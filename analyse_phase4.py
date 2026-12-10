"""Phase 4.4 : analyse temporelle et comparaison de runs, reproductible.

Une valeur par RUN pour chaque mesure : le run est l'unite statistique (les
interactions et les decisions d'un meme run sont liees, elles ne sont jamais
traitees comme des observations independantes). Les conditions se comparent
entre runs independants : permutation exacte de la difference des moyennes,
taille d'effet (g de Hedges, delta de Cliff), correction de Holm sur toutes les
mesures d'une meme paire de conditions. Rien n'est ecrit dans runs/.

    python3 analyse_phase4.py --condition n20='runs/exp_tailles_v2_n20_0*.jsonl' \\
        --condition n100='runs/exp_tailles_v2_n100_0*.jsonl' --sortie resultats/phase4/x.json
    python3 analyse_phase4.py runs/c1_llm_01.jsonl              # mesures d'un run, sans comparaison

Mesures (None quand elles ne sont pas definies pour ce run, avec la raison
dans les details) : voir documentation/phase4/METRIQUES_RESEAUX.md et
PHENOMENES_EMERGENTS.md. Analyse de sensibilite : fenetre d'exposition 1, 3 et
7 jours ; graphe des lectures ou des observations.
"""
import argparse
import glob
import hashlib
import json
import os
import sys
import time

import graphe_social as GS
import historique as H
import phenomenes as P
import reseaux as R
import statistiques as S

LECTURES = ("A_LU", "A_ENVOYE", "A_REPONDU")
OBSERVATIONS = ("A_OBSERVE", "A_VU_PORTER")
FENETRES = (1, 3, 7)
TIRAGES_NUL = 19


def _moyenne(x):
    x = [v for v in x if v is not None]
    return sum(x) / len(x) if x else None


def _sha(chemin):
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


def mesures_run(chemin, tirages_nul=TIRAGES_NUL, graine=0):
    """Mesures scalaires d'un run et leurs details."""
    p = GS.projeter_journal(chemin)
    m, d = {}, {"run": p.run, "sha256": _sha(chemin), "controle": p.bilan()["controle"]}
    groupe = {n["id"]: n.get("groupe") for n in p.liste_noeuds() if n["genre"] == "agent"}

    for nom, types in (("lectures", LECTURES), ("observations", OBSERVATIONS)):
        g = R.graphe_agents(p, types, oriente=False)
        s = R.structure(g)
        m[f"{nom}_densite"] = s["densite"] if s["aretes"] else None
        lv = R.louvain(g)
        m[f"{nom}_modularite"] = lv["modularite"]
        if lv["partition"] is not None:
            actifs = {u for u in g.noeuds if g.succ[u]}
            c = R.comparer_partitions({u: lv["partition"][u] for u in actifs},
                                      {u: groupe[u] for u in actifs if groupe.get(u)})
            m[f"{nom}_nmi_groupes"] = c["nmi"]
            sig = R.signification_modularite(g, tirages_nul, graine)
            m[f"{nom}_modularite_z"] = sig["z"]
            d[f"{nom}_signification"] = sig
        else:
            m[f"{nom}_nmi_groupes"] = m[f"{nom}_modularite_z"] = None
        ev = R.evolution(p, types, 1, oriente=False)
        stab = [x["stabilite_ari"] for x in ev.get("suivi_communautes", [])]
        m[f"{nom}_stabilite_communautes"] = _moyenne(stab)
        m[f"{nom}_jaccard_aretes"] = _moyenne([f.get("jaccard") for f in ev["fenetres"]])
        d[f"{nom}_durees_relations"] = ev.get("durees_relations")

    for valeur in (P.RUBAN, "ringard", "cercle_creatif"):
        df = P.diffusion(p, valeur)
        cle = "ruban" if valeur == P.RUBAN else valeur
        n = df["adoptions"]
        m[f"{cle}_adoptions"] = n
        nm = df["adoptions_exposition_mesurable"]
        m[f"{cle}_part_exposees"] = df["adoptions_exposees"] / nm if nm else None
        m[f"{cle}_part_mesurable"] = nm / n if n else None
        m[f"{cle}_part_attribuees"] = df["adoptions_attribuees"] / n if n else None
        m[f"{cle}_profondeur_attribuee"] = df["profondeur_max_attribuee"]
        m[f"{cle}_delai_median_jours"] = df["delai_median_jours"]
        m[f"{cle}_jour_mi_diffusion"] = df["jour_mi_diffusion"]
        d[f"{cle}_adoptions_par_jour"] = df["adoptions_par_jour"]
    for f in FENETRES:
        a = P.association(p, P.RUBAN, fenetre_jours=f, tirages=1000, graine=graine)
        m[f"ruban_association_f{f}"] = a.get("difference")
        d[f"ruban_association_f{f}"] = {k: v for k, v in a.items() if k != "interpretation"}

    pol = P.polarisation(p)
    if pol:
        dernier = pol[-1]
        m["divergence_js_finale"] = dernier["divergence_js_moyenne"]
        m["assortativite_sens_finale"] = dernier["assortativite_sens"]
        m["ei_groupes_moyen"] = _moyenne([x["ei_groupes_interactions"] for x in pol])
        d["polarisation_graphe"] = dernier["graphe_assortativite"]
        etat = P.etat_au(p, (dernier["jour"] + 1) * P.JOUR)
        dn = P.divergence_nulle({a: e["categorie"] for a, e in etat.items()}, groupe,
                                tirages=199, graine=graine)
        m["divergence_js_exces_finale"] = dn.get("exces")
        d["divergence_js_nulle_finale"] = dn
    ig = P.attribution_intergroupe(p)
    m["sens_part_attribuee_intergroupe"] = ig["part"]
    d["sens_attribution_intergroupe"] = ig
    rep = P.repulsions_declarees(p)
    m["abandons_ringard"] = rep["abandons_ringard"]
    m["repoussoirs_intergroupes"] = sum(rep["sources_repoussoirs"].values())
    return m, d


