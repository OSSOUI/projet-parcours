"""Lot 7 de la V2 : mesures de la figure populaire et d'un agent ordinaire temoin.

Journaux synthetiques (valeurs connues a la main) et un run V2 court a LLM simule.
Aucun appel au modele.

Lancer : .venv/bin/python tests/test_v2_influence.py
"""
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import simuler                                               # noqa: E402
from client_simule import ClientSimule                       # noqa: E402
from ephemere import metriques_v2 as m                       # noqa: E402

CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


# Population : figure f dans g1 avec a, b, c, d ; e, h, k dans g2 ; p pionnier dans g2.
AGENTS = [{"id": "f", "nom": "F", "profil": "figure_populaire", "groupe": "g1", "moteur": "llm_grand"},
          *[{"id": x, "nom": x.upper(), "profil": "suiveur", "groupe": "g1", "moteur": "regles"}
            for x in "abcd"],
          *[{"id": x, "nom": x.upper(), "profil": "suiveur", "groupe": "g2", "moteur": "regles"}
            for x in "ehk"],
          {"id": "p", "nom": "P", "profil": "pionnier", "groupe": "g2", "moteur": "llm_grand"}]


def journal(porteurs_par_jour):
    evts = [{"schema": "run.v2", "graine": 3, "version_ephemere": "v2"},
            {"schema": "population.v1", "agents": AGENTS}]
    for j, p in enumerate(porteurs_par_jour):
        evts.append({"schema": "indicateurs.v1", "t_sim": j * 1440, "porteurs": sorted(p),
                     "taux_adoption": len(p) / len(AGENTS)})
    return evts


print("1. Valeurs initiales, finales et variations (cas connu)")
jours = [{"p"}, {"p"}, {"p", "f", "a"}, {"p", "f", "a", "b"}, {"p", "f", "a", "b", "c", "e"},
         {"p", "a", "b", "c", "e"}, {"p", "a", "b", "c", "e"}]
r = m.suivi_influence(journal(jours), graine=3)
fig = r["figures"][0]
verifier("jours de port de la figure", fig["jours_porte"] == [2, 3, 4], fig["jours_porte"])
ad, ab = fig["evenements"]
verifier("adoption detectee au jour 2", ad["type"] == "adoption" and ad["jour"] == 2)
# groupe hors f = {a,b,c,d} : jour 2 -> a (1/4), jour 4 -> a,b,c (3/4)
verifier("groupe : initial 0,25, final 0,75, variation +0,5",
         ad["groupe"] == {"initial": 0.25, "final": 0.75, "variation": 0.5}, ad["groupe"])
# campus hors f = 8 agents : jour 2 -> p,a (2/8), jour 4 -> p,a,b,c,e (5/8)
verifier("campus : initial 0,25, final 0,625, variation +0,375",
         ad["campus"] == {"initial": 0.25, "final": 0.625, "variation": 0.375}, ad["campus"])
verifier("l'agent suivi n'entre pas dans les taux",
         fig["taille_groupe_hors_agent"] == 4 and fig["campus_hors_agent"] == 8)
verifier("abandon au jour 5, suivi jusqu'au jour 7 -> incomplet (run fini au jour 6)",
         ab["type"] == "abandon" and ab["jour"] == 5 and not ab["complet"]
         and ab["groupe"]["final"] is None and ab["groupe"]["variation"] is None
         and ab["groupe"]["initial"] == 0.75 and "incomplete" in ab["note"], ab)

print("2. Bord exact : deux jours de suivi disponibles = complet")
r2 = m.suivi_influence(journal(jours[:5] + [jours[5], jours[6], jours[6]]), graine=3)
ab2 = r2["figures"][0]["evenements"][1]
verifier("abandon jour 5, run fini jour 7 : complet", ab2["complet"]
         and ab2["groupe"]["variation"] == 0.0, ab2)

print("3. Agent temoin")
t = r["temoin"]
verifier("temoin ni pionnier ni figure", t["profil"] not in ("pionnier", "figure_populaire"))
verifier("temoin : memes mesures que la figure",
         set(t) == set(fig) and all(set(e) >= {"type", "jour", "groupe", "campus", "complet"}
                                    for e in t["evenements"]))
verifier("meme graine, meme temoin", m.tirer_temoin(AGENTS, 3) == m.tirer_temoin(AGENTS, 3))
verifier("le temoin change avec la graine",
         len({m.tirer_temoin(AGENTS, g) for g in range(20)}) > 1)
verifier("tirage du temoin independant de l'ordre des agents",
         m.tirer_temoin(AGENTS, 5) == m.tirer_temoin(list(reversed(AGENTS)), 5))
verifier("aucune figure : liste vide, temoin present",
         (lambda x: x["figures"] == [] and x["temoin"])(
             m.suivi_influence([{"schema": "population.v1", "agents": AGENTS[1:]},
                                *journal(jours)[2:]], 1)))
verifier("figure jamais portee : aucun evenement",
         m.suivi_influence(journal([{"p"}] * 5), 3)["figures"][0]["evenements"] == [])

print("4. Run V2 a LLM simule : le resume contient les mesures")
with tempfile.TemporaryDirectory() as d:
    a = simuler.analyser(["--agents", "20", "--jours", "6", "--graine", "2", "--config", CONFIG_V2,
                          "--energie", "non", "--nom", "infl", "--lassitude-proba"])
    ch = simuler.executer_v1(a, dossier=d, client=ClientSimule(graine=2, p_porte=0.6))
    with open(ch.replace(".jsonl", ".resume.json"), encoding="utf-8") as f:
        res = json.load(f)
    recalc = m.resume_run(ch)
infl = res.get("influence") or {}
verifier("resume.json : bloc influence", infl.get("figures") and infl.get("temoin"))
verifier("une figure populaire suivie", len(infl["figures"]) == 1
         and infl["figures"][0]["profil"] == "figure_populaire")
evs = [e for x in infl["figures"] + [infl["temoin"]] for e in x["evenements"]]
verifier("des evenements mesures", evs)
verifier("chaque evenement : initial et final dates, ou incomplet",
         all((e["complet"] and e["campus"]["final"] is not None)
             or (not e["complet"] and e["campus"]["variation"] is None) for e in evs))
verifier("recalcul depuis le journal = resume ecrit en fin de run", recalc["influence"] == infl)
print(f"\n{'OK' if not echecs else 'ECHEC'} ({len(echecs)} echec(s))")
sys.exit(1 if echecs else 0)
