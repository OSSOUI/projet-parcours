"""Phase 4.2 : metriques de reseau (reseaux.py) contre leurs valeurs THEORIQUES.

    python3 tests/test_reseaux.py

Sans networkx (le controle croise facultatif est tests/croisement_networkx_phase4.py).
  1. cas limites : graphe vide, 1 ou 2 noeuds, refus motives ;
  2. cas synthetiques (tests/synthetiques_phase4.py) : complet, deux communautes,
     chaine, etoile, fragmentation, agent central, apparition et disparition ;
  3. comparaison de partitions (NMI, ARI) et suivi des communautes ;
  4. modularite contre le hasard ; determinisme.
"""
import math
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import graphe_social as G  # noqa: E402
import reseaux as R  # noqa: E402
import synthetiques_phase4 as SY  # noqa: E402

echecs = []
J = R.JOUR
MSG = ("A_ENVOYE",)


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def proche(a, b, tol=1e-9):
    return a is not None and abs(a - b) <= tol


def projeter(cas):
    evts, att = SY.CAS[cas]()
    return G.projeter(evts), att


print("1. cas limites")
g = R.Graphe(["a"], oriente=False)
s = R.structure(g)
verifier("1 noeud : densite refusee avec raison", s["densite"] is None and s["raison_densite"])
g = R.Graphe(["a", "b"], oriente=False)
g.ajouter("a", "b")
verifier("2 noeuds relies : densite 1", R.structure(g)["densite"] == 1.0)
g.ajouter("a", "a")
verifier("une boucle est comptee, pas gardee", g.boucles == 1 and len(g.aretes()) == 1)
o = R.Graphe(["a", "b", "c"], oriente=True)
o.ajouter("a", "b")
verifier("spectrale refusee sur un graphe oriente", R.spectrale(o) == (None, "graphe oriente"))
nc = R.Graphe(["a", "b", "c", "d"], oriente=False)
nc.ajouter("a", "b")
nc.ajouter("c", "d")
verifier("spectrale refusee sur un graphe non connexe", R.spectrale(nc)[1] == "graphe non connexe")
try:
    o.ajouter("a", "z")
    verifier("noeud inconnu refuse", False)
except KeyError:
    verifier("noeud inconnu refuse", True)

p, att = projeter("vide")
g = R.graphe_agents(p, ("A_LU", "A_ENVOYE", "A_OBSERVE", "A_REPONDU"), oriente=False)
s = R.structure(g)
verifier("vide : 0 arete, densite 0, 5 composantes, 5 isoles",
         (s["aretes"], s["densite"], s["composantes"], s["isoles"]) == (0, 0.0, 5, 5), s)
lv = R.louvain(g)
verifier("vide : pas de communaute ni de modularite, avec raison",
         lv["partition"] is None and lv["modularite"] is None and lv["raison"] == "aucune arete")
verifier("vide : spectrale refusee", R.spectrale(g) == (None, att["spectrale"]))
verifier("vide : evolution sans fenetre, avec raison", R.evolution(p, MSG)["raison"])

print("2. cas synthetiques")
p, att = projeter("complet")
go = R.graphe_agents(p, ("A_OBSERVE",), oriente=True)
s = R.structure(go)
verifier("complet oriente : densite 1, reciprocite 1, 1 composante forte",
         (s["densite"], s["reciprocite"], s["composantes_fortes"]) == (1.0, 1.0, 1), s)
gn = R.graphe_agents(p, ("A_OBSERVE",), oriente=False)
sn = R.structure(gn)
verifier("complet : centralisation 0", proche(sn["centralisation_degre"], 0.0))
verifier("complet : intermediarite nulle partout", all(v == 0 for v in R.intermediarite(gn).values()))
verifier("complet : proximite 1 partout", all(proche(v, 1.0) for v in R.proximite(gn).values()))
sp, _ = R.spectrale(gn)
verifier("complet : spectrale 1/sqrt(5) partout", all(proche(v, att["spectrale"], 1e-4)
                                                       for v in sp.values()), sp)
lv = R.louvain(gn)
verifier("complet : une communaute, modularite 0",
         len(lv["communautes"]) == 1 and proche(lv["modularite"], 0.0), lv)

p, att = projeter("deux_communautes")
g = R.graphe_agents(p, MSG, oriente=False)
verifier("deux communautes : 13 aretes", R.structure(g)["aretes"] == att["aretes"])
lv = R.louvain(g)
verifier("deux communautes : retrouvees exactement", lv["communautes"] == att["communautes"],
         lv["communautes"])
verifier("deux communautes : modularite = 12/13 - 1/2", proche(lv["modularite"], att["modularite"]),
         lv["modularite"])
grp = {n["id"]: n["groupe"] for n in p.liste_noeuds() if n["genre"] == "agent"}
c = R.comparer_partitions(lv["partition"], grp)
verifier("deux communautes : NMI = ARI = 1 contre les groupes declares",
         proche(c["nmi"], 1.0) and proche(c["ari"], 1.0), c)
bc = R.intermediarite(g)
top = sorted(bc, key=lambda u: -bc[u])[:2]
verifier("deux communautes : les ponts a1, b1 ont l'intermediarite maximale",
         sorted(top) == att["ponts"], bc)
pc = R.participation(g, lv["partition"])
verifier("deux communautes : seuls les ponts participent a deux communautes",
         {u for u, v in pc.items() if v and v > 0} == set(att["ponts"]), pc)

p, att = projeter("chaine")
g = R.graphe_agents(p, MSG, oriente=True)
s = R.structure(g)
verifier("chaine : densite 0,2 ; 1 composante faible, 5 fortes",
         (s["densite"], s["composantes"], s["composantes_fortes"]) == (0.2, 1, 5), s)
