"""Analyse du run B1 (protocole resultats/PROTOCOLE_B1.md). Lecture seule, aucun appel LLM.

    python3 analyse_b1.py runs/<B1>.jsonl --reference runs/explo_04_llm7b_g101.jsonl \
        [--annotation annotation_b1.csv] [--modele-annotation modele.csv] [--json sortie.json]

Sans --annotation, V2 et la borne basse restent "en attente" et le verdict est provisoire.
--modele-annotation ecrit la liste des decisions decisives a annoter, SANS la classe automatique.
"""
import argparse, csv, json, os, random, re, sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from ephemere.agents_llm import _DIT_PORTE, _DIT_PAS  # motifs du detecteur du simulateur

J = 1440
# Negations que _DIT_PAS ne couvre pas, relevees dans les journaux explo 02-05.
_PAS_EXTRA = re.compile(
    r"\bsans (le |la )?porter\b|\bsans porter (le|ce) ruban\b"
    r"|\bde ne (pas|plus) (le |la )?porter\b|\bne (pas|plus) porter (le|ce) ruban\b"
    r"|\bje ne porte (pas|plus)\b|\bne porte (pas|plus) le ruban\b"
    r"|\bje refuse\b|\bje ne veux pas (le )?porter\b",
    re.IGNORECASE)
CLASSES = ("concordante", "muette", "ambigue", "contradictoire")

ATTENDU = {"mode": "synchrone", "nb_agents": 20, "graine": 101, "jours": 25,
           "config": "explo_03_tout_petit.json", "corpus": "corpus", "sortie_structuree": False,
           "definitions": "courtes", "conversation": {"par_jour": 0, "repliques": 3},
           "ombres": ["sans_discours", "sans_social"], "memoire_sens": False,
           "temperature": 0.9, "empreinte_prompt": "ceb1fc47a4f9", "modele_social": "v1"}
EMPREINTES = {"llm_grand": "845dbda0ea48", "llm_petit": "357c53fb659c"}


def lecture(sens, raison, publication):
    """'porte', 'pas', 'les_deux' ou 'muet' : ce que le texte dit du geste (heuristique)."""
    t = " ".join(str(x or "") for x in (sens, raison, publication))
    oui = bool(_DIT_PORTE.search(t))
    non = bool(_DIT_PAS.search(t) or _PAS_EXTRA.search(t))
    return "les_deux" if oui and non else "porte" if oui else "pas" if non else "muet"


def classe(porte, lu):
    if lu == "muet":
        return "muette"
    if lu == "les_deux":
        return "ambigue"
    return "concordante" if (lu == "porte") == bool(porte) else "contradictoire"


def brut_json(s):
    if not s:
        return None
    try:
        return json.loads(s)
    except ValueError:
        d, f = s.find("{"), s.rfind("}")
        try:
            return json.loads(s[d:f + 1]) if d != -1 and f > d else None
        except ValueError:
            return None


def charger(chemin):
    ev = [json.loads(l) for l in open(chemin, encoding="utf-8") if l.strip()]
    r = {"ev": ev, "h": ev[0], "nom": ev[0]["run"], "base": chemin[:-len(".jsonl")]}
    r["pop"] = next(e for e in ev if e["schema"] == "population.v1")["agents"]
    r["per"] = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "perception.v1"}
    r["inc"] = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "incident.v1"}
    r["dec"] = [e for e in ev if e["schema"] == "decision.v1"]
    r["ombres"] = [e for e in ev if e["schema"] == "ombre.v1"]
    r["ind"] = [e for e in ev if e["schema"] == "indicateurs.v1"]
    r["bilan"] = ev[-1] if ev[-1]["schema"] == "bilan.v1" else None
    return r


def classer(r):
    """Une ligne par decision LLM : classe textuelle et nature (adoption, abandon, maintien)."""
    out = []
    for d in r["dec"]:
        k = (d["agent"], d["t_sim"])
        if k not in r["per"]:
            continue  # agent a regles
        p = r["per"][k]
        avant = p["vue"]["porte"]
        b = brut_json(p.get("reponse_brute")) or {}
        if k in r["inc"]:
            c, lu = "invalidee", None
        else:
            lu = lecture(b.get("sens"), b.get("raison"), b.get("publication"))
            c = classe(d["porte"], lu)
        nature = ("adoption" if d["porte"] and not avant else
                  "abandon" if avant and not d["porte"] else "maintien")
        out.append({"agent": d["agent"], "t_sim": d["t_sim"], "jour": d["t_sim_lisible"][:3],
                    "avant": avant, "porte": d["porte"], "valide": d["valide"], "classe": c,
                    "nature": nature, "sens": b.get("sens", ""), "raison": b.get("raison", ""),
                    "publication": b.get("publication", "")})
    return out


