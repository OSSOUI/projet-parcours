"""Journal d'un run : evenements valides d'un cote, rejets de l'autre (F3, F4).

Deux fichiers par run, et c'est volontaire :
  runs/<run>.jsonl         les evenements conformes au contrat
  runs/<run>.rejets.jsonl  ceux qui ne le sont pas, avec la raison

Le fichier reste la reference : c'est lui qui permet le rejeu sans appel
LLM (E3). Kafka s'y branche (bus.py) : il recoit les memes evenements, apres
leur ecriture, et une panne de Kafka ne touche jamais le fichier.

Chaque evenement conforme porte seq (contrat 1.9.0) : son rang parmi les
evenements conformes du run, 0 pour l'en-tete. Un evenement rejete n'en
consomme pas, si bien que seq vaut le numero de ligne du fichier et qu'un
trou dans les seq recus par un consommateur est une perte, pas un rejet.

Garanties d'ecriture (P2) :
  - un nom de run deja utilise est refuse : rien n'est jamais ecrase ;
  - l'en-tete de run est la premiere ligne, et la seule : un evenement
    conforme sans en-tete, ou un en-tete invalide, arrete le run ;
  - le regime du contrat est celui de l'en-tete, pour toute la vie du journal ;
  - seq contigu, t_sim qui ne recule pas, enveloppe intouchable par le corps ;
  - JSON standard (ni NaN ni Infinity), verifie avant toute ecriture ;
  - une ligne est ecrite en entier ou pas du tout : sur interruption ou erreur
    disque, le fichier revient a la derniere ligne complete ; une erreur disque
    met le journal en echec et arrete le run (JournalEcriture) ;
  - fsync a la fermeture ; un verrou serialise les ecritures.
On ne rouvre jamais un journal pour le completer : un run interrompu reste
clos tel quel, et se relance sous un autre nom.
"""
import copy
import json
import os
import threading
from datetime import datetime

from . import contrat

# Champs que le Journal remplit lui-meme : un producteur ne les fournit jamais.
ENVELOPPE = ("schema", "run", "seq", "t_sim", "t_sim_lisible", "t_emission", "t_traitement")
# Fichiers qu'un Journal cree pour son run : un seul suffit a dire le nom utilise.
SUFFIXES = (".jsonl", ".rejets.jsonl", ".kafka.json")


class JournalExistant(FileExistsError):
    """Le nom de run est deja utilise : on n'ecrase jamais un journal."""


class JournalInvalide(ValueError):
    """Usage impossible : evenement conforme sans en-tete, en-tete invalide, journal ferme."""


class JournalEcriture(RuntimeError):
    """Ecriture impossible : le journal est en echec et le run doit s'arreter.

    Ni OSError ni KeyboardInterrupt : aucun `except` existant ne l'avale."""


def nom_libre(dossier, nom_run, autres=()):
    """Leve JournalExistant si un fichier du run existe deja dans dossier.

    autres : suffixes de plus, ecrits par l'appelant (.direct.jsonl pour simuler).
    """
    pris = [nom_run + s for s in SUFFIXES + tuple(autres)
            if os.path.exists(os.path.join(dossier, nom_run + s))]
    if pris:
        raise JournalExistant(f"run {nom_run!r} deja utilise : {', '.join(pris)} existe(nt) "
                              f"deja dans {dossier}. Choisir un autre nom (--nom).")


class _Fichier:
    """Fichier en ajout dont chaque ligne est ecrite entiere ou pas du tout."""

    def __init__(self, chemin):
        self.chemin = chemin
        self.f = open(chemin, "xb", buffering=0)   # sans tampon : une ligne = des write() directs
        self.taille = 0

    def ajouter(self, ligne):
        """Ecrit ligne en entier (write() peut n'en prendre qu'une partie)."""
        debut = self.taille
        vue = memoryview(ligne)
        while vue:
            n = self.f.write(vue)
            vue = vue[n:]
        self.taille = debut + len(ligne)

    def ramener(self, taille):
        os.ftruncate(self.f.fileno(), taille)
        self.f.seek(taille)
        self.taille = taille

    def fermer(self):
        try:
            os.fsync(self.f.fileno())
        finally:
            self.f.close()


