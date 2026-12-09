"""Controle croise de reseaux.py contre networkx (Phase 4.2), FACULTATIF.

networkx n'est PAS une dependance du projet. Ce controle se lance avec un
interpreteur qui l'a, installe a part (environnement jetable) :

    python3 -m venv /tmp/venv-nx && /tmp/venv-nx/bin/pip install networkx numpy scipy
    /tmp/venv-nx/bin/python tests/croisement_networkx_phase4.py

Sans networkx, il se declare SAUTE (code 0) : il ne remplace pas
tests/test_reseaux.py, qui verifie les valeurs theoriques sans networkx.

Graphes : 60 graphes au hasard (orientes ou non, connexes ou non, ponderes ou
non) et des graphes tires de journaux reels (lectures et observations).
"""
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)

try:
    import networkx as nx
except ImportError:
    print("SAUTE : networkx absent (controle facultatif, voir l'en-tete)")
    sys.exit(0)

import graphe_social as GS  # noqa: E402
import reseaux as R  # noqa: E402

TOL = 1e-9
echecs, verifs = [], 0


def ok(cond, nom):
    global verifs
    verifs += 1
    if not cond:
        echecs.append(nom)
        print("  ECHEC", nom)


def proche(a, b, tol=TOL):
    return all(abs(a[k] - b[k]) <= tol for k in a) and set(a) == set(b)


def vers_nx(g, poids=True):
    h = nx.DiGraph() if g.oriente else nx.Graph()
    h.add_nodes_from(g.noeuds)
    for u, v, w in g.aretes():
        h.add_edge(u, v, weight=w if poids else 1.0)
    return h


def comparer(g, nom):
    h = vers_nx(g)
    s = R.structure(g)
    if len(g) >= 2:
        ok(abs(s["densite"] - nx.density(h)) < TOL, f"{nom} densite")
    comps = nx.weakly_connected_components(h) if g.oriente else nx.connected_components(h)
    ok(s["composantes"] == len(list(comps)), f"{nom} composantes")
    if g.oriente:
        ok(s["composantes_fortes"] == nx.number_strongly_connected_components(h),
           f"{nom} composantes fortes")
        if s["aretes"]:
            ok(abs(s["reciprocite"] - nx.reciprocity(h)) < TOL, f"{nom} reciprocite")
    ok(proche(R.intermediarite(g), nx.betweenness_centrality(h, normalized=True)),
       f"{nom} intermediarite")
    ok(proche(R.proximite(g), nx.closeness_centrality(h)), f"{nom} proximite")
    hr = nx.harmonic_centrality(h.reverse() if g.oriente else h)
    n = len(g)
    ok(proche(R.harmonique(g), {k: v / (n - 1) for k, v in hr.items()}), f"{nom} harmonique")
    if not g.oriente:
        sp, raison = R.spectrale(g)
        if raison is None:
            ref = nx.eigenvector_centrality(h, weight="weight")
            ok(proche(sp, ref, 1e-4), f"{nom} spectrale")
        else:
            ok(raison in ("graphe non connexe", "aucune arete"), f"{nom} spectrale refusee")
    u = h.to_undirected() if g.oriente else h
    if g.oriente:
        u = nx.Graph()
        u.add_nodes_from(g.noeuds)
        for a, b, w in g.non_oriente().aretes():
            u.add_edge(a, b, weight=w)
    lv = R.louvain(g)
    if lv["partition"] is not None:
        ref = nx.community.modularity(u, [set(c) for c in lv["communautes"]], weight="weight")
        ok(abs(lv["modularite"] - ref) < TOL, f"{nom} modularite d'une partition")
        best = max(nx.community.modularity(u, nx.community.louvain_communities(u, seed=s),
                                           weight="weight") for s in range(5))
        ok(lv["modularite"] >= best - 0.03, f"{nom} louvain {lv['modularite']:.4f} vs nx {best:.4f}")
    att = {k: ("a", "b", "c")[i % 3] for i, k in enumerate(g.noeuds)}
    r = R.assortativite(g, att)
    if r is not None:
        nx.set_node_attributes(h, att, "x")
        ok(abs(r - nx.attribute_assortativity_coefficient(h, "x")) < 1e-9, f"{nom} assortativite")


print("1. Graphes au hasard")
rng = random.Random(20261209)
for i in range(60):
    oriente = i % 2 == 0
    n = rng.randint(3, 30)
    p = rng.choice((0.05, 0.1, 0.3, 0.7))
    g = R.Graphe([f"n{k:02d}" for k in range(n)], oriente=oriente)
    for a in g.noeuds:
        for b in g.noeuds:
            if a != b and (oriente or a < b) and rng.random() < p:
                g.ajouter(a, b, float(rng.randint(1, 4)) if i % 3 == 0 else 1.0)
    comparer(g, f"hasard{i:02d}(n={n},o={int(oriente)})")
print(f"   {verifs} verifications")

print("2. Graphes des journaux reels")
avant = verifs
for journal in ("runs/exp_tailles_v2_n20_01.jsonl", "runs/c1_llm_01.jsonl",
                "runs/demo_d3_direct_llm_106.jsonl", "runs/exp_tailles_v2_n50_01.jsonl"):
    p = GS.projeter_journal(journal)
    for types in (("A_LU", "A_ENVOYE", "A_REPONDU"), ("A_OBSERVE",), ("CONNAIT",)):
        for oriente in (True, False):
            g = R.graphe_agents(p, types, oriente=oriente)
            if g.aretes():
                comparer(g, f"{os.path.basename(journal)} {types[0]} o={int(oriente)}")
print(f"   {verifs - avant} verifications")

print(f"\n{verifs} verifications, {len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