def vue_par_jour(chemin, types=LECTURES, largeur_jours=1):
    """Donnees d'une vue de rejeu (Godot ou autre), jour par jour, calculees
    APRES le run depuis son journal : agents (groupe, etat declare, communaute
    du jour), aretes ponderees de la fenetre, indicateurs. Aucun calcul n'est
    renvoye vers la simulation."""
    p = GS.projeter_journal(chemin)
    groupe = {n["id"]: n.get("groupe") for n in p.liste_noeuds() if n["genre"] == "agent"}
    b = R.bornes(p) or (0, 0)
    jours = []
    for j in range(b[0], b[1] + 1):
        g = R.graphe_agents(p, types, j * P.JOUR, (j + largeur_jours) * P.JOUR, oriente=False)
        lv = R.louvain(g)
        etat = P.etat_au(p, (j + 1) * P.JOUR)
        s = R.structure(g)
        jours.append({
            "jour": j,
            "agents": [{"id": a, "groupe": groupe.get(a),
                        "porte": (etat.get(a) or {}).get("porte"),
                        "categorie": (etat.get(a) or {}).get("categorie"),
                        "communaute": lv["partition"][a] if lv["partition"] else None}
                       for a in g.noeuds],
            "aretes": [[u, v, w] for u, v, w in g.aretes()],
            "indicateurs": {"densite": s["densite"], "composantes": s["composantes"],
                            "modularite": lv["modularite"]}})
    return {"format": "vue_reseau_jours.v1", "run": p.run, "types": list(types),
            "largeur_jours": largeur_jours, "jours": jours}


def holm(ps):
    """p ajustees de Holm (meme ordre que l'entree ; None garde None)."""
    idx = sorted((p, i) for i, p in enumerate(ps) if p is not None)
    k, sortie, courant = len(idx), [None] * len(ps), 0.0
    for rang, (p, i) in enumerate(idx):
        courant = max(courant, min(1.0, (k - rang) * p))
        sortie[i] = courant
    return sortie


