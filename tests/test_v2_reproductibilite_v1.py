"""V2 : la V1 reste REPRODUCTIBLE (pas seulement recuperable).

    python3 tests/test_v2_reproductibilite_v1.py

  1. runs a regles seulement (moteur v1, config/tessaline.json, options V1) :
     le code actuel et le code de soutenance-v1 (git archive, dossier temporaire)
     produisent les memes decisions et les memes indicateurs, evenement par
     evenement, en synchrone et en asynchrone, avec et sans --lassitude-suiveurs ;
  2. runs mixtes LLM + regles : rejeu_complet.py (reponses LLM enregistrees, code
     actuel) redonne a l'identique les 7 runs de comparaison V1 du 17/12. Ces runs
     sont ignores par Git : s'ils manquent, le test le dit et echoue (il ne se
     declare pas vert sans les avoir rejoues).
Lecture seule de runs/ ; tout est ecrit dans des dossiers temporaires.
"""
import json
import os
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

echecs = []
VOLATILS = {"t_emission", "t_traitement", "run"}
RUNS_V1 = ["comparaison_sync_25j_g1", "comparaison_async_25j_g1", "configA_sync_25j_g3",
           "configA_sync_25j_g25", "configAL_sync_25j_g1", "configAL_sync_25j_g3",
           "configAL_sync_25j_g25"]


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def lancer(arbre, dossier, options, nom):
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import os; os.chdir(sys.argv[1]);"
            "import simuler as s; a = s.analyser(sys.argv[3:]); s.executer_v1(a, dossier=sys.argv[2])")
    subprocess.run([sys.executable, "-c", code, arbre, dossier] + options + ["--nom", nom],
                   capture_output=True, text=True, check=True)
    with open(os.path.join(dossier, nom + ".jsonl"), encoding="utf-8") as f:
        evs = [json.loads(l) for l in f]
    return [{k: v for k, v in e.items() if k not in VOLATILS}
            for e in evs if e["schema"] in ("decision.v1", "indicateurs.v1", "population.v1")]


print("1. runs a regles : code actuel contre soutenance-v1")
with tempfile.TemporaryDirectory() as d:
    ancien = os.path.join(d, "soutenance-v1")
    os.makedirs(ancien)
    archive = subprocess.run(["git", "-C", RACINE, "archive", "soutenance-v1"], capture_output=True,
                             check=True).stdout
    subprocess.run(["tar", "-x", "-C", ancien], input=archive, check=True)
    base = ["--tout-regles", "--agents", "20", "--jours", "25", "--config",
            os.path.join(RACINE, "config", "tessaline.json")]
    for mode in ("synchrone", "asynchrone"):
        for lass in ([], ["--lassitude-suiveurs"]):
            for g in (1, 3, 25):
                opts = base + ["--mode", mode, "--graine", str(g)] + lass
                nom = f"v1_{mode}_{'L' if lass else 'N'}_g{g}"
                os.makedirs(os.path.join(d, "a", nom)); os.makedirs(os.path.join(d, "b", nom))
                x = lancer(ancien, os.path.join(d, "a", nom), opts, nom)
                y = lancer(RACINE, os.path.join(d, "b", nom), opts, nom)
                ecart = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), None)
                verifier(f"{nom} : {len(y)} evenements identiques",
                         len(x) == len(y) and ecart is None and len(x) > 0,
                         {"longueurs": (len(x), len(y)), "premier_ecart": ecart})

print("2. runs mixtes : rejeu complet des 7 runs de comparaison V1")
import rejeu_complet  # noqa: E402
for r in RUNS_V1:
    chemin = os.path.join(RACINE, "runs", r + ".jsonl")
    if not os.path.exists(chemin):
        verifier(f"{r} : present dans runs/", False, "absent : run ignore par Git, non rejoue")
        continue
    import contextlib, io  # noqa: E401
    with contextlib.redirect_stdout(io.StringIO()):
        res = rejeu_complet.rejouer(chemin)
    verifier(f"{r} : rejeu identique ({res.get('evenements')} evenements, "
             f"{res.get('appels_rendus')} reponses LLM rendues)", res.get("statut") == "identique",
             {k: res.get(k) for k in ("statut", "premier_ecart", "cause")})

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
