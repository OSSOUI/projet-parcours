"""Annotations A-INC (detecteur incoherence_texte_etat) et A-PUB (parole et geste).
Protocole : resultats/PROTOCOLE_ANNOTATIONS.md. Lecture seule, aucun appel LLM.

    python3 analyse_annotations.py generer
    python3 analyse_annotations.py analyser [--json sortie.json]

`generer` ecrit les deux fichiers a annoter (sans run, modele, agent, jour ni motif)
et la cle, a ne pas ouvrir avant la fin de l'annotation. Il n'affiche aucune classe.
`analyser` lit les fichiers annotes et la cle, et calcule les mesures de la partie 6.
"""
import argparse, csv, hashlib, json, math, os, random, sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from ephemere.agents_llm import _DIT_PORTE, _DIT_PAS  # motifs du detecteur du simulateur
from analyse_b1 import brut_json, lecture

RUNS_INC = ["explo_02_llm_g100", "explo_03_llm3b_g100", "explo_04_llm7b_g101",
            "explo_05_mixte_g100", "explo_06_llm3b_g101"]
RUNS_PUB = ["explo_06_llm3b_g101", "explo_04_llm7b_g101"]
B1 = "explo_06_llm3b_g101"
ANNOT_B1 = os.path.join(RACINE, "resultats", "b1", "annotation_b1_a_remplir.csv")
DOSSIER = os.path.join(RACINE, "resultats", "annotations")
F_INC = os.path.join(DOSSIER, "incidents_a_annoter.csv")
F_PUB = os.path.join(DOSSIER, "publications_a_annoter.csv")
# Hors du depot, pour ne pas l'ouvrir par megarde (additif du 25/11/2026).
F_CLE = os.path.expanduser("~/projet-parcours_sauvegardes/cle_ne_pas_ouvrir.json")

GRAINE_INC_TIRAGE = 20261125   # tirage des 40 decisions valides
GRAINE_INC_ORDRE = 20261126    # melange des 79 lignes
GRAINE_PUB_TIRAGE = 20261127   # tirage des 40 + 40 publications
GRAINE_PUB_ORDRE = 20261128    # melange des 80 lignes
N_VALIDES, N_PUB = 40, 40

CLASSES_INC = ("contradiction", "pas_de_contradiction", "ambigu")
CLASSES_PUB = ("concordante", "contradictoire", "ambigue", "muette")


def charger(nom):
    ev = [json.loads(l) for l in open(os.path.join(RACINE, "runs", nom + ".jsonl"), encoding="utf-8")
          if l.strip()]
    per = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "perception.v1"}
    inc = {}
    for e in ev:
        if e["schema"] == "incident.v1":
            inc.setdefault((e["agent"], e["t_sim"]), []).append(e)
    dec = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "decision.v1"}
    pubs = [e for e in ev if e["schema"] == "publication.v1"]
    return {"per": per, "inc": inc, "dec": dec, "pubs": pubs}


def decisives_b1():
    """Les 29 decisions de l'annexe B de B1 : deja lues par l'annotatrice, donc exclues."""
    with open(ANNOT_B1, encoding="utf-8") as f:
        return {(l["agent"], int(l["t_sim"])) for l in csv.DictReader(f)}


def detecteur(sens, raison, porte):
    """Rejoue la regle incoherence_texte_etat (agents_llm.py) sur sens + raison."""
    avis = " ".join(str(x or "") for x in (sens, raison))
    oui, non = bool(_DIT_PORTE.search(avis)), bool(_DIT_PAS.search(avis))
    return (oui and not non and not porte) or (non and not oui and bool(porte))


def pools():
    exclus = decisives_b1()
    signales, valides, pub = [], [], {n: [] for n in RUNS_PUB}
    for nom in RUNS_INC:
        r = charger(nom)
        for k, p in sorted(r["per"].items(), key=lambda x: (x[0][1], x[0][0])):
            b = brut_json(p.get("reponse_brute")) or {}
            ligne = {"run": nom, "agent": k[0], "t_sim": k[1], "porte": bool(b.get("porte")),
                     "sens": b.get("sens", ""), "raison": b.get("raison", "")}
            incs = r["inc"].get(k, [])
            if any(i["nature"] == "incoherence_texte_etat" for i in incs):
                i = next(i for i in incs if i["nature"] == "incoherence_texte_etat")
                ligne["porte"] = bool(i["details"]["porte"])
                ligne["motif"] = i["details"]["dit"]
                signales.append(ligne)
            elif not incs and k in r["dec"] and r["dec"][k]["valide"] and \
                    not (nom == B1 and k in exclus):
                valides.append(ligne)
        if nom in RUNS_PUB:
            for e in r["pubs"]:
                k = (e["agent"], e["t_sim"])
                if nom == B1 and k in exclus:
                    continue
                pub[nom].append({"run": nom, "agent": k[0], "t_sim": k[1], "seq": e["seq"],
                                 "porte": bool(r["dec"][k]["porte"]), "texte": e["texte"],
                                 "portee": e["portee"]})
    return signales, valides, pub