class Journal:
    def __init__(self, dossier, nom_run, horloge, bus=None):
        os.makedirs(dossier, exist_ok=True)
        nom_libre(dossier, nom_run)
        self.nom_run = nom_run
        self.horloge = horloge
        self.chemin = os.path.join(dossier, f"{nom_run}.jsonl")
        self.chemin_rejets = os.path.join(dossier, f"{nom_run}.rejets.jsonl")
        self.chemin_kafka = os.path.join(dossier, f"{nom_run}.kafka.json")
        try:
            self._f = _Fichier(self.chemin)
        except FileExistsError as e:
            raise JournalExistant(f"run {nom_run!r} deja utilise : {self.chemin}") from e
        self._r = None
        self.bus = bus          # publication Kafka, facultative (exigence C1)
        self.nb_ecrits = 0
        self.nb_rejets = 0
        self.regime = None      # celui de l'en-tete, fixe a son ecriture
        self.derniere_raison = None   # raison du dernier rejet (incident V5)
        self._t_prec = None
        self._etat = "ouvert"   # ouvert, echec, ferme
        self._verrou = threading.Lock()

    @property
    def ferme(self):
        return self._etat == "ferme"

    def ecrire(self, schema, **corps):
        """Enveloppe, verifie puis enregistre un evenement.

        Renvoie l'evenement ecrit, ou None s'il est rejete (isole dans les rejets).
        Leve JournalInvalide (evenement conforme sans en-tete, en-tete invalide,
        journal ferme) et JournalEcriture (disque) : dans ces cas le run s'arrete.
        """
        with self._verrou:
            if self._etat == "ferme":
                raise JournalInvalide(f"{self.chemin} : journal ferme")
            if self._etat == "echec":
                raise JournalEcriture(f"{self.chemin} : journal en echec, plus aucune ecriture")
            entete = self.nb_ecrits == 0 and schema in contrat.SCHEMAS_RUN
            evt = {
                "schema": schema,
                "run": self.nom_run,
                "seq": self.nb_ecrits,
                "t_sim": self.horloge.minutes,
                "t_sim_lisible": self.horloge.lisible(),
                "t_emission": datetime.now().isoformat(timespec="milliseconds"),
                "t_traitement": None,
            }
            reserves = sorted(set(corps) & set(ENVELOPPE))
            raison, ligne = None, None
            if reserves:
                raison = f"champs d'enveloppe dans le corps : {reserves}"
                del evt["seq"]                       # un rejet ne consomme pas de seq
                evt.update(corps)                    # il montre ce qui a ete tente
            else:
                evt.update(corps)
                ok, raison = contrat.verifier(evt, None if entete else self.regime)
            if raison is None and schema in contrat.SCHEMAS_OBSERVATEUR:
                # Le journal du monde est ce que le monde peut relire ; la
                # narratrice n'y entre pas (elle a son fichier, narratrice.py).
                raison = f"{schema} : evenement d'observateur hors du journal du monde"
            if raison is None and self.nb_ecrits and schema in contrat.SCHEMAS_RUN:
                raison = "second en-tete de run : l'en-tete est unique, en premiere ligne"
            if raison is None and self._t_prec is not None and evt["t_sim"] < self._t_prec:
                raison = f"le temps simule recule : {evt['t_sim']} apres {self._t_prec}"
            if raison is None:
                try:
                    ligne = (json.dumps(evt, ensure_ascii=False, allow_nan=False)
                             + "\n").encode("utf-8")
                except (TypeError, ValueError) as e:
                    raison = f"evenement non serialisable en JSON standard : {e}"[:300]
            if raison is not None:
                if not reserves:
                    del evt["seq"]
                self._rejeter(evt, raison)
                if entete:
                    raise JournalInvalide(f"en-tete de run invalide, run arrete : {raison}")
                return None
            if self.nb_ecrits == 0 and not entete:
                raise JournalInvalide(f"{schema} conforme mais aucun en-tete de run ecrit : "
                                      "l'en-tete (run.v1 ou run.v2) doit etre la premiere ligne")
            if entete:
                # Calcule avant l'ecriture : aucune fenetre ou l'en-tete serait
                # ecrit sans que son regime s'applique a la suite.
                self.regime = contrat.regime(copy.deepcopy(evt))
            self._ajouter(self._f, ligne, "nb_ecrits")
            self._t_prec = evt["t_sim"]
            # Seuls les evenements ecrits partent dans Kafka, apres le fichier :
            # un consommateur n'a pas a re-valider, et Kafka ne touche jamais au fichier.
            if self.bus:
                try:
                    self.bus.publier(evt)
                except Exception as e:  # noqa: BLE001 : Kafka ne doit rien casser ici
                    print(f"  [Kafka : publication impossible ({e}), le fichier continue]")
            return evt

    def verifier_avant(self, schema, **corps):
        """(ok, raison) qu'aurait ecrire(schema, **corps) maintenant, sans rien ecrire.

        V5 (P4, P5) : un effet sur le monde (injection, publication) n'a lieu que si
        l'evenement qui le decrit sera accepte. Memes controles qu'ecrire : contrat
        dans le regime de l'en-tete, enveloppe, temps qui ne recule pas.
        """
        with self._verrou:
            if self._etat != "ouvert" or self.nb_ecrits == 0:
                return False, f"journal {self._etat}, ou sans en-tete"
            reserves = sorted(set(corps) & set(ENVELOPPE))
            if reserves:
                return False, f"champs d'enveloppe dans le corps : {reserves}"
            evt = {"schema": schema, "run": self.nom_run, "seq": self.nb_ecrits,
                   "t_sim": self.horloge.minutes, "t_sim_lisible": self.horloge.lisible(),
                   "t_emission": datetime.now().isoformat(timespec="milliseconds"),
                   "t_traitement": None, **copy.deepcopy(corps)}
            if schema in contrat.SCHEMAS_RUN or schema in contrat.SCHEMAS_OBSERVATEUR:
                return False, f"{schema} : pas un evenement du monde"
            ok, raison = contrat.verifier(evt, self.regime)
            if ok and self._t_prec is not None and evt["t_sim"] < self._t_prec:
                ok, raison = False, f"le temps simule recule : {evt['t_sim']} apres {self._t_prec}"
            if ok:
                try:
                    json.dumps(evt, ensure_ascii=False, allow_nan=False)
                except (TypeError, ValueError) as e:
                    ok, raison = False, f"evenement non serialisable en JSON standard : {e}"[:300]
            return ok, raison

    def isoler(self, contenu, raison, origine):
        """Isole dans les rejets une entree venue d'ailleurs que le simulateur.

        origine dit d'ou elle vient ("commande" : topic des commandes de la scene).
        Rien n'entre dans le journal du monde, aucun seq n'est consomme, rien ne
        part dans Kafka : comme un evenement rejete, avec sa provenance en plus.
        """
        with self._verrou:
            if self._etat == "ferme":
                raise JournalInvalide(f"{self.chemin} : journal ferme")
            if self._etat == "echec":
                raise JournalEcriture(f"{self.chemin} : journal en echec, plus aucune ecriture")
            self._rejeter(contenu, raison, origine)

    def _ajouter(self, fichier, ligne, compteur):
        """Ajoute une ligne entiere et incremente compteur, ou ni l'un ni l'autre.

        L'increment fait partie de la zone protegee : sur exception, le fichier
        n'est ramene a sa taille d'avant que si le compteur n'a pas bouge. Une
        interruption tombee entre l'ecriture et l'increment ne laisse donc ni
        ligne sans seq, ni seq en double. KeyboardInterrupt est relance tel
        quel (le run se termine proprement, bilan compris) ; toute autre
        erreur met le journal en echec et leve JournalEcriture.
        """
        n0, debut = getattr(self, compteur), fichier.taille
        try:
            fichier.ajouter(ligne)
            setattr(self, compteur, n0 + 1)
        except BaseException as e:
            if getattr(self, compteur) == n0:
                try:
                    fichier.ramener(debut)
                except OSError:
                    self._etat = "echec"
            if isinstance(e, KeyboardInterrupt) and self._etat != "echec":
                raise
            self._etat = "echec"
            raise JournalEcriture(f"{fichier.chemin} : ecriture impossible ({e!r}) ; "
                                  "fichier ramene a sa derniere ligne complete") from e

    def _rejeter(self, evt, raison, origine=None):
        self.derniere_raison = raison
        rejet = {"raison": raison, "seq_suivant": self.nb_ecrits,
                 "t_rejet": datetime.now().isoformat(timespec="milliseconds"),
                 "evenement": evt}
        if origine is not None:
            rejet["origine"] = origine
        try:
            texte = json.dumps(rejet, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError):
            texte = json.dumps({**rejet, "evenement": repr(evt)[:4000]}, ensure_ascii=False)
        if self._r is None:
            try:
                self._r = _Fichier(self.chemin_rejets)
            except OSError as e:
                self._etat = "echec"
                raise JournalEcriture(f"{self.chemin_rejets} : creation impossible ({e})") from e
        self._ajouter(self._r, (texte + "\n").encode("utf-8"), "nb_rejets")
        if self.nb_rejets == 1:
            print(f"  [evenement non conforme isole : {raison}]")

    def fermer(self):
        """Vide sur disque (fsync) et ferme. Sans effet la deuxieme fois."""
        with self._verrou:
            if self._etat == "ferme":
                return
            self._etat = "ferme"
            erreurs = []
            for fichier in (self._f, self._r):
                if fichier is None:
                    continue
                try:
                    fichier.fermer()
                except OSError as e:
                    erreurs.append(f"{fichier.chemin} : {e}")
            if self.bus:
                # Bilan du producteur, que verifier_kafka.py confronte au topic (C1).
                try:
                    bilan = self.bus.fermer()
                except Exception as e:  # noqa: BLE001
                    bilan = {"erreur": f"fermeture du bus impossible : {e}"}
                with open(self.chemin_kafka, "x", encoding="utf-8") as f:
                    json.dump({**bilan, "ecrits": self.nb_ecrits}, f, ensure_ascii=False, indent=1)
            if erreurs:
                raise JournalEcriture("fermeture incomplete, donnees peut-etre perdues : "
                                      + " ; ".join(erreurs))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fermer()


