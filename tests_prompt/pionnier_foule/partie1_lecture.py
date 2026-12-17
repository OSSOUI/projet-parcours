"""Partie 1 : lecture seule des 7 runs de comparaison (aucune ecriture hors de ce dossier)."""
import json, os, re, sys
RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUNS = ["comparaison_sync_25j_g1", "comparaison_async_25j_g1", "configA_sync_25j_g3",
        "configA_sync_25j_g25", "configAL_sync_25j_g1", "configAL_sync_25j_g3", "configAL_sync_25j_g25"]
MOTS = re.compile(r"foule|masse|tendance", re.I)
MENEURS = ("pionnier", "figure_populaire")

def charger(r):
    with open(os.path.join(RACINE, "runs", r + ".jsonl"), encoding="utf-8") as f:
        return [json.loads(l) for l in f]

abandons, porteurs = [], {}
for r in RUNS:
    ev = charger(r)
    pop = next(e for e in ev if e["schema"] == "population.v1")
    ag = {a["id"]: dict(a) for a in pop["agents"]}
    porte = {i: a["porte"] for i, a in ag.items()}
    depuis = {i: (1 if a["porte"] else None) for i, a in ag.items()}
    # la perception est journalisee APRES la decision : on les indexe d'abord
    percep = {(e["agent"], e["t_decision"]): e for e in ev if e["schema"] == "perception.v1"}
    for e in ev:
        if e["schema"] == "decision.v1" and e.get("valide", True):
            i, jour = e["agent"], e["t_sim"] // 1440 + 1
            if porte[i] and not e["porte"] and ag[i]["profil"] in MENEURS:
                p = percep.get((i, e.get("t_decision", e["t_sim"])))
                vue = p["vue"] if p else {}
                msgs = p["messages"] if p else []
                abandons.append({"run": r, "jour": jour, "heure": e["t_sim_lisible"], "agent": ag[i]["nom"],
                                 "profil": ag[i]["profil"],
                                 "campus": vue.get("campus"),
                                 "groupe": f"{len(vue.get('porteurs_groupe', []))}/{vue.get('pairs_groupe')}" if vue else None,
                                 "messages_fil": len(msgs),
                                 "messages_mots": sum(bool(MOTS.search(m.get("texte", ""))) for m in msgs),
                                 "raison": e["raison"], "perception_trouvee": p is not None})
            if e["porte"] and not porte[i]:
                depuis[i] = jour
            if not e["porte"]:
                depuis[i] = None
            porte[i] = e["porte"]
    if r.startswith("configAL"):
        porteurs[r] = [{"nom": ag[i]["nom"], "profil": ag[i]["profil"], "moteur": ag[i]["moteur"],
                        "depuis_jour": depuis[i]} for i in ag if porte[i]]

json.dump({"abandons": abandons, "porteurs_fin": porteurs},
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "partie1.json"), "w"),
          ensure_ascii=False, indent=1)
for a in abandons:
    print(f"{a['run']:26} J{a['jour']:>2} {a['agent']:6} campus=[{a['campus']}] groupe={a['groupe']} "
          f"fil={a['messages_fil']} mots={a['messages_mots']} | {a['raison']}")
for r, l in porteurs.items():
    print(r, len(l), "porteurs")
    for p in l: print("   ", p)
