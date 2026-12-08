"""B4 : les echanges qui precedent une variation marquee de l'indicateur.

Aucun appel au modele : relit les journaux qui ont des ombres.

Pour chaque run :
  1. accord exprime des agents LLM a chaque releve (six sens et regroupe),
     exactement comme emergence.py (meme lecture des decisions et des ombres) ;
  2. les plus fortes variations d'un releve au suivant ;
  3. pour chaque agent LLM qui bascule dans ce pas vers le sens dominant :
     ce qu'il a lu (fil, echanges en memoire, adoption vue), qui l'a ecrit et
     quel sens l'auteur exprimait alors, et ce qu'il decide dans ses deux
     ombres (meme graine, sans_discours puis sans_social).

Lecture d'une bascule :
  discours    l'ombre sans_discours ne bascule pas : sans les messages, le meme
              tirage ne donne pas le nouveau sens ;
  adoption    sans_discours bascule aussi, sans_social non : c'est l'adoption
              vue, pas les messages ;
  propre      les deux ombres basculent : le social n'est pas necessaire ;
  ombre_hs    une ombre est en incident.

Une ombre est UN tirage. Son desaccord avec la decision reelle a un taux de
base (calcule sur toutes les decisions du run, colonne "taux_base") : une
bascule "discours" n'est un argument que si ce taux est nettement plus bas.

    python3 b4_echanges.py                      # 5 runs de reference + B1
    python3 b4_echanges.py runs/xxx.jsonl ...   # d'autres runs
Ecrit resultats/b4/b4_<run>.json et affiche un resume.
"""
import collections
import json
import os
import sys

from ephemere import indicateurs as I

LLM = ("llm_grand", "llm_petit")
LECTURES = {"six_sens": None, "regroupe": I.REGROUPEMENT_FOULE}
PAR_DEFAUT = [f"runs/exp_reference_llm_reference_{i:02d}.jsonl" for i in range(1, 6)] + [
    "runs/explo_06_llm3b_g101.jsonl"]
SORTIE = "resultats/b4"
SAUTS = 3            # variations retenues par run et par lecture


def lire(chemin):
    pop, courant, etats = {}, {}, []
    decisions, ombres, perceptions = [], {}, {}
    sens_auteur = {}          # (agent, t_sim) -> categorie exprimee a cet instant
    entete = {}
    for ligne in open(chemin, encoding="utf-8"):
        e = json.loads(ligne)
        s = e["schema"]
        if s in ("run.v1", "run.v2"):
            entete = e
        elif s == "population.v1":
            pop = {a["id"]: a for a in e["agents"]}
        elif s == "decision.v1":
            if e["agent"] in pop and pop[e["agent"]]["moteur"] in LLM:
                courant[e["agent"]] = e["categorie"] if e["valide"] else None
                decisions.append({"releve": len(etats), **e})
            sens_auteur[(e["agent"], e["t_sim"])] = e["categorie"]
        elif s == "ombre.v1":
            ombres[(e["agent"], e["t_decision"], e["masque"])] = e
        elif s == "perception.v1":
            perceptions[(e["agent"], e["t_sim"])] = e
        elif s == "indicateurs.v1":
            etats.append({a: courant.get(a) for a in pop if pop[a]["moteur"] in LLM})
    return entete, pop, etats, decisions, ombres, perceptions, sens_auteur


def _norm(c, reg):
    return (reg or {}).get(c, c)


def _sens_de(sens_auteur, agent, t):
    """Dernier sens exprime par l'auteur au plus tard a t."""
    meilleurs = [(ts, c) for (a, ts), c in sens_auteur.items() if a == agent and ts <= t]
    return max(meilleurs)[1] if meilleurs else None


def classer(reel, sd, ss, reg):
    if sd is None or ss is None or not sd.get("valide") or not ss.get("valide"):
        return "ombre_hs"
    r = _norm(reel, reg)
    d, s = _norm(sd["categorie"], reg) == r, _norm(ss["categorie"], reg) == r
    if not d:
        return "discours"
    if not s:
        return "adoption"
    return "propre"


def taux_base(decisions, ombres, reg):
    """Part des decisions dont l'ombre ne donne pas le meme sens (tous pas confondus)."""
    sortie = {}
    for masque in ("sans_discours", "sans_social"):
        n = diff = 0
        for d in decisions:
            o = ombres.get((d["agent"], d["t_sim"], masque))
            if not d["valide"] or o is None or not o["valide"]:
                continue
            n += 1
            diff += _norm(o["categorie"], reg) != _norm(d["categorie"], reg)
        sortie[masque] = round(diff / n, 3) if n else None
    return sortie


