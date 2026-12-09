"""Phase 4.6 : calibrage A/A de la chaine d'analyse (avant toute experience).

Des runs d'une MEME condition, separes en deux groupes, ne doivent pas differer :
la chaine (simulation, projection, mesures, permutation, Holm) doit declarer une
difference dans environ 5 % des comparaisons au seuil 0,05, et la correction de
Holm doit garder sous 5 % la part des comparaisons ou au moins une mesure sort.
Le calibrage donne aussi le plancher de bruit : l'effet minimal detectable avec
le plan prevu (30 runs contre 30).

Condition : le temoin des questions Q1 et Q2 du protocole (v2, agents a regles,
50 agents, 25 jours, tessaline_v2, canal public, non cloisonne). Graines 900 a
959 : distinctes de celles reservees aux experiences (300 et suivantes).

    python3 calibrage_aa.py --simuler     # ecrit runs/p4_aa/p4_aa_n50_g9xx.jsonl (jamais d'ecrasement)
    python3 calibrage_aa.py --analyser --sortie resultats/phase4/calibrage_aa.json

Les journaux sont dans runs/p4_aa/ (ignore par git, comme tous les runs) : ils se
regenerent a l'identique depuis leur graine (verifie), et leur SHA-256 est
garde dans la sortie. Rien d'existant dans runs/ n'est lu ni modifie.
"""
import argparse
import hashlib
import json
import math
import os
import random
import sys
import time

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import analyse_phase4 as A  # noqa: E402
import statistiques as S  # noqa: E402

DOSSIER = os.path.join(RACINE, "runs", "p4_aa")
GRAINES = list(range(900, 960))
AGENTS, JOURS = 50, 25
PARTAGES = 200
PERMUTATIONS_PARTAGE = 200
TIRAGES_NUL = 99


def nom(graine):
    return f"p4_aa_n{AGENTS}_g{graine}"


def commande(graine):
    return ["--modele-social", "v2", "--tout-regles", "--agents", str(AGENTS), "--jours",
            str(JOURS), "--graine", str(graine), "--nom", nom(graine), "--energie", "non"]


def simuler(graines=GRAINES, dossier=DOSSIER):
    import simuler as sim
    os.makedirs(dossier, exist_ok=True)
    faits = 0
    for g in graines:
        if os.path.exists(os.path.join(dossier, nom(g) + ".jsonl")):
            continue
        sim.executer_v2(sim.analyser(commande(g)), dossier=dossier)
        faits += 1
    return faits


def _sha(chemin):
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


def _quantile(x, q):
    x = sorted(x)
    if not x:
        return None
    return x[min(len(x) - 1, int(q * len(x)))]


