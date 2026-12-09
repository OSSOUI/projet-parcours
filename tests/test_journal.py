"""Journal du monde (P2) : creation exclusive, en-tete, seq, temps, serialisation, pannes.

Aucun appel au modele. Les journaux de ce test vivent dans des dossiers temporaires ;
seul le groupe 14 cree des noms _test_journal_* dans runs/ et les efface ensuite.
La non-regression du rejeu (P0) se verifie a cote : python3 rejeu_reference.py --verifier.

    python3 tests/test_journal.py
"""
import contextlib
import copy
import errno
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import types

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import simuler  # noqa: E402
from ephemere import boucle_v2, contrat, journal, population, population_v2  # noqa: E402
from ephemere import reseau as reseau_v2  # noqa: E402
from ephemere.agents_llm import DecideurLLM  # noqa: E402
from ephemere.contrat import SENS  # noqa: E402
from ephemere.horloge import MINUTES_PAR_JOUR as JOUR, Horloge  # noqa: E402
from ephemere.journal import Journal  # noqa: E402
from ephemere.monde import Monde  # noqa: E402
from ephemere.rag import Base  # noqa: E402
from ephemere.regles_v1 import Regles  # noqa: E402
from ephemere.regles_v2 import ReglesV2  # noqa: E402

RUNS = os.path.join(RACINE, "runs")
REFERENCE = "a2c363d"   # dernier commit avant P2 : son Journal sert d'etalon d'octets
echecs = []


def controler(nom, condition, detail=""):
    # Sur la vraie sortie : certains groupes taisent les messages du Journal.
    print(f"  {'ok  ' if condition else 'ECHEC'} {nom}", file=sys.__stdout__)
    if not condition:
        echecs.append(nom)
        if detail != "":
            print(f"        {str(detail)[:600]}", file=sys.__stdout__)


def leve(fonction, *args, **kw):
    """Le type de l'exception levee, ou None."""
    try:
        fonction(*args, **kw)
    except BaseException as e:  # noqa: BLE001 : on veut voir KeyboardInterrupt aussi
        return type(e)
    return None


ENTETE = dict(mode="synchrone", nb_agents=2, graine=1, jours=1, config="tessaline.json",
              version_contrat=contrat.VERSION_CONTRAT, modele_social="v1")
DEC = dict(agent="a", porte=True, categorie="tendance", sens="s", raison="r",
           moteur="regles", valide=True)


def octets(chemin):
    with open(chemin, "rb") as f:
        return f.read()


def seqs(chemin):
    return [json.loads(l)["seq"] for l in octets(chemin).decode("utf-8").splitlines()]


def rejets(chemin):
    if not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f]


def ouvert(d, nom, h=None, bus=None):
    """Un journal avec son en-tete deja ecrit."""
    j = Journal(d, nom, h or Horloge(0), bus=bus)
    j.ecrire("run.v2", **ENTETE)
    return j


class Panne:
    """Fichier qui tombe en panne au prochain write : apres `ecrits` octets, leve `erreur`."""

    def __init__(self, f, ecrits, erreur):
        self._f, self.ecrits, self.erreur, self.declenchee = f, ecrits, erreur, False

    def write(self, b):
        if self.declenchee:
            return self._f.write(b)
        self.declenchee = True
        n = len(b) if self.ecrits is None else self.ecrits
        if n:
            self._f.write(bytes(b[:n]))
        raise self.erreur

    def __getattr__(self, nom):
        return getattr(self._f, nom)


class Bus:
    """Bus Kafka factice : note ce qu'on lui publie ; peut tomber en panne."""

    def __init__(self, panne_publier=False, panne_fermer=False):
        self.recus, self.panne_publier, self.panne_fermer = [], panne_publier, panne_fermer

    def publier(self, evt):
        if self.panne_publier:
            raise RuntimeError("broker injoignable")
        self.recus.append(copy.deepcopy(evt))

    def fermer(self):
        if self.panne_fermer:
            raise RuntimeError("broker injoignable a la fermeture")
        return {"publies": len(self.recus)}


