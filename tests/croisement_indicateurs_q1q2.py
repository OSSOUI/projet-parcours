"""Verification P4 : indicateurs de Q1 et Q2 recalcules INDEPENDAMMENT, FACULTATIF.

    <python avec networkx, numpy, scipy> tests/croisement_indicateurs_q1q2.py

Les indicateurs primaires du gel (et quelques secondaires) sont recalcules
directement depuis les evenements bruts des 60 journaux A/A (runs/p4_aa/), sans
graphe_social, reseaux ni phenomenes : lecture du JSONL, networkx pour
l'assortativite, scipy pour Jensen-Shannon. Les valeurs sont comparees a celles
deja enregistrees dans resultats/phase4/calibrage_aa_final.json (rien n'est
regenere). Le SHA-256 de chaque journal est compare a celui de la sortie A/A :
c'est bien le meme fichier.

Lecture seule : runs/ et resultats/ ne sont qu'ouverts en lecture. networkx,
numpy et scipy ne sont pas des dependances du projet : sans eux, le controle
se declare SAUTE (code 0).

Mesures :
  Q1  divergence_js_finale (observee), divergence_js_exces_finale (au hasard
      pres : le modele nul est tire au sort, tolerance de Monte-Carlo),
      assortativite_sens_finale (networkx, sur reseau.v1) ;
  Q2  ringard_adoptions, ringard_jour_mi_diffusion, ringard_profondeur_attribuee ;
  secondaires : ringard_part_attribuees, sens_part_attribuee_intergroupe.
Additif A1 : la profondeur par contenus (profondeur_contenus.py, sortie
resultats/phase4/additif_a1_aa.json) est comparee run par run a ce recalcul.
Diagnostic : part des adoptions de ringard attribuees a des observations seules.
"""
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RACINE)

try:
    import networkx as nx
    import numpy as np
    from scipy.spatial.distance import jensenshannon
except ImportError:
    print("SAUTE : networkx, numpy ou scipy absent (controle facultatif, voir l'en-tete)")
    sys.exit(0)

SORTIE_AA = os.path.join("resultats", "phase4", "calibrage_aa_final.json")
JOUR = 1440
TOL = 1e-9
echecs, verifs = [], 0


def ok(cond, nom):
    global verifs
    verifs += 1
    if not cond:
        echecs.append(nom)


def lire(chemin):
    groupe, liens, decisions = {}, [], []
    vus = defaultdict(dict)     # agent -> id -> (genre, emetteur, categorie)
    pubs = {}                   # id -> (emetteur, categorie)
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            e = json.loads(ligne)
            s = e["schema"]
            if s == "population.v2":
                groupe = {a["id"]: a.get("groupe") for a in e["agents"]}
            elif s == "reseau.v1":
                liens = [(l["a"], l["b"]) for l in e["liens"]]
            elif s == "publication.v2":
                pubs[e["id"]] = (e["agent"], e.get("categorie"))
            elif s == "perception.v2":
                a = e["agent"]
                for m in e.get("messages") or []:
                    vus[a][m["id"]] = ("message", m.get("de"), m.get("categorie"))
                for p in e.get("publications") or []:
                    vus[a][p["id"]] = ("publication", p.get("agent"), p.get("categorie"))
                for o in e.get("observations") or []:
                    vus[a][o["id"]] = ("observation", o.get("qui"), None)
            elif s == "decision.v2" and e.get("valide", True):
                a = e["agent"]
                srcs = []
                for ident in e.get("sources") or []:
                    if ident in vus[a]:
                        srcs.append(vus[a][ident])
                    elif ident in pubs:
                        srcs.append(("publication", pubs[ident][0], pubs[ident][1]))
                decisions.append((e["t_sim"], e["seq"], a, e.get("categorie"), srcs))
    return groupe, liens, decisions


def adoptions(decisions, valeur):
    par = defaultdict(list)
    for d in sorted(decisions, key=lambda x: (x[0], x[1])):
        par[d[2]].append(d)
    sortie = []
    for a, ds in par.items():
        for prec, cur in zip(ds, ds[1:]):
            if prec[3] != valeur and cur[3] == valeur:
                soutien = [s for s in cur[4] if s[2] == valeur
                           or (valeur == "ringard" and s[0] == "observation")]
                sortie.append({"agent": a, "t": cur[0], "seq": cur[1], "soutien": soutien})
    return sorted(sortie, key=lambda x: (x["t"], x["seq"]))


def profondeur(lignes, genres=None):
    hist, prof = defaultdict(list), []
    for i, l in enumerate(lignes):
        parents = {str(s[1]) for s in l["soutien"] if genres is None or s[0] in genres}
        d = 0
        for p in parents:
            ant = [k for (t, s, k) in hist[p] if (t, s) < (l["t"], l["seq"])]
            d = max(d, 1 + (prof[ant[-1]] if ant else 0))
        prof.append(d)
        hist[l["agent"]].append((l["t"], l["seq"], i))
    return max(prof, default=0)


