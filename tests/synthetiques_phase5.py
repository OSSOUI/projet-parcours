"""Scenarios synthetiques de la Phase 5 : journaux v2 conformes au contrat,
chacun avec ses resultats ATTENDUS, fixes a la main avant les tests.

Reutilise la Fabrique de la Phase 4 (tests/synthetiques_phase4.py). Les
structures d'interaction sont construites avec des OBSERVATIONS (percues le
jour meme) pour que chaque fenetre d'un jour soit nette ; un message n'est lu
que le lendemain et brouillerait les frontieres.

Dix scenarios (1 a 10) et des controles (N1 a N8 ; N6 est un controle positif). Rien n'est ecrit
sur disque : tests/test_transformation.py projette les evenements en memoire.
"""
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.dirname(ICI))

from synthetiques_phase4 import Fabrique  # noqa: E402


def clique(f, jour, membres, fois=1):
    for _ in range(fois):
        for u in membres:
            for v in membres:
                if u != v:
                    f.observe(jour, u, v)


def tous(f, jours, etats=None):
    for j in jours:
        f.tous_decident(j, etats or {})


A = [f"a{i}" for i in range(1, 5)]
B = [f"b{i}" for i in range(1, 5)]


# --------------------------------------------------------------------------
# 1 a 10

def communaute_stable():
    f = Fabrique("p5_stable", {**{a: "A" for a in A}, **{b: "B" for b in B}})
    for j in range(1, 7):
        clique(f, j, A)
        clique(f, j, B)
    tous(f, range(1, 7))
    return f.evenements(), {"communautes": [2] * 6, "evenements": {}, "instabilite": 0.0,
                            "mobilite": 0.0, "declin_structurel": False, "baisse_activite": False}


def fusion():
    f = Fabrique("p5_fusion", {**{a: "A" for a in A}, **{b: "B" for b in B}})
    for j in (1, 2, 3):
        clique(f, j, A)
        clique(f, j, B)
    for j in (4, 5, 6):
        clique(f, j, A + B)
    tous(f, range(1, 7))
    return f.evenements(), {"communautes": [2, 2, 2, 1, 1, 1], "fenetre_fusion": 3,
                            "parents": ["C0", "C1"], "nouvel_id": "C2"}


def fragmentation():
    f = Fabrique("p5_fragmentation", {**{a: "A" for a in A}, **{b: "B" for b in B}})
    for j in (1, 2, 3):
        clique(f, j, A + B)
    for j in (4, 5, 6):
        clique(f, j, A)
        clique(f, j, B)
    tous(f, range(1, 7))
    return f.evenements(), {"communautes": [1, 1, 1, 2, 2, 2], "composantes": [1, 1, 1, 2, 2, 2],
                            "part_geante": [1, 1, 1, .5, .5, .5], "fenetre_scission": 3,
                            "parent": "C0", "fragmentation": True, "declin_structurel": True}


def disparition_progressive():
    ag = [f"u{i}" for i in range(1, 9)]
    f = Fabrique("p5_disparition", {a: "g" for a in ag})
    for j in range(1, 7):
        clique(f, j, ag[:9 - j])          # 8, 7, 6, 5, 4, 3 membres
    tous(f, range(1, 8))                  # jour 7 : decisions, aucune interaction
    return f.evenements(), {"tailles": [8, 7, 6, 5, 4, 3], "id_garde": "C0",
                            "fenetre_disparition": 6, "part_isoles_fin": 1.0,
                            "hausse_isolement": True, "declin_structurel": True}


