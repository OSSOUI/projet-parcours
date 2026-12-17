"""Decision A3 : intervalles par inversion du test gele (intervalles_a3.py).

    python3 tests/test_intervalles_a3.py

  1. p(d) de l'inversion = p du code gele (statistiques.permutation_independante)
     en plusieurs d, en mode tire et en mode exact ;
  2. coherence : l'intervalle exclut 0 si et seulement si p brute <= 0,05 ;
  3. couverture sur donnees synthetiques ou la vraie difference est connue ;
  4. groupes minuscules (exact, 3 contre 3) : intervalle non borne, sans plantage ;
     mesure constante : intervalle declare degenere ;
  5. lecture d'une sortie au format de analyse_phase4 ; refus d'ecraser ;
     determinisme.
"""
import json
import os
import random
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import intervalles_a3 as IA  # noqa: E402
import statistiques as S  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


rng = random.Random(12)
a = [rng.gauss(1.0, 1.0) for _ in range(30)]
b = [rng.gauss(0.0, 1.0) for _ in range(30)]

# 1. egalite avec le code gele
inv = IA.Inversion(a, b, permutations=999, graine=0)
ds = [-1.0, -0.3, 0.0, 0.2, inv.obs, 0.9, 1.7]
ecarts = [(d, inv.p(d), inv.p_gele(d)) for d in ds if inv.p(d) != inv.p_gele(d)]
verifier("mode tire : p(d) = p du code gele en 7 decalages", not ecarts, ecarts)
verifier("mode tire : p(0) = permutation_independante(a, b)",
         inv.p(0.0) == S.permutation_independante(a, b, permutations=999, graine=0)["p"])
petit_a, petit_b = a[:7], b[:6]
inv_e = IA.Inversion(petit_a, petit_b)
verifier("mode exact choisi comme le code gele (C(13,7) <= 2^18)", inv_e.methode == "exacte")
ecarts = [d for d in (-0.5, 0.0, 0.4, 1.1) if inv_e.p(d) != inv_e.p_gele(d)]
verifier("mode exact : p(d) = p du code gele", not ecarts, ecarts)

# 2. coherence et controles
r = inv.intervalle()
verifier("controles internes tous vrais", all(r["controles"].values()), r["controles"])
verifier("l'intervalle contient la difference observee", r["borne_basse"] <= r["difference"] <= r["borne_haute"])
verifier("exclut 0 <=> p brute <= 0,05", r["exclut_0"] == (r["p_0"] <= 0.05), r)

nul = IA.Inversion([rng.gauss(0, 1) for _ in range(30)], [rng.gauss(0, 1) for _ in range(30)],
                   permutations=999).intervalle()
verifier("sous l'hypothese nulle (ce tirage) : p > 0,05 et 0 dans l'intervalle",
         nul["p_0"] > 0.05 and not nul["exclut_0"] and all(nul["controles"].values()), nul)

# 3. couverture sur 40 jeux synthetiques (vraie difference 0,5)
gen, dedans = random.Random(7), 0
for _ in range(40):
    x = [gen.gauss(0.5, 1.0) for _ in range(30)]
    y = [gen.gauss(0.0, 1.0) for _ in range(30)]
    iv = IA.Inversion(x, y, permutations=499).intervalle()
    dedans += iv["borne_basse"] <= 0.5 <= iv["borne_haute"]
verifier(f"couverture plausible sur 40 jeux (obtenu {dedans}/40, attendu ~38)", 34 <= dedans <= 40)

# 4. groupes minuscules
tiny = IA.Inversion([1.0, 2.0, 3.0], [2.0, 3.0, 5.0]).intervalle()
verifier("3 contre 3 : intervalle non borne declare, sans plantage",
         tiny["borne_basse"] is None or tiny["borne_haute"] is None, tiny)

const = IA.Inversion([0.0] * 30, [0.0] * 30, permutations=499).intervalle()
verifier("mesure constante : intervalle declare degenere, controles ok",
         const["degenere"] and all(const["controles"].values()), const)

# 5. format analyse_phase4, refus d'ecraser, determinisme
q = {"parametres": {"permutations": 499, "graine": 0},
     "conditions": {"temoin": [{"mesures": {"m": v, "n": None}} for v in a],
                    "autre": [{"mesures": {"m": v, "n": None}} for v in b]},
     "comparaisons": {"temoin vs autre": [
         {"mesure": "m", "role": "primaire", "p": S.permutation_independante(a, b, permutations=499)["p"],
          "p_holm": None},
         {"mesure": "n", "role": "secondaire", "p": None, "p_holm": None}]}}
with tempfile.TemporaryDirectory() as d:
    entree, sortie = os.path.join(d, "q.json"), os.path.join(d, "iv.json")
    with open(entree, "w") as f:
        json.dump(q, f)
    code = IA.main(["--fichier", entree, "--sortie", sortie])
    res = json.load(open(sortie))
    ligne = res["intervalles"]["temoin vs autre"][0]
    verifier("sortie ecrite, controles ok, p(0) = p de l'analyse", code == 0
             and ligne["intervalle"]["controles"]["p_0_identique_analyse_gelee"], res["controles_en_echec"])
    verifier("mesure jamais definie : pas d'intervalle",
             res["intervalles"]["temoin vs autre"][1]["intervalle"] is None)
    try:
        IA.main(["--fichier", entree, "--sortie", sortie])
        verifier("refus d'ecraser", False)
    except FileExistsError:
        verifier("refus d'ecraser", True)
    sortie2 = os.path.join(d, "iv2.json")
    IA.main(["--fichier", entree, "--sortie", sortie2])
    verifier("determinisme : deux executions, memes intervalles",
             json.load(open(sortie2))["intervalles"] == res["intervalles"])

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