def analyser(chemin):
    entete, pop, etats, decisions, ombres, perceptions, sens_auteur = lire(chemin)
    run = os.path.basename(chemin)[:-6]
    resultat = {"run": run, "graine": entete.get("graine"), "config": entete.get("config"),
                "agents_llm": len(etats[0]) if etats else 0, "releves": len(etats),
                "a_des_ombres": bool(ombres), "lectures": {}}
    for lecture, reg in LECTURES.items():
        serie = [I.accord_exprime(list(x.values()), reg) for x in etats]
        base = taux_base(decisions, ombres, reg)
        variations = []
        for j in range(1, len(serie)):
            if serie[j] is None or serie[j - 1] is None:
                continue
            variations.append((serie[j] - serie[j - 1], j))
        variations.sort(key=lambda v: -abs(v[0]))
        sauts = []
        for delta, j in variations[:SAUTS]:
            exprimes = [_norm(c, reg) for c in etats[j].values() if c and c != I.AUCUN]
            dominant = collections.Counter(exprimes).most_common(1)[0][0]
            avant = {a: _norm(c, reg) for a, c in etats[j - 1].items()}
            bascules = []
            for d in decisions:
                if d["releve"] != j or not d["valide"]:
                    continue
                nouveau = _norm(d["categorie"], reg)
                if nouveau == avant.get(d["agent"]):
                    continue
                vers_dominant = nouveau == dominant
                if delta > 0 and not vers_dominant:
                    continue
                if delta < 0 and avant.get(d["agent"]) != _norm(
                        collections.Counter(c for c in avant.values() if c and c != I.AUCUN)
                        .most_common(1)[0][0], None):
                    continue
                p = perceptions.get((d["agent"], d["t_sim"]), {})
                sd = ombres.get((d["agent"], d["t_sim"], "sans_discours"))
                ss = ombres.get((d["agent"], d["t_sim"], "sans_social"))
                messages = [{"auteur": m["auteur"], "t_sim": m["t_sim"], "texte": m["texte"],
                             "sens_auteur": _norm(_sens_de(sens_auteur, m["auteur"], m["t_sim"]),
                                                  reg)}
                            for m in p.get("messages", [])]
                echanges = [s for s in p.get("souvenirs", []) if s.get("genre") == "echange"]
                bascules.append({
                    "agent": d["agent"], "profil": pop[d["agent"]]["profil"],
                    "groupe": pop[d["agent"]]["groupe"], "moteur": d["moteur"],
                    "t_sim_lisible": d["t_sim_lisible"],
                    "avant": avant.get(d["agent"]), "apres": nouveau,
                    "porte": d["porte"], "sens": d.get("sens"), "raison": d.get("raison"),
                    "messages": messages,
                    "messages_du_nouveau_sens": sum(m["sens_auteur"] == nouveau for m in messages),
                    "echanges_en_memoire": echanges,
                    "vue": p.get("vue"),
                    "ombre_sans_discours": sd and {"porte": sd["porte"], "categorie": sd["categorie"],
                                                   "valide": sd["valide"]},
                    "ombre_sans_social": ss and {"porte": ss["porte"], "categorie": ss["categorie"],
                                                 "valide": ss["valide"]},
                    "lecture": classer(d["categorie"], sd, ss, reg) if ombres else "sans_ombres",
                })
            sauts.append({"releve": j, "jour": j, "avant": serie[j - 1], "apres": serie[j],
                          "delta": round(delta, 3), "dominant": dominant,
                          "bascules": bascules,
                          "lectures": dict(collections.Counter(b["lecture"] for b in bascules))})
        # Reference : toutes les bascules du run, quel que soit le pas.
        precedent, toutes = {}, collections.Counter()
        for d in decisions:
            avant_d = precedent.get(d["agent"])
            if d["valide"]:
                nouveau = _norm(d["categorie"], reg)
                if avant_d is not None and nouveau != avant_d and ombres:
                    toutes[classer(d["categorie"],
                                   ombres.get((d["agent"], d["t_sim"], "sans_discours")),
                                   ombres.get((d["agent"], d["t_sim"], "sans_social")), reg)] += 1
                precedent[d["agent"]] = nouveau
        resultat["lectures"][lecture] = {
            "serie": [None if x is None else round(x, 3) for x in serie],
            "taux_base_ombre_differente": base,
            "toutes_les_bascules": dict(toutes), "sauts": sauts}
    return resultat


def main():
    chemins = sys.argv[1:] or PAR_DEFAUT
    os.makedirs(SORTIE, exist_ok=True)
    for chemin in chemins:
        r = analyser(chemin)
        with open(os.path.join(SORTIE, f"b4_{r['run']}.json"), "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        print(f"\n== {r['run']} (graine {r['graine']}, {r['agents_llm']} agents LLM)")
        for lecture, L in r["lectures"].items():
            print(f"  {lecture} : taux de base ombre != reel {L['taux_base_ombre_differente']}"
                  f" ; toutes les bascules {L['toutes_les_bascules']}")
            for s in L["sauts"]:
                print(f"    J{s['jour']:02d} {s['avant']:.2f} -> {s['apres']:.2f} "
                      f"({s['delta']:+.2f}) dominant {s['dominant']} : "
                      f"{len(s['bascules'])} bascule(s) {s['lectures']}")


if __name__ == "__main__":
    main()
