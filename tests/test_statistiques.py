"""Module statistique partage : identique aux methodes deja employees.

    python3 tests/test_statistiques.py

  1. permutation_appariee = experience_memoire.permutation_agents (fichier gele,
     lu sans modification) : meme p, meme methode, en enumeration exacte et en
     tirage, sur des donnees aleatoires ;
  2. bootstrap_grappes reproduit l'intervalle de mesures_llm.comparer_confusion ;
  3. test du signe : valeurs connues (5/5 -> 1/32) ;
  4. temoins : une difference nulle donne p = 1 en exact ; un effet net donne un
     p petit ; l'intervalle d'un effet constant est degenere.
"""
import hashlib
import json
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import experience_memoire as em  # noqa: E402
import statistiques as st  # noqa: E402
from ephemere import mesures_llm  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


gel = json.load(open(os.path.join(RACINE, "resultats", "memoire_gel.json"), encoding="utf-8"))
sha = hashlib.sha256(open(os.path.join(RACINE, "experience_memoire.py"), "rb").read()).hexdigest()
verifier("experience_memoire.py intact (empreinte du gel)",
         json.dumps(gel).count(sha) >= 1, sha)

print("1. permutation : identique a experience_memoire.permutation_agents")
hasard = random.Random(7)
for n in (5, 12, 19):          # 2^19 > 2^18 : methode tiree
    for essai in range(3):
        valeurs = [((hasard.randint(0, 9), 10), (hasard.randint(0, 9), 10)) for _ in range(n)]
        a = em.permutation_agents(valeurs, em.ecart_taux, graine=essai)
        b = st.permutation_appariee(valeurs, em.ecart_taux, graine=essai)
        verifier(f"n={n} essai {essai} : {a['methode']}, p={a['p']:.4f}", a == b, (a, b))

print("2. bootstrap : identique a mesures_llm.comparer_confusion")
reponses_a, reponses_b = [], []
cats = ["tendance", "suivre_la_foule", "ironie"]
for i in range(12):
    for k in range(6):
        reponses_a.append({"agent": f"x{i}", "categorie": hasard.choice(cats), "tirage": k})
        reponses_b.append({"agent": f"x{i}", "categorie": hasard.choice(cats[:2] * 3 + cats), "tirage": k})
try:
    ref = mesures_llm.comparer_confusion(reponses_a, reponses_b, tirages=500, graine=3)
    pa = mesures_llm._paires_par_agent(reponses_a, "tendance", "suivre_la_foule")
    pp = mesures_llm._paires_par_agent(reponses_b, "tendance", "suivre_la_foule")
    agents = sorted(set(pa) | set(pp))

    def baisse(tire):
        n_a = sum(pa.get(x, (0, 0))[0] for x in tire)
        n_p = sum(pp.get(x, (0, 0))[0] for x in tire)
        if not (n_a and n_p):
            return None
        return (sum(pa.get(x, (0, 0))[1] for x in tire) / n_a
                - sum(pp.get(x, (0, 0))[1] for x in tire) / n_p)

    b = st.bootstrap_grappes(agents, baisse, tirages=500, graine=3)
    verifier("meme intervalle a 95 %", ref["intervalle_95"] == b["intervalle"],
             (ref["intervalle_95"], b["intervalle"]))
    verifier("meme estimation", abs(ref["baisse"] - b["estimation"]) < 1e-12, (ref["baisse"], b["estimation"]))
except (KeyError, TypeError) as e:
    verifier("format des reponses attendu par mesures_llm", False, repr(e))

print("3. test du signe")
verifier("5 sur 5 : p = 1/32", st.test_du_signe(5, 5) == 1 / 32)
verifier("9 sur 10 : p = 11/1024", abs(st.test_du_signe(9, 10) - 11 / 1024) < 1e-15)
verifier("0 sur n : p = 1", st.test_du_signe(0, 7) == 1.0)

print("4. temoins")
nul = [((5, 10), (5, 10))] * 8
verifier("aucune difference : p = 1 (exact)", st.permutation_appariee(nul, em.ecart_taux)["p"] == 1.0)
net = [((1, 10), (9, 10))] * 10
verifier("effet net sur 10 unites : p = 1/1024",
         st.permutation_appariee(net, em.ecart_taux)["p"] == 1 / 1024)
cst = st.bootstrap_grappes(list(range(10)), lambda t: 0.5, tirages=200)
verifier("effet constant : intervalle degenere [0.5, 0.5]", cst["intervalle"] == [0.5, 0.5])

print("5. comparaisons de runs independants (Phase 4)")
r = st.permutation_independante([1, 2, 3], [4, 5, 6])
verifier("separation totale 3 contre 3 : p exacte = 2/20", r["methode"] == "exacte"
         and abs(r["p"] - 2 / 20) < 1e-15 and r["observe"] == -3.0, r)
verifier("groupes identiques : p = 1", st.permutation_independante([2, 2], [2, 2])["p"] == 1.0)
verifier("5 contre 5 : 252 affectations enumerees",
         st.permutation_independante(range(5), range(5, 10))["affectations"] == 252)
t = st.permutation_independante(list(range(15)), list(range(15, 30)))
verifier("15 contre 15 : tiree, p = 1/1001 a la separation totale",
         t["methode"] == "tiree" and t["p"] == 1 / 1001, t)
verifier("groupe vide : non defini", st.permutation_independante([], [1])["p"] is None)
g = st.hedges_g([1, 2, 3], [4, 5, 6])
verifier("Hedges g de (1,2,3) contre (4,5,6) = -3 x (1 - 3/15)", abs(g - (-3 * (1 - 3 / 15))) < 1e-12, g)
verifier("Hedges g : dispersion nulle -> non defini", st.hedges_g([1, 1], [1, 1]) is None)
verifier("Cliff delta : separation totale -1, egalite 0",
         st.cliff_delta([1, 2], [3, 4]) == -1.0 and st.cliff_delta([1, 2], [1, 2]) == 0.0)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
