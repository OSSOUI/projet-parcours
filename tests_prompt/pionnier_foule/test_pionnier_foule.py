"""Partie 2 : le pionnier Qwen abandonne-t-il le ruban a cause de la foule ?

Le prompt est construit par le VRAI code (ephemere.agents_llm.DecideurLLM.decider,
donc _consigne, SYSTEME, CONSIGNE) sur un vrai ephemere.monde.Monde. Rien n'est
recopie a la main. Aucun fichier du projet n'est modifie ; seules sorties :
ce dossier (resultats.jsonl, prompts_exemples.txt).

Etat fixe :
  - pionnier qui porte le ruban depuis 3 jours (J04 00:00), memoire vide, fil vide,
    aucun document (base=None) ;
  - son groupe : 5 autres membres, dont 2 portent le ruban ;
  - tendance du campus « stable » (trois releves identiques) ;
  - personnalites : on alterne les 3 pionniers de la graine 1 (Yanis, Adam, Nora).
Seule variable : le nombre de porteurs sur le campus, 3, 10 ou 17 sur 20.
  (2 et 18 demandes sont impossibles dans un monde coherent : le pionnier et ses
  2 voisins portent deja, donc au moins 3 ; et 1 + 2 + 14 autres = 17 au plus.)
Modeles : llm_grand (qwen2.5:7b) et llm_petit (qwen2.5:3b), ClientLLM avec ses
parametres par defaut, ceux de la simulation (temperature 0,9, pas de max_tokens,
response_format json_object, graine d'appel).
Tirages apparies : le tirage k a la graine de client 5000 + k et la meme cle
d'appel dans les 3 conditions, donc la meme graine d'appel.

    python3 tests_prompt/pionnier_foule/test_pionnier_foule.py --essai   # prompts, aucun appel
    python3 tests_prompt/pionnier_foule/test_pionnier_foule.py           # 120 appels
"""
import argparse
import copy
import hashlib
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
sys.path.insert(0, RACINE)

from ephemere import population as P  # noqa: E402
from ephemere.agents_llm import DecideurLLM, SYSTEME  # noqa: E402
from ephemere.horloge import Horloge  # noqa: E402
from ephemere.monde import Monde  # noqa: E402

CONFIG = os.path.join(RACINE, "config", "tessaline.json")
CONDITIONS = (3, 10, 17)
TIRAGES = 20
T_SIM = 3 * 1440                      # J04 00:00
GROUPE = "atelier_design"
SORTIE = os.path.join(ICI, "resultats.jsonl")


def pionniers_graine1():
    agents, config = P.construire(CONFIG, 20, 1)
    return [a for a in agents if a["profil"] == "pionnier"], config


def monde_pour(pionnier, n_campus, config):
    """20 agents : le pionnier + 5 membres de son groupe (2 porteurs) + 14 ailleurs."""
    p = copy.deepcopy(pionnier)
    p.update(groupe=GROUPE, porte=True, categorie="cercle_creatif", minutes_porte=3 * 1440,
             memoire=[], vu_jusqu_a=0)
    autres = []
    for i in range(19):
        dans_groupe = i < 5
        autres.append({"id": f"x{i:02d}", "nom": f"Etudiant{i:02d}", "profil": "suiveur",
                       "groupe": GROUPE if dans_groupe else "residence_a",
                       "porte": False, "categorie": "aucun_sens", "minutes_porte": 0,
                       "memoire": []})
    for a in autres[:2]:
        a["porte"] = True                       # 2 porteurs sur 5 dans le groupe
    reste = n_campus - 3                        # porteurs hors du groupe
    for a in autres[5:5 + reste]:
        a["porte"] = True
    monde = Monde([p] + autres, config.get("perception"))
    taux = n_campus / 20
    monde.historique = [{"t_sim": T_SIM - 1440 * j, "taux_adoption": taux} for j in (2, 1, 0)]
    return monde, monde.agents[p["id"]]


def verifier_monde(monde, agent, n_campus):
    porteurs, pairs = monde.porteurs_du_groupe(agent)
    assert (len(porteurs), len(pairs)) == (2, 5), (len(porteurs), len(pairs))
    assert len(monde.porteurs()) == n_campus and len(monde.agents) == 20
    assert monde.tendance() == "stable"
    assert monde.fil_visible(agent, T_SIM) == []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--essai", action="store_true", help="construit et montre les prompts, sans appel")
    args = ap.parse_args(argv)
    pionniers, config = pionniers_graine1()
    lisible = Horloge(T_SIM).lisible()
    if args.essai:
        from ephemere.llm import ClientLLM  # noqa: F401  (import seulement)
        with open(os.path.join(ICI, "prompts_exemples.txt"), "x", encoding="utf-8") as f:
            f.write("=== SYSTEME ===\n" + SYSTEME + "\n")
            for n in CONDITIONS:
                monde, agent = monde_pour(pionniers[0], n, config)
                verifier_monde(monde, agent, n)
                d = DecideurLLM(client=None, taille="llm_grand")
                d.simultane = True
                consigne, _ = d._consigne(agent, monde, T_SIM, lisible)
                f.write(f"\n=== CONSIGNE, {pionniers[0]['nom']}, campus {n}/20 ===\n{consigne}\n")
        print("ecrit : prompts_exemples.txt")
        return 0

    from ephemere.llm import ClientLLM
    if os.path.exists(SORTIE):
        raise SystemExit(f"{SORTIE} existe deja : pas d'ecrasement")
    with open(SORTIE, "x", encoding="utf-8") as out:
        for k in range(TIRAGES):
            pionnier = pionniers[k % 3]
            for taille in ("llm_grand", "llm_petit"):
                client = ClientLLM("ollama", config["modeles"]["ollama"], pause=0, graine=5000 + k)
                decideur = DecideurLLM(client, taille)
                decideur.simultane = True
                for n in CONDITIONS:
                    monde, agent = monde_pour(pionnier, n, config)
                    verifier_monde(monde, agent, n)
                    d = decideur.decider(agent, monde, T_SIM, lisible)
                    consigne, _ = decideur._consigne(agent, monde, T_SIM, lisible)
                    ligne = {"tirage": k, "graine_client": 5000 + k,
                             "graine_appel": client.graine_appel(f"decision:{agent['id']}:{T_SIM}"),
                             "modele": taille, "modele_nom": config["modeles"]["ollama"][taille],
                             "campus": n, "pionnier": pionnier["nom"],
                             "sha_consigne": hashlib.sha256(consigne.encode()).hexdigest()[:12],
                             "valide": d["valide"], "porte": d["porte"] if d["valide"] else None,
                             "categorie": d["categorie"] if d["valide"] else None,
                             "raison": d["raison"], "incident": d.get("incident"),
                             "reponse_brute": d["perception"].get("reponse_brute"),
                             "mesure": d.get("mesure")}
                    out.write(json.dumps(ligne, ensure_ascii=False) + "\n")
                    out.flush()
                    print(k, taille, n, "valide" if d["valide"] else "INVALIDE",
                          d["porte"] if d["valide"] else "-", "|", d["raison"][:70], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
