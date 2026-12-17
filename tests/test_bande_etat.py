"""Bande d'etat de la scene (demo du 17/12) : le bloc « execution » de l'instantane.

Il ne contient que ce que le flux porte deja : mode et modeles de l'en-tete du run,
ecart entre les horodatages d'emission, decisions recues par moteur, bilan. Une
donnee absente reste None (affichee N/D) : rien n'est estime.

    .venv/bin/python tests/test_bande_etat.py
"""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere.campus import Campus  # noqa: E402

echecs = 0


def verifier(nom, ok, detail=""):
    global echecs
    print(("  ok    " if ok else "  ECHEC ") + nom + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        echecs += 1


def lire(run):
    with open(os.path.join(RACINE, "runs", run + ".jsonl"), encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


for run in ("exp_reference_llm_reference_01", "n4_llm_suivi"):
    evs = lire(run)
    c = Campus(en_direct=False)
    entete = evs[0]
    bilan = [e for e in evs if e["schema"] == "bilan.v1"]
    avant_bilan = None
    for e in evs:
        if e["schema"] == "bilan.v1":
            avant_bilan = c.instantane()["execution"]
        c.appliquer(dict(e))
    ex = c.instantane()["execution"]
    print(f"== {run}")
    verifier("mode lu dans l'en-tete", ex["mode"] == entete.get("mode"), ex["mode"])
    verifier("modeles lus dans l'en-tete",
             ex["modeles"] == {k: v["modele"] for k, v in entete["modeles"].items()}, ex["modeles"])
    llm = sum(1 for e in evs if e["schema"] == "decision.v1" and e.get("moteur") != "regles")
    regles = sum(1 for e in evs if e["schema"] == "decision.v1" and e.get("moteur") == "regles")
    verifier("decisions recues comptees par moteur",
             ex["decisions"] == {"llm": llm, "regles": regles}, ex["decisions"])
    verifier("appels LLM inconnus avant le bilan", avant_bilan is not None and avant_bilan["bilan"] is None)
    verifier("appels LLM = ceux du bilan", ex["bilan"]["appels"] == bilan[0]["appels"])
    verifier("latences par taille de modele = celles du bilan",
             all(ex["bilan"]["par_taille"][k]["latence_moy_s"] == v["latence_moy_s"]
                 for k, v in bilan[0]["par_taille"].items()))
    from datetime import datetime
    attendu = round((datetime.fromisoformat(evs[-1]["t_emission"])
                     - datetime.fromisoformat(entete["t_emission"])).total_seconds(), 1)
    verifier("temps reel du run = ecart des horodatages d'emission", ex["duree_reelle_s"] == attendu,
             f"{ex['duree_reelle_s']} != {attendu}")
    verifier("rejeu : pas de duree de traitement du pont", ex["traitement_pont_ms"] is None)
    # Rejouer deux fois donne le meme bloc : rien ne depend de l'horloge locale.
    c2 = Campus(en_direct=False)
    for e in evs:
        c2.appliquer(dict(e))
    verifier("deux rejeux, meme bloc execution", c2.instantane()["execution"] == ex)

print("== donnees absentes")
c = Campus(en_direct=False, valider=False)
c.appliquer({"schema": "run.v2", "run": "x", "t_sim": 0, "jours": 2})
ex = c.instantane()["execution"]
verifier("sans mode ni modeles : None et vide", ex["mode"] is None and ex["modeles"] == {})
verifier("sans horodatage : duree inconnue", ex["duree_reelle_s"] is None)
verifier("sans bilan : None", ex["bilan"] is None)

print("Toutes les verifications passent." if echecs == 0 else f"{echecs} echec(s).")
sys.exit(1 if echecs else 0)