# ------------------------------------------------------------------ 1. creation exclusive

print("1. Un nom de run deja utilise est refuse, sans rien toucher")
with tempfile.TemporaryDirectory() as d:
    for suffixe in (".jsonl", ".rejets.jsonl", ".kafka.json"):
        chemin = os.path.join(d, f"r{suffixe}")
        with open(chemin, "wb") as f:
            f.write(b'{"ancien": true}\n')
        avant = octets(chemin)
        controler(f"{suffixe} existant : JournalExistant",
                  leve(Journal, d, "r", Horloge(0)) is journal.JournalExistant)
        controler(f"{suffixe} existant : fichier intact, rien d'autre cree",
                  octets(chemin) == avant and os.listdir(d) == [os.path.basename(chemin)],
                  os.listdir(d))
        os.remove(chemin)
    controler("JournalExistant est un FileExistsError",
              issubclass(journal.JournalExistant, FileExistsError))
    controler("nom libre : aucune exception", leve(journal.nom_libre, d, "r") is None)
    with open(os.path.join(d, "r.direct.jsonl"), "w") as f:
        f.write("{}\n")
    controler("nom_libre avec autres=(.direct.jsonl,) voit la telemetrie",
              leve(journal.nom_libre, d, "r", autres=(".direct.jsonl",))
              is journal.JournalExistant)
    controler("sans autres, le Journal seul ne regarde pas .direct.jsonl",
              leve(journal.nom_libre, d, "r") is None)
    with open(os.path.join(d, "r.pont.log"), "w") as f:
        f.write("x")
    controler("un fichier annexe d'un autre outil (.pont.log) ne bloque pas le nom",
              leve(journal.nom_libre, os.path.join(d), "q") is None
              and leve(journal.nom_libre, d, "r") is None)
    j = ouvert(d, "neuf")
    j.fermer()
    controler("deux Journal successifs sous le meme nom : le second est refuse",
              leve(Journal, d, "neuf", Horloge(0)) is journal.JournalExistant)


# ------------------------------------------------------------------ 2. en-tete

print("\n2. En-tete unique, en premiere ligne")
with tempfile.TemporaryDirectory() as d:
    j = Journal(d, "a", Horloge(0))
    controler("evenement conforme avant l'en-tete : JournalInvalide",
              leve(j.ecrire, "decision.v1", **DEC) is journal.JournalInvalide)
    controler("... et rien n'est ecrit", octets(j.chemin) == b"" and j.nb_ecrits == 0)
    j.fermer()

    j = Journal(d, "b", Horloge(0))
    controler("en-tete invalide (modele_social v9) : JournalInvalide",
              leve(j.ecrire, "run.v2", **{**ENTETE, "modele_social": "v9"})
              is journal.JournalInvalide)
    controler("... fichier vide, l'en-tete refuse est trace dans les rejets",
              octets(j.chemin) == b"" and len(rejets(j.chemin_rejets)) == 1)
    j.fermer()

    j = Journal(d, "c", Horloge(0))
    controler("en-tete illisible (version 3.0.0) : JournalInvalide",
              leve(j.ecrire, "run.v2", **{**ENTETE, "version_contrat": "3.0.0"})
              is journal.JournalInvalide)
    j.fermer()

    with contextlib.redirect_stdout(io.StringIO()):
        j = Journal(d, "e", Horloge(0))
        refuse = j.ecrire("narratrice.v1", source="x", empreinte_source=None, mode="post",
                          periode=1, taille="llm_grand", modele="m", temperature=0.3,
                          empreinte_prompt="e", version_contrat="1")
        tete = j.ecrire("run.v2", **ENTETE)
    controler("evenement non conforme avant l'en-tete : isole, sans arret",
              refuse is None and j.nb_rejets == 1)
    controler("... puis l'en-tete recoit seq 0", tete is not None and tete["seq"] == 0)
    with contextlib.redirect_stdout(io.StringIO()):
        second = j.ecrire("run.v2", **ENTETE)
        apres = j.ecrire("decision.v1", **DEC)
    controler("second en-tete : refuse, sans consommer de seq",
              second is None and apres["seq"] == 1 and "second en-tete"
              in rejets(j.chemin_rejets)[-1]["raison"])
    j.fermer()
    controler("journal lisible, seq 0..1", [e["seq"] for e in journal.lire(j.chemin)] == [0, 1])