def lire_annotation(chemin):
    lab = {}
    with open(chemin, encoding="utf-8") as f:
        for l in csv.DictReader(f):
            c = l["classe_humaine"].strip()
            if c not in CLASSES:
                raise SystemExit(f"classe humaine inconnue : {c!r} ({l['agent']} {l['t_sim']})")
            lab[(l["agent"], int(l["t_sim"]))] = c
    return lab


def techniques(r, ref):
    h, b = r["h"], r["bilan"]
    ecarts = [f"{k}: {h.get(k)!r} au lieu de {v!r}" for k, v in ATTENDU.items() if h.get(k) != v]
    for t, e in EMPREINTES.items():
        if ((h.get("modeles") or {}).get(t) or {}).get("empreinte") != e:
            ecarts.append(f"empreinte {t}")
    cles = ("id", "nom", "profil", "groupe", "porte")
    meme_pop = [{k: a[k] for k in cles} for a in r["pop"]] == [{k: a[k] for k in cles} for a in ref["pop"]]
    tous_petits = all(a["moteur"] == "llm_petit" for a in r["pop"])
    j02 = [a for (a, t) in r["per"] if t == J]
    champs = ("vue", "messages", "souvenirs", "documents")
    j02_id = sum(all(r["per"][(a, J)][c] == ref["per"][(a, J)][c] for c in champs)
                 for a in j02 if (a, J) in ref["per"])
    kafka = pont = None
    base = r["base"]
    if os.path.exists(base + ".kafka.json"):
        k = json.load(open(base + ".kafka.json"))
        kafka = k["perdus"] == 0 and k["publies"] == k["confirmes"] == len(r["ev"])
    if os.path.exists(base + ".pont.json"):
        p = json.load(open(base + ".pont.json"))
        pont = p["manquants_non_rattrapes"] == 0 and p["evenements_appliques"] == len(r["ev"])
    return {"bilan_present": b is not None,
            "interrompu": None if b is None else b["interrompu"],
            "decisions": len(r["dec"]), "incidents": len(r["inc"]),
            "ecarts_en_tete": ecarts, "population_identique_ref": meme_pop,
            "tous_llm_petit": tous_petits, "perceptions_J02_identiques_ref": f"{j02_id}/{len(j02)}",
            "kafka_sans_perte": kafka, "pont_sans_manque": pont,
            "recevable": bool(b and not b["interrompu"] and len(r["dec"]) == 462
                              and len(r["inc"]) < 46 and not ecarts and meme_pop and tous_petits
                              and kafka is not False and pont is not False)}


def ombres(r, lignes):
    """Decision reelle contre chaque ombre, sur les decisions valides des deux cotes (descriptif)."""
    reel = {(l["agent"], l["t_sim"]): l for l in lignes if l["valide"]}
    res = {}
    for m in ("sans_discours", "sans_social"):
        paires = [(reel[(o["agent"], o["t_decision"])], o) for o in r["ombres"]
                  if o["masque"] == m and o["valide"] and (o["agent"], o["t_decision"]) in reel]
        if not paires:
            res[m] = None
            continue
        def taux(sel, cle):
            return (sum(cle(x) for x in sel) / len(sel)) if sel else None
        np_ = [(l, o) for l, o in paires if not l["avant"]]
        p_ = [(l, o) for l, o in paires if l["avant"]]
        # ecart par agent (reel - ombre) sur le geste, permutation de signe par agent
        par = {}
        for l, o in paires:
            par.setdefault(l["agent"], []).append(int(l["porte"]) - int(o["porte"]))
        moy = [sum(v) / len(v) for v in par.values()]
        obs = sum(moy) / len(moy)
        rng, plus = random.Random(0), 0
        for _ in range(10000):
            s = sum(x if rng.random() < .5 else -x for x in moy) / len(moy)
            plus += abs(s) >= abs(obs) - 1e-12
        res[m] = {"paires": len(paires),
                  "ombres_invalides": sum(1 for o in r["ombres"] if o["masque"] == m and not o["valide"]),
                  "meme_geste": taux(paires, lambda x: x[0]["porte"] == x[1]["porte"]),
                  "meme_categorie": taux(paires, lambda x: x[1]["categorie"] == x[1]["reel_categorie"]),
                  "non_porteurs": len(np_),
                  "adoption_reelle": taux(np_, lambda x: x[0]["porte"]),
                  "adoption_ombre": taux(np_, lambda x: x[1]["porte"]),
                  "porteurs": len(p_),
                  "abandon_reel": taux(p_, lambda x: not x[0]["porte"]),
                  "abandon_ombre": taux(p_, lambda x: not x[1]["porte"]),
                  "ecart_moyen_par_agent": obs, "p_permutation_bilaterale": plus / 10000}
    return res