def mi_diffusion(lignes):
    if not lignes:
        return None
    jours = Counter(l["t"] // JOUR for l in lignes)
    cumul = 0
    for j in sorted(jours):
        cumul += jours[j]
        if cumul >= len(lignes) / 2:
            return j


def js_moyenne(sens, groupe):
    par = defaultdict(Counter)
    for a, c in sens.items():
        if groupe.get(a):
            par[groupe[a]][c] += 1
    gros = sorted(g for g, c in par.items() if sum(c.values()) >= 2)
    cats = sorted({c for a, c in sens.items()})
    vec = {g: np.array([par[g][c] for c in cats], float) for g in gros}
    d = [jensenshannon(vec[x], vec[y], base=2) ** 2 for i, x in enumerate(gros) for y in gros[i + 1:]]
    return float(np.mean(d)) if d else None


def proche(a, b, tol=TOL):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


aa = json.load(open(SORTIE_AA, encoding="utf-8"))
if not all(os.path.exists(r["fichier"]) for r in aa["runs"]):
    print("SAUTE : journaux A/A absents (runs/p4_aa/ est ignore par git ; "
          "calibrage_aa.py --simuler les regenere a l'identique)")
    sys.exit(0)
# Additif A1 : la secondaire de profondeur_contenus.py, si elle a ete calculee.
F_A1 = os.path.join("resultats", "phase4", "additif_a1_aa.json")
additif = ({x["graine"]: x["secondaire"] for x in json.load(open(F_A1, encoding="utf-8"))["runs"]}
           if os.path.exists(F_A1) else None)
rng = np.random.default_rng(12345)
diag = {"obs_seules": [], "prof_contenus": [], "prof": [], "ecarts_exces_z": []}
for r in aa["runs"]:
    ch = r["fichier"]
    m = r["mesures"]
    ok(hashlib.sha256(open(ch, "rb").read()).hexdigest() == r["sha256"], f"{ch} : meme journal")
    groupe, liens, decisions = lire(ch)

    rg = adoptions(decisions, "ringard")
    ok(len(rg) == m["ringard_adoptions"], f"{ch} ringard_adoptions {len(rg)} != {m['ringard_adoptions']}")
    ok(mi_diffusion(rg) == m["ringard_jour_mi_diffusion"], f"{ch} ringard_jour_mi_diffusion")
    p = profondeur(rg)
    ok(p == m["ringard_profondeur_attribuee"], f"{ch} profondeur {p} != {m['ringard_profondeur_attribuee']}")
    pa = sum(bool(l["soutien"]) for l in rg) / len(rg) if rg else None
    ok(proche(pa, m["ringard_part_attribuees"]), f"{ch} ringard_part_attribuees")

    att = [(l, v) for v in ("ringard", "cercle_creatif") for l in adoptions(decisions, v) if l["soutien"]]
    inter = sum(any(groupe.get(s[1]) is not None and groupe.get(s[1]) != groupe.get(l["agent"])
                    for s in l["soutien"]) for l, _ in att)
    ok(proche(inter / len(att) if att else None, m["sens_part_attribuee_intergroupe"]),
       f"{ch} sens_part_attribuee_intergroupe")

    final = {}
    for t, s, a, c, _ in sorted(decisions, key=lambda x: (x[0], x[1])):
        final[a] = c
    js = js_moyenne(final, groupe)
    ok(proche(js, m["divergence_js_finale"], 1e-9), f"{ch} divergence_js_finale {js} {m['divergence_js_finale']}")
    agents, etiq = sorted(a for a in final if groupe.get(a)), None
    etiq = np.array([groupe[a] for a in agents])
    nuls = []
    for _ in range(2000):
        perm = rng.permutation(etiq)
        nuls.append(js_moyenne(final, dict(zip(agents, perm))))
    exces = js - float(np.mean(nuls))
    se = float(np.std(nuls, ddof=1)) / math.sqrt(199)     # erreur de la moyenne a 199 tirages
    z = (m["divergence_js_exces_finale"] - exces) / se
    diag["ecarts_exces_z"].append(z)
    ok(abs(z) < 4.5, f"{ch} divergence_js_exces_finale hors tolerance (z = {z:.2f})")

    g = nx.Graph()
    g.add_nodes_from(groupe)
    g.add_edges_from(liens)
    nx.set_node_attributes(g, final, "sens")
    ass = nx.attribute_assortativity_coefficient(g.subgraph([a for a in g if a in final]), "sens")
    ok(proche(ass, m["assortativite_sens_finale"], 1e-9), f"{ch} assortativite {ass} {m['assortativite_sens_finale']}")

    att_rg = [l for l in rg if l["soutien"]]
    if att_rg:
        diag["obs_seules"].append(sum(all(s[0] == "observation" for s in l["soutien"])
                                      for l in att_rg) / len(att_rg))
    diag["prof"].append(p)
    diag["prof_contenus"].append(profondeur(rg, genres=("message", "publication")))
    if additif is not None:
        ok(additif.get(r["graine"]) == diag["prof_contenus"][-1],
           f"{ch} : additif A1 {additif.get(r['graine'])} != {diag['prof_contenus'][-1]}")

print(f"{len(aa['runs'])} journaux A/A, {verifs} comparaisons, {len(echecs)} ecart(s)")
for e in echecs[:20]:
    print("  ECART", e)
z = np.array(diag["ecarts_exces_z"])
print(f"exces de divergence : ecart normalise moyen {z.mean():+.2f}, ecart-type {z.std(ddof=1):.2f}, "
      f"max |z| {abs(z).max():.2f} (attendu : moyenne ~ 0, ecart-type ~ 1)")
o = np.array(diag["obs_seules"])
print(f"DIAGNOSTIC ringard : part des adoptions attribuees a des observations seules : "
      f"moyenne {o.mean():.3f}, min {o.min():.3f}, max {o.max():.3f} ({len(o)} runs)")
pc, pr = np.array(diag["prof_contenus"]), np.array(diag["prof"])
print(f"DIAGNOSTIC profondeur de ringard : gelee moyenne {pr.mean():.2f} ; en ne suivant que les "
      f"contenus {pc.mean():.2f} ; runs ou elles different : {int((pc != pr).sum())}/{len(pr)}")
if echecs:
    sys.exit(1)
print("Toutes les comparaisons passent.")