# ------------------------------------------------------------------ 3. seq et enveloppe

print("\n3. seq contigu ; le corps ne touche pas a l'enveloppe")
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    j = ouvert(d, "s")
    resultats = {}
    for cle, valeur in (("seq", 7), ("run", "autre"), ("t_sim", 99), ("t_sim_lisible", "J09"),
                        ("t_emission", "x"), ("t_traitement", "x")):
        resultats[cle] = j.ecrire("decision.v1", **DEC, **{cle: valeur})
    j.ecrire("decision.v1", **{**DEC, "categorie": "licorne"})
    for _ in range(3):
        j.ecrire("decision.v1", **DEC)
    j.fermer()
    controler("chaque cle d'enveloppe dans le corps est refusee",
              all(v is None for v in resultats.values()), resultats)
    controler("raison explicite", all("enveloppe" in r["raison"] for r in rejets(j.chemin_rejets)[:6]))
    controler("seq contigus apres 7 rejets : 0..3", seqs(j.chemin) == [0, 1, 2, 3], seqs(j.chemin))
    rs = rejets(j.chemin_rejets)
    controler("rejets : seq_suivant et t_rejet, aucun seq dans l'evenement refuse",
              [r["seq_suivant"] for r in rs] == [1] * 7
              and all(re.match(r"\d{4}-\d\d-\d\dT", r["t_rejet"]) for r in rs)
              and all("seq" not in r["evenement"] or r["evenement"]["seq"] == 7 for r in rs))
    controler("le rejet garde ce que le producteur a tente (seq=7 visible)",
              rs[0]["evenement"].get("seq") == 7)


# ------------------------------------------------------------------ 4. temps

print("\n4. t_sim monotone a l'ecriture")
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    h = Horloge(0)
    j = ouvert(d, "t", h)
    h.minutes = 100
    j.ecrire("decision.v1", **DEC)
    h.minutes = 50
    recul = j.ecrire("decision.v1", **DEC)
    h.minutes = 100
    egal = j.ecrire("decision.v1", **DEC)
    j.fermer()
    controler("recul refuse", recul is None and "recule" in rejets(j.chemin_rejets)[0]["raison"])
    controler("meme minute acceptee", egal is not None and egal["seq"] == 2)
    controler("journal lisible", len(journal.lire(j.chemin)) == 3)


# ------------------------------------------------------------------ 5. serialisation

print("\n5. Serialisation verifiee avant toute ecriture ; NaN et Infinity refuses")
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    j = ouvert(d, "n")
    taille = os.path.getsize(j.chemin)
    res = {}
    for nom, details in (("ensemble", {"k": {1, 2}}), ("objet", {"k": object()}),
                         ("nan", {"k": float("nan")}), ("inf", {"k": float("inf")}),
                         ("-inf", {"k": -float("inf")})):
        res[nom] = leve(j.ecrire, "incident.v1", agent="a", nature="x", details=details) \
            or j.nb_ecrits
    kwh = j.ecrire("energie.v1", outil=None, kwh=float("nan"), co2_kg=None, portee="p", note="n")
    j.fermer()
    controler("ecrire ne leve pas, rien n'est ecrit", all(v == 1 for v in res.values())
              and kwh is None and os.path.getsize(j.chemin) == taille, res)
    texte = octets(j.chemin).decode()
    controler("ni NaN ni Infinity dans le journal", "NaN" not in texte and "Infinity" not in texte)
    rs = rejets(j.chemin_rejets)
    controler("6 rejets, raison 'non serialisable', fichier de rejets lisible",
              len(rs) == 6 and all("serialisable" in r["raison"] for r in rs), [r["raison"] for r in rs])


