"""Indicateur d'emergence valide, calcule au fil du flux (exigence B2).

emergence.py calcule l'indicateur de reference sur un journal termine. Ce
module applique EXACTEMENT la meme definition, evenement par evenement, pour
que la scene puisse montrer pendant le run ce que l'analyse validee dira a la
fin, sans confondre trois grandeurs :

  adoption observee  porteurs / tous les agents (indicateurs.v1, en direct) ;
  accord exprime     part du sens le plus repandu parmi les agents LLM qui
                     expriment un sens autre qu'"aucun sens" (indicateurs.py),
                     non defini sous MIN_EXPRIMES agents ;
  Delta A            gain soutenu de l'accord exprime sur FENETRE releves,
                     moins A0. PROVISOIRE pendant le run (releves deja recus) ;
                     VALIDE au bilan.v1, avec le seuil du modele nul de Markov,
                     identique a emergence.analyser sur le meme journal.

Semantique reprise d'emergence.lire, sans rien changer :
  - perimetre : les agents de population.v1 dont le moteur est un LLM ;
  - un releve (indicateurs.v1) fige le dernier sens de chaque agent LLM, tire
    de son dernier decision.v1 ; une decision en incident (valide = false)
    est une valeur manquante, un agent qui n'a pas encore decide aussi ;
  - deux lectures : six sens, et regroupe (tendance = suivre la foule) ;
  - A0 et le seuil : point zero resultats/sens_a_priori_g100_complet_t5.json,
    graine 0, TIRAGES_NULS tirages, comme emergence.py.

Seules les fonctions d'ephemere/indicateurs.py calculent ; ce module ne fait
que leur donner les memes entrees. Aucun evenement n'est produit ni modifie.
"""
import json
import os
import random

from . import indicateurs as I
from .contrat import modele_social

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Le meme fichier qu'emergence.POINT_ZERO (verifie par les tests).
POINT_ZERO = os.path.join(RACINE, "resultats", "sens_a_priori_g100_complet_t5.json")
LECTURES = {"six_sens": None, "regroupe": I.REGROUPEMENT_FOULE}
LECTURE_PRINCIPALE = "six_sens"   # celle du protocole (narration._faits_emergence)
LLM = ("llm_petit", "llm_grand")
GRAINE_NUL = 0

_distributions = {}


def distributions(chemin=None):
    """(profil, taille) -> Counter du point zero, lu une fois. FileNotFoundError
    si le fichier manque : l'indicateur est alors non calculable, jamais invente."""
    chemin = chemin or POINT_ZERO
    if chemin not in _distributions:
        with open(chemin, encoding="utf-8") as f:
            _distributions[chemin] = I.distributions_point_zero(json.load(f)["reponses"])
    return _distributions[chemin]


def a0(classes, dist, regroupement=None, tirages=I.TIRAGES_NULS, graine=GRAINE_NUL):
    """A0 tel que le calcule indicateurs.modele_nul : la moyenne des TIRAGES
    premiers releves tires avec random.Random(graine). A0 ne depend que de ces
    tirages, pas du nombre de releves : on peut le donner des le premier releve.
    KeyError pour une classe absente du point zero, comme modele_nul."""
    rng = random.Random(graine)
    comptes = [dist[c] for c in classes]
    echantillon = [x for x in (I.accord_exprime([I._tirer(rng, c) for c in comptes], regroupement)
                               for _ in range(tirages)) if x is not None]
    return sum(echantillon) / len(echantillon) if echantillon else None


