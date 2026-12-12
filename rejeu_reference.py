"""Liste de reference du rejeu des runs LLM (P0) : qui se rejoue a l'identique, et sinon pourquoi.

Chaque run LLM de runs/ (bilan.v1 avec au moins un appel) est rejoue sans aucun
appel au modele par rejeu_integration.py (monde, ombres, scene a chaque releve,
narrations). Trois categories :

  identique       tout est identique, seq compris
  non_rejouable   le journal ne permet pas de rejouer fidelement ; la cause est donnee
  herite          le run a ete produit par un code anterieur que le rejeu actuel ne
                  peut pas restaurer ; la preuve est donnee (HERITES), et le run doit
                  effectivement diverger pour etre classe ainsi
  diverge         divergence non expliquee : a examiner, jamais acceptee en l'etat

    python3 rejeu_reference.py                    # rejoue et ecrit resultats/rejeu/reference_p0.json
    python3 rejeu_reference.py --verifier         # rejoue et refuse toute regression
"""
import argparse
import glob
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import rejeu_integration as R  # noqa: E402
from ephemere import journal  # noqa: E402
from verifier_comparabilite import REFERENCE, source_reference  # noqa: E402

SORTIE = os.path.join(RACINE, "resultats", "rejeu", "reference_p0.json")

# Runs produits par un code que l'on ne peut plus restaurer, avec la preuve.
HERITES = {
    "essai": (
        "produit le 21/10 (contrat 1.1.0) avant le commit d6ea8ac (21/10 09:34 UTC), qui a "
        "remplace la requete documentaire 'ruban au poignet mode du campus ...' par la "
        "requete actuelle (agents_llm.requete_de). Le journal porte l'ancienne requete ; "
        "le code de l'epoque n'a pas d'outil de rejeu, et le rejeu actuel ne peut pas "
        "restaurer cette fonction sans changer le moteur."),
}


def runs_llm():
    """Journaux de run (en-tete run.*) dont le bilan compte au moins un appel au modele."""
    choisis = []
    for chemin in sorted(glob.glob(os.path.join(RACINE, "runs", "*.jsonl"))):
        if "." in os.path.basename(chemin)[:-len(".jsonl")]:
            continue   # fichiers derives : .direct, .narration, .traitement, .scene_temoin...
        try:
            evs = journal.lire(chemin)
        except (journal.JournalIllisible, ValueError, KeyError):
            continue
        if evs and evs[-1]["schema"] == "bilan.v1" and evs[-1].get("appels", 0) > 0:
            choisis.append(chemin)
    return choisis


def classer(chemin):
    nom = os.path.basename(chemin)[:-len(".jsonl")]
    evs = R.lire(chemin)
    r = {"monde": R.rejouer_monde(evs), "narrations": R.rejouer_narrations(chemin),
         "scene": R.rejouer_scene(evs)}
    m, s = r["monde"], r["scene"]
    ligne = {"run": nom, "evenements": len(evs)}
    if R.identique(r):
        ligne["statut"] = "identique"
    elif not m.get("rejoue"):
        ligne.update(statut="non_rejouable", cause=m["raison"])
    elif nom in HERITES:
        ligne.update(statut="herite", cause=HERITES[nom], premier_ecart=m.get("premier_ecart"))
    else:
        ligne.update(statut="diverge", premier_ecart=m.get("premier_ecart"),
                     scene=s.get("premier_releve_different"),
                     ombres_memes_cles=m.get("ombres_memes_cles_et_reel"),
                     narrations_ecarts=(r["narrations"].get("ecarts") or [])[:3])
    if m.get("rejoue"):
        ligne["parametres"] = {k: m.get(k) for k in ("pas_min", "releve_min", "jours",
                                                     "lassitude_suiveurs", "moteurs",
                                                     "injections_rejouees",
                                                     "injections_texte_du_code")}
    ligne["scene"] = {"releves_identiques": s["releves_identiques"],
                      "releves_compares": s["releves_compares"], "manquants": s["manquants"]}
    return ligne


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--verifier", action="store_true",
                   help="compare a la liste enregistree ; echec si un run identique ne l'est plus")
    p.add_argument("--processus", type=int, default=4)
    args = p.parse_args()
    chemins = runs_llm()
    with ProcessPoolExecutor(args.processus) as ex:
        lignes = list(ex.map(classer, chemins))
    commit = subprocess.run(["git", "-C", RACINE, "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    modifie = subprocess.run(["git", "-C", RACINE, "status", "--porcelain", "--", "*.py"],
                             capture_output=True, text=True).stdout.strip()
    bilan = {"reference_donnees": REFERENCE,
             "source_donnees": source_reference(),
             "commit_du_code": commit,
             # Le code qui a produit la liste : le commit, plus ces fichiers non commites.
             "fichiers_python_non_commites": [l.strip() for l in modifie.splitlines()], "runs": len(lignes),
             "par_statut": {s: sum(l["statut"] == s for l in lignes)
                            for s in ("identique", "non_rejouable", "herite", "diverge")},
             "lignes": lignes}
    for l in lignes:
        print(f"{l['statut']:14s} {l['run']:36s} {l.get('cause', '')[:90]}")
    print(json.dumps(bilan["par_statut"]))
    if args.verifier:
        with open(SORTIE, encoding="utf-8") as f:
            avant = {l["run"]: l["statut"] for l in json.load(f)["lignes"]}
        perdus = [l["run"] for l in lignes
                  if avant.get(l["run"]) == "identique" and l["statut"] != "identique"]
        # Runs de la liste absents du disque (clone neuf : journaux non versionnes).
        # Ils ne sont pas comptes comme regressions, mais jamais passes sous silence.
        presents = {l["run"] for l in lignes}
        absents = sorted(r for r in avant if r not in presents)
        print(f"donnees de reference : {source_reference()}")
        print(f"runs de la liste rejoues : {len(avant) - len(absents)} sur {len(avant)}"
              + (f" ; absents du disque, non verifies : {', '.join(absents)}" if absents else ""))
        print("regressions :", perdus or "aucune")
        return 1 if perdus else 0
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(bilan, f, ensure_ascii=False, indent=1)
    print(f"ecrit : {os.path.relpath(SORTIE, RACINE)}")
    return 0 if not bilan["par_statut"]["diverge"] else 1


if __name__ == "__main__":
    sys.exit(main())
