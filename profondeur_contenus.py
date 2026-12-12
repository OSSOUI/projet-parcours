"""Additif A1 au gel Q1/Q2 : profondeur des cascades par TRANSMISSION DE CONTENUS.

Mesure SECONDAIRE, non confirmatoire, declaree avant tout run de Q2
(resultats/phase4/GEL_Q1_Q2_ADDITIF_A1.md). Elle ne remplace jamais la primaire
gelee `ringard_profondeur_attribuee`.

  primaire (gelee)    propagation au sens large : les parents d'une adoption
                      sont les emetteurs de toutes les sources soutenantes,
                      OBSERVATIONS COMPRISES (phenomenes._soutient) ;
  secondaire (A1)     transmission de contenus : les parents sont les seuls
                      emetteurs de MESSAGES et de PUBLICATIONS dont la categorie
                      est la valeur. Une observation (voir quelqu'un porter le
                      ruban) ne transmet aucun sens : elle n'ouvre pas de lien.

Tout le reste est IDENTIQUE a la primaire, par reutilisation du code gele sans
le modifier : memes adoptions (phenomenes.adoptions : decisions valides, la
premiere decision d'un agent n'est jamais une adoption), meme regle de
profondeur (phenomenes._profondeurs : 1 + la profondeur de la derniere adoption
anterieure du parent, 0 s'il n'en a pas), meme projection (graphe_social).

    python3 profondeur_contenus.py runs/<run>.jsonl ...      # la mesure par run
    python3 profondeur_contenus.py --aa --sortie resultats/phase4/additif_a1_aa.json
    python3 profondeur_contenus.py --question Q2             # APRES les runs de Q2 seulement

Lecture seule : les journaux ne sont jamais modifies ; --sortie refuse d'ecraser.
"""
import argparse
import json
import math
import os
import random
import sys
from collections import defaultdict

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import graphe_social as GS  # noqa: E402
import phenomenes as P  # noqa: E402
import statistiques as S  # noqa: E402

VALEUR = "ringard"
GENRES_CONTENUS = ("message", "publication")
NOM = "ringard_profondeur_contenus"


def profondeur_contenus(proj, valeur=VALEUR, fenetre_jours=P.FENETRE_JOURS):
    """Profondeur maximale de la cascade de `valeur` en ne suivant que les contenus.

    Rend aussi la primaire recalculee sur les memes adoptions (controle : la
    secondaire ne peut pas la depasser) et la part des adoptions attribuees
    dont les seules sources soutenantes sont des observations.
    """
    lignes = P.adoptions(proj, valeur, fenetre_jours)
    sources = defaultdict(list)
    for a in proj.aretes.values():
        if a["type"] == "SOURCE_DECLAREE":
            sources[a["seq"]].append(a)
    obs_seules = 0
    for l in lignes:
        soutiens = [s for s in sources.get(l["seq"], []) if P._soutient(s, valeur)]
        contenus = [s for s in soutiens if s["attributs"].get("genre") in GENRES_CONTENUS]
        l["parents_contenus"] = sorted({s["de"] for s in contenus})
        obs_seules += bool(soutiens) and not contenus
    P._profondeurs(lignes, "parents_declares", "profondeur_attribuee")
    P._profondeurs(lignes, "parents_contenus", "profondeur_contenus")
    attribuees = sum(l["attribuee"] for l in lignes)
    return {
        "valeur": valeur, "adoptions": len(lignes), "adoptions_attribuees": attribuees,
        "profondeur_contenus": max((l["profondeur_contenus"] for l in lignes), default=0),
        "profondeur_attribuee": max((l["profondeur_attribuee"] for l in lignes), default=0),
        "adoptions_attribuees_observations_seules": obs_seules,
        "part_observations_seules": obs_seules / attribuees if attribuees else None,
        "adoptions_avec_parent_contenu": sum(bool(l["parents_contenus"]) for l in lignes),
    }


def mesure_run(chemin):
    proj = GS.projeter_journal(chemin)
    r = profondeur_contenus(proj)
    r["run"] = proj.run
    r["sha256"] = S_sha(chemin)
    return r


def S_sha(chemin):
    import hashlib
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


