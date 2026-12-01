"""Analyse de sensibilite P3/P4 pour A/E (resultats/PROTOCOLE_B1.md, partie 10).

Lecture seule, aucun appel au modele. Ne modifie aucun fichier gele : ni
PROTOCOLE_MEMOIRE.md, ni memoire_gel.json, ni experience_memoire.py, ni le
critere principal. Complementaire et descriptive, ajoutee apres le gel du 4 novembre.

    python3 sensibilite_p3p4.py [--json resultats/sensibilite_p3p4.json]

Pour chaque graine 100 a 109 et chaque condition A et E (journal absent = "absent") :
  1. taux d'incidents : incident.v1 / decisions LLM ;
  2. part des prompts exposes et des paires exposees ;
  3. persistance du sens sur les paires non exposees, puis exposees ;
  4. sur les paires non exposees : graines ou E > A, ecart apparie moyen, IC 95 % de Student ;
  5. la meme chose sur toutes les paires (le resultat principal), pour comparaison.

Paire de persistance : deux decisions LLM valides consecutives d'un meme agent, les
invalidees etant sautees (audit_memoire.py). Paire exposee : perception.v1.souvenirs
de la seconde decision contient un souvenir genre "decision" dont le t_sim est celui
d'un incident.v1 du meme agent.
"""
import argparse, json, math, os, statistics

RACINE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(RACINE, "runs")
LLM = ("llm_petit", "llm_grand")
# Quantiles de Student a 97,5 % (bilateral 95 %), par degres de liberte.
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def chemin(graine, cond):
    if cond == "A":
        nom = (f"exp_reference_llm_reference_{graine - 99:02d}" if graine <= 104
               else f"exp_memoire_A_g{graine}")
    else:
        nom = f"exp_memoire_E_g{graine}"
    return os.path.join(RUNS, nom + ".jsonl")


def mesurer(p):
    ev = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    pop = next(e for e in ev if e["schema"] in ("population.v1", "population.v2"))
    moteur = {a["id"]: a["moteur"] for a in pop["agents"]}
    inc = {(e["agent"], e["t_sim"]) for e in ev if e["schema"] == "incident.v1"}
    per = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "perception.v1"}
    dec = [e for e in ev if e["schema"] == "decision.v1" and moteur.get(e["agent"]) in LLM]

    def expose(k):
        p_ = per.get(k)
        return bool(p_) and any(s.get("genre") == "decision" and (k[0], s.get("t_sim")) in inc
                                for s in p_.get("souvenirs", []))

    prompts_exposes = sum(expose(k) for k in per)
    prec = {}
    tout, nexp, exp_ = [0, 0], [0, 0], [0, 0]   # [paires, gardees]
    for d in dec:
        if not d["valide"]:
            continue
        a = d["agent"]
        if a in prec:
            garde = prec[a] == d["categorie"]
            cible = exp_ if expose((a, d["t_sim"])) else nexp
            for c in (tout, cible):
                c[0] += 1
                c[1] += garde
        prec[a] = d["categorie"]
    pers = lambda c: round(c[1] / c[0], 4) if c[0] else None
    return {"run": ev[0]["run"], "decisions_llm": len(dec), "incidents": len(inc),
            "taux_incidents": round(len(inc) / len(dec), 4) if dec else None,
            "prompts": len(per), "prompts_exposes": prompts_exposes,
            "part_prompts_exposes": round(prompts_exposes / len(per), 4) if per else None,
            "paires": tout[0], "paires_exposees": exp_[0],
            "part_paires_exposees": round(exp_[0] / tout[0], 4) if tout[0] else None,
            "persistance_toutes": pers(tout), "persistance_non_exposees": pers(nexp),
            "persistance_exposees": pers(exp_)}


def apparie(res, cle):
    ecarts = [(g, res[g]["E"][cle] - res[g]["A"][cle]) for g in sorted(res)
              if isinstance(res[g]["A"], dict) and isinstance(res[g]["E"], dict)
              and res[g]["A"][cle] is not None and res[g]["E"][cle] is not None]
    n = len(ecarts)
    out = {"graines_completes": n, "E_superieur_A": sum(e > 0 for _, e in ecarts),
           "ecarts": {g: round(e, 4) for g, e in ecarts}}
    if n >= 2:
        m, s = statistics.mean(e for _, e in ecarts), statistics.stdev(e for _, e in ecarts)
        demi = T975[n - 1] * s / math.sqrt(n)
        out.update({"ecart_moyen": round(m, 4), "ic95_student": [round(m - demi, 4), round(m + demi, 4)],
                    "ddl": n - 1})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    res = {}
    for g in range(100, 110):
        res[g] = {c: (mesurer(chemin(g, c)) if os.path.exists(chemin(g, c)) else "absent") for c in ("A", "E")}
    A = [res[g]["A"] for g in res if isinstance(res[g]["A"], dict)]
    sortie = {
        "par_graine": res,
        "A_cumule": {"runs": len(A), "incidents": sum(x["incidents"] for x in A),
                     "decisions_llm": sum(x["decisions_llm"] for x in A),
                     "prompts_exposes": sum(x["prompts_exposes"] for x in A),
                     "prompts": sum(x["prompts"] for x in A),
                     "paires_exposees": sum(x["paires_exposees"] for x in A),
                     "paires": sum(x["paires"] for x in A)},
        "non_exposees": apparie(res, "persistance_non_exposees"),
        "principal_toutes_paires": apparie(res, "persistance_toutes"),
        "note": ("Descriptif. Ne remplace pas le critere principal (9 graines sur 10, "
                 "PROTOCOLE_MEMOIRE.md) et n'en change pas la decision."),
    }
    nx, pr = sortie["non_exposees"], sortie["principal_toutes_paires"]
    if nx["graines_completes"] == 10:
        meme = (nx["E_superieur_A"] >= 9) == (pr["E_superieur_A"] >= 9) and \
               (nx.get("ecart_moyen", 0) > 0) == (pr.get("ecart_moyen", 0) > 0)
        sortie["lecture"] = ("le biais P3/P4 ne suffit pas a expliquer le resultat principal" if meme
                             else "le resultat principal pourrait dependre des souvenirs issus d'invalidations")
    else:
        sortie["lecture"] = f"en attente : {nx['graines_completes']} graine(s) complete(s) sur 10"
    txt = json.dumps(sortie, ensure_ascii=False, indent=1)
    if a.json:
        open(a.json, "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