def analyser(graines=GRAINES, dossier=DOSSIER, partages=PARTAGES,
             permutations=PERMUTATIONS_PARTAGE, tirages_nul=TIRAGES_NUL, graine=0):
    runs = []
    for g in graines:
        c = os.path.join(dossier, nom(g) + ".jsonl")
        m, _ = A.mesures_run(c, tirages_nul, graine)
        runs.append({"graine": g, "fichier": os.path.relpath(c, RACINE), "sha256": _sha(c),
                     "commande": commande(g), "mesures": m})
    mesures = sorted(runs[0]["mesures"])

    def comparer(ia, ib, perms, g):
        lignes = []
        for k in mesures:
            a = [runs[i]["mesures"][k] for i in ia if runs[i]["mesures"][k] is not None]
            b = [runs[i]["mesures"][k] for i in ib if runs[i]["mesures"][k] is not None]
            t = S.permutation_independante(a, b, permutations=perms, graine=g)
            lignes.append({"mesure": k, "n": [len(a), len(b)], "p": t["p"],
                           "methode": t["methode"], "hedges_g": S.hedges_g(a, b),
                           "cliff_delta": S.cliff_delta(a, b)})
        for l, ph in zip(lignes, A.holm([l["p"] for l in lignes])):
            l["p_holm"] = ph
        return lignes

    # 1. Le A/A principal, fixe d'avance : graines paires contre impaires.
    pairs = [i for i, r in enumerate(runs) if r["graine"] % 2 == 0]
    impairs = [i for i, r in enumerate(runs) if r["graine"] % 2 == 1]
    principal = comparer(pairs, impairs, 1000, graine)

    # 2. Partages au hasard en deux moities : taux de faux positifs par mesure
    #    et taux de partages ou Holm laisse passer au moins une mesure.
    rng = random.Random(graine)
    fp = {k: 0 for k in mesures}
    definis = {k: 0 for k in mesures}
    holm_au_moins_un, brut_au_moins_un = 0, 0
    g_partages = {k: [] for k in mesures}
    for s in range(partages):
        idx = list(range(len(runs)))
        rng.shuffle(idx)
        h = len(idx) // 2
        lignes = comparer(idx[:h], idx[h:], permutations, graine + 1 + s)
        holm_au_moins_un += any(l["p_holm"] is not None and l["p_holm"] <= 0.05 for l in lignes)
        brut_au_moins_un += any(l["p"] is not None and l["p"] <= 0.05 for l in lignes)
        for l in lignes:
            if l["p"] is not None:
                definis[l["mesure"]] += 1
                fp[l["mesure"]] += l["p"] <= 0.05
            if l["hedges_g"] is not None:
                g_partages[l["mesure"]].append(abs(l["hedges_g"]))

    # 3. Plancher de bruit et effet minimal detectable (30 contre 30, 3 mesures
    #    primaires sous Holm : alpha = 0,05 / 3 bilateral, puissance 0,8).
    z = 2.394 + 0.8416
    par_mesure = {}
    for k in mesures:
        v = [r["mesures"][k] for r in runs if r["mesures"][k] is not None]
        et = None
        if len(v) > 1:
            moy = sum(v) / len(v)
            et = math.sqrt(sum((x - moy) ** 2 for x in v) / (len(v) - 1))
        n1 = len(v) // 2
        par_mesure[k] = {
            "runs_definis": len(v), "moyenne": sum(v) / len(v) if v else None, "ecart_type": et,
            "taux_faux_positifs": fp[k] / definis[k] if definis[k] else None,
            "partages_definis": definis[k],
            "g_absolu_q95_sous_A_A": _quantile(g_partages[k], 0.95),
            "effet_minimal_detectable_g": z * math.sqrt(2 / n1) if n1 > 1 else None,
            "effet_minimal_detectable_unites": (z * math.sqrt(2 / n1) * et
                                                if et is not None and n1 > 1 else None)}
    taux = [x["taux_faux_positifs"] for x in par_mesure.values()
            if x["taux_faux_positifs"] is not None]
    return {
        "condition": {"modele_social": "v2", "agents": AGENTS, "jours": JOURS,
                      "config": "tessaline_v2.json", "graines": [graines[0], graines[-1]]},
        "parametres": {"partages": partages, "permutations_par_partage": permutations,
                       "tirages_nul": tirages_nul, "graine": graine},
        "principal_pairs_contre_impairs": {
            "mesures": len(principal),
            "p_brute_le_005": sorted(l["mesure"] for l in principal
                                     if l["p"] is not None and l["p"] <= 0.05),
            "p_holm_le_005": sorted(l["mesure"] for l in principal
                                    if l["p_holm"] is not None and l["p_holm"] <= 0.05),
            "lignes": principal},
        "partages": {
            "taux_faux_positifs_moyen": sum(taux) / len(taux) if taux else None,
            "taux_faux_positifs_min_max": [min(taux), max(taux)] if taux else None,
            "part_partages_au_moins_une_p_brute": brut_au_moins_un / partages,
            "part_partages_au_moins_une_p_holm": holm_au_moins_un / partages},
        "par_mesure": par_mesure,
        "runs": runs}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--simuler", action="store_true")
    ap.add_argument("--analyser", action="store_true")
    ap.add_argument("--sortie", help="fichier JSON (jamais d'ecrasement)")
    ap.add_argument("--partages", type=int, default=PARTAGES)
    args = ap.parse_args(argv)
    if args.simuler:
        t = time.time()
        print(f"{simuler()} run(s) simule(s) en {time.time() - t:.0f} s dans {DOSSIER}")
    if args.analyser:
        t = time.time()
        r = analyser(partages=args.partages)
        r["duree_s"] = round(time.time() - t, 1)
        p = r["principal_pairs_contre_impairs"]
        print(f"A/A principal (pairs contre impairs, {p['mesures']} mesures) : "
              f"p <= 0,05 brute : {p['p_brute_le_005']} ; apres Holm : {p['p_holm_le_005']}")
        print(json.dumps(r["partages"], ensure_ascii=False))
        if args.sortie:
            with open(args.sortie, "x", encoding="utf-8") as f:
                json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)
            print(f"ecrit : {args.sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