def calibrer_aa(sortie_aa=os.path.join(RACINE, "resultats", "phase4", "calibrage_aa_final.json"),
                partages=200, permutations=200, graine=0):
    """La secondaire sur les 60 journaux A/A existants (aucun run cree).

    Meme procedure que calibrage_aa.py, pour cette seule mesure : A/A pairs
    contre impairs (1 000 permutations), 200 partages au hasard (memes
    partages : random.Random(graine)), taux de faux positifs, effet minimal
    detectable indicatif (mesure secondaire : alpha 0,05 sans correction).
    """
    aa = json.load(open(sortie_aa, encoding="utf-8"))
    runs = []
    for r in aa["runs"]:
        ch = os.path.join(RACINE, r["fichier"])
        m = mesure_run(ch)
        if m["sha256"] != r["sha256"]:
            raise ValueError(f"{ch} : le journal differe de celui du calibrage A/A")
        runs.append({"graine": r["graine"], "fichier": r["fichier"], "sha256": m["sha256"],
                     "secondaire": m["profondeur_contenus"],
                     "primaire_recalculee": m["profondeur_attribuee"],
                     "primaire_enregistree": r["mesures"]["ringard_profondeur_attribuee"],
                     "adoptions": m["adoptions"],
                     "part_observations_seules": m["part_observations_seules"]})
    v = [r["secondaire"] for r in runs]
    pairs = [r["secondaire"] for r in runs if r["graine"] % 2 == 0]
    impairs = [r["secondaire"] for r in runs if r["graine"] % 2 == 1]
    t = S.permutation_independante(pairs, impairs, permutations=1000, graine=graine)
    rng = random.Random(graine)
    fp, gs = 0, []
    for s in range(partages):
        idx = list(range(len(runs)))
        rng.shuffle(idx)
        h = len(idx) // 2
        a = [v[i] for i in idx[:h]]
        b = [v[i] for i in idx[h:]]
        fp += S.permutation_independante(a, b, permutations=permutations, graine=graine + 1 + s)["p"] <= 0.05
        g = S.hedges_g(a, b)
        if g is not None:
            gs.append(abs(g))
    moy = sum(v) / len(v)
    et = math.sqrt(sum((x - moy) ** 2 for x in v) / (len(v) - 1))
    z = 1.959964 + 0.841621
    gs.sort()
    controles = {
        "primaire_recalculee_egale_enregistree": sum(r["primaire_recalculee"] == r["primaire_enregistree"]
                                                     for r in runs),
        "secondaire_inferieure_ou_egale_primaire": sum(r["secondaire"] <= r["primaire_recalculee"]
                                                       for r in runs),
        "secondaire_differente_de_primaire": sum(r["secondaire"] != r["primaire_recalculee"]
                                                 for r in runs),
        "runs": len(runs)}
    parts = [r["part_observations_seules"] for r in runs if r["part_observations_seules"] is not None]
    return {
        "mesure": NOM, "statut": "secondaire, non confirmatoire (additif A1)",
        "condition": aa["condition"], "parametres": {"partages": partages,
                                                     "permutations_par_partage": permutations,
                                                     "graine": graine},
        "distribution": {"runs_definis": len(v), "moyenne": moy, "ecart_type": et,
                         "min": min(v), "max": max(v)},
        "primaire_meme_runs": {"moyenne": sum(r["primaire_recalculee"] for r in runs) / len(runs)},
        "part_observations_seules": {"moyenne": sum(parts) / len(parts), "runs": len(parts),
                                     "min": min(parts), "max": max(parts)},
        "aa_pairs_contre_impairs": {"p": t["p"], "hedges_g": S.hedges_g(pairs, impairs),
                                    "cliff_delta": S.cliff_delta(pairs, impairs)},
        "partages": {"taux_faux_positifs": fp / partages,
                     "g_absolu_q95": gs[min(len(gs) - 1, int(0.95 * len(gs)))] if gs else None},
        "effet_minimal_detectable_indicatif": {
            "alpha": 0.05, "puissance": 0.8, "g": z * math.sqrt(2 / (len(v) // 2)),
            "unites": z * math.sqrt(2 / (len(v) // 2)) * et},
        "controles": controles,
        "runs": runs}


def comparer_question(question="Q2", permutations=9999, graine=0):
    """Mesure secondaire sur les runs de la question, APRES les controles de
    manipulation du plan gele. p brute seulement : jamais de Holm, jamais de
    conclusion confirmatoire."""
    import glob
    import experiences_phase4 as X
    q = X.QUESTIONS[question]
    ecarts, _ = X.verifier(conditions=q["conditions"])
    if ecarts:
        raise SystemExit(f"controles de manipulation en echec : {ecarts}")
    valeurs = {}
    for c in q["conditions"]:
        chemins = sorted(glob.glob(os.path.join(X.DOSSIER, f"p4_exp_{c}_n{X.AGENTS}_g*.jsonl")))
        valeurs[c] = [mesure_run(ch) for ch in chemins]
    a, b = q["conditions"]
    va = [r["profondeur_contenus"] for r in valeurs[a]]
    vb = [r["profondeur_contenus"] for r in valeurs[b]]
    t = S.permutation_independante(va, vb, permutations=permutations, graine=graine)
    return {"mesure": NOM, "statut": "secondaire, non confirmatoire (additif A1)",
            "question": question, "conditions": [a, b], "n": [len(va), len(vb)],
            "moyenne_a": sum(va) / len(va), "moyenne_b": sum(vb) / len(vb),
            "difference": t["observe"], "p_brute": t["p"], "methode": t["methode"],
            "hedges_g": S.hedges_g(va, vb), "cliff_delta": S.cliff_delta(va, vb),
            "p_holm": None, "runs": valeurs}


def ecrire(objet, chemin):
    os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
    with open(chemin, "x", encoding="utf-8") as f:
        json.dump(objet, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"ecrit : {chemin}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("journaux", nargs="*")
    ap.add_argument("--aa", action="store_true", help="les 60 journaux A/A existants")
    ap.add_argument("--question", choices=("Q2",), help="apres les runs de Q2 seulement")
    ap.add_argument("--sortie", help="fichier JSON (jamais d'ecrasement)")
    args = ap.parse_args(argv)
    if args.journaux:
        for ch in args.journaux:
            r = mesure_run(ch)
            print(f"{r['run']:32} contenus={r['profondeur_contenus']} "
                  f"attribuee={r['profondeur_attribuee']} adoptions={r['adoptions']}")
    if args.aa:
        r = calibrer_aa()
        print(json.dumps({k: r[k] for k in ("distribution", "primaire_meme_runs",
                                            "aa_pairs_contre_impairs", "partages", "controles")},
                         ensure_ascii=False))
        if args.sortie:
            ecrire(r, args.sortie)
    if args.question:
        r = comparer_question(args.question)
        sortie = args.sortie or os.path.join(RACINE, "resultats", "phase4",
                                             f"{args.question.lower()}_additif_a1.json")
        ecrire(r, sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
