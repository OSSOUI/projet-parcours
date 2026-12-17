"""États RÉELS pour le banc Godot de la démonstration (godot/verifier_demo.gd).

Rien n'est fabriqué : on rejoue exp_reference_llm_reference_01 avec la vraie
classe du pont (Campus, en mode rejeu) et on écrit, au format exact du pont :

  etat_mi.json        l'instantané à la fin du jour 10 (avant le bilan) ;
  message_prive.json  le premier message privé réel après le jour 10
                      ({"type": "evenement", "evenement": ..., "etat": ...}) ;
  etat_fin.json       l'instantané en fin de run (bilan reçu) ;
  attendu.json        les valeurs que la scène doit afficher, calculées ici
                      depuis le journal (mode, appels, incidents, durée...).

    .venv/bin/python tests/etat_demo_godot.py <dossier>
"""
import copy
import json
import os
import sys
from datetime import datetime

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere.campus import Campus  # noqa: E402

RUN = os.path.join(RACINE, "runs", "exp_reference_llm_reference_01.jsonl")
JOUR = 1440


def ecrire(dossier, nom, donnees):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False)


def main(dossier):
    os.makedirs(dossier, exist_ok=True)
    with open(RUN, encoding="utf-8") as f:
        evs = [json.loads(l) for l in f if l.strip()]
    c = Campus(en_direct=False)
    mi = None
    prive = None
    for e in evs:
        if mi is None and e.get("t_sim", 0) > 10 * JOUR:
            mi = copy.deepcopy(c.instantane())   # figé : les agents changent ensuite
        evt = c.appliquer(dict(e))
        if mi is not None and prive is None and e["schema"] == "publication.v1" \
                and e.get("portee") == "personne" and e.get("destinataire"):
            prive = copy.deepcopy({"type": "evenement", "evenement": evt, "etat": c.instantane()})
    fin = c.instantane()
    bilan = [e for e in evs if e["schema"] == "bilan.v1"][0]
    entete = evs[0]
    incidents_mi = mi["indicateurs"]["incidents"]
    ecrire(dossier, "etat_mi.json", mi)
    ecrire(dossier, "etat_fin.json", fin)
    ecrire(dossier, "message_prive.json", prive)
    # La fiche est vérifiée sur l'état de mi-parcours : valeurs attendues de cet état.
    regles = [a for a in mi["agents"] if a["moteur"] == "regles"]
    llm = [a for a in mi["agents"] if a["moteur"] != "regles" and a.get("raison")]
    ecrire(dossier, "attendu.json", {
        "run": entete["run"], "mode": entete["mode"],
        "modeles": {k: v["modele"] for k, v in entete["modeles"].items()},
        "appels_bilan": bilan["appels"],
        "incidents_mi": sum(incidents_mi.values()),
        "duree_mi_s": mi["execution"]["duree_reelle_s"],
        "duree_fin_s": round((datetime.fromisoformat(evs[-1]["t_emission"])
                              - datetime.fromisoformat(entete["t_emission"])).total_seconds(), 1),
        "agent_llm": llm[0]["id"], "raison_llm": llm[0]["raison"],
        "agent_regles": regles[0]["id"] if regles else None,
        "prive_de": prive["evenement"]["agent"],
        "prive_vers": prive["evenement"]["destinataire"],
    })
    print(f"etats reels ecrits dans {dossier} ({entete['run']}, mi-parcours J10, "
          f"message prive de {prive['evenement']['agent']} a {prive['evenement']['destinataire']})")


if __name__ == "__main__":
    main(sys.argv[1])
