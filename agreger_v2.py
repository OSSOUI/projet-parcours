"""Agregation multi-graines des runs V2 (lot 5.2).

Lit les resumes (<run>.resume.json) et manifestes (<run>.manifeste.json) ecrits
a cote des journaux V2, groupe les runs par condition (options identiques hors
graine et nom, et meme empreinte de configuration), et donne pour chaque
condition moyenne, min et max du pic, du jour du pic, du jour du declin (avec
le nombre de runs sans declin) et du niveau final.

Comparaisons : les conditions qui ne different que par UNE option sont
appariees et leur ecart de moyennes est donne (ex. V2 complete contre V2 sans
lassitude : --lassitude-proba ; synchrone contre asynchrone : --mode).

Controle : deux runs d'une meme condition doivent avoir la meme empreinte de
configuration, de corpus et de prompts, et le meme commit ; un ecart est
signale, la condition est marquee "non comparable".

Usage :
  python agreger_v2.py runs/v2_*.jsonl [--sortie resultats/v2/agregat.json]
"""
import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
MESURES = ("pic", "jour_pic", "jour_declin", "niveau_final")
IDENTITE = ("config_sha256", "corpus_sha256", "prompts_sha256", "git_commit")


def charger(journaux):
    runs = []
    for j in journaux:
        base = j.rsplit(".jsonl", 1)[0]
        try:
            with open(base + ".resume.json", encoding="utf-8") as f:
                resume = json.load(f)
            with open(base + ".manifeste.json", encoding="utf-8") as f:
                manifeste = json.load(f)
        except FileNotFoundError as e:
            raise SystemExit(f"{j} : resume ou manifeste absent ({e.filename}). "
                             "Seuls les runs V2 en ont.")
        runs.append({"journal": j, "resume": resume, "manifeste": manifeste})
    return runs


def cle_condition(manifeste):
    """Options hors graine et nom, plus le NOM du fichier de config : deux fichiers
    differents ne se melangent pas ; un meme nom au contenu different est signale."""
    return json.dumps({**manifeste["condition"], "config": manifeste["config"]}, sort_keys=True)


def stats(valeurs):
    presentes = [v for v in valeurs if v is not None]
    if not presentes:
        return {"moyenne": None, "min": None, "max": None, "n": 0, "absents": len(valeurs)}
    return {"moyenne": round(sum(presentes) / len(presentes), 4), "min": min(presentes),
            "max": max(presentes), "n": len(presentes),
            "absents": len(valeurs) - len(presentes)}


def agreger(runs):
    conditions = {}
    for r in runs:
        conditions.setdefault(cle_condition(r["manifeste"]), []).append(r)
    sortie = []
    for cle, membres in sorted(conditions.items()):
        ecarts = {c: sorted({str(m["manifeste"].get(c)) for m in membres}) for c in IDENTITE}
        ecarts = {c: v for c, v in ecarts.items() if len(v) > 1}
        sortie.append({
            "condition": json.loads(cle),
            "runs": [m["resume"]["run"] for m in membres],
            "graines": [m["resume"]["graine"] for m in membres],
            "comparable": not ecarts, "ecarts_identite": ecarts,
            **{x: stats([m["resume"][x] for m in membres]) for x in MESURES},
        })
    return sortie


def comparer(conditions):
    """Paires de conditions qui ne different que par une option."""
    paires = []
    for i, a in enumerate(conditions):
        for b in conditions[i + 1:]:
            cles = set(a["condition"]) | set(b["condition"])
            diff = sorted(k for k in cles if a["condition"].get(k) != b["condition"].get(k))
            if len(diff) != 1:
                continue
            k = diff[0]
            paires.append({
                "option": k, "a": a["condition"].get(k), "b": b["condition"].get(k),
                "ecart_moyennes_b_moins_a": {
                    x: (None if a[x]["moyenne"] is None or b[x]["moyenne"] is None
                        else round(b[x]["moyenne"] - a[x]["moyenne"], 4)) for x in MESURES},
                "comparable": a["comparable"] and b["comparable"]})
    return paires


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("journaux", nargs="+")
    p.add_argument("--sortie", default=None)
    a = p.parse_args(argv)
    conds = agreger(charger(a.journaux))
    res = {"conditions": conds, "comparaisons": comparer(conds)}
    for c in conds:
        options = {k: v for k, v in c["condition"].items()
                   if k in ("mode", "lassitude_proba", "lassitude_suiveurs", "tout_regles",
                            "agents", "jours")}
        print(f"{options}  graines {c['graines']}"
              + ("" if c["comparable"] else f"  NON COMPARABLE {c['ecarts_identite']}"))
        for x in MESURES:
            s = c[x]
            print(f"   {x:13s} moy {s['moyenne']}  min {s['min']}  max {s['max']}"
                  + (f"  ({s['absents']} sans valeur)" if s["absents"] else ""))
    for pq in res["comparaisons"]:
        print(f"{pq['option']} : {pq['a']} -> {pq['b']}  {pq['ecart_moyennes_b_moins_a']}")
    if a.sortie:
        os.makedirs(os.path.dirname(os.path.abspath(a.sortie)), exist_ok=True)
        with open(a.sortie, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        print(f"Ecrit {a.sortie}")
    return res


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