def rumeur_propagee():
    ag = ["r", "a", "b", "c", "d"]
    f = Fabrique("p5_rumeur", {x: "g" for x in ag})
    etat = {x: ("aucun_sens", False) for x in ag}
    p = f.publier(1, "r", "tendance", ["a"])
    tous(f, [1], etat)
    src, prec = p, None
    for j, (x, y) in enumerate((("a", "b"), ("b", "c"), ("c", "d")), start=2):
        f.decider(j, x, "tendance", False, [src])
        etat[x] = ("tendance", False)
        src = f.message(j, x, y, "tendance")
        tous(f, [j], etat)
    f.decider(5, "d", "tendance", False, [src])
    etat["d"] = ("tendance", False)
    tous(f, [5], etat)
    return f.evenements(), {"contenu_jour": 1, "portee": 4, "profondeur": 4, "transformations": 0,
                            "fidelite": 1.0, "interrompue": False, "categories_niveau":
                            {1: {"tendance": 1}, 2: {"tendance": 1}, 3: {"tendance": 1},
                             4: {"tendance": 1}}}


def information_transformee():
    ag = ["r", "a", "b", "c"]
    f = Fabrique("p5_transformee", {x: "g" for x in ag})
    etat = {x: ("aucun_sens", False) for x in ag}
    p = f.publier(1, "r", "tendance", ["a"])
    tous(f, [1], etat)
    f.decider(2, "a", "ironie", False, [p])          # tendance -> ironie
    etat["a"] = ("ironie", False)
    m1 = f.message(2, "a", "b", "ironie")
    tous(f, [2], etat)
    f.decider(3, "b", "ringard", False, [m1])        # ironie -> ringard
    etat["b"] = ("ringard", False)
    m2 = f.message(3, "b", "c", "ringard")
    tous(f, [3], etat)
    f.decider(4, "c", "ringard", False, [m2])        # fidele
    etat["c"] = ("ringard", False)
    tous(f, [4], etat)
    return f.evenements(), {"portee": 3, "profondeur": 3, "transformations": 2, "ecarts": 3,
                            "fidelite": 1 / 3,
                            "matrice": {"ironie -> ringard": 1, "tendance -> ironie": 1}}


