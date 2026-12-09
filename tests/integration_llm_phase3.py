"""Phase 3 avec un VRAI modele (Ollama local) : trace, memoire, RAG, reproductibilite.

    python3 tests/integration_llm_phase3.py [--agents 8] [--jours 3] [--rapport F]

Ce n'est pas un tests/test_*.py : il appelle le modele (quelques dizaines
d'appels). Ce n'est pas une experience : deux petits runs identiques (meme
graine), dans une COPIE temporaire du code ; runs/ n'est jamais ecrit.

Verifie, sur des journaux produits par le code actuel avec un vrai modele :
  1. les deux runs sont conformes au contrat ;
  2. trace_decisions : une trace complete par decision LLM (perception,
     recuperation, reponse brute, latence, t_decision, archive, nom du modele,
     graine de l'appel) ;
  3. memoire_niveaux : aucun acces refuse, provenance de tout element injecte ;
  4. rag_memoire C0_journal : le rejeu hors ligne redonne le prompt reel ;
  5. reproductibilite : memes decisions dans les deux runs (meme graine).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402
import rag_memoire as rm  # noqa: E402
import reference_phase2 as ref  # noqa: E402
import trace_decisions as td  # noqa: E402
from ephemere import contrat, journal  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:400]}")
    if not condition:
        echecs.append(nom)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agents", type=int, default=8)
    p.add_argument("--jours", type=int, default=3)
    p.add_argument("--graine", type=int, default=4242)
    p.add_argument("--rapport")
    a = p.parse_args()
    options = ["--agents", str(a.agents), "--jours", str(a.jours), "--graine", str(a.graine),
               "--fournisseur", "ollama", "--mode", "synchrone", "--energie", "non",
               "--ombres", "sans_souvenirs"]
    mesures = {"options": options}
    with tempfile.TemporaryDirectory(prefix="ephemere_llm_") as tmp:
        ref.copier_code(tmp)
        chemins = []
        for k in (1, 2):
            nom = f"p3_reel_{k}"
            t0 = time.time()
            r = subprocess.run([sys.executable, "simuler.py", "--nom", nom, *options], cwd=tmp,
                               capture_output=True, text=True,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            mesures[f"duree_run_{k}_s"] = round(time.time() - t0, 1)
            if r.returncode:
                raise SystemExit(f"run {nom} en echec :\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
            chemins.append(os.path.join(tmp, "runs", f"{nom}.jsonl"))
        print(f"deux runs : {mesures['duree_run_1_s']} s et {mesures['duree_run_2_s']} s")

        print("1. contrat")
        for c in chemins:
            evs = journal.lire(c)
            reg = contrat.regime(evs[0])
            refus = [(e["seq"], contrat.verifier(dict(e), reg)[1]) for e in evs
                     if not contrat.verifier(dict(e), reg)[0]]
            verifier(f"{os.path.basename(c)} : {len(evs)} evenements conformes", not refus, refus[:3])

        print("2. traces de decision")
        t = td.traces(chemins[0])
        mesures["decisions_llm"] = len(t)
        champs = {
            "perception": lambda x: x["perception_seq"] is not None,
            "recuperation": lambda x: x["recuperation"] is not None,
            "reponse brute": lambda x: x["reponse_brute"] is not None,
            "latence reelle": lambda x: x["temps"]["latence_s"] is not None,
            "t_decision": lambda x: x["temps"]["t_decision"] is not None,
            "archive (commit, prompts, corpus)": lambda x: bool(x["prompt"]["archive"]),
            "empreinte du gabarit": lambda x: x["prompt"]["empreinte_gabarit"] is not None,
            "nom du modele": lambda x: x["modele"]["nom"] is not None,
            "graine de l'appel": lambda x: x["modele"]["graine_appel"] is not None,
        }
        verifier(f"{len(t)} decisions LLM tracees", len(t) > 0)
        for nom, f in champs.items():
            n = sum(map(f, t))
            verifier(f"{nom} : {n}/{len(t)}", n == len(t))
        verifier("ombres rattachees a chaque decision", all(x["ombres"] for x in t),
                 sum(not x["ombres"] for x in t))
        lat = sorted(x["temps"]["latence_s"] for x in t if x["temps"]["latence_s"] is not None)
        mesures["latence_s"] = {"mediane": lat[len(lat) // 2], "max": lat[-1]} if lat else None
        mesures["modeles"] = sorted({json.dumps(x["modele"]["nom"], sort_keys=True) for x in t if x["modele"]["nom"]})

        print("3. memoire L1-L4")
        b = mn.auditer(chemins[0], details=10 ** 6)
        verifier(f"{b['prompts']} prompts : aucun acces refuse, tout a une provenance",
                 b["acces_refuses"] == 0 and b["sans_provenance"] == 0, b["exemples_anomalies"][:2])
        mesures["memoire"] = {k: b[k] for k in ("prompts", "injectes_par_niveau", "acces_refuses",
                                                "sans_provenance", "agregat_campus_d7")}

        print("4. RAG : rejeu hors ligne")
        e = rm.evaluer([chemins[0]], "C0_journal")
        verifier(f"C0_journal redonne le prompt reel : {e['identique_au_prompt_reel']}",
                 e["identique_au_prompt_reel"] == {"souvenirs": 1.0, "documents": 1.0}
                 and e["retenus_illisibles"] == 0)

        print("5. reproductibilite (meme graine, meme modele)")
        d = [[(x["agent"], x["t_sim"], x["decision"]["porte"], x["decision"]["categorie"],
               x["decision"]["valide"]) for x in td.traces(c)] for c in chemins]
        identiques = sum(u == v for u, v in zip(*d))
        mesures["reproduction"] = f"{identiques}/{len(d[0])}"
        verifier(f"decisions identiques : {identiques}/{len(d[0])}",
                 len(d[0]) == len(d[1]) and identiques == len(d[0]))
        brutes = sum(x["reponse_brute"] == y["reponse_brute"]
                     for x, y in zip(td.traces(chemins[0]), td.traces(chemins[1])))
        mesures["reponses_brutes_identiques"] = f"{brutes}/{len(d[0])}"
        print(f"       reponses brutes identiques mot pour mot : {brutes}/{len(d[0])}")
        if identiques < len(d[0]) or len(d[0]) != len(d[1]):
            mesures["divergences"] = [{"run1": u, "run2": v} for u, v in zip(*d) if u != v][:10]
            print(f"       divergences : {mesures['divergences'][:5]}")
        schemas = [sorted(__import__("collections").Counter(e["schema"] for e in journal.lire(c)).items())
                   for c in chemins]
        mesures["evenements_par_schema"] = {"run1": schemas[0], "run2": schemas[1]}

    print(f"\nmesures : {json.dumps(mesures, ensure_ascii=False)}")
    if a.rapport:
        with open(a.rapport, "x", encoding="utf-8") as f:
            json.dump({"date": time.strftime("%Y-%m-%dT%H:%M:%S"), "mesures": mesures,
                       "echecs": echecs}, f, ensure_ascii=False, indent=1)
    if echecs:
        print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
        return 1
    print("\nToutes les verifications passent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