# ------------------------------------------------------------------ 6. pannes

print("\n6. Interruptions et erreurs disque : jamais de ligne partielle ni de seq en double")
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    for nom, ecrits in (("apres l'ecriture complete", None), ("au milieu de la ligne", 25),
                        ("avant le premier octet", 0)):
        j = ouvert(d, f"k{len(os.listdir(d))}")
        j.ecrire("decision.v1", **DEC)
        avant = octets(j.chemin)
        j._f.f = Panne(j._f.f, ecrits, KeyboardInterrupt())
        interrompu = leve(j.ecrire, "decision.v1", **DEC) is KeyboardInterrupt
        tronque = octets(j.chemin) == avant and j.nb_ecrits == 2
        suite = j.ecrire("decision.v1", **DEC)
        j._f.f = j._f.f._f
        j.ecrire("bilan.v1", appels=0, tokens_entree=0, tokens_sortie=0, duree_run_s=0.0,
                 interrompu=True, incidents=0, par_taille={})
        j.fermer()
        controler(f"Ctrl-C {nom} : relance, fichier ramene a la derniere ligne complete",
                  interrompu and tronque, (interrompu, tronque))
        controler(f"Ctrl-C {nom} : le run continue, seq contigus, journal lisible",
                  suite["seq"] == 2 and seqs(j.chemin) == [0, 1, 2, 3]
                  and len(journal.lire(j.chemin)) == 4)

    j = ouvert(d, "disque")
    j.ecrire("decision.v1", **DEC)
    avant = octets(j.chemin)
    j._f.f = Panne(j._f.f, 30, OSError(errno.ENOSPC, "No space left on device"))
    e1 = leve(j.ecrire, "decision.v1", **DEC)
    controler("disque plein : JournalEcriture", e1 is journal.JournalEcriture)
    controler("... fichier tronque a la derniere ligne complete", octets(j.chemin) == avant)
    j._f.f = j._f.f._f
    controler("... journal en echec : toute ecriture suivante est refusee",
              leve(j.ecrire, "decision.v1", **DEC) is journal.JournalEcriture
              and octets(j.chemin) == avant)
    controler("... fermer() fonctionne", leve(j.fermer) is None)
    controler("... journal lisible (sans bilan)", len(journal.lire(j.chemin)) == 2)

    j = ouvert(d, "rejets_disque")
    with contextlib.redirect_stdout(io.StringIO()):
        j.ecrire("decision.v1", **{**DEC, "categorie": "licorne"})
    j._r.f = Panne(j._r.f, 5, OSError(errno.EIO, "I/O error"))
    controler("echec d'ecriture d'un rejet : JournalEcriture, run arrete",
              leve(j.ecrire, "decision.v1", **{**DEC, "categorie": "licorne"})
              is journal.JournalEcriture and leve(j.ecrire, "decision.v1", **DEC)
              is journal.JournalEcriture)
    j._r.f = j._r.f._f
    j.fermer()
    controler("JournalEcriture n'est ni un OSError ni un KeyboardInterrupt (rien ne l'avale)",
              not issubclass(journal.JournalEcriture, (OSError, KeyboardInterrupt)))


# ------------------------------------------------------------------ 7. regime

print("\n7. Regime du contrat fixe par l'en-tete pour toute la vie du Journal")
PARAMETRES = {"pas_min": JOUR, "releve_min": JOUR, "minutes_par_seconde": 5.0,
              "pionnieres_simultanees": False, "passages": 3}
ARCHIVE = {"fichier": "r.archive.json", "config": "sha256:" + "a" * 64,
           "corpus": "sha256:" + "b" * 64, "prompts": "sha256:" + "c" * 64,
           "git_commit": "a2c363d", "git_propre": True}