def generer(_):
    signales, valides, pub = pools()
    if len(signales) != 39:
        raise SystemExit(f"attendu 39 incoherence_texte_etat, trouve {len(signales)}")
    tir = random.Random(GRAINE_INC_TIRAGE).sample(valides, N_VALIDES)
    lignes = [dict(l, signale=True) for l in signales] + [dict(l, signale=False) for l in tir]
    random.Random(GRAINE_INC_ORDRE).shuffle(lignes)
    cle = {"incidents": {}, "publications": {},
           "pools": {"signales": len(signales), "valides": len(valides),
                     **{f"publications_{n}": len(v) for n, v in pub.items()}}}
    os.makedirs(DOSSIER, exist_ok=True)
    with open(F_INC, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "porte", "sens", "raison", "classe_humaine", "deja_vu"])
        for i, l in enumerate(lignes, 1):
            ident = f"I{i:02d}"
            w.writerow([ident, l["porte"], l["sens"], l["raison"], "", ""])
            cle["incidents"][ident] = {
                "run": l["run"], "agent": l["agent"], "t_sim": l["t_sim"], "signale": l["signale"],
                "motif": l.get("motif"), "detecteur_rejoue": detecteur(l["sens"], l["raison"], l["porte"])}

    rng = random.Random(GRAINE_PUB_TIRAGE)
    plignes = []
    for nom in RUNS_PUB:
        plignes += rng.sample(pub[nom], N_PUB)
    random.Random(GRAINE_PUB_ORDRE).shuffle(plignes)
    with open(F_PUB, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "porte", "publication", "classe_humaine"])
        for i, l in enumerate(plignes, 1):
            ident = f"P{i:02d}"
            w.writerow([ident, l["porte"], l["texte"], ""])
            cle["publications"][ident] = {
                "run": l["run"], "agent": l["agent"], "t_sim": l["t_sim"], "seq": l["seq"],
                "portee": l["portee"], "lecture_auto": lecture("", "", l["texte"])}
    with open(F_CLE, "w", encoding="utf-8") as f:
        json.dump(cle, f, ensure_ascii=False, indent=1)
    for p in (F_INC, F_PUB, F_CLE):
        print(hashlib.sha256(open(p, "rb").read()).hexdigest(), os.path.relpath(p, RACINE))
    print(f"{len(lignes)} lignes incidents, {len(plignes)} lignes publications. Aucune classe affichee.")


# --- statistiques -------------------------------------------------------------

def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - m), 4), round(min(1, c + m), 4)]