def comparer(cond_a, cond_b, valeurs, primaires=None, permutations=1000, graine=0):
    """Toutes les mesures, condition a contre condition b (runs independants).

    Sans primaires : Holm sur toutes les mesures (exploration). Avec primaires
    (fixees avant les runs) : Holm sur elles seules ; les autres sont
    secondaires, rapportees avec leur p brute, sans p de Holm ni conclusion.
    """
    noms = sorted(set(valeurs[cond_a][0]) & set(valeurs[cond_b][0]))
    if primaires:
        absentes = sorted(set(primaires) - set(noms))
        if absentes:
            raise ValueError(f"mesures primaires inconnues : {absentes}")
    lignes = []
    for nom in noms:
        a = [r[nom] for r in valeurs[cond_a] if r[nom] is not None]
        b = [r[nom] for r in valeurs[cond_b] if r[nom] is not None]
        t = S.permutation_independante(a, b, permutations=permutations, graine=graine)
        apparie = None
        if len(a) == len(b) == len(valeurs[cond_a]) == len(valeurs[cond_b]) and a:
            apparie = S.permutation_appariee(list(zip(a, b)),
                                             lambda v: abs(sum(x - y for x, y in v) / len(v)))["p"]
        lignes.append({"mesure": nom, "n": [len(a), len(b)],
                       "moyenne_a": _moyenne(a), "moyenne_b": _moyenne(b),
                       "difference": t["observe"], "p": t["p"], "methode": t["methode"],
                       "hedges_g": S.hedges_g(a, b), "cliff_delta": S.cliff_delta(a, b),
                       "p_apparie_par_graine": apparie,
                       "role": ("primaire" if nom in primaires else "secondaire")
                       if primaires else "exploratoire"})
    tests = [l for l in lignes if not primaires or l["mesure"] in primaires]
    for l, ph in zip(tests, holm([l["p"] for l in tests])):
        l["p_holm"] = ph
    for l in lignes:
        l.setdefault("p_holm", None)
    return lignes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("journaux", nargs="*")
    ap.add_argument("--condition", action="append", default=[], metavar="NOM=MOTIF",
                    help="une condition : nom et motif de fichiers (glob)")
    ap.add_argument("--tirages-nul", type=int, default=TIRAGES_NUL)
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--permutations", type=int, default=1000,
                    help="permutations au hasard quand l'enumeration exacte est trop grande")
    ap.add_argument("--primaires", default="",
                    help="mesures primaires fixees d'avance, separees par des virgules : "
                         "Holm sur elles seules")
    ap.add_argument("--sortie", help="fichier JSON (jamais d'ecrasement)")
    ap.add_argument("--vue", metavar="DOSSIER",
                    help="ecrit aussi <run>.reseau_jours.json par run (rejeu, jamais d'ecrasement)")
    args = ap.parse_args(argv)
    conditions = {}
    for c in args.condition:
        nom, motif = c.split("=", 1)
        tous = sorted(glob.glob(motif))
        conditions[nom] = [c for c in tous if not c.endswith(H.ANNEXES) and H.est_un_journal(c)]
        ecartes = sorted(set(tous) - set(conditions[nom]))
        if ecartes:
            print(f"{nom} : {len(ecartes)} fichier(s) annexe(s) ecarte(s) : {', '.join(ecartes)}")
        if not conditions[nom]:
            ap.error(f"condition {nom} : aucun fichier pour {motif}")
    if args.journaux:
        conditions["_runs"] = args.journaux
    t0 = time.time()
    primaires = [x for x in args.primaires.split(",") if x]
    resultat = {"parametres": {"tirages_nul": args.tirages_nul, "graine": args.graine,
                               "permutations": args.permutations, "primaires": primaires,
                               "fenetres_jours": FENETRES, "lectures": LECTURES,
                               "observations": OBSERVATIONS},
                "conditions": {}, "comparaisons": {}}
    valeurs = {}
    for nom, chemins in conditions.items():
        valeurs[nom] = []
        resultat["conditions"][nom] = []
        for c in chemins:
            m, d = mesures_run(c, args.tirages_nul, args.graine)
            valeurs[nom].append(m)
            if args.vue:
                os.makedirs(args.vue, exist_ok=True)
                v = vue_par_jour(c)
                with open(os.path.join(args.vue, f"{v['run']}.reseau_jours.json"), "x",
                          encoding="utf-8") as f:
                    json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
            resultat["conditions"][nom].append({"fichier": c, "mesures": m, "details": d})
            print(f"{nom:8} {os.path.basename(c):34} " + " ".join(
                f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}"
                for k, v in m.items() if k in ("lectures_modularite", "lectures_modularite_z",
                                               "ruban_part_exposees", "ruban_association_f3",
                                               "assortativite_sens_finale")))
    noms = [n for n in conditions if n != "_runs"]
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            resultat["comparaisons"][f"{a} vs {b}"] = comparer(a, b, valeurs, primaires,
                                                            args.permutations, args.graine)
            print(f"\n{a} contre {b} (runs independants, Holm) :")
            for l in resultat["comparaisons"][f"{a} vs {b}"]:
                if l["p_holm"] is not None and l["p_holm"] <= 0.05:
                    print(f"  {l['mesure']:32} {l['moyenne_a']:.4g} vs {l['moyenne_b']:.4g} "
                          f"p={l['p']:.4f} p_holm={l['p_holm']:.4f} g={l['hedges_g']}")
    resultat["duree_s"] = round(time.time() - t0, 1)
    if args.sortie:
        os.makedirs(os.path.dirname(args.sortie) or ".", exist_ok=True)
        with open(args.sortie, "x", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"\necrit : {args.sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
