"""Recalcule, a la main, les decisions d'un agent a regles d'un run v1 synchrone.

Lecture seule : ne lance aucune simulation, n'ecrit aucun fichier. Le seuil
personnel de l'agent n'est pas dans le journal : on le retrouve en retirant la
population avec la meme graine (population.construire, deterministe).

    python3 documentation/comprehension/outils/anatomie_decision.py \
        runs/explo_01_regles_g100.jsonl yanis --graine 100

Pour chaque decision : l'etat juste avant (synchrone : l'etat apres le pas
precedent), la part de son groupe et du campus qui portent le ruban (lui
compris), l'adoption percue 0,4 x groupe + 0,6 x campus, son seuil, le geste
choisi, et le pourcentage ecrit par le simulateur dans "raison" pour controle.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, RACINE)
from ephemere import population  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("journal")
    p.add_argument("agent")
    p.add_argument("--graine", type=int, required=True)
    p.add_argument("--config", default=os.path.join(RACINE, "config", "tessaline.json"))
    a = p.parse_args()

    evs = [json.loads(l) for l in open(a.journal, encoding="utf-8")]
    pop = {x["id"]: x for x in next(e for e in evs if e["schema"] == "population.v1")["agents"]}
    agents, config = population.construire(a.config, len(pop), a.graine)
    seuil = {x["id"]: x["seuil"] for x in agents}[a.agent]
    poids = config.get("perception", {})
    pg, pc = poids.get("poids_groupe", 0.4), poids.get("poids_campus", 0.6)
    groupe = pop[a.agent]["groupe"]
    membres = [k for k, v in pop.items() if v["groupe"] == groupe]
    porte = {k: v["porte"] for k, v in pop.items()}

    par_t = defaultdict(list)
    for e in evs:
        if e["schema"] == "decision.v1":
            par_t[e["t_sim"]].append(e)

    print(f"{a.agent} ({pop[a.agent]['profil']}, {groupe}), seuil {seuil}, "
          f"perception = {pg} x groupe + {pc} x campus")
    for t in sorted(par_t):
        avant = dict(porte)          # synchrone : tous decident sur cet etat
        for e in par_t[t]:
            if e["agent"] != a.agent:
                continue
            ng = sum(avant[k] for k in membres)
            nc = sum(avant.values())
            percu = pg * ng / len(membres) + pc * nc / len(pop)
            print(f"{e['t_sim_lisible']}  avant : {'porte' if avant[a.agent] else 'ne porte pas'}"
                  f" | groupe {ng}/{len(membres)} | campus {nc}/{len(pop)}"
                  f" | percu {percu:.3f} vs seuil {seuil}"
                  f" -> {'PORTE' if e['porte'] else 'ne porte pas'} ({e['categorie']})"
                  f" | journal : {e['raison']} | {e['run']}#{e['seq']}")
        for e in par_t[t]:
            porte[e["agent"]] = e["porte"]


if __name__ == "__main__":
    main()