def analyser(r, ref, lab=None):
    lignes = classer(r)
    porte_v = [l for l in lignes if l["valide"] and l["porte"]]
    n = len(porte_v) or 1
    contra = sum(l["classe"] == "contradictoire" for l in porte_v)
    ambig = sum(l["classe"] == "ambigue" for l in porte_v)
    v1 = {"decisions_porte_true_valides": len(porte_v), "contradictoires": contra,
          "ambigues": ambig, "part_contradictoires": contra / n,
          "part_contra_ambigues": (contra + ambig) / n}
    v1["respecte"] = v1["part_contradictoires"] <= 0.10 and v1["part_contra_ambigues"] <= 0.15

    adoptions = [l for l in lignes if l["nature"] == "adoption"]
    abandons = [l for l in lignes if l["nature"] == "abandon"]
    initiaux_non = {a["id"] for a in r["pop"] if not a["porte"]}
    premiere = {}
    for l in sorted(adoptions, key=lambda l: l["t_sim"]):
        premiere.setdefault(l["agent"], l)
    adopt_avant_j10 = sum(1 for a, l in premiere.items() if a in initiaux_non and l["t_sim"] <= 8 * J)
    porteurs_j26 = r["ind"][-1]["porteurs"] if r["ind"] else []

    def compter(sel, source):
        return {c: sum(source(l) == c for l in sel) for c in CLASSES}
    auto = lambda l: l["classe"]
    v2 = {"adoptions": len(adoptions), "abandons": len(abandons),
          "adoptions_auto": compter(adoptions, auto), "abandons_auto": compter(abandons, auto)}
    borne = None
    if lab is not None:
        manquants = [(l["agent"], l["t_sim"]) for l in adoptions + abandons
                     if (l["agent"], l["t_sim"]) not in lab]
        if manquants:
            raise SystemExit(f"annotation incomplete : {len(manquants)} decisions decisives manquantes")
        hum = lambda l: lab[(l["agent"], l["t_sim"])]
        v2["adoptions_humain"] = compter(adoptions, hum)
        v2["abandons_humain"] = compter(abandons, hum)
        k = v2["adoptions_humain"]
        v2["part_contra_ambigues_adoptions"] = ((k["contradictoire"] + k["ambigue"]) / len(adoptions)
                                                if adoptions else 0.0)
        v2["respecte"] = v2["part_contra_ambigues_adoptions"] <= 1 / 3
        derniere = {}
        for l in sorted(adoptions, key=lambda l: l["t_sim"]):
            derniere[l["agent"]] = l
        contestes = [a for a in porteurs_j26 if a in derniere
                     and hum(derniere[a]) in ("contradictoire", "ambigue")]
        borne = len(porteurs_j26) - len(contestes)
    else:
        v2["respecte"] = None

    champ_ok = len(porteurs_j26) >= 18 and adopt_avant_j10 >= 14
    if len(porteurs_j26) <= 10:
        verdict = "non repliquee"
    elif champ_ok and lab is None:
        verdict = "en attente d'annotation (champ atteint)"
    elif champ_ok and v1["respecte"] and v2["respecte"] and borne is not None and borne >= 14:
        verdict = "saturation repliquee et appuyee par le texte"
    elif champ_ok:
        verdict = "saturation repliquee sur le champ seulement"
    else:
        verdict = "partielle"
    return {"run": r["nom"], "techniques": techniques(r, ref),
            "porteurs_J26": len(porteurs_j26), "adoptions_avant_J10_sur_17": adopt_avant_j10,
            "repartition_classes": {c: sum(l["classe"] == c for l in lignes)
                                    for c in CLASSES + ("invalidee",)},
            "V1": v1, "V2": v2, "borne_basse": borne, "verdict": verdict,
            "ombres": ombres(r, lignes)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("journal")
    p.add_argument("--reference", required=True)
    p.add_argument("--annotation")
    p.add_argument("--modele-annotation")
    p.add_argument("--json")
    a = p.parse_args()
    r, ref = charger(a.journal), charger(a.reference)
    if a.modele_annotation:
        with open(a.modele_annotation, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["agent", "t_sim", "jour", "nature", "porte", "sens", "raison",
                        "publication", "classe_humaine"])
            for l in classer(r):
                if l["nature"] != "maintien":
                    w.writerow([l["agent"], l["t_sim"], l["jour"], l["nature"], l["porte"],
                                l["sens"], l["raison"], l["publication"], ""])
    res = {"b1": analyser(r, ref, lire_annotation(a.annotation) if a.annotation else None),
           "reference": analyser(ref, ref)}
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    if a.json:
        open(a.json, "w", encoding="utf-8").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