bc = R.intermediarite(g)
verifier("chaine : intermediarite theorique (b 1/4, c 1/3, d 1/4)",
         all(proche(bc[k], v) for k, v in att["intermediarite"].items()), bc)
h = R.harmonique(g)
verifier("chaine : portee harmonique de a = (1 + 1/2 + 1/3 + 1/4) / 4",
         proche(h["a"], (1 + 1 / 2 + 1 / 3 + 1 / 4) / 4) and h["e"] == 0.0, h)

p, att = projeter("etoile")
g = R.graphe_agents(p, MSG, oriente=False)
verifier("etoile : centralisation de Freeman 1", proche(R.structure(g)["centralisation_degre"], 1.0))
verifier("etoile : intermediarite du centre 1", proche(R.intermediarite(g)["h"], 1.0))
sp, _ = R.spectrale(g)
verifier("etoile : spectrale du centre 1/sqrt(2)", proche(sp["h"], att["spectrale_hub"], 1e-4), sp)
cen = R.centralites(g)
verifier("etoile : le centre est le premier structurant de chaque centralite",
         all(v and v[0] == "h" for k, v in cen["structurants"].items()), cen["structurants"])

p, att = projeter("fragmentation")
ev = R.evolution(p, MSG, jours=(1, 4))
verifier("fragmentation : composantes par jour 1, 1, 2, 2",
         [f["composantes"] for f in ev["fenetres"]] == att["composantes"], ev["fenetres"])
verifier("fragmentation : communautes par jour 1, 1, 2, 2",
         [f["communautes"] for f in ev["fenetres"]] == att["communautes"])
sc = ev["suivi_communautes"]
verifier("fragmentation : une scission entre le jour 2 et le jour 3, rien d'autre",
         sc[1]["evenements"] == {"scission": 1, "continuation": 0}
         and sc[0]["evenements"] == {"continuation": 1}
         and sc[2]["evenements"] == {"continuation": 2}, sc)

p, att = projeter("agent_central")
for j, attendu in att["centralisation"].items():
    g = R.graphe_agents(p, MSG, j * J, (j + 1) * J, oriente=False)
    verifier(f"agent central : centralisation jour {j} = {attendu}",
             proche(R.structure(g)["centralisation_degre"], attendu))
g3 = R.graphe_agents(p, MSG, 3 * J, 4 * J, oriente=False)
verifier("agent central : intermediarite de c au jour 3 = 1",
         proche(R.intermediarite(g3)["c"], att["intermediarite_c_jour3"]))
verifier("agent central : c est le premier structurant au jour 3",
         R.centralites(g3)["structurants"]["intermediarite"][0] == att["structurant_jour3"])

p, att = projeter("apparition_disparition")
ev = R.evolution(p, MSG, jours=(1, 4), avec_communautes=False)
f = ev["fenetres"]
verifier("apparition : aretes par jour 1, 2, 1, 1", [x["aretes"] for x in f] == att["aretes"], f)
verifier("apparition : nouvelles et disparues",
         [x.get("nouvelles") for x in f] == att["nouvelles"]
         and [x.get("disparues") for x in f] == att["disparues"], f)
verifier("apparition : durees {1: 1, 4: 1}, 2 paires",
         ev["durees_relations"] == att["durees"] and ev["paires_distinctes"] == att["paires"], ev)

print("3. partitions et suivi")
a = {"x1": 0, "x2": 0, "x3": 1, "x4": 1}
verifier("NMI = ARI = 1 a un renommage pres",
         R.comparer_partitions(a, {"x1": 7, "x2": 7, "x3": 9, "x4": 9}) == {"noeuds": 4, "nmi": 1.0,
                                                                           "ari": 1.0})
c = R.comparer_partitions(a, {"x1": 0, "x2": 1, "x3": 0, "x4": 1})
verifier("partitions independantes : NMI 0, ARI negatif (-1/2)",
         proche(c["nmi"], 0.0) and proche(c["ari"], -0.5), c)
parts = [{"a": 0, "b": 0, "c": 1, "d": 1},
         {"a": 0, "b": 0, "c": 0, "d": 0},
         {"a": 0, "b": 1, "c": 2, "d": 3},
         None]
sc = R.suivre_communautes(parts)
verifier("suivi : deux communautes fusionnent", sc[0]["evenements"].get("fusion") == 1, sc)
verifier("suivi : une communaute se defait en isoles (disparition)",
         sc[1]["evenements"].get("disparition") == 1, sc)
verifier("suivi : fenetre sans arete -> stabilite non definie", sc[2]["stabilite_ari"] is None)

print("4. modularite contre le hasard, determinisme")
p, _ = projeter("deux_communautes")
g = R.graphe_agents(p, MSG, oriente=False)
sig = R.signification_modularite(g, tirages=99, graine=1)
verifier("deux communautes : modularite au-dessus du hasard (p <= 0,05)", sig["p"] <= 0.05, sig)
verifier("  et la modularite au hasard n'est pas nulle (d'ou ce controle)",
         sig["hasard_moyenne"] > 0.05, sig)
verifier("signification reproductible avec la meme graine",
         R.signification_modularite(g, 99, 1) == sig)
pc, _ = projeter("complet")
sc = R.signification_modularite(R.graphe_agents(pc, ("A_OBSERVE",), oriente=False), 20)
verifier("complet : rien a melanger, modularite non significative", sc["p"] == 1.0, sc)
verifier("louvain deterministe", R.louvain(g) == R.louvain(g))
s0 = R.signification_modularite(g, 0)
verifier("aucun tirage demande : z et p non definis, pas d'erreur",
         s0["z"] is None and s0["p"] is None and s0["observee"] == sig["observee"], s0)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