def _beta_inv(q, a, b):
    """Quantile de la loi beta par dichotomie sur la fonction de repartition (Clopper-Pearson)."""
    def cdf(x):
        # somme binomiale : P(Bin(a+b-1, x) >= a)
        n = a + b - 1
        return sum(math.comb(n, j) * x ** j * (1 - x) ** (n - j) for j in range(a, n + 1))
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if cdf(mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return None
    bas = 0.0 if k == 0 else _beta_inv(alpha / 2, k, n - k + 1)
    haut = 1.0 if k == n else _beta_inv(1 - alpha / 2, k + 1, n - k)
    return [round(bas, 4), round(haut, 4)]


def lire(chemin, classes, avec_deja_vu):
    out = {}
    with open(chemin, encoding="utf-8") as f:
        for l in csv.DictReader(f):
            c = l["classe_humaine"].strip()
            if c not in classes:
                raise SystemExit(f"{os.path.basename(chemin)} {l['id']} : classe inconnue {c!r}")
            v = {"classe": c}
            if avec_deja_vu:
                d = l["deja_vu"].strip().lower()
                if d not in ("oui", "non"):
                    raise SystemExit(f"{l['id']} : deja_vu doit valoir oui ou non, trouve {d!r}")
                v["deja_vu"] = d
            out[l["id"]] = v
    return out


def mesures_incidents(lab, cle, pool_valides):
    sig = [i for i in lab if cle[i]["signale"]]
    non = [i for i in lab if not cle[i]["signale"]]
    c = lambda ids, k: sum(lab[i]["classe"] == k for i in ids)
    vp, fp, am = (c(sig, k) for k in CLASSES_INC)
    om, ok, oam = (c(non, k) for k in CLASSES_INC)
    n1, n2 = len(sig), len(non)
    taux = clopper_pearson(om, n2)
    taux_p = clopper_pearson(om + oam, n2)
    par_run = {}
    for i in sig:
        r = cle[i]["run"]
        par_run.setdefault(r, dict.fromkeys(CLASSES_INC, 0))[lab[i]["classe"]] += 1
    return {
        "signales": {"n": n1, "vraies_contradictions": vp, "faux_positifs": fp, "ambigus": am,
                     "precision_stricte": round(vp / n1, 4) if n1 else None,
                     "precision_stricte_ic95_wilson": wilson(vp, n1),
                     "precision_large_avec_ambigus": round((vp + am) / n1, 4) if n1 else None,
                     "precision_large_ic95_wilson": wilson(vp + am, n1),
                     "par_run": par_run},
        "non_signales": {"n": n2, "contradictions_omises": om, "pas_de_contradiction": ok, "ambigus": oam,
                         "taux_omission": round(om / n2, 4) if n2 else None,
                         "taux_omission_ic95_clopper_pearson": taux,
                         "taux_omission_prudent_avec_ambigus": round((om + oam) / n2, 4) if n2 else None,
                         "taux_omission_prudent_ic95": taux_p,
                         "pool_valides": pool_valides,
                         "omissions_extrapolees_au_pool": round(om / n2 * pool_valides, 1) if n2 else None,
                         "omissions_extrapolees_ic95": [round(x * pool_valides, 1) for x in taux] if taux else None},
    }


def mesures_publications(lab, cle):
    out = {}
    for nom in RUNS_PUB:
        ids = [i for i in lab if cle[i]["run"] == nom]
        n = len(ids)
        cpt = {k: sum(lab[i]["classe"] == k for i in ids) for k in CLASSES_PUB}
        dec = cpt["contradictoire"] + cpt["ambigue"]
        croise = {}
        for i in ids:
            a = cle[i]["lecture_auto"]
            croise.setdefault(a, dict.fromkeys(CLASSES_PUB, 0))[lab[i]["classe"]] += 1
        out[nom] = {"n": n, "classes": cpt,
                    "decalage_strict": round(cpt["contradictoire"] / n, 4) if n else None,
                    "decalage_strict_ic95_wilson": wilson(cpt["contradictoire"], n),
                    "decalage_prudent_avec_ambigues": round(dec / n, 4) if n else None,
                    "decalage_prudent_ic95_wilson": wilson(dec, n),
                    "muettes": round(cpt["muette"] / n, 4) if n else None,
                    "muettes_ic95_wilson": wilson(cpt["muette"], n),
                    "humain_selon_lecture_auto": croise}
    return out


def analyser(a):
    cle = json.load(open(F_CLE, encoding="utf-8"))
    res = {}
    li = lire(F_INC, CLASSES_INC, True)
    if set(li) != set(cle["incidents"]):
        raise SystemExit("les identifiants du fichier incidents ne correspondent pas a la cle")
    sans_vu = {i: v for i, v in li.items() if v["deja_vu"] == "non"}
    res["incidents"] = {
        "toutes_lignes": mesures_incidents(li, cle["incidents"], cle["pools"]["valides"]),
        "sans_deja_vu": mesures_incidents(sans_vu, cle["incidents"], cle["pools"]["valides"]),
        "deja_vu_oui": {"signales": sum(1 for i, v in li.items()
                                        if v["deja_vu"] == "oui" and cle["incidents"][i]["signale"]),
                        "non_signales": sum(1 for i, v in li.items()
                                            if v["deja_vu"] == "oui" and not cle["incidents"][i]["signale"])},
        "detecteur_rejoue_concorde": all(v["detecteur_rejoue"] == v["signale"]
                                         for v in cle["incidents"].values()),
    }
    lp = lire(F_PUB, CLASSES_PUB, False)
    if set(lp) != set(cle["publications"]):
        raise SystemExit("les identifiants du fichier publications ne correspondent pas a la cle")
    res["publications"] = mesures_publications(lp, cle["publications"])
    res["pools"] = cle["pools"]
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    print(txt)
    if a.json:
        open(a.json, "w", encoding="utf-8").write(txt + "\n")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("generer").set_defaults(f=generer)
    s = sp.add_parser("analyser")
    s.add_argument("--json")
    s.set_defaults(f=analyser)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