DEC2 = dict(DEC, t_decision=JOUR, t_effet=JOUR, latence_s=None, reflexion_min=0,
            reponse_brute=None)
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    j = ouvert(d, "r1")
    controler("1.11.0 : regime 1.x tolerant", j.regime.majeure == 1 and not j.regime.strict)
    h = Horloge(0)
    j2 = Journal(d, "r2", h)
    tete = dict(ENTETE, version_contrat="2.0.0", parametres=copy.deepcopy(PARAMETRES),
                archive=dict(ARCHIVE))
    j2.ecrire("run.v2", **tete)
    tete["parametres"]["pas_min"] = 60          # le producteur modifie son dictionnaire
    h.minutes = JOUR
    controler("2.0.0 v1 : regime strict", j2.regime.strict)
    controler("le regime ne suit pas une modification ulterieure du producteur",
              j2.regime.parametres["pas_min"] == JOUR)
    controler("2.x v1 : champ inconnu refuse", j2.ecrire("decision.v1", **DEC2, humeur="x") is None)
    controler("2.x v1 : champ exige absent refuse",
              j2.ecrire("decision.v1", **{k: v for k, v in DEC2.items() if k != "t_effet"}) is None)
    controler("2.x v1 : decision complete acceptee", j2.ecrire("decision.v1", **DEC2) is not None)
    h.minutes = JOUR + 60
    controler("2.x v1 synchrone : decision hors de la grille de pas refusee",
              j2.ecrire("decision.v1", **dict(DEC2, t_decision=JOUR + 60, t_effet=JOUR + 60))
              is None)
    j3 = Journal(d, "r3", Horloge(0))
    j3.ecrire("run.v2", **dict(ENTETE, version_contrat="2.0.0", modele_social="v2"))
    controler("2.x v2 : tolerant, champ inconnu accepte",
              not j3.regime.strict and j3.ecrire("decision.v1", **DEC, humeur="x") is not None)
    for x in (j, j2, j3):
        x.fermer()


# ------------------------------------------------------------------ 8. fermeture

print("\n8. Fermeture : idempotente, fsync, rien apres")
with tempfile.TemporaryDirectory() as d:
    appels = []
    vrai_fsync = journal.os.fsync
    journal.os.fsync = lambda fd: appels.append(fd) or vrai_fsync(fd)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            j = ouvert(d, "f", bus=Bus())
            j.ecrire("decision.v1", **{**DEC, "categorie": "licorne"})
            j.fermer()
            deux = leve(j.fermer)
    finally:
        journal.os.fsync = vrai_fsync
    controler("fsync a la fermeture (journal et rejets)", len(appels) == 2, appels)
    controler("double fermer() sans erreur", deux is None)
    controler("ecrire apres fermer : JournalInvalide",
              leve(j.ecrire, "decision.v1", **DEC) is journal.JournalInvalide)
    controler(".kafka.json ecrit a la fermeture", json.load(open(j.chemin_kafka))["ecrits"] == 1)
    with tempfile.TemporaryDirectory() as d2:
        with Journal(d2, "w", Horloge(0)) as jw:
            jw.ecrire("run.v2", **ENTETE)
        controler("le gestionnaire de contexte ferme le journal", jw.ferme)


# ------------------------------------------------------------------ 9. lire()

print("\n9. lire() : en-tete unique, ligne finale complete")
with tempfile.TemporaryDirectory() as d:
    tete = json.dumps({"schema": "run.v2", "run": "x", "seq": 0, "t_sim": 0, **ENTETE})
    dec = json.dumps({"schema": "decision.v1", "run": "x", "seq": 1, "t_sim": 0, **DEC})
    cas = {"second en-tete": tete + "\n" + tete.replace('"seq": 0', '"seq": 1') + "\n",
           "ligne finale tronquee": tete + "\n" + dec[:30],
           "ligne finale sans saut de ligne": tete + "\n" + dec,
           "journal vide": ""}
    for nom, texte in cas.items():
        chemin = os.path.join(d, re.sub(r"\W", "_", nom) + ".jsonl")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(texte)
        controler(f"{nom} : JournalIllisible", leve(journal.lire, chemin) is journal.JournalIllisible)
    chemin = os.path.join(d, "sain.jsonl")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(tete + "\n" + dec + "\n")
    controler("journal sain : lu", len(journal.lire(chemin)) == 2)


