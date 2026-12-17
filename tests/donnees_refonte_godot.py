"""Scénario CONTRÔLÉ pour le banc Godot de la refonte visuelle (godot/verifier_refonte.gd).

Ce n'est pas un run. On part d'un état RÉEL : exp_reference_llm_reference_01 lu
jusqu'au relevé de la fin du jour 10, par la vraie classe du pont (Campus). Puis
on applique, avec la même classe, des événements FABRIQUÉS ici et marqués comme
tels (source "scenario_controle_refonte", run inchangé, seq suivants) :

  1. etape_injection.json   injection.v1 relais_massif avec le commande_id que le
                            faux pont du banc renvoie dans son accusé ;
  2. etape_decision.json    decision.v1 : un porteur retire le ruban (abandon) ;
  3. etape_autre_client.json injection.v1 message, commande_id inconnu de la scène
                            (comme une commande envoyée par un autre client) ;
  4. narration.json         une narration dont le constat est le fait d'injection
                            calculé par ephemere/narration.faits (même phrase que
                            la narratrice publierait).

Chaque fichier est un message au format exact du pont : {"type": "evenement",
"evenement": ..., "etat": ...}. Rien n'est écrit hors du dossier donné.

    .venv/bin/python tests/donnees_refonte_godot.py <dossier>
"""
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import journal as J  # noqa: E402
from ephemere import narration as N  # noqa: E402
from ephemere.campus import Campus  # noqa: E402

RUN = os.path.join(RACINE, "runs", "exp_reference_llm_reference_01.jsonl")
JOUR_FIN = 10
COMMANDE = "c0ffee00refonte0000000000000001"
COMMANDE_AUTRE = "0ther00client000000000000000002"
SOURCE = "scenario_controle_refonte"


def ecrire(dossier, nom, objet):
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
        json.dump(objet, f, ensure_ascii=False, default=str)


def main(dossier):
    os.makedirs(dossier, exist_ok=True)
    evs = J.lire(RUN)
    c = Campus(en_direct=False)
    lus = []
    for e in evs:
        c.appliquer(copy.deepcopy(e))
        lus.append(e)
        if e["schema"] == "indicateurs.v1" and e["t_sim"] == JOUR_FIN * 1440:
            break
    base = c.instantane()
    base["narrations"] = []
    ecrire(dossier, "etat_base.json", base)
    dernier = lus[-1]
    seq = len(lus)

    def evenement(schema, **champs):
        nonlocal seq
        seq += 1
        return {"schema": schema, "run": dernier["run"], "seq": seq, "t_sim": dernier["t_sim"],
                "t_sim_lisible": dernier["t_sim_lisible"], "t_emission": "2026-12-17T00:00:00.000",
                "t_traitement": None, **champs}

    def etape(nom, evt):
        if c.appliquer(copy.deepcopy(evt)) is None:
            raise SystemExit(f"{nom} : evenement refuse par Campus")
        etat = c.instantane()
        etat["narrations"] = []
        ecrire(dossier, nom, {"type": "evenement", "evenement": evt, "etat": etat})

    inj = evenement("injection.v1", nature="relais_massif", source="scene_godot",
                    commande_id=COMMANDE, statut="appliquee", t_sim_scene=dernier["t_sim"],
                    details={"texte": "Le ruban au poignet, nouveau signe de ralliement du campus ?",
                             "agents_touches": 20, "scenario": SOURCE})
    etape("etape_injection.json", inj)
    porteur = next(a for a in sorted(c.agents.values(), key=lambda a: a["nom"])
                   if a["porte"] and a["moteur"] != "regles")
    dec = evenement("decision.v1", agent=porteur["id"], porte=False, categorie="ringard",
                    sens="scenario controle", raison="scenario controle de la refonte",
                    moteur=porteur["moteur"], valide=True)
    etape("etape_decision.json", dec)
    autre = evenement("injection.v1", nature="message", source="client_test",
                      commande_id=COMMANDE_AUTRE, statut="appliquee", t_sim_scene=None,
                      details={"texte": "il parait que le ruban ne veut plus rien dire",
                               "auteur": "Anonyme", "scenario": SOURCE})
    etape("etape_autre_client.json", autre)

    # Le fait d'injection, tel que narration.faits le calcule sur une fenêtre
    # qui contient l'injection (mêmes relevés au début et à la fin).
    avant, apres = N.Etat(), N.Etat()
    for e in lus:
        avant.appliquer(e)
        apres.appliquer(e)
    table, _ = N.faits((1, [inj], dernier, dernier), avant, apres)
    fait = next(f for f in table.values() if f.get("nature") == "injection")
    ecrire(dossier, "narration.json", {"type": "narration", "narration": {
        "narration": "N_controle", "statut": "complet", "t_sim": dernier["t_sim"],
        "t_sim_lisible": dernier["t_sim_lisible"],
        "fenetre": {"debut": dernier["t_sim_lisible"], "fin": dernier["t_sim_lisible"]},
        "constats": [{"texte": fait["texte"], "sources": fait["sources"]}],
        "hypotheses": [], "incertitudes": [], "rejetees": 0}})
    ecrire(dossier, "attendu.json", {"commande": COMMANDE, "commande_autre": COMMANDE_AUTRE,
                                     "texte": inj["details"]["texte"], "retire": porteur["id"],
                                     "fait": fait["texte"], "seq_injection": inj["seq"]})
    print(f"scenario controle ecrit dans {dossier} (etat reel {os.path.basename(RUN)} a J{JOUR_FIN}, "
          f"puis 3 evenements fabriques, seq {inj['seq']} a {seq})")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
