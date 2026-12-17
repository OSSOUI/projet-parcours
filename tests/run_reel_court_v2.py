"""Run REEL court de la V2 (lot 5) : Ollama, qwen2.5:7b, deux moteurs (LLM et
regles) dans le meme run, 5 agents, 3 jours, synchrone puis asynchrone.

Hors de la suite (son nom ne commence pas par test_) : il appelle Ollama. Budget
du lot : un run de 2 a 3 jours avec 4 a 6 agents. Les journaux vont dans
resultats/v2/runs_courts/ (jamais dans runs/, que d'autres tests parcourent).

Lancer : .venv/bin/python tests/run_reel_court_v2.py
"""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import rejeu_complet                         # noqa: E402
import simuler                               # noqa: E402
from ephemere.campus import Campus           # noqa: E402

CONFIG = os.path.join(RACINE, "config", "tessaline_ephemere_v2_court.json")
SORTIE = os.path.join(RACINE, "resultats", "v2", "runs_courts")
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


for mode in ("synchrone", "asynchrone"):
    nom = f"v2_court_{mode[:4]}_g1"
    print(f"== {nom}")
    a = simuler.analyser(["--agents", "5", "--jours", "3", "--graine", "1", "--mode", mode,
                          "--config", CONFIG, "--lassitude-proba", "--energie", "non",
                          "--nom", nom])
    chemin = simuler.executer_v1(a, dossier=SORTIE)
    with open(chemin, encoding="utf-8") as f:
        evts = [json.loads(l) for l in f]
    dec = [e for e in evts if e["schema"] == "decision.v1"]
    moteurs = {e["moteur"] for e in dec}
    verifier("deux moteurs dans le run (llm_grand et regles)", moteurs == {"llm_grand", "regles"},
             moteurs)
    verifier("aucun evenement rejete",
             not os.path.exists(chemin.replace(".jsonl", ".rejets.jsonl")))
    llm = [e for e in dec if e["moteur"] == "llm_grand"]
    valides = [e for e in llm if e["valide"]]
    verifier("decisions LLM valides avec sens libre", valides and all(e["sens_libre"]
                                                                      for e in valides),
             f"{len(valides)}/{len(llm)} valides")
    m = json.load(open(chemin.replace(".jsonl", ".manifeste.json")))
    verifier("manifeste : empreinte Ollama du 7B",
             (m["modeles"] or {}).get("llm_grand", {}).get("empreinte") == "845dbda0ea48",
             m["modeles"])
    print("   resume :", json.load(open(chemin.replace(".jsonl", ".resume.json"))))
    if mode == "asynchrone":
        verifier("asynchrone : reflexion = duree configuree (60 min pour le 7B)",
                 all(e["reflexion_min"] == 60 for e in llm))
        verifier("latence reelle journalisee a cote", all(e["latence_s"] for e in llm))
    camp = Campus(valider=True)
    for e in evts:
        camp.appliquer(dict(e), cle=nom)
    verifier("pont : aucun rejet", camp.rejets == 0, camp.dernier_rejet)
    rj = rejeu_complet.rejouer(chemin)
    verifier("rejeu identique (reponses enregistrees)", rj.get("statut") == "identique", rj)
    for e in llm:
        print(f"   {e['t_sim_lisible']} {e['agent']:6s} porte={e['porte']!s:5s} "
              f"{e['categorie']:15s} {e.get('sens_libre')!r}")

print()
print("ECHEC" if echecs else "OK", f"({len(echecs)} echec(s))" if echecs else "")
sys.exit(1 if echecs else 0)
