"""Phase 5 : plancher des indicateurs sur les 60 journaux A/A (lecture seule).

    python3 tests/plancher_aa_p5.py                      # affiche le resume
    python3 tests/plancher_aa_p5.py --sortie FICHIER     # cree le JSON (jamais ecrase)

Les runs A/A (runs/p4_aa/, 60 graines, une seule condition) n'ont aucune
manipulation : un signal qui s'y declenche est soit un faux positif des
conventions de lecture, soit un effet du moteur lui-meme (dynamique commune a
tous les runs). Ce plancher dit comment lire les signaux sur un run v2 ; il
ne valide rien. Les journaux sont seulement lus (empreintes verifiees).
"""
import argparse
import glob
import hashlib
import json
import os
import statistics
import sys
from collections import Counter

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import transformation as T  # noqa: E402

DOSSIER = os.path.join(RACINE, "runs", "p4_aa")


def _sha(chemin):
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


def _distribution(x):
    x = [v for v in x if v is not None]
    if not x:
        return {"n": 0}
    return {"n": len(x), "moyenne": statistics.fmean(x),
            "ecart_type": statistics.stdev(x) if len(x) > 1 else None,
            "min": min(x), "max": max(x)}


def plancher(journaux, tirages=199):
    avant = {j: _sha(j) for j in journaux}
    signaux, valeurs, evts = Counter(), {}, Counter()
    definis = Counter()
    jours_rupture = Counter()
    for j in journaux:
        r = T.analyser_journal(j, tirages=tirages)
        for k, v in r["signaux"].items():
            if k == "jours_rupture":
                jours_rupture.update(v)
                continue
            if v is not None:
                definis[k] += 1
                signaux[k] += bool(v)
        st, ss = r["stabilite"]["structure"], r["stabilite"]["sens"]
        fen = r["structure"]["fenetres"]
        it = r["information"]
        ligne = {
            "activite_difference_relative": (st["activite"]["difference"] / st["activite"]["debut"]
                                             if st["activite"]["debut"] else None),
            "part_geante_difference": st["part_geante"]["difference"],
            "cohesion_interne_difference": st["cohesion_interne"]["difference"],
            "communautes_moyenne": T._moyenne([l["communautes"] for l in fen]),
            "instabilite_ari_moyenne": T._moyenne([l["instabilite_ari"] for l in fen]),
            "mobilite_moyenne": T._moyenne([l["mobilite"] for l in fen]),
            "persistance_relations_moyenne": T._moyenne([l["persistance_relations"] for l in fen]),
            "entropie_debut": ss["entropie"]["debut"], "entropie_fin": ss["entropie"]["fin"],
            "js_veille_max": max((l["js_veille"] for l in r["sens"]["serie"]
                                  if l["js_veille"] is not None), default=None),
            "fidelite": it["transmissions"]["fidelite"],
            "part_appui_sens_percu": (it["transmissions"]["natures"].get("appui_sens_percu", 0)
                                      / it["transmissions"]["transmissions"]
                                      if it["transmissions"]["transmissions"] else None),
            "part_changements": it["transmissions"]["part_changements"],
            "part_changees_hors_sens_percu": it["trajectoires"].get("part_changees_hors_sens_percu"),
            "part_intergroupe": it["transmissions"]["part_intergroupe"],
            "part_intercommunautes": it["transmissions"]["part_intercommunautes"],
            "profondeur_max_information": it["trajectoires"].get("profondeur_max"),
            "part_transformees": it["trajectoires"].get("part_transformees"),
            "part_interrompues": it["trajectoires"].get("part_interrompues"),
            "part_jamais_repris": it["trajectoires"].get("part_jamais_repris"),
            "abandons": r["sens"]["episodes"]["abandons"],
        }
        for k, v in ligne.items():
            valeurs.setdefault(k, []).append(v)
        for e in r["structure"]["suivi"]:
            evts.update(e["evenements"])
    apres = {j: _sha(j) for j in journaux}
    return {"runs": len(journaux), "journaux_intacts": avant == apres,
            "parametres": {"tirages_nul": tirages, "seuils": T.SEUILS, "largeur_jours": 1,
                           "types": list(T.TYPES)},
            "signaux": {k: {"definis": definis[k], "vrais": signaux[k],
                            "part": signaux[k] / definis[k] if definis[k] else None}
                        for k in sorted(definis)},
            "jours_rupture": dict(sorted(jours_rupture.items())),
            "evenements_communautes_total": dict(sorted(evts.items())),
            "indicateurs": {k: _distribution(v) for k, v in sorted(valeurs.items())}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie")
    ap.add_argument("--tirages", type=int, default=199)
    a = ap.parse_args(argv)
    journaux = sorted(glob.glob(os.path.join(DOSSIER, "p4_aa_n50_g*.jsonl")))
    if not journaux:
        print("journaux A/A absents : rien a mesurer")
        return 0
    r = plancher(journaux, a.tirages)
    if a.sortie:
        with open(a.sortie, "x", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
    print(json.dumps({"runs": r["runs"], "journaux_intacts": r["journaux_intacts"],
                      "signaux": r["signaux"], "evenements": r["evenements_communautes_total"]},
                     ensure_ascii=False, indent=1))
    return 0 if r["journaux_intacts"] else 1


if __name__ == "__main__":
    sys.exit(main())
