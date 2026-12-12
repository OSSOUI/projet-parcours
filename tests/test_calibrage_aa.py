"""Calibrage A/A (calibrage_aa.py), en petit : 6 runs de 20 agents sur 5 jours,
dans un dossier temporaire (runs/ n'est jamais ecrit).

    python3 tests/test_calibrage_aa.py

  1. un run se regenere a l'identique depuis sa graine (horloges reelles exceptees) ;
  2. une seconde simulation n'ecrase rien ;
  3. sortie coherente : taux dans [0, 1], Holm jamais plus permissif que les p
     brutes, SHA-256 des journaux, commande de chaque run ;
  4. deterministe a graine fixee.
"""
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import calibrage_aa as C  # noqa: E402

echecs = []
C.AGENTS, C.JOURS = 20, 5
GRAINES = list(range(900, 906))


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def sans_horloges(chemin):
    sortie = []
    for l in open(chemin, encoding="utf-8"):
        e = json.loads(l)
        for k in ("t_emission", "t_traitement"):
            e.pop(k, None)
        if e["schema"] == "bilan.v1":
            e.pop("duree_run_s", None)
        sortie.append(e)
    return sortie


avant = sorted(os.listdir(os.path.join(RACINE, "runs")))
with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
    print("1. regeneration depuis la graine")
    verifier("6 runs simules", C.simuler(GRAINES, d1) == 6)
    C.simuler(GRAINES[:1], d2)
    f = C.nom(GRAINES[0]) + ".jsonl"
    verifier("meme graine, meme journal (horloges exceptees)",
             sans_horloges(os.path.join(d1, f)) == sans_horloges(os.path.join(d2, f)))

    print("2. aucun ecrasement")
    sha = C._sha(os.path.join(d1, f))
    verifier("seconde simulation : rien de refait", C.simuler(GRAINES, d1) == 0)
    verifier("  journal inchange", C._sha(os.path.join(d1, f)) == sha)

    print("3. sortie")
    r = C.analyser(GRAINES, d1, partages=10, permutations=50, tirages_nul=5)
    p = r["partages"]
    verifier("taux de faux positifs dans [0, 1]",
             all(0 <= x["taux_faux_positifs"] <= 1 for x in r["par_mesure"].values()
                 if x["taux_faux_positifs"] is not None))
    verifier("Holm jamais plus permissif que les p brutes",
             p["part_partages_au_moins_une_p_holm"] <= p["part_partages_au_moins_une_p_brute"])
    verifier("A/A principal : 3 graines paires contre 3 impaires",
             all(l["n"][0] <= 3 and l["n"][1] <= 3 for l in r["principal_pairs_contre_impairs"]["lignes"]))
    verifier("chaque run : SHA-256 exact et commande",
             all(x["sha256"] == C._sha(os.path.join(d1, C.nom(x["graine"]) + ".jsonl"))
                 and "--graine" in x["commande"] for x in r["runs"]))

    print("4. determinisme")
    verifier("deux analyses identiques",
             C.analyser(GRAINES, d1, partages=10, permutations=50, tirages_nul=5) == r)
verifier("runs/ non modifie", sorted(os.listdir(os.path.join(RACINE, "runs"))) == avant)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
