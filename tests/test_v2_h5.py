"""Mesures de H5 dans classer_sens.py : similarite entre agents le meme jour,
similarite d'un agent avec lui-meme d'un jour a l'autre, indice de grappe par
agents distincts, et reference de hasard par permutations. Donnees synthetiques,
aucun appel au modele.

Lancer : .venv/bin/python tests/test_v2_h5.py
"""
import os
import sys
import tempfile

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import classer_sens as C        # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


rng = np.random.default_rng(1)
DIM = 32
AGENTS = ["a", "b", "c", "d", "e"]
JOURS = range(1, 9)


def monde(textes_de):
    """entrees + vecteurs : textes_de(agent, jour) -> (texte, vecteur)."""
    entrees, vec = [], {}
    for j in JOURS:
        for a in AGENTS:
            t, v = textes_de(a, j)
            entrees.append(("r", j, a, t))
            vec[t] = v
    return entrees, vec


def bruit():
    return rng.normal(0, 0.15, DIM)


# 1. Chaque agent se repete (sa propre direction), aucun sens partage.
propres = {a: rng.normal(0, 1, DIM) for a in AGENTS}
e1, v1 = monde(lambda a, j: (f"{a}{j}", propres[a] + bruit()))
grappe1 = {t: AGENTS.index(t[0]) for t in v1}       # une grappe par agent
L1 = C.mesures_h5(e1, v1, grappe1, permutations=1000, graine=3)

print("1. Agents qui se repetent, sans sens partage")
intra = [l for l in L1 if l["intra"] is not None]
verifier("intra haute (> 0,9) chaque jour", all(l["intra"] > 0.9 for l in intra))
verifier("inter basse (< 0,3) chaque jour", all(abs(l["inter"]) < 0.3 for l in L1))
verifier("intra au-dessus du hasard (p < 0,01)", all(l["intra_p"] < 0.01 for l in intra))
verifier("inter pas au-dessus du hasard (p > 0,05)", all(l["inter_p"] > 0.05 for l in L1))
verifier("jour 1 : pas d'intra (aucun jour precedent)",
         next(l for l in L1 if l["jour"] == 1)["intra"] is None)
verifier("indice par agents distincts : 1 agent sur 5 par grappe, chaque jour",
         all(l["indice_agents"] == 0.2 for l in L1))
verifier("agents distincts par grappe : 1",
         set(C.agents_par_grappe(e1, grappe1).values()) == {1})

# 2. Convergence : a partir du jour 5, tous les agents disent la meme chose.
commun = rng.normal(0, 1, DIM)
e2, v2 = monde(lambda a, j: (f"{a}{j}", (commun if j >= 5 else propres[a]) + bruit()))
grappe2 = {t: (9 if int(t[1:]) >= 5 else AGENTS.index(t[0])) for t in v2}
L2 = C.mesures_h5(e2, v2, grappe2, permutations=1000, graine=3)
print("2. Convergence vers un sens commun au jour 5")
avant = [l for l in L2 if l["jour"] < 5]
apres = [l for l in L2 if l["jour"] >= 5]
verifier("inter haute apres le jour 5, basse avant",
         all(l["inter"] > 0.9 for l in apres) and all(abs(l["inter"]) < 0.3 for l in avant))
# Avec 5 agents et 40 cases dont 20 « communes », un melange met 5 textes communs le
# meme jour avec une probabilite C(20,5)/C(40,5) = 2,4 % : p ne descend pas beaucoup
# plus bas. C'est la resolution reelle du test par jour, pas une erreur.
verifier("inter apres le jour 5 au-dessus du hasard (p < 0,05, au-dessus de la moyenne)",
         all(l["inter_p"] < 0.05 and l["inter"] > l["inter_hasard"] for l in apres))
verifier("indice par agents distincts : 1,0 apres le jour 5",
         all(l["indice_agents"] == 1.0 for l in apres))
verifier("indice au-dessus du hasard apres le jour 5",
         all(l["indice_agents_p"] < 0.05 for l in apres))
verifier("intra au jour 5 basse (chacun a change de sens)",
         next(l for l in L2 if l["jour"] == 5)["intra"] < 0.3)

print("3. Reference de hasard : graine, nombre de permutations")
L1b = C.mesures_h5(e1, v1, grappe1, permutations=1000, graine=3)
L1c = C.mesures_h5(e1, v1, grappe1, permutations=1000, graine=4)
verifier("meme graine : memes references", L1 == L1b)
verifier("autre graine : references differentes, observes identiques",
         L1 != L1c and [l["inter"] for l in L1] == [l["inter"] for l in L1c])
verifier("hasard dans [bas, haut]", all(l["inter_hasard_bas"] <= l["inter_hasard"]
                                         <= l["inter_hasard_haut"] for l in L1))
L_min = C.mesures_h5(e1, v1, grappe1, permutations=9, graine=3)
verifier("p minimal = 1 / (1 + N)", min(l["intra_p"] for l in L_min if l["intra_p"]) == 0.1)

print("4. Runs independants, jours manquants")
e3 = [("r1", 1, "a", "x"), ("r1", 1, "b", "y"), ("r1", 3, "a", "z"),
      ("r2", 1, "a", "x"), ("r2", 2, "b", "y")]
v3 = {"x": np.array([1.0, 0]), "y": np.array([0, 1.0]), "z": np.array([1.0, 0.1])}
L3 = C.mesures_h5(e3, v3, {"x": 0, "y": 1, "z": 0}, permutations=50, graine=0)
cle = {(l["run"], l["jour"]): l for l in L3}
verifier("intra de a : jour 1 -> jour 3 (dernier jour decrit)",
         abs(cle[("r1", 3)]["intra"] - float(np.dot([1, 0], [1, .1]) / np.linalg.norm([1, .1])))
         < 1e-3)
verifier("jour avec un seul agent : inter null", cle[("r1", 3)]["inter"] is None)
verifier("pas d'intra entre deux runs", cle[("r2", 2)]["intra"] is None)

print("5. Bout en bout : classer() ecrit h5_similarites.csv")


def plonger(textes):
    return np.array([v1[t] for t in textes])


res = C.classer(e1, plonger, None, kmax=6, seuil=0.25, graine=3, permutations=200)
sortie = tempfile.mkdtemp()
C.ecrire(res, sortie)
lignes = open(os.path.join(sortie, "h5_similarites.csv")).read().splitlines()
verifier("une ligne par (run, jour) + en-tete", len(lignes) == len(JOURS) + 1)
verifier("colonnes : inter, intra, indice_agents et leur hasard",
         all(c in lignes[0] for c in ("inter_hasard_bas", "intra_p", "indice_agents_hasard_haut")))
verifier("grappes : agents distincts rapportes",
         all("agents_distincts" in g for g in res["grappes"].values()))

print()
print("ECHEC" if echecs else "OK", f"({len(echecs)} echec(s))" if echecs else "")
sys.exit(1 if echecs else 0)