class JournalIllisible(ValueError):
    pass


def lire(chemin):
    """Les evenements d'un run, chacun avec son seq, anciens runs compris.

    Avant le contrat 1.9.0, les evenements n'avaient pas de seq. Le journal
    etait alors aussi le seul ecrivain du fichier, ouvert en "w", une ligne par
    evenement conforme, dans l'ordre d'ecriture : le numero de ligne (a partir
    de 0) est donc ce seq. On ne le suppose pas, on le verifie : un seul run
    par fichier, l'en-tete en premiere ligne et nulle part ailleurs, aucune
    ligne vide, illisible ou tronquee (la derniere finit par un saut de ligne),
    et un temps simule qui ne recule jamais. Sinon JournalIllisible, plutot
    qu'un identifiant faux. Un seq present doit valoir le numero de ligne.
    Verifie le 4 novembre 2026 sur les 120 journaux de runs/, et le 8 decembre
    sur les 182 : tous passent.
    """
    evenements, runs, t_prec = [], set(), None
    with open(chemin, encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            if not ligne.endswith("\n"):
                raise JournalIllisible(f"{chemin}:{i + 1} : derniere ligne tronquee "
                                       "(pas de saut de ligne final)")
            try:
                e = json.loads(ligne)
            except ValueError:
                raise JournalIllisible(f"{chemin}:{i + 1} : ligne illisible")
            if i == 0 and e.get("schema") not in contrat.SCHEMAS_RUN:
                raise JournalIllisible(f"{chemin} : pas d'en-tete de run en tete")
            if i > 0 and e.get("schema") in contrat.SCHEMAS_RUN:
                raise JournalIllisible(f"{chemin}:{i + 1} : second en-tete de run")
            if e.get("seq", i) != i:
                raise JournalIllisible(f"{chemin}:{i + 1} : seq {e['seq']} au lieu de {i}")
            if t_prec is not None and e["t_sim"] < t_prec:
                raise JournalIllisible(f"{chemin}:{i + 1} : le temps simule recule")
            t_prec = e["t_sim"]
            runs.add(e.get("run"))
            e.setdefault("seq", i)
            evenements.append(e)
    if not evenements:
        raise JournalIllisible(f"{chemin} : journal vide, sans en-tete de run")
    if len(runs) > 1:
        raise JournalIllisible(f"{chemin} : plusieurs runs dans un fichier {sorted(runs)}")
    return evenements


def identifiant(evt):
    """L'identifiant d'un evenement, cite par la narratrice et l'analyse."""
    return f"{evt['run']}#{evt['seq']}"