class EmergenceFlux:
    """Etat de l'indicateur pour un run, nourri par les evenements du flux."""

    def __init__(self, chemin_point_zero=None):
        self.chemin_point_zero = chemin_point_zero
        self.reinitialiser()

    def reinitialiser(self, entete=None):
        self.modele_social = modele_social(entete) if entete else None
        self.pop = {}            # agents LLM de population.v1, dans l'ordre du journal
        self.courant = {}        # agent -> dernier sens (None = incident)
        self.etats = []          # par releve : agent -> sens ou None
        self.t_releves = []      # t_sim de chaque releve
        self.incidents = 0
        self.final = None        # resultat au bilan.v1, comme emergence.analyser
        self.interrompu = False
        self._a0 = {}
        self._cache = None       # (cle, provisoire) : recalcule seulement a un nouveau releve

    # ------------------------------------------------------------ flux
    def appliquer(self, evt):
        s = evt.get("schema")
        if s in ("run.v1", "run.v2"):
            self.reinitialiser(evt)
        elif s == "population.v1":
            self.pop = {a["id"]: a for a in evt.get("agents", []) if a.get("moteur") in LLM}
            self._a0 = {}
        elif s == "decision.v1" and evt.get("agent") in self.pop:
            self.courant[evt["agent"]] = evt["categorie"] if evt.get("valide") else None
            self.incidents += not evt.get("valide")
        elif s == "indicateurs.v1":
            self.etats.append({a: self.courant.get(a) for a in self.pop})
            self.t_releves.append(evt.get("t_sim"))
        elif s == "bilan.v1":
            self.interrompu = bool(evt.get("interrompu"))
            self.final = self.valider()

    # ------------------------------------------------------------ calculs
    def classes(self):
        return [(a["profil"], a["moteur"]) for a in self.pop.values()]

    def _non_calculable(self):
        """Raison pour laquelle Delta A ne peut pas etre calcule, ou None."""
        if self.modele_social not in (None, "v1", "v1.1"):
            return f"modèle social {self.modele_social} : indicateur défini pour le moteur v1"
        if not self.pop:
            return "aucun agent LLM : l'accord exprimé n'est défini que pour eux"
        try:
            dist = distributions(self.chemin_point_zero)
        except (OSError, ValueError, KeyError) as e:
            return f"point zéro illisible ({type(e).__name__})"
        manque = sorted({c for c in self.classes() if c not in dist})
        if manque:
            return "classe absente du point zéro : " + ", ".join(f"{p}/{t}" for p, t in manque)
        return None

    def a0(self, lecture):
        if lecture not in self._a0:
            self._a0[lecture] = a0(self.classes(), distributions(self.chemin_point_zero),
                                   LECTURES[lecture])
        return self._a0[lecture]

    def serie(self, lecture):
        return [I.accord_exprime(list(x.values()), LECTURES[lecture]) for x in self.etats]

    def provisoire(self):
        """Ce que la scene peut afficher maintenant, releves deja recus seulement.
        Ne change qu'a un releve, a la population ou au bilan : mis en cache."""
        cle = (len(self.etats), len(self.pop), self.final is not None)
        if self._cache is None or self._cache[0] != cle:
            self._cache = (cle, self._provisoire())
        return self._cache[1]

    def _provisoire(self):
        sortie = {"perimetre": {"agents_llm": len(self.pop)}, "releves": len(self.etats),
                  "lecture_principale": LECTURE_PRINCIPALE, "lectures": {},
                  "incidents": self.incidents}
        dernier = self.etats[-1] if self.etats else {}
        sortie["perimetre"]["expriment_un_sens"] = sum(
            1 for v in dernier.values() if v and v != I.AUCUN)
        raison = self._non_calculable()
        for lecture in LECTURES:
            serie = self.serie(lecture)
            ligne = {"accord_exprime": serie[-1] if serie else None,
                     "accord_max": max((x for x in serie if x is not None), default=None)}
            if raison is None:
                ligne["a0"] = self.a0(lecture)
                gain, debut = I.gain_soutenu(serie, ligne["a0"])
                ligne.update({"delta_a": gain, "fenetre_debut": debut})
            sortie["lectures"][lecture] = ligne
        # Une raison de non-calcul l'emporte toujours, bilan recu ou non : un run
        # sans agent LLM ou hors point zero n'a jamais de Delta A "valide".
        if self.final is not None:
            sortie["final"] = self.final
            erreur = self.final["seuil_persistance"][LECTURE_PRINCIPALE].get("erreur")
            if raison is None and erreur:
                raison = erreur   # ex. moins de releves que la fenetre (emergence.py)
        if raison is not None:
            sortie["statut"], sortie["raison"] = "non_calculable", raison
        elif self.final is not None:
            sortie["statut"] = "interrompu" if self.interrompu else "valide"
        elif not self.etats:
            sortie["statut"] = "en_attente"
        else:
            sortie["statut"] = "provisoire"
        return sortie

    def valider(self):
        """Le resultat d'emergence.analyser (partie seuil_persistance) pour les
        releves recus : persistance, puis, par lecture, accord_max, exprimes_min,
        A0, seuil du modele nul de Markov, Delta A et verdict. Memes fonctions,
        memes entrees, memes cles."""
        p = I.persistance(self.etats)
        sortie = {"agents_llm": len(self.pop), "releves": len(self.etats),
                  "incidents": self.incidents, "persistance": p, "seuil_persistance": {}}
        raison = self._non_calculable()
        for lecture, reg in LECTURES.items():
            serie = self.serie(lecture)
            ligne = {"accord_max": max((x for x in serie if x is not None), default=None),
                     "exprimes_min": min((sum(1 for v in x.values() if v and v != I.AUCUN)
                                          for x in self.etats[1:]), default=0)}
            if raison is not None and not raison.startswith("classe absente"):
                ligne["erreur"] = raison
            else:
                try:
                    nul = I.modele_nul_markov(self.classes(), distributions(self.chemin_point_zero),
                                              len(self.etats), p or 0.0, regroupement=reg)
                    gain, debut = I.gain_soutenu(serie, nul["a0"])
                    ligne.update({"a0": nul["a0"], "seuil": nul["seuil"], "delta_a": gain,
                                  "fenetre_debut": debut,
                                  "emergent": gain is not None and gain > nul["seuil"]})
                except KeyError as manque:
                    ligne["erreur"] = f"classe absente du point zero : {manque}"
                except ValueError as court:
                    ligne["erreur"] = str(court)
            sortie["seuil_persistance"][lecture] = ligne
        return sortie
