"""Cas synthetiques controles de la Phase 4 : journaux v2 conformes au contrat,
chacun avec les resultats THEORIQUES attendus (calcules a la main, ci-dessous).

    python3 tests/synthetiques_phase4.py --ecrire tests/donnees_phase4   # fixe les journaux

Les journaux ecrits sont la trace reproductible des cas ; tests/test_reseaux.py
et tests/test_phenomenes.py les regenerent et verifient qu'ils n'ont pas change.
Conventions : jour d -> t_sim = d * 1440 ; un message publie au jour d est lu
(perception) au jour d + 1 ; perception, decision puis publication dans un jour.
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import contrat as C  # noqa: E402

JOUR = 1440
HORLOGE = "2026-12-09T00:00:00.000"


class Fabrique:
    def __init__(self, run, groupes, porteurs=(), affinites=None, liens=()):
        self.run = run
        self.groupes = dict(groupes)
        self.porteurs = set(porteurs)
        self.affinites = affinites or {}
        self.liens = list(liens)
        self.jours = defaultdict(lambda: {"obs": defaultdict(list), "msg": defaultdict(list),
                                          "pub": defaultdict(list), "dec": [], "pubs": []})
        self.n = Counter()

    def _id(self, p):
        self.n[p] += 1
        return f"{p}{self.n[p]}"

    def observe(self, jour, observateur, qui, porte=False):
        oid = self._id("o")
        self.jours[jour]["obs"][observateur].append(
            {"id": oid, "qui": qui, "groupe": self.groupes[qui], "porte": porte, "via": "fort",
             "poids": 1.0})
        return oid

    def message(self, jour, de, vers, categorie="aucun_sens"):
        mid = self._id("m")
        self.jours[jour]["pubs"].append({"agent": de, "id": mid, "texte": C.SENS[categorie],
                                         "portee": "personne", "destinataire": vers,
                                         "categorie": categorie})
        self.jours[jour + 1]["msg"][vers].append(
            {"id": mid, "de": de, "nom_auteur": de.capitalize(), "texte": C.SENS[categorie],
             "t_sim": jour * JOUR, "categorie": categorie, "lien": "fort"})
        return mid

    def publier(self, jour, de, categorie, lecteurs):
        pid = self._id("p")
        self.jours[jour]["pubs"].append({"agent": de, "id": pid, "texte": C.SENS[categorie],
                                         "portee": "campus", "destinataire": None,
                                         "categorie": categorie})
        for l in lecteurs:
            self.jours[jour + 1]["pub"][l].append(
                {"id": pid, "agent": de, "nom_auteur": de.capitalize(), "texte": C.SENS[categorie],
                 "t_sim": jour * JOUR, "categorie": categorie, "portee": "campus"})
        return pid

    def decider(self, jour, agent, categorie, porte=False, sources=()):
        self.jours[jour]["dec"].append({"agent": agent, "porte": porte, "categorie": categorie,
                                        "sens": C.SENS[categorie], "sens_percu": "aucun_sens",
                                        "confiance": 0.5, "sources": list(sources),
                                        "raison": "synthetique", "moteur": "regles",
                                        "valide": True})

    def tous_decident(self, jour, etats):
        """etats : agent -> (categorie, porte) ; les agents absents gardent aucun_sens."""
        deja = {d["agent"] for d in self.jours[jour]["dec"]}
        for a in sorted(self.groupes):
            if a not in deja:
                c, p = etats.get(a, ("aucun_sens", False))
                self.decider(jour, a, c, p)

    def evenements(self):
        agents = sorted(self.groupes)
        dernier = max(self.jours) if self.jours else 1
        evts = [
            {"schema": "run.v2", "mode": "synchrone", "nb_agents": len(agents), "graine": 0,
             "jours": dernier + 1, "config": "synthetique", "version_contrat": C.VERSION_CONTRAT,
             "modele_social": "v2", "t_sim": 0},
            {"schema": "population.v2", "t_sim": 0, "graines": {},
             "resume": {"total": len(agents)},
             "agents": [{"id": a, "nom": a.capitalize(), "profil": "suiveur",
                         "groupe": self.groupes[a], "moteur": "regles", "porte": a in self.porteurs,
                         "traits": {"affinites": self.affinites.get(a, {})}} for a in agents]},
            {"schema": "reseau.v1", "t_sim": 0, "cloisonne": False,
             "resume": {"liens": len(self.liens)},
             "liens": [{"a": a, "b": b, "type": "fort", "poids": 1.0} for a, b in self.liens]},
        ]
        for j in sorted(self.jours):
            d = self.jours[j]
            t = j * JOUR
            decideurs = {x["agent"] for x in d["dec"]}
            for a in agents:
                # Comme le moteur v2 : une perception par agent qui decide, meme vide.
                if d["obs"][a] or d["msg"][a] or d["pub"][a] or a in decideurs:
                    evts.append({"schema": "perception.v2", "t_sim": t, "agent": a,
                                 "moteur": "regles", "observations": d["obs"][a],
                                 "messages": d["msg"][a], "publications": d["pub"][a],
                                 "souvenirs": [], "documents": []})
            for x in d["dec"]:
                evts.append({"schema": "decision.v2", "t_sim": t, **x})
            for x in d["pubs"]:
                evts.append({"schema": "publication.v2", "t_sim": t, **x})
        evts.append({"schema": "bilan.v1", "t_sim": (dernier + 1) * JOUR, "appels": 0,
                     "tokens_entree": 0, "tokens_sortie": 0, "duree_run_s": 0.0,
                     "interrompu": False, "incidents": 0, "par_taille": {}})
        sortie = []
        for i, e in enumerate(evts):
            e = {"schema": e["schema"], "run": self.run, "seq": i, "t_sim": e["t_sim"],
                 "t_sim_lisible": f"J{e['t_sim'] // JOUR + 1:02d} 00:00", "t_emission": HORLOGE,
                 "t_traitement": None, **{k: v for k, v in e.items() if k not in ("schema", "t_sim")}}
            sortie.append(e)
        regime = C.regime(sortie[0])
        for e in sortie:
            ok, raison = C.verifier(dict(e), regime)
            assert ok, f"{self.run} seq {e['seq']} non conforme : {raison}"
        return sortie


# --------------------------------------------------------------------------
# Les cas. Chacun rend (evenements, attendus).

def vide():
    f = Fabrique("synth_vide", {a: "g1" for a in "abcde"})
    for j in (1, 2, 3):
        f.tous_decident(j, {})
    return f.evenements(), {"aretes": 0, "densite": 0.0, "composantes": 5, "isoles": 5,
                            "modularite": None, "spectrale": "aucune arete", "adoptions": 0}


def complet():
    ag = ["a", "b", "c", "d", "e"]
    f = Fabrique("synth_complet", {a: "g1" for a in ag})
    for o in ag:
        for q in ag:
            if o != q:
                f.observe(1, o, q)
    f.tous_decident(1, {})
    return f.evenements(), {"densite": 1.0, "reciprocite": 1.0, "composantes_fortes": 1,
                            "centralisation_degre": 0.0, "intermediarite": 0.0,
                            "proximite": 1.0, "communautes": 1, "modularite": 0.0,
                            "spectrale": 1 / 5 ** 0.5}


def deux_communautes():
    A, B = ["a1", "a2", "a3", "a4"], ["b1", "b2", "b3", "b4"]
    f = Fabrique("synth_deux_communautes", {**{a: "A" for a in A}, **{b: "B" for b in B}})
    for grp in (A, B):
        for i, u in enumerate(grp):
            for v in grp[i + 1:]:
                f.message(1, u, v, "aucun_sens")
    f.message(1, "a1", "b1", "aucun_sens")
    f.tous_decident(1, {})
    f.tous_decident(2, {**{a: ("cercle_creatif", True) for a in A}, **{b: ("ironie", True) for b in B}})
    return f.evenements(), {
        "aretes": 13, "communautes": [A, B], "modularite": 12 / 13 - 1 / 2,
        "nmi_groupes": 1.0, "ari_groupes": 1.0, "ponts": ["a1", "b1"],
        "jour_polarisation": 2, "divergence_js": 1.0, "assortativite_sens": 11 / 13,
        "ei_groupes": -11 / 13}


def chaine():
    ag = ["a", "b", "c", "d", "e"]
    f = Fabrique("synth_chaine", {a: "g1" for a in ag})
    tient = {"a": ("ironie", True)}
    m = f.message(1, "a", "b", "ironie")
    f.tous_decident(1, tient)
    for j, (u, v) in enumerate((("b", "c"), ("c", "d"), ("d", "e")), start=2):
        f.decider(j, u, "ironie", True, [m])
        tient[u] = ("ironie", True)
        m = f.message(j, u, v, "ironie")
        f.tous_decident(j, tient)
    f.decider(5, "e", "ironie", True, [m])
    tient["e"] = ("ironie", True)
    f.tous_decident(5, tient)
    return f.evenements(), {
        "valeur": "ironie", "adoptions": 4, "exposees": 4, "attribuees": 4,
        "profondeur": 4, "delai_median_jours": 0.0, "par_jour": {2: 1, 3: 1, 4: 1, 5: 1},
        "mi_diffusion": 3, "densite": 0.2, "intermediarite": {"a": 0.0, "b": 0.25, "c": 1 / 3,
                                                              "d": 0.25, "e": 0.0},
        "p_exposees": 1.0, "p_non_exposees": 0.0}


def etoile():
    feuilles = [f"f{i}" for i in range(1, 7)]
    f = Fabrique("synth_etoile", {a: "g1" for a in ["h"] + feuilles})
    ms = {x: f.message(1, "h", x, "cercle_creatif") for x in feuilles}
    f.tous_decident(1, {"h": ("cercle_creatif", True)})
    for x in feuilles:
        f.decider(2, x, "cercle_creatif", True, [ms[x]])
    f.tous_decident(2, {"h": ("cercle_creatif", True)})
    return f.evenements(), {"valeur": "cercle_creatif", "adoptions": 6, "attribuees": 6,
                            "profondeur": 1, "exposes": 6, "centralisation_degre": 1.0,
                            "intermediarite_hub": 1.0, "spectrale_hub": 2 ** -0.5}


def fragmentation():
    ag = [f"u{i}" for i in range(1, 7)]
    f = Fabrique("synth_fragmentation", {a: "g1" for a in ag})
    for j in (1, 2):
        for i, u in enumerate(ag):
            for v in ag[i + 1:]:
                f.message(j, u, v)
    for j in (3, 4):
        for grp in (ag[:3], ag[3:]):
            for i, u in enumerate(grp):
                for v in grp[i + 1:]:
                    f.message(j, u, v)
    for j in (1, 2, 3, 4):
        f.tous_decident(j, {})
    return f.evenements(), {"composantes": [1, 1, 2, 2], "communautes": [1, 1, 2, 2],
                            "scission_entre_jours": (2, 3)}


def agent_central():
    ag = ["c", "r1", "r2", "r3", "r4", "r5"]
    f = Fabrique("synth_agent_central", {a: "g1" for a in ag})
    for j in (1, 2):
        for i, u in enumerate(ag):
            f.message(j, u, ag[(i + 1) % len(ag)])
    for j in (3, 4):
        for r in ag[1:]:
            f.message(j, r, "c")
    for j in (1, 2, 3, 4):
        f.tous_decident(j, {})
    return f.evenements(), {"centralisation": {1: 0.0, 2: 0.0, 3: 1.0, 4: 1.0},
                            "intermediarite_c_jour3": 1.0, "structurant_jour3": "c"}


def rumeur():
    ag = ["r", "a", "b", "c", "d", "x"]
    f = Fabrique("synth_rumeur", {a: "g1" for a in ag})
    cc = ("cercle_creatif", False)
    etat = {a: cc for a in ag}
    etat["r"] = ("aucun_sens", False)
    p = f.publier(1, "r", "aucun_sens", ["a", "b"])
    f.tous_decident(1, etat)
    f.decider(2, "a", "aucun_sens", False, [p])
    etat["a"] = ("aucun_sens", False)
    m = f.message(2, "a", "c", "aucun_sens")
    f.tous_decident(2, etat)
    f.decider(3, "c", "aucun_sens", False, [m])
    f.decider(3, "d", "aucun_sens", False, [])
    etat["c"] = etat["d"] = ("aucun_sens", False)
    f.tous_decident(3, etat)
    return f.evenements(), {"valeur": "aucun_sens", "exposes": 3, "par_niveau": {1: 2, 2: 1},
                            "profondeur": 2, "reprises": 1, "adoptions_apres_exposition": ["a", "c"],
                            "adoptions": 3, "adoptions_exposees": 2, "adoptions_attribuees": 2,
                            "sans_exposition": ["d"]}


def apparition_disparition():
    f = Fabrique("synth_apparition_disparition", {a: "g1" for a in "abcd"})
    for j in (1, 2, 3, 4):
        f.message(j, "c", "d")
    f.message(2, "a", "b")
    for j in (1, 2, 3, 4):
        f.tous_decident(j, {})
    return f.evenements(), {"aretes": [1, 2, 1, 1], "nouvelles": [None, 1, 0, 0],
                            "disparues": [None, 0, 1, 0], "durees": {1: 1, 4: 1}, "paires": 2}


def repulsion():
    groupes = {"a1": "A", "a2": "A", "a3": "A", "b1": "B"}
    f = Fabrique("synth_repulsion", groupes, porteurs=("a1", "a2", "a3", "b1"),
                 affinites={"a1": {"B": -0.5, "A": 0.5}, "a2": {"B": -0.5, "A": 0.5},
                            "a3": {"A": 0.5}, "b1": {"A": 0.1}})
    porteurs = {a: ("cercle_creatif", True) for a in groupes}
    f.tous_decident(1, porteurs)
    o1 = f.observe(2, "a1", "b1", porte=True)
    o2 = f.observe(2, "a2", "a3", porte=True)
    f.decider(2, "a1", "ringard", False, [o1])
    f.decider(2, "a2", "ringard", False, [o2])
    f.tous_decident(2, porteurs)
    return f.evenements(), {"abandons": 2, "repoussoirs": {"A <- B": 1}}


CAS = {"vide": vide, "complet": complet, "deux_communautes": deux_communautes,
       "chaine": chaine, "etoile": etoile, "fragmentation": fragmentation,
       "agent_central": agent_central, "rumeur": rumeur,
       "apparition_disparition": apparition_disparition, "repulsion": repulsion}


def chemin(dossier, nom):
    return os.path.join(dossier, f"synth_{nom}.jsonl")


def texte(evenements):
    return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in evenements)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ecrire", metavar="DOSSIER", help="ecrit les journaux (jamais d'ecrasement)")
    args = ap.parse_args(argv)
    for nom, f in CAS.items():
        evts, attendus = f()
        print(f"{nom:24} {len(evts):4} evenements")
        if args.ecrire:
            os.makedirs(args.ecrire, exist_ok=True)
            with open(chemin(args.ecrire, nom), "x", encoding="utf-8") as sortie:
                sortie.write(texte(evts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
