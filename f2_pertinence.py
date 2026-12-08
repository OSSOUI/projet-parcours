"""F2 : qualite de la recuperation, jugee a la main sur un echantillon.

Aucun appel au modele. Deux temps :

    python3 f2_pertinence.py --tirer      # ecrit resultats/f2/f2_a_annoter.csv
    (annotation a la main de la colonne "pertinent", voir resultats/F2_PROTOCOLE.md)
    python3 f2_pertinence.py              # lit le fichier annote, ecrit resultats/f2/f2_bilan.json

L'echantillon : 6 decisions LLM par run de reference (graines 100 a 104), soit
30, tirees avec la graine i pour le i-eme run (0 a 4) par l'outil existant (mesures_llm.echantillon_f2).
Le tirage ne regarde pas le contenu : il est fait avant toute lecture.

Le bilan ne fabrique aucun jugement : une ligne non annotee reste non annotee.
"""
import collections
import csv
import json
import os
import sys

from ephemere import mesures_llm as M
from ephemere.journal import lire

RUNS = [f"runs/exp_reference_llm_reference_{i:02d}.jsonl" for i in range(1, 6)]
PAR_RUN = 6
DOSSIER = "resultats/f2"
A_ANNOTER = os.path.join(DOSSIER, "f2_a_annoter.csv")
COLONNE = "pertinent (oui / en partie / non)"
VALEURS = ("oui", "en partie", "non")


def tirer():
    if os.path.exists(A_ANNOTER):
        sys.exit(f"{A_ANNOTER} existe deja : on ne retire pas un echantillon (il peut etre annote).")
    lignes = []
    for i, chemin in enumerate(RUNS):
        run = os.path.basename(chemin)[:-6]
        # Une graine par run : avec la meme graine, les runs de meme longueur
        # donnaient les memes positions, et 29 decisions sur 30 du petit modele.
        for l in M.echantillon_f2(list(lire(chemin)), "corpus", n=PAR_RUN, graine=i):
            lignes.append({"run": run, **l})
    os.makedirs(DOSSIER, exist_ok=True)
    M.ecrire_csv(lignes, A_ANNOTER)
    vides = sum(1 for l in lignes if not l["documents"])
    print(f"{len(lignes)} decisions ecrites dans {A_ANNOTER} ({vides} recherche(s) sans resultat)")


def bilan():
    lignes = list(csv.DictReader(open(A_ANNOTER, encoding="utf-8")))
    jugees = [l for l in lignes if l[COLONNE].strip().lower() in VALEURS]
    sortie = {"lignes": len(lignes), "jugees": len(jugees),
              "sans_resultat": sum(1 for l in lignes if not l["documents"])}
    if not jugees:
        print(f"Aucune ligne annotee sur {len(lignes)} : rien a calculer.")
    else:
        def compte(sous):
            c = collections.Counter(l[COLONNE].strip().lower() for l in sous)
            n = sum(c.values())
            return {**{v: c[v] for v in VALEURS}, "n": n,
                    "pertinent_au_moins_en_partie": round((c["oui"] + c["en partie"]) / n, 3)}
        sortie["global"] = compte(jugees)
        for cle in ("moteur", "profil", "run"):
            groupes = collections.defaultdict(list)
            for l in jugees:
                groupes[l[cle]].append(l)
            sortie[f"par_{cle}"] = {k: compte(v) for k, v in sorted(groupes.items())}
        print(json.dumps(sortie, ensure_ascii=False, indent=1))
    with open(os.path.join(DOSSIER, "f2_bilan.json"), "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    tirer() if "--tirer" in sys.argv else bilan()