# ------------------------------------------------------------------ 10. Kafka et verrou

print("\n10. Kafka ne recoit que l'accepte ; une panne Kafka ne touche pas le fichier ; verrou")
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    bus = Bus()
    j = ouvert(d, "k", bus=bus)
    j.ecrire("decision.v1", **{**DEC, "categorie": "licorne"})
    j.ecrire("decision.v1", **DEC, seq=4)
    j.ecrire("decision.v1", **DEC)
    j.fermer()
    fichier = [json.loads(l) for l in octets(j.chemin).decode().splitlines()]
    controler("Kafka recoit exactement les evenements ecrits, dans l'ordre des seq",
              bus.recus == fichier and [e["seq"] for e in bus.recus] == [0, 1])
    for etiquette, b in (("publier", Bus(panne_publier=True)), ("fermer", Bus(panne_fermer=True))):
        j = ouvert(d, f"kp_{etiquette}", bus=b)
        ok = j.ecrire("decision.v1", **DEC) is not None
        ferme = leve(j.fermer)
        controler(f"panne Kafka a {etiquette} : journal complet et lisible, aucune exception",
                  ok and ferme is None and len(journal.lire(j.chemin)) == 2)

    j = ouvert(d, "fils")
    erreurs = []

    def ecrire_beaucoup():
        try:
            for _ in range(250):
                j.ecrire("decision.v1", **DEC)
        except BaseException as e:  # noqa: BLE001
            erreurs.append(e)
    fils = [threading.Thread(target=ecrire_beaucoup) for _ in range(8)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    j.fermer()
    controler("8 fils x 250 ecritures : 2001 lignes, seq 0..2000, journal lisible",
              not erreurs and seqs(j.chemin) == list(range(2001))
              and len(journal.lire(j.chemin)) == 2001, erreurs[:1])


# ------------------------------------------------------------------ 11. historique

PROTEGES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "journaux_proteges.json"), encoding="utf-8"))


def controler_proteges(cle, presents):
    """Chaque fichier protege est present ; les fichiers apparus depuis sont acceptes
    (et controles comme les autres par la boucle qui suit)."""
    noms = {os.path.basename(f) for f in presents}
    manquants = sorted(set(PROTEGES[cle]) - noms)
    controler(f"{len(PROTEGES[cle])} {cle} proteges presents ({len(noms)} lus, "
              f"{len(noms - set(PROTEGES[cle]))} apparus depuis le releve)", not manquants, manquants[:5])


print("\n11. Les journaux et les narrations restent lisibles (tests/journaux_proteges.json)")
mondes = [f for f in sorted(glob.glob(os.path.join(RUNS, "*.jsonl")))
          if os.path.basename(f).count(".") == 1]
illisibles = []
for f in mondes:
    try:
        journal.lire(f)
    except journal.JournalIllisible as e:
        illisibles.append(str(e))
controler_proteges("journaux", mondes)
controler(f"{len(mondes)} journaux lus par lire()", not illisibles, illisibles[:3])
narrations = sorted(glob.glob(os.path.join(RUNS, "*.narration.jsonl")))
mauvaises = []
for f in narrations:
    b = octets(f)
    lignes = [json.loads(l) for l in b.decode("utf-8").splitlines()]
    if not b.endswith(b"\n") or [e["seq"] for e in lignes] != list(range(len(lignes))) \
            or lignes[0]["schema"] != "narratrice.v1":
        mauvaises.append(f)
controler_proteges("narrations", narrations)
controler(f"{len(narrations)} narrations lisibles (seq contigus, en-tete narratrice.v1)",
          not mauvaises, mauvaises[:3])


# ------------------------------------------------------------------ 12. octets identiques

print(f"\n12. Octets identiques au Journal d'avant P2 ({REFERENCE}), hors t_emission")


