"""Phase 4.6 : experiences Q1 et Q2, plan GELE (voir resultats/phase4/GEL_Q1_Q2.md).

Ce script n'est que le plan rendu executable : conditions, graines, noms de
runs, mesures primaires et parametres d'analyse sont des constantes, fixees
avant le premier run. Les changer apres coup, c'est sortir du protocole gele :
il faut un additif date au GEL, pas une modification silencieuse.

    python3 experiences_phase4.py --plan                 # affiche le plan (JSON)
    python3 experiences_phase4.py --simuler              # runs/p4_exp/ (jamais d'ecrasement)
    python3 experiences_phase4.py --verifier             # controles de manipulation
    python3 experiences_phase4.py --analyser Q1          # resultats/phase4/q1.json
    python3 experiences_phase4.py --analyser Q2          # resultats/phase4/q2.json

Q1 : les ponts entre groupes reduisent-ils la separation des sens ?
     temoin contre --cloisonne.
Q2 : le canal public porte-t-il la diffusion du sens « ringard » ?
     temoin contre --canal-public-coupe.
Le temoin est COMMUN aux deux questions (memes 30 runs) : les deux questions
ne sont donc pas independantes ; Holm s'applique a l'interieur de chacune.

Les controles de manipulation doivent passer AVANT toute analyse : un run ou la
manipulation n'a pas eu lieu n'appartient pas a sa condition. --analyser refuse
de tourner si --verifier echoue.
"""
import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

DOSSIER = os.path.join(RACINE, "runs", "p4_exp")
GRAINES = list(range(300, 330))
AGENTS, JOURS = 50, 25
BASE = ["--modele-social", "v2", "--tout-regles", "--agents", str(AGENTS),
        "--jours", str(JOURS), "--energie", "non"]
CONDITIONS = {
    "temoin": [],
    "cloisonne": ["--cloisonne"],
    "public_coupe": ["--canal-public-coupe"],
}
QUESTIONS = {
    "Q1": {"conditions": ("temoin", "cloisonne"),
           "primaires": ["divergence_js_exces_finale", "assortativite_sens_finale"],
           "sortie": os.path.join("resultats", "phase4", "q1.json")},
    "Q2": {"conditions": ("temoin", "public_coupe"),
           "primaires": ["ringard_profondeur_attribuee", "ringard_jour_mi_diffusion",
                         "ringard_adoptions"],
           "sortie": os.path.join("resultats", "phase4", "q2.json")},
}
ANALYSE = {"tirages_nul": 99, "permutations": 9999, "graine": 0, "alpha": 0.05,
           "bilateral": True, "correction": "Holm, mesures primaires de la question"}


def nom(condition, graine):
    return f"p4_exp_{condition}_n{AGENTS}_g{graine}"


def commande(condition, graine):
    return BASE + ["--graine", str(graine), "--nom", nom(condition, graine)] + CONDITIONS[condition]


def plan():
    return {"dossier": os.path.relpath(DOSSIER, RACINE), "graines": [GRAINES[0], GRAINES[-1]],
            "agents": AGENTS, "jours": JOURS, "config": "tessaline_v2.json (defaut de simuler.py)",
            "conditions": {c: commande(c, "<graine>") for c in CONDITIONS},
            "questions": {q: {**v, "conditions": list(v["conditions"])} for q, v in QUESTIONS.items()},
            "analyse": ANALYSE}


def simuler(dossier=DOSSIER, graines=GRAINES, conditions=CONDITIONS):
    import simuler as sim
    os.makedirs(dossier, exist_ok=True)
    faits = 0
    for c in conditions:
        for g in graines:
            if os.path.exists(os.path.join(dossier, nom(c, g) + ".jsonl")):
                continue
            sim.executer_v2(sim.analyser(commande(c, g)), dossier=dossier)
            faits += 1
    return faits


def controle_manipulation(chemin, condition):
    """Ce que la condition impose, lu dans le journal lui-meme. Rend la liste des ecarts."""
    run, groupe, liens, publications_percues = None, {}, [], 0
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            e = json.loads(ligne)
            s = e.get("schema")
            if s == "run.v2":
                run = e
            elif s == "population.v2":
                groupe = {a["id"]: a.get("groupe") for a in e.get("agents") or []}
            elif s == "reseau.v1":
                liens = e.get("liens") or []
            elif s == "perception.v2":
                publications_percues += len(e.get("publications") or [])
    if run is None:
        return ["pas d'evenement run.v2"]
    ponts = sum(groupe.get(l["a"]) != groupe.get(l["b"]) for l in liens)
    attendu_cloisonne = condition == "cloisonne"
    attendu_public = condition != "public_coupe"
    ecarts = []
    if run.get("cloisonne") is not attendu_cloisonne:
        ecarts.append(f"run.v2 cloisonne = {run.get('cloisonne')}")
    if run.get("canal_public") is not attendu_public:
        ecarts.append(f"run.v2 canal_public = {run.get('canal_public')}")
    if (run.get("nb_agents"), run.get("jours"), run.get("modele_social")) != (AGENTS, JOURS, "v2"):
        ecarts.append("taille, duree ou modele social differents du plan")
    if attendu_cloisonne and ponts:
        ecarts.append(f"{ponts} lien(s) entre groupes malgre le cloisonnement")
    if not attendu_cloisonne and not ponts:
        ecarts.append("aucun lien entre groupes dans un reseau non cloisonne")
    if not attendu_public and publications_percues:
        ecarts.append(f"{publications_percues} publication(s) percue(s) canal coupe")
    if attendu_public and not publications_percues:
        ecarts.append("aucune publication percue avec le canal ouvert")
    return ecarts


def verifier(dossier=DOSSIER, graines=GRAINES, conditions=CONDITIONS):
    bilan = {}
    for c in conditions:
        for g in graines:
            ch = os.path.join(dossier, nom(c, g) + ".jsonl")
            bilan[nom(c, g)] = (controle_manipulation(ch, c) if os.path.exists(ch)
                                else ["journal absent"])
    return {k: v for k, v in bilan.items() if v}, len(bilan)


def analyser(question, dossier=DOSSIER):
    import analyse_phase4 as A
    q = QUESTIONS[question]
    ecarts, _ = verifier(dossier, conditions=q["conditions"])
    if ecarts:
        raise SystemExit(f"controles de manipulation en echec : {ecarts}")
    argv = []
    for c in q["conditions"]:
        argv += ["--condition", f"{c}={os.path.join(dossier, f'p4_exp_{c}_n{AGENTS}_g*.jsonl')}"]
    argv += ["--tirages-nul", str(ANALYSE["tirages_nul"]), "--permutations",
             str(ANALYSE["permutations"]), "--graine", str(ANALYSE["graine"]),
             "--primaires", ",".join(q["primaires"]), "--sortie", os.path.join(RACINE, q["sortie"])]
    return A.main(argv)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--simuler", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--analyser", choices=sorted(QUESTIONS))
    args = ap.parse_args(argv)
    if args.plan:
        print(json.dumps(plan(), ensure_ascii=False, indent=1))
    if args.simuler:
        print(f"{simuler()} run(s) simule(s) dans {DOSSIER}")
    if args.verifier:
        ecarts, n = verifier()
        print(f"{n - len(ecarts)} run(s) conformes sur {n}")
        for k, v in sorted(ecarts.items()):
            print(f"  {k} : {'; '.join(v)}")
        if ecarts:
            return 1
    if args.analyser:
        return analyser(args.analyser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