def opinion_convergente():
    cats = ["tendance", "ironie", "ringard", "cercle_creatif", "suivre_la_foule"]
    ag = [f"x{i}" for i in range(10)]
    f = Fabrique("p5_convergence", {a: ("A" if i < 5 else "B") for i, a in enumerate(ag)})
    etat = {a: (cats[i // 2], False) for i, a in enumerate(ag)}
    a_changer = [a for a in ag if etat[a][0] != "tendance"]
    for j in range(1, 10):
        if j >= 2:
            etat[a_changer[j - 2]] = ("tendance", False)
        tous(f, [j], etat)
    return f.evenements(), {"entropie_debut": 2.321928094887362, "entropie_fin": 0.0,
                            "part_dominante_fin": 1.0, "convergence": True, "rupture": False,
                            "abandons": 8}


def polarisation():
    ga = [f"p{i}" for i in range(6)]
    gb = [f"q{i}" for i in range(6)]
    f = Fabrique("p5_polarisation", {**{a: "A" for a in ga}, **{b: "B" for b in gb}})
    etat = {}
    for grp in (ga, gb):
        for i, a in enumerate(grp):
            etat[a] = ("cercle_creatif" if i % 2 == 0 else "ringard", False)
    tous(f, [1, 2, 3], etat)
    # chaque jour, un agent de A passe a cercle_creatif et un de B a ringard
    ra = [a for a in ga if etat[a][0] == "ringard"]
    cb = [b for b in gb if etat[b][0] == "cercle_creatif"]
    for k, j in enumerate((4, 5, 6)):
        etat[ra[k]] = ("cercle_creatif", False)
        etat[cb[k]] = ("ringard", False)
        tous(f, [j], etat)
    tous(f, [7, 8, 9], etat)
    return f.evenements(), {"divergence_debut": 0.0, "divergence_fin": 1.0, "entropie_fin": 1.0,
                            "intra_fin": 0.0, "polarisation": True, "convergence": False}


def agent_isole():
    ag = ["c1", "c2", "c3", "c4", "c5", "f"]
    f = Fabrique("p5_isole", {a: "g" for a in ag})
    for j in (1, 2, 3):
        clique(f, j, ag)
    for j in (4, 5, 6):
        clique(f, j, ag[:5])
    tous(f, range(1, 7))
    return f.evenements(), {"isole_f": [False, False, False, True, True, True],
                            "communaute_f": ["C0", "C0", "C0", None, None, None],
                            "part_isoles_fin": 1 / 6, "hausse_isolement": False,
                            "declin_structurel": False, "id_garde": "C0"}


def cascade_interrompue():
    ag = ["r", "a", "b", "c"]
    f = Fabrique("p5_interrompue", {x: "g" for x in ag})
    etat = {x: ("aucun_sens", False) for x in ag}
    p = f.publier(1, "r", "cercle_creatif", ["a"])
    tous(f, [1], etat)
    f.decider(2, "a", "cercle_creatif", False, [p])
    etat["a"] = ("cercle_creatif", False)
    m = f.message(2, "a", "b", "cercle_creatif")
    tous(f, [2], etat)
    f.decider(3, "b", "cercle_creatif", False, [m])
    etat["b"] = ("cercle_creatif", False)
    tous(f, range(3, 11), etat)           # plus aucune reprise jusqu'au jour 10
    return f.evenements(), {"portee": 2, "profondeur": 2, "dernier_jour": 3,
                            "interrompue": True}


# --------------------------------------------------------------------------
# Controles negatifs : le phenomene est ABSENT, il ne doit pas etre signale

def n1_bruit_sans_rupture():
    """Deux groupes stables ; chaque jour, une observation sur cinq manque au hasard."""
    rng = random.Random(5)
    ga = [f"a{i}" for i in range(1, 7)]
    gb = [f"b{i}" for i in range(1, 7)]
    f = Fabrique("p5_n1_bruit", {**{a: "A" for a in ga}, **{b: "B" for b in gb}})
    for j in range(1, 10):
        for grp in (ga, gb):
            for u in grp:
                for v in grp:
                    if u != v and rng.random() >= 0.2:
                        f.observe(j, u, v)
    tous(f, range(1, 10))
    return f.evenements(), {"fusions": 0, "declin_structurel": False, "baisse_activite": False,
                            "rupture": False, "convergence": False}


def n2_baisse_activite_seule():
    """Meme structure, trois fois moins d'interactions : baisse, pas declin."""
    f = Fabrique("p5_n2_baisse", {**{a: "A" for a in A}, **{b: "B" for b in B}})
    for j in (1, 2, 3):
        clique(f, j, A, fois=3)
        clique(f, j, B, fois=3)
    for j in (4, 5, 6):
        clique(f, j, A)
        clique(f, j, B)
    tous(f, range(1, 7))
    return f.evenements(), {"baisse_activite": True, "declin_structurel": False,
                            "baisse_activite_seule": True, "evenements": {}}


def n3_aucune_transformation():
    ag = ["r", "a", "b", "c", "d", "e"]
    f = Fabrique("p5_n3_fidele", {x: "g" for x in ag})
    etat = {x: ("aucun_sens", False) for x in ag}
    p = f.publier(1, "r", "tendance", ag[1:])
    tous(f, [1], etat)
    for x in ag[1:]:
        f.decider(2, x, "tendance", False, [p])
        etat[x] = ("tendance", False)
    tous(f, [2, 3], etat)
    return f.evenements(), {"transmissions": 5, "fidelite": 1.0, "transformations": {},
                            "portee": 5, "profondeur": 1, "ecarts": 0}


def n4_opinions_stables():
    ga = [f"p{i}" for i in range(6)]
    gb = [f"q{i}" for i in range(6)]
    f = Fabrique("p5_n4_stables", {**{a: "A" for a in ga}, **{b: "B" for b in gb}})
    cats = ["tendance", "ironie", "ringard"]
    etat = {a: (cats[i % 3], False) for grp in (ga, gb) for i, a in enumerate(grp)}
    tous(f, range(1, 10), etat)
    return f.evenements(), {"taux_changement": 0.0, "js_veille": 0.0, "abandons": 0,
                            "convergence": False, "divergence_sens": False, "rupture": False,
                            "polarisation": False}


def n5_journal_vide():
    f = Fabrique("p5_n5_vide", {a: "g" for a in "abc"})
    return f.evenements(), {"jours": None, "serie": [], "fenetres": []}


def n6_rupture_brutale():
    """Controle POSITIF de la rupture : tout le monde change le meme jour."""
    ag = [f"x{i}" for i in range(8)]
    f = Fabrique("p5_n6_rupture", {a: "g" for a in ag})
    tous(f, [1, 2, 3], {a: ("tendance", False) for a in ag})
    tous(f, [4, 5, 6], {a: ("ringard", False) for a in ag})
    return f.evenements(), {"rupture": True, "jours_rupture": [4]}


def n7_contenu_anterieur():
    """Un contenu emis AVANT que son auteur soit atteint ne prolonge pas la cascade.

    b ecrit a c au jour 1 ; c reprend ce message au jour 2. La rumeur de r
    n'atteint b qu'au jour 3 : c ne doit pas etre compte comme un niveau 3."""
    ag = ["r", "a", "b", "c"]
    f = Fabrique("p5_n7_anterieur", {x: "g" for x in ag})
    etat = {x: ("aucun_sens", False) for x in ag}
    p = f.publier(1, "r", "tendance", ["a"])
    m_bc = f.message(1, "b", "c", "tendance")
    tous(f, [1], etat)
    f.decider(2, "a", "tendance", False, [p])
    f.decider(2, "c", "tendance", False, [m_bc])
    etat["a"] = etat["c"] = ("tendance", False)
    m_ab = f.message(2, "a", "b", "tendance")
    tous(f, [2], etat)
    f.decider(3, "b", "tendance", False, [m_ab])
    etat["b"] = ("tendance", False)
    tous(f, [3], etat)
    return f.evenements(), {"contenu": p, "portee": 2, "profondeur": 2, "atteints": ["a", "b"]}


def n8_appui_sens_percu():
    """Une source dont la categorie egale le sens PERCU n'est pas une transformation.

    La Fabrique ecrit sens_percu = aucun_sens : a cite un contenu aucun_sens et
    decide tendance pour lui-meme (comme decision.v2.sources en v2)."""
    ag = ["r", "a", "b"]
    f = Fabrique("p5_n8_percu", {x: "g" for x in ag})
    etat = {x: ("aucun_sens", False) for x in ag}
    p = f.publier(1, "r", "aucun_sens", ["a", "b"])
    tous(f, [1], etat)
    f.decider(2, "a", "tendance", False, [p])        # appui du sens percu
    f.decider(2, "b", "aucun_sens", False, [p])      # fidele
    etat["a"] = ("tendance", False)
    tous(f, [2, 3], etat)
    return f.evenements(), {"natures": {"appui_sens_percu": 1, "fidele": 1},
                            "part_changements": 0.0, "transformations": {"aucun_sens -> tendance": 1}}


SCENARIOS = {"communaute_stable": communaute_stable, "fusion": fusion,
             "fragmentation": fragmentation, "disparition_progressive": disparition_progressive,
             "rumeur_propagee": rumeur_propagee, "information_transformee": information_transformee,
             "opinion_convergente": opinion_convergente, "polarisation": polarisation,
             "agent_isole": agent_isole, "cascade_interrompue": cascade_interrompue}
CONTROLES = {"n1_bruit_sans_rupture": n1_bruit_sans_rupture,
             "n2_baisse_activite_seule": n2_baisse_activite_seule,
             "n3_aucune_transformation": n3_aucune_transformation,
             "n4_opinions_stables": n4_opinions_stables, "n5_journal_vide": n5_journal_vide,
             "n6_rupture_brutale": n6_rupture_brutale,
             "n7_contenu_anterieur": n7_contenu_anterieur,
             "n8_appui_sens_percu": n8_appui_sens_percu}
