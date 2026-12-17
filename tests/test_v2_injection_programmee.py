"""Injections programmees (--injection NATURE@JOUR) : fixees avant le run, appliquees
une fois au debut du jour dit, reproductibles ; sans l'option, rien ne change.

    python3 tests/test_v2_injection_programmee.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import simuler                                       # noqa: E402
from client_simule import ClientSimule               # noqa: E402
from ephemere import metriques_v2                    # noqa: E402

CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def run(extra):
    with tempfile.TemporaryDirectory() as d:
        a = simuler.analyser(["--agents", "8", "--jours", "13", "--graine", "1", "--config", CONFIG_V2,
                              "--lassitude-proba", "--energie", "non", "--nom", "t", *extra])
        with contextlib.redirect_stdout(io.StringIO()):
            ch = simuler.executer_v1(a, dossier=d, client=ClientSimule(graine=1))
        rej = ch[:-len(".jsonl")] + ".rejets.jsonl"
        rejets = open(rej).read() if os.path.exists(rej) else ""
        with open(ch, encoding="utf-8") as f:
            return [json.loads(l) for l in f], rejets, a


def trajectoire(evts):
    return [(e["schema"], e["t_sim"], e.get("agent"), e.get("porte"), e.get("taux_adoption"))
            for e in evts if e["schema"] in ("decision.v1", "indicateurs.v1", "injection.v1")]


print("1. Une tendance rivale au jour 12")
e1, rej1, a1 = run(["--injection", "tendance_rivale@12"])
inj = [e for e in e1 if e["schema"] == "injection.v1"]
verifier("une seule injection", len(inj) == 1, inj)
verifier("au debut du jour 12 (J12 00:00, minute 11 x 1440)",
         inj and inj[0]["t_sim"] == 11 * 1440 and inj[0]["t_sim_lisible"].startswith("J12"),
         inj and (inj[0]["t_sim"], inj[0]["t_sim_lisible"]))
verifier("nature, source programmee, appliquee, texte effectif",
         inj and inj[0]["nature"] == "tendance_rivale" and inj[0]["source"] == "programmee"
         and inj[0]["statut"] == "appliquee" and inj[0]["details"].get("texte"))
verifier("aucun evenement rejete par le contrat", rej1 == "", rej1[:300])
verifier("avant le jour 12, trajectoire identique a celle sans injection",
         [x for x in trajectoire(e1) if x[1] < 11 * 1440]
         == [x for x in trajectoire(run([])[0]) if x[1] < 11 * 1440])

print("2. Reproductible : meme graine, meme run")
e2, _, _ = run(["--injection", "tendance_rivale@12"])
verifier("deux runs identiques (trajectoire et injection)", trajectoire(e1) == trajectoire(e2))

print("3. Condition du run")
c1 = metriques_v2.condition_de(metriques_v2.options_de(a1))
c0 = metriques_v2.condition_de(metriques_v2.options_de(run([])[2]))
verifier("avec : injection dans la condition", c1.get("injection") == ["tendance_rivale@12"], c1)
verifier("sans : pas de cle injection (manifestes anterieurs comparables)", "injection" not in c0)

print("4. Refus avant le run")
for v in ("rumeur@3", "tendance_rivale@0", "tendance_rivale@14", "tendance_rivale"):
    try:
        run(["--injection", v])
        verifier(f"{v} refuse", False)
    except SystemExit:
        verifier(f"{v} refuse", True)

print(f"\n{'OK' if not echecs else 'ECHEC'} ({len(echecs)} echec(s))")
sys.exit(1 if echecs else 0)