def journal_de_reference():
    code = subprocess.run(["git", "-C", RACINE, "show", f"{REFERENCE}:ephemere/journal.py"],
                          capture_output=True, text=True, check=True).stdout
    module = types.ModuleType("ephemere._journal_reference")
    module.__package__ = "ephemere"
    exec(compile(code, "journal_reference.py", "exec"), module.__dict__)
    return module.Journal


class Factice:
    graine = 1

    def __init__(self):
        self.derniere_mesure, self.dernier_brut = {}, None

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        h = int(hashlib.sha256(cle.encode()).hexdigest(), 16)
        sens = sorted(SENS)[h % len(SENS)]
        rep = {"porte": bool(h % 3), "categorie": sens, "sens": f"pour moi, {SENS[sens]} é",
               "raison": "je regarde autour de moi", "destinataire": "",
               "publication": "le ruban, encore" if h % 4 == 0 else ""}
        self.derniere_mesure = {"latence_s": 6.0}
        self.dernier_brut = json.dumps(rep, ensure_ascii=False)
        return rep


def run_v1(classe, d, mode):
    agents, config = population.construire(os.path.join(RACINE, "config", "tessaline.json"), 12, 7)
    for a in agents:
        a["moteur"] = "llm_grand" if a["profil"] in ("pionnier", "figure_populaire") else "regles"
    llm = DecideurLLM(Factice(), "llm_grand", base=Base(os.path.join(RACINE, "corpus")))
    regles = Regles()
    with classe(d, "v1", Horloge(0)) as j:
        j.ecrire("run.v2", **dict(ENTETE, mode=mode, nb_agents=12, jours=3))
        j.ecrire("population.v1", resume=population.resume(agents), agents=[
            {k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")} for a in agents])
        args = types.SimpleNamespace(jours=3, pas_min=JOUR, releve_min=JOUR, ombres=[],
                                     telemetrie=None, dialogue=None, pionnieres_simultanees=False,
                                     minutes_par_seconde=5.0)
        dec = {a["id"]: llm if a["moteur"] == "llm_grand" else regles for a in agents}
        monde = Monde(agents, config.get("perception"))
        with contextlib.redirect_stdout(io.StringIO()):
            if mode == "synchrone":
                simuler.tourner_synchrone(monde, dec, j, j.horloge, args)
            else:
                import random
                simuler.tourner_asynchrone(monde, dec, j, j.horloge, args, random.Random(7))
        return j.chemin


def run_v2(classe, d):
    monde, config, graines, liens = boucle_v2.construire(
        os.path.join(RACINE, "config", "tessaline_v2.json"), 16, 3)
    agents = list(monde.agents.values())
    for a in agents:
        a["moteur"] = "regles"
    regles = ReglesV2(config["decision"], graines["dynamique"])
    with classe(d, "v2", Horloge(0)) as j:
        j.ecrire("run.v2", mode="synchrone", nb_agents=16, graine=3, jours=3,
                 config="tessaline_v2.json", version_contrat=contrat.VERSION_CONTRAT,
                 modele_social="v2", cloisonne=False, canal_public=True, reglages={},
                 decision=config["decision"])
        j.ecrire("population.v2", resume=population.resume(agents), graines=graines,
                 agents=population_v2.decrire(agents))
        j.ecrire("reseau.v1", liens=liens, resume=reseau_v2.resume(agents, liens), cloisonne=False)
        boucle_v2.tourner(monde, config, {a["id"]: regles for a in agents}, j, j.horloge, 3)
        return j.chemin


def sans_heure(b):
    return re.sub(rb'"t_emission": "[^"]*"', b'"t_emission": ""', b)


Ancien = journal_de_reference()
for etiquette, produire in (("v1 synchrone", lambda c, d: run_v1(c, d, "synchrone")),
                            ("v1 asynchrone", lambda c, d: run_v1(c, d, "asynchrone")),
                            ("v2", run_v2)):
    with tempfile.TemporaryDirectory() as da, tempfile.TemporaryDirectory() as dn:
        a, n = sans_heure(octets(produire(Ancien, da))), sans_heure(octets(produire(Journal, dn)))
        lignes = len(a.splitlines())
        controler(f"{etiquette} : {lignes} lignes, octets identiques", a == n and lignes > 0,
                  next((i for i, (x, y) in enumerate(zip(a.splitlines(), n.splitlines()))
                        if x != y), "longueurs differentes"))


# ------------------------------------------------------------------ 14. simuler.py

print("\n14. simuler.py refuse un nom utilise avant tout fichier, bus, energie ou client")
ENV = dict(os.environ, OLLAMA_URL="http://127.0.0.1:9/v1/chat/completions")


def simuler_avec(nom, *options):
    return subprocess.run([sys.executable, os.path.join(RACINE, "simuler.py"), "--agents", "8",
                           "--jours", "1", "--energie", "non", "--nom", nom, *options],
                          capture_output=True, text=True, env=ENV, cwd=RACINE)


crees = []
try:
    for etiquette, options, existant in (
            ("v1 LLM, journal existant", ("--meneurs-llm",), ".jsonl"),
            ("v1 LLM, seule la telemetrie existe", ("--meneurs-llm",), ".direct.jsonl"),
            ("v1 regles, rejets existants", ("--tout-regles",), ".rejets.jsonl"),
            ("v2, journal existant", ("--tout-regles", "--modele-social", "v2"), ".jsonl")):
        nom = f"_test_journal_{len(crees)}"
        chemin = os.path.join(RUNS, nom + existant)
        crees.append(nom)
        with open(chemin, "wb") as f:
            f.write(b'{"ancien": "contenu"}\n')
        avant = {p: octets(p) for p in glob.glob(os.path.join(RUNS, nom + ".*"))}
        r = simuler_avec(nom, *options)
        apres = {p: octets(p) for p in glob.glob(os.path.join(RUNS, nom + ".*"))}
        sortie = r.stdout + r.stderr
        controler(f"{etiquette} : refus, code non nul, fichiers intacts, rien cree",
                  r.returncode != 0 and "deja utilise" in sortie and apres == avant,
                  (r.returncode, sortie[-300:], sorted(apres)))
        controler(f"{etiquette} : arret avant population, corpus et client LLM",
                  "Tessaline" not in sortie and "->" not in sortie and "corpus" not in sortie,
                  sortie[-300:])
    nom = "_test_journal_neuf"
    crees.append(nom)
    r = simuler_avec(nom, "--tout-regles")
    controler("nom libre : le run se fait normalement", r.returncode == 0
              and len(journal.lire(os.path.join(RUNS, nom + ".jsonl"))) > 3, r.stderr[-300:])
    r = simuler_avec(nom, "--tout-regles")
    controler("le meme nom relance juste apres : refuse", r.returncode != 0
              and "deja utilise" in r.stdout + r.stderr)
finally:
    for nom in crees:
        for p in glob.glob(os.path.join(RUNS, nom + ".*")):
            os.remove(p)
controler("noms de test effaces de runs/",
          not glob.glob(os.path.join(RUNS, "_test_journal_*")))


# ------------------------------------------------------------------ narration

print("\n7b. Les narrations ne s'ecrasent plus (A7)")
from ephemere import narration as N  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    source = os.path.join(d, "r.jsonl")
    sortie = os.path.join(d, "r.narration.jsonl")
    with open(sortie, "wb") as f:
        f.write(b'{"ancienne": "narration"}\n')
    avant = octets(sortie)
    controler("Sortie sur une narration existante : FileExistsError, fichier intact",
              leve(N.Sortie, sortie, "r", source) is FileExistsError and octets(sortie) == avant)
    neuve = os.path.join(d, "r2.narration.jsonl")
    s = N.Sortie(neuve, "r", source)
    s.fermer()
    controler("Sortie sur un chemin libre : creee", os.path.exists(neuve))


print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("Toutes les verifications passent.")
