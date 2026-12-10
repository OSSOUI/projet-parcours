"""Phase 4.6 : plan gele des experiences Q1 et Q2 (experiences_phase4.py).

    python3 tests/test_experiences_phase4.py

  1. le plan : graines disjointes du calibrage A/A, noms de runs nouveaux,
     au plus 3 mesures primaires par question, toutes calculees par l'analyse ;
  2. controles de manipulation sur de vrais runs (une graine hors plan, 3
     conditions, dans un dossier temporaire) : chaque run passe dans sa
     condition et echoue dans les autres.
"""
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import analyse_phase4 as A  # noqa: E402
import calibrage_aa as AA  # noqa: E402
import experiences_phase4 as X  # noqa: E402
import synthetiques_phase4 as SY  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


print("1. plan")
verifier("30 graines 300-329, disjointes de l'A/A (900-959)",
         X.GRAINES == list(range(300, 330)) and not set(X.GRAINES) & set(AA.GRAINES))
noms = [X.nom(c, g) for c in X.CONDITIONS for g in X.GRAINES]
verifier("90 noms de runs distincts, prefixe p4_exp_", len(set(noms)) == 90
         and all(n.startswith("p4_exp_") for n in noms))
verifier("dossier dedie runs/p4_exp", X.DOSSIER == os.path.join(RACINE, "runs", "p4_exp"))
m, _ = A.mesures_run(SY.chemin(os.path.join(RACINE, "tests", "donnees_phase4"), "chaine"),
                     tirages_nul=9)
verifier("au plus 3 primaires par question, toutes calculees par mesures_run",
         all(len(q["primaires"]) <= 3 and set(q["primaires"]) <= set(m) for q in X.QUESTIONS.values()))
verifier("le temoin est commun a Q1 et Q2",
         X.QUESTIONS["Q1"]["conditions"][0] == X.QUESTIONS["Q2"]["conditions"][0] == "temoin")
verifier("commande : seule l'option de la condition change",
         X.commande("cloisonne", 300)
         == [x.replace("temoin", "cloisonne") for x in X.commande("temoin", 300)] + ["--cloisonne"]
         and X.commande("public_coupe", 300)[-1] == "--canal-public-coupe")
verifier("le plan s'ecrit en JSON", X.plan()["analyse"]["permutations"] == 9999)

print("2. controles de manipulation (graine 7, hors plan)")
with tempfile.TemporaryDirectory() as tmp:
    X.simuler(dossier=tmp, graines=[7])
    ecarts, n = X.verifier(dossier=tmp, graines=[7])
    verifier("3 runs, chacun conforme a sa condition", n == 3 and not ecarts, ecarts)
    croise = {(c, d): X.controle_manipulation(os.path.join(tmp, X.nom(c, 7) + ".jsonl"), d)
              for c in X.CONDITIONS for d in X.CONDITIONS if c != d}
    verifier("chaque run echoue dans les deux autres conditions",
             all(croise.values()), {k: v for k, v in croise.items() if not v})
    verifier("cloisonne lu comme temoin : drapeau et absence de ponts signales",
             any("lien" in e for e in croise[("cloisonne", "temoin")])
             and any("cloisonne" in e for e in croise[("cloisonne", "temoin")]),
             croise[("cloisonne", "temoin")])
    ecarts, _ = X.verifier(dossier=tmp, graines=[8])
    verifier("journal absent signale", all(v == ["journal absent"] for v in ecarts.values())
             and len(ecarts) == 3, ecarts)
    verifier("rien n'est ecrase : une deuxieme simulation ne refait aucun run",
             X.simuler(dossier=tmp, graines=[7]) == 0)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
