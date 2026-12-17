"""Analyse de la campagne du protocole V2 (lot 10) : tableaux, figures, predictions.

Lit les runs de la campagne (config/campagne_v2.json), garde pour chaque
emplacement (configuration, graine) le premier run VALIDE au sens du lanceur
(lancer_campagne_v2.valider_run), et ecrit tout dans un NOUVEAU dossier
resultats/v2/analyse_<date>_<heure>/ (jamais d'ecrasement : refus si le dossier
existe). PREDICTIONS_V2.md est lu, jamais ecrit.

Campagne incomplete : l'analyse tourne sur les runs valides disponibles, liste
les emplacements manquants ou invalides, et se declare PROVISOIRE partout
(rapport, tableaux, titres des figures). Les comparaisons entre configurations
sont faites par graine appariee (A et B, ou A et C, valides pour la meme graine) ;
le nombre de paires est toujours donne.

Sens : UN classement commun a toutes les descriptions valides de tous les runs
analyses (ephemere/sens_v2.classement_commun), recalcule a chaque analyse. Tant
que la campagne est incomplete, les grappes peuvent changer quand des runs
s'ajoutent : seule l'analyse finale, sur les 9 runs valides, fait foi.

Sorties :
  RAPPORT.md                 statut, runs, tableaux, comparaisons, predictions, sens
  runs.csv                   une ligne par run valide (indicateurs)
  tableau_configurations.csv par configuration et indicateur : moyenne, min, max, n
  comparaisons_appariees.csv A - B et A - C par graine appariee
  predictions_comparaison.csv prediction, valeur mesuree, ecart (ou « non renseignee »)
  sens_par_jour.csv          adoption, indice, diversite, stabilite, manquants, par run et jour
  sens_apres_abandon.csv     devenir du sens apres chaque abandon (k = 0..5 jours)
  sens_apres_abandon_resume.csv  par configuration et k
  h5_similarites.csv         mesures de H5 (inter, intra, hasard), grappes communes
  classement_sens.json       trace du classement (modele, algorithme, parametres, k, exclusions)
  affectations_sens.csv      grappe de chaque description
  influence.json, influence_evenements.csv  figure populaire et agent temoin (lot 7)
  versions.json              versions des dependances, du modele d'embeddings, commit
  figures/                   1_adoption, 2_indice_sens, 3_adoption_et_sens,
                             4_figure_populaire, 5_temoin (PNG)

Usage :
  .venv/bin/python analyser_campagne_v2.py [--campagne config/campagne_v2.json]
      [--modele-embedding bge-m3] [--annotateur qwen2.5:7b | --sans-etiquettes]
      [--juge qwen2.5:7b] [--permutations 1000] [--sortie resultats/v2/<nom>]
"""
import argparse
import csv
import json
import os
import platform
import subprocess
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime

import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import classer_sens                                          # noqa: E402
import fidelite_roles                                        # noqa: E402
import lancer_campagne_v2 as L                               # noqa: E402
from ephemere import metriques_v2, predictions_v2, sens_v2   # noqa: E402

INDICATEURS = ("pic", "jour_pic", "jour_declin", "niveau_final", "indice_sens_jour_final",
               "diversite_finale", "fidelite_regles", "fidelite_llm_grand", "fidelite_llm_petit")
# Couleurs : palette categorielle de reference (dataviz), ordre fixe A, B, C ;
# validee (CVD, vision normale) ; contraste < 3:1 pour B et C, d'ou un style de
# trait different par configuration et une table pour chaque figure.
COULEURS = {"A": "#257de0", "B": "#f47230", "C": "#00b894", "A_async": "#8e5bd6"}
TRAITS = {"A": "-", "B": "--", "C": ":", "A_async": "-."}
PROVISOIRE = "ANALYSE PROVISOIRE (campagne incomplete)"


# ----------------------------------------------------------------- runs
def inventaire(c):
    """{(cfg, graine): {'statut': valide|invalide|absent, 'run', 'raisons', 'essais'}}"""
    dossier = L.dossier_de(c)
    conds = L.verifier_configurations(c)
    inv = {}
    for cfg, g in L.plan(c):
        noms = L.runs_existants(c, dossier, cfg, g)
        essais, choisi = [], None
        for n in noms:
            ok, raisons, _ = L.valider_run(c, dossier, n, cfg, g, conds[cfg])
            essais.append({"run": n, "valide": ok, "raisons": raisons})
            if ok and choisi is None:
                choisi = n
        statut = "valide" if choisi else ("invalide" if noms else "absent")
        inv[(cfg, g)] = {"statut": statut, "run": choisi, "essais": essais}
    return inv


def jour_final(r):
    return max(r["jours"]) if r["jours"] else None


def fidelite_par_moteur(chemin, juge=None):
    """Part des decisions conformes au role, par moteur (attente claire, plus le juge
    a l'aveugle s'il est donne), toutes les lignes de fidelite_roles reunies."""
    r = fidelite_roles.mesurer([chemin], juge=juge)
    par = defaultdict(lambda: [0.0, 0])
    for l in r["lignes"]:
        par[l["moteur"]][0] += l["score"] * l["n"]
        par[l["moteur"]][1] += l["n"]
    return {m: round(s / n, 4) for m, (s, n) in par.items() if n}, r


# ----------------------------------------------------------------- calculs
def resumer(valeurs):
    """moyenne, min, max, n sur les valeurs non nulles ; nuls comptes a part."""
    v = [x for x in valeurs if x is not None]
    return {"moyenne": round(float(np.mean(v)), 4) if v else None,
            "min": min(v) if v else None, "max": max(v) if v else None,
            "n": len(v), "n_null": len(valeurs) - len(v)}


def analyser(c, plonger, modele, annotateur=None, juge=None, permutations=1000, kmax=8,
             seuil=0.25, chemin_predictions=None):
    inv = inventaire(c)
    dossier = L.dossier_de(c)
    jours = c["commun"]["jours"]
    valides = {k: v["run"] for k, v in inv.items() if v["statut"] == "valide"}
    complet = len(valides) == len(inv)
    config_v2 = json.load(open(L.chemin_absolu(c, c["config"]), encoding="utf-8"))
    regle = metriques_v2.regle_declin(config_v2)

    runs_sens, par_run = [], {}
    for (cfg, g), nom in valides.items():
        chemin = os.path.join(dossier, nom + ".jsonl")
        evts = metriques_v2.lire(chemin)
        res = metriques_v2.resume_run(chemin, regle)
        rs = sens_v2.lire_run(evts, nom)
        runs_sens.append(rs)
        fid, fid_detail = fidelite_par_moteur(chemin, juge)
        par_run[(cfg, g)] = {"run": nom, "configuration": cfg, "graine": g, "resume": res,
                             "sens": rs, "fidelite": fid, "fidelite_detail": fid_detail}

    sortie = {"complet": complet, "inventaire": inv, "valides": valides, "jours": jours,
              "par_run": par_run, "regle_declin": regle}
    if not runs_sens:
        return sortie
    grappe_de, vecteur_de, trace = sens_v2.classement_commun(
        runs_sens, plonger, modele, kmax=kmax, seuil=seuil, annotateur=annotateur)
    trace["provisoire"] = not complet
    sortie["trace"] = trace
    lignes_jour, abandons = [], []
    for (cfg, g), x in sorted(par_run.items()):
        lj = sens_v2.mesures_jour(x["sens"], grappe_de)
        for l in lj:
            l.update(configuration=cfg, graine=g)
        x["sens_jour"] = lj
        lignes_jour += lj
        ab = sens_v2.apres_abandon(x["sens"], grappe_de, vecteur_de)
        for a in ab:
            a.update(configuration=cfg, graine=g)
        x["abandons"] = ab
        abandons += ab
        fin = next((l for l in lj if l["jour"] == jour_final(x["sens"])), {})
        r = x["resume"]
        x["indicateurs"] = {
            "pic": r["pic"], "jour_pic": r["jour_pic"], "jour_declin": r["jour_declin"],
            "niveau_final": r["niveau_final"],
            "indice_sens_jour_final": fin.get("indice_sens_partage"),
            "diversite_finale": fin.get("diversite_bits"),
            "fidelite_regles": x["fidelite"].get("regles"),
            "fidelite_llm_grand": x["fidelite"].get("llm_grand"),
            "fidelite_llm_petit": x["fidelite"].get("llm_petit")}
    sortie["sens_jour"] = lignes_jour
    sortie["abandons"] = abandons
    sortie["abandons_resume"] = {cfg: sens_v2.resumer_abandons(
        [a for a in abandons if a["configuration"] == cfg]) for cfg in c["configurations"]}
    entrees = [(rs["run"], j, a, cs["texte"]) for rs in runs_sens
               for (a, j), cs in sorted(rs["cases"].items()) if cs["statut"] == "valide"]
    sortie["h5"] = classer_sens.mesures_h5(entrees, vecteur_de, grappe_de, permutations, 0)

    tableau = {}
    for cfg in c["configurations"]:
        xs = [x for (k, _), x in par_run.items() if k == cfg]
        tableau[cfg] = {ind: resumer([x["indicateurs"][ind] for x in xs]) for ind in INDICATEURS}
        tableau[cfg]["runs_valides"] = len(xs)
        tableau[cfg]["graines"] = sorted(x["graine"] for x in xs)
    sortie["tableau"] = tableau

    comparaisons = []
    for cfg, d in c["configurations"].items():
        ref = d.get("reference")
        if not ref:
            continue
        paires = sorted(g for g in c["graines"] if (ref, g) in par_run and (cfg, g) in par_run)
        for ind in INDICATEURS:
            ecarts = []
            for g in paires:
                a, b = par_run[(ref, g)]["indicateurs"][ind], par_run[(cfg, g)]["indicateurs"][ind]
                ecarts.append(None if a is None or b is None else round(a - b, 4))
            v = [e for e in ecarts if e is not None]
            comparaisons.append({"comparaison": f"{ref} - {cfg}", "variable": d["variable"],
                                 "indicateur": ind, "graines_appariees": paires,
                                 "ecarts_par_graine": ecarts,
                                 "ecart_moyen": round(float(np.mean(v)), 4) if v else None,
                                 "n_paires": len(v)})
    sortie["comparaisons"] = comparaisons

    pred = None
    if chemin_predictions:
        try:
            pred = predictions_v2.lire(chemin_predictions)
        except (OSError, predictions_v2.StructureInvalide) as e:
            sortie["predictions_erreur"] = str(e)
    if pred:
        comp = []
        for cfg in predictions_v2.CONFIGURATIONS:
            xs = [x for (k, _), x in sorted(par_run.items()) if k == cfg]
            for champ in predictions_v2.CHAMPS:
                mesure = predictions_v2.MESURE_DE[champ]
                comp.append({"configuration": cfg, "champ": champ, **predictions_v2.comparer(
                    pred[cfg][champ], champ, [x["indicateurs"][mesure] for x in xs])})
        sortie["predictions"] = comp
    return sortie


# ----------------------------------------------------------------- ecriture
def _csv(chemin, lignes, champs=None):
    champs = champs or (list(lignes[0]) if lignes else [])
    with open(chemin, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=champs, extrasaction="ignore")
        w.writeheader()
        for l in lignes:
            w.writerow({k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict))
                            else v) for k, v in l.items()})


def _json(chemin, obj):
    with open(chemin, "x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)


def versions(modele):
    def ollama(chemin):
        try:
            with urllib.request.urlopen(f"{classer_sens.OLLAMA}{chemin}", timeout=5) as r:
                return json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError):
            return None
    import matplotlib
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RACINE, capture_output=True,
                            text=True).stdout.strip() or None
    return {"python": platform.python_version(), "numpy": np.__version__,
            "matplotlib": matplotlib.__version__, "ollama": (ollama("/api/version") or {}).get("version"),
            "modele_embeddings": modele, "git_commit": commit,
            "plateforme": platform.platform()}


def info_modele(nom):
    try:
        with urllib.request.urlopen(f"{classer_sens.OLLAMA}/api/tags", timeout=5) as r:
            for m in json.loads(r.read().decode("utf-8"))["models"]:
                if m["name"] in (nom, f"{nom}:latest"):
                    return {"nom": m["name"], "digest": m.get("digest"),
                            "details": m.get("details")}
    except (OSError, ValueError):
        pass
    return {"nom": nom, "digest": None}


def figures(s, c, dossier):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(dossier)
    graines = c["graines"]
    cfgs = list(c["configurations"])
    noms = {k: f"{k} — {v['nom']}" for k, v in c["configurations"].items()}
    suffixe = "" if s["complet"] else f"\n{PROVISOIRE}"
    if c.get("_exploratoire"):
        suffixe += "\n" + c["_exploratoire"].upper()
    par_run = s["par_run"]
    jours = list(range(0, s["jours"] + 1))
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
                         "xtick.color": "#666666", "ytick.color": "#666666",
                         "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.8,
                         "font.size": 9})

    def serie_adoption(x):
        a = x["sens"]["adoption"]
        return [a.get(j) for j in jours]

    def serie_indice(x):
        d = {l["jour"]: l["indice_sens_partage"] for l in x["sens_jour"]}
        return [d.get(j) for j in jours]

    def par_graine(nom, titre, serie, ylabel):
        fig, axes = plt.subplots(1, len(graines), figsize=(4.2 * len(graines), 3.6),
                                 sharey=True, squeeze=False)
        for ax, g in zip(axes[0], graines):
            for cfg in cfgs:
                x = par_run.get((cfg, g))
                if x is None:
                    continue
                y = [np.nan if v is None else v for v in serie(x)]
                ax.plot(jours, y, TRAITS[cfg], color=COULEURS[cfg], linewidth=2, label=noms[cfg])
            manquants = [cfg for cfg in cfgs if (cfg, g) not in par_run]
            ax.set_title(f"graine {g}" + (f" (manque : {', '.join(manquants)})" if manquants else ""))
            ax.set_ylim(0, 1.02)
            ax.set_xlim(0, s["jours"])
            ax.set_xlabel("jour")
        axes[0][0].set_ylabel(ylabel)
        h, l = axes[0][0].get_legend_handles_labels()
        for ax in axes[0][1:]:
            if not h:
                h, l = ax.get_legend_handles_labels()
        fig.legend(h, l, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.0))
        fig.suptitle(titre + suffixe, y=1.08 if suffixe else 1.05, fontsize=10)
        fig.tight_layout()
        fig.savefig(os.path.join(dossier, nom), dpi=150, bbox_inches="tight")
        plt.close(fig)

    par_graine("1_adoption.png", "Adoption jour par jour (part des 20 agents qui portent)",
               serie_adoption, "adoption")
    par_graine("2_indice_sens.png", "Indice de sens partage jour par jour "
               "(part des descriptions valides dans la plus grande grappe)",
               serie_indice, "indice de sens partage")

    fig, axes = plt.subplots(len(cfgs), len(graines), figsize=(4.2 * len(graines),
                                                               2.6 * len(cfgs)),
                             sharex=True, sharey=True, squeeze=False)
    for i, cfg in enumerate(cfgs):
        for j, g in enumerate(graines):
            ax = axes[i][j]
            x = par_run.get((cfg, g))
            if x is None:
                ax.text(0.5, 0.5, "run manquant", ha="center", va="center",
                        transform=ax.transAxes, color="#666666")
            else:
                ax.plot(jours, [np.nan if v is None else v for v in serie_adoption(x)], "-",
                        color="#191919", linewidth=2, label="adoption (geste)")
                ax.plot(jours, [np.nan if v is None else v for v in serie_indice(x)], "--",
                        color=COULEURS[cfg], linewidth=2, label="indice de sens partage (couleur de la configuration)")
            ax.set_ylim(0, 1.02)
            if i == 0:
                ax.set_title(f"graine {g}")
            if j == 0:
                ax.set_ylabel(noms[cfg])
            if i == len(cfgs) - 1:
                ax.set_xlabel("jour")
    h, l = [], []
    for ax in axes.flat:
        h, l = ax.get_legend_handles_labels()
        if h:
            break
    fig.legend(h, l, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.0))
    fig.suptitle("Adoption et sens partage : deux courbes, deux phenomenes" + suffixe,
                 y=1.05 if suffixe else 1.03, fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(dossier, "3_adoption_et_sens.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)

    for cle, fichier, titre in (("figures", "4_figure_populaire.png", "Figure populaire"),
                                ("temoin", "5_temoin.png", "Agent ordinaire temoin")):
        fig, axes = plt.subplots(len(cfgs), len(graines), figsize=(4.2 * len(graines),
                                                                   2.6 * len(cfgs)),
                                 sharex=True, sharey=True, squeeze=False)
        for i, cfg in enumerate(cfgs):
            for j, g in enumerate(graines):
                ax = axes[i][j]
                x = par_run.get((cfg, g))
                suivi = None
                if x is not None:
                    infl = x["resume"].get("influence") or {}
                    suivi = (infl.get("figures") or [None])[0] if cle == "figures" \
                        else infl.get("temoin")
                if suivi is None:
                    ax.text(0.5, 0.5, "run manquant" if x is None else "aucun agent suivi",
                            ha="center", va="center", transform=ax.transAxes, color="#666666")
                else:
                    por = x["sens"]["porteurs"]
                    agents = x["sens"]["agents"]
                    aid = suivi["agent"]
                    grp = {a for a, v in agents.items() if v["groupe"] == suivi["groupe"] and a != aid}
                    cmp_ = {a for a in agents if a != aid}
                    taux = lambda ids, jj: (len(por[jj] & ids) / len(ids)) if ids and jj in por else np.nan
                    for jj in suivi["jours_porte"]:
                        ax.axvspan(jj - 0.5, jj + 0.5, color="#e6e6e6", linewidth=0)
                    ax.plot(jours, [taux(grp, jj) for jj in jours], "-", color=COULEURS[cfg],
                            linewidth=2, label="adoption de son groupe (hors de l'agent suivi)")
                    ax.plot(jours, [taux(cmp_, jj) for jj in jours], "--", color="#191919",
                            linewidth=2, label="adoption du campus (hors de l'agent suivi)")
                    for e in suivi["evenements"]:
                        ax.plot([e["jour"]], [1.1], "^" if e["type"] == "adoption" else "v",
                                color="#191919", markersize=8, linestyle="none", clip_on=False)
                    ax.text(0.02, 0.04, f"{suivi['nom']} ({suivi['profil']})", fontsize=8,
                            transform=ax.transAxes, color="#666666",
                            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
                ax.set_ylim(0, 1.15)
                ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
                if i == 0:
                    ax.set_title(f"graine {g}")
                if j == 0:
                    ax.set_ylabel(noms[cfg])
                if i == len(cfgs) - 1:
                    ax.set_xlabel("jour")
        h, l = [], []
        for ax in axes.flat:
            h, l = ax.get_legend_handles_labels()
            if h:
                break
        fig.legend(h, l, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.0))
        fig.suptitle(f"{titre} : jours de port (fond gris), adoptions (triangle haut) et "
                     f"abandons (triangle bas)" + suffixe, y=1.05 if suffixe else 1.03,
                     fontsize=10)
        fig.tight_layout()
        fig.savefig(os.path.join(dossier, fichier), dpi=150, bbox_inches="tight")
        plt.close(fig)


def _fmt(v):
    return "null" if v is None else (f"{v:.3f}".rstrip("0").rstrip(".") if isinstance(v, float)
                                     else str(v))


def ecrire(s, c, sortie, modele):
    os.makedirs(sortie, exist_ok=False)
    statut = "COMPLETE" if s["complet"] else PROVISOIRE
    inv_lignes = [{"configuration": cfg, "graine": g, "statut": v["statut"], "run": v["run"],
                   "essais": v["essais"]} for (cfg, g), v in s["inventaire"].items()]
    _csv(os.path.join(sortie, "inventaire_runs.csv"), inv_lignes)
    _json(os.path.join(sortie, "versions.json"), versions(modele))
    par_run = s["par_run"]
    _csv(os.path.join(sortie, "runs.csv"),
         [{"configuration": x["configuration"], "graine": x["graine"], "run": x["run"],
           **x.get("indicateurs", {})} for _, x in sorted(par_run.items())],
         ["configuration", "graine", "run", *INDICATEURS])
    lignes = []
    if "tableau" in s:
        for cfg, t in s["tableau"].items():
            for ind in INDICATEURS:
                lignes.append({"statut_analyse": statut, "configuration": cfg, "indicateur": ind,
                               **t[ind], "runs_valides": t["runs_valides"],
                               "graines": t["graines"]})
        _csv(os.path.join(sortie, "tableau_configurations.csv"), lignes)
        _csv(os.path.join(sortie, "comparaisons_appariees.csv"), s["comparaisons"])
        _csv(os.path.join(sortie, "sens_par_jour.csv"), s["sens_jour"],
             ["configuration", "graine", "run", "jour", "adoption", "agents", "n_valides",
              "n_agent_a_regles", "n_invalide", "n_sans_decision", "n_vide", "grappes_presentes",
              "indice_sens_partage", "grappe_majoritaire", "diversite_bits",
              "stabilite_individuelle", "n_comparables", "n_non_comparables"])
        ab_l = [{"configuration": a["configuration"], "graine": a["graine"], "run": a["run"],
                 "agent": a["agent"], "profil": a["profil"], "jour_abandon": a["jour_abandon"],
                 "reference_jour": (a["reference"] or {}).get("jour"),
                 "reference_grappe": (a["reference"] or {}).get("grappe"),
                 "k": e["k"], "etat": e["etat"], "raison": e.get("raison"),
                 "grappe": e.get("grappe"), "similarite": e.get("similarite")}
                for a in s["abandons"] for e in a["suivi"]]
        _csv(os.path.join(sortie, "sens_apres_abandon.csv"), ab_l,
             ["configuration", "graine", "run", "agent", "profil", "jour_abandon",
              "reference_jour", "reference_grappe", "k", "etat", "raison", "grappe", "similarite"])
        _csv(os.path.join(sortie, "sens_apres_abandon_resume.csv"),
             [{"configuration": cfg, **l} for cfg, ls in s["abandons_resume"].items() for l in ls],
             ["configuration", "k", "abandons", "meme_grappe", "autre_grappe", "manquant",
              "a_repris", "a_repris_avant", "fin_du_run", "sans_reference", "part_meme_grappe",
              "similarite_moyenne", "n_similarites"])
        if s["h5"]:
            _csv(os.path.join(sortie, "h5_similarites.csv"), s["h5"])
        trace = dict(s["trace"])
        aff = trace.pop("affectations")
        _json(os.path.join(sortie, "classement_sens.json"), trace)
        _csv(os.path.join(sortie, "affectations_sens.csv"), aff,
             ["run", "agent", "jour", "grappe", "texte"])
        infl = {x["run"]: x["resume"].get("influence") for _, x in sorted(par_run.items())}
        _json(os.path.join(sortie, "influence.json"), infl)
        ev = []
        for (cfg, g), x in sorted(par_run.items()):
            i = x["resume"].get("influence") or {}
            for role, suivi in [("figure", f) for f in i.get("figures") or []] + \
                               [("temoin", i.get("temoin"))]:
                if not suivi:
                    continue
                for e in suivi["evenements"]:
                    ev.append({"configuration": cfg, "graine": g, "run": x["run"], "role": role,
                               "agent": suivi["agent"], "type": e["type"], "jour": e["jour"],
                               "jour_final": e["jour_final"], "complet": e["complet"],
                               "groupe_initial": e["groupe"]["initial"],
                               "groupe_final": e["groupe"]["final"],
                               "groupe_variation": e["groupe"]["variation"],
                               "campus_initial": e["campus"]["initial"],
                               "campus_final": e["campus"]["final"],
                               "campus_variation": e["campus"]["variation"],
                               "note": e.get("note")})
        _csv(os.path.join(sortie, "influence_evenements.csv"), ev,
             ["configuration", "graine", "run", "role", "agent", "type", "jour", "jour_final",
              "complet", "groupe_initial", "groupe_final", "groupe_variation", "campus_initial",
              "campus_final", "campus_variation", "note"])
        _json(os.path.join(sortie, "fidelite_detail.json"),
              {x["run"]: x["fidelite_detail"] for _, x in sorted(par_run.items())})
        figures(s, c, os.path.join(sortie, "figures"))
    if s.get("predictions"):
        _csv(os.path.join(sortie, "predictions_comparaison.csv"), s["predictions"],
             ["configuration", "champ", "prediction", "forme", "statut", "moyenne_observee",
              "min_observe", "max_observe", "runs", "runs_sans_valeur", "ecart",
              "dans_intervalle", "observe", "accord"])
    rapport(s, c, sortie, statut)


def rapport(s, c, sortie, statut):
    L_ = [f"# Analyse de la campagne V2 : {statut}", "",
          f"Ecrit le {datetime.now():%d/%m/%Y a %H:%M}. Campagne : `{os.path.relpath(c['_chemin'], RACINE)}`.", ""]
    if c.get("_exploratoire"):
        L_ += [f"**{c['_exploratoire'].upper()}.** Rien ici ne teste une hypothese : aucune "
               "prediction n'a ete enregistree avant les runs, et une seule graine ne donne "
               "aucune variabilite entre runs. Les ecarts entre configurations sont des "
               "observations, a confirmer par une campagne avec predictions et plusieurs graines.", ""]
    if not s["complet"]:
        L_ += [f"**{PROVISOIRE}.** Les statistiques portent sur les runs valides disponibles ; "
               "le classement des sens changera quand des runs s'ajouteront. Aucun de ces "
               "chiffres n'est un resultat definitif.", ""]
    L_ += ["## Runs", "", "| Configuration | Graine | Statut | Run | Raisons (essais invalides) |",
           "|---|---|---|---|---|"]
    for (cfg, g), v in s["inventaire"].items():
        raisons = "; ".join(f"{e['run']} : {', '.join(e['raisons'])}" for e in v["essais"]
                            if not e["valide"])
        L_.append(f"| {cfg} | {g} | {v['statut']} | {v['run'] or '-'} | {raisons or '-'} |")
    graines_ok = sorted({g for (_, g) in s["valides"]})
    L_ += ["", f"Runs valides : {len(s['valides'])} sur {len(s['inventaire'])} ; graines "
           f"representees : {graines_ok or 'aucune'}.", ""]
    if "tableau" not in s:
        L_ += ["Aucun run valide : rien a analyser."]
    else:
        L_ += ["## Resultats par configuration", "",
               "Moyenne [min ; max] (n runs valides). `null` : jour du declin jamais atteint "
               "(compte entre parentheses). Jours numerotes comme les releves.", "",
               "| Indicateur | " + " | ".join(c["configurations"]) + " |",
               "|---|" + "---|" * len(c["configurations"])]
        for ind in INDICATEURS:
            cases = []
            for cfg in c["configurations"]:
                t = s["tableau"][cfg][ind]
                if t["n"] == 0:
                    cases.append(f"null (n = {t['n_null']})" if t["n_null"] else "-")
                else:
                    cases.append(f"{_fmt(t['moyenne'])} [{_fmt(t['min'])} ; {_fmt(t['max'])}] "
                                 f"(n = {t['n']}" + (f", null : {t['n_null']}" if t["n_null"] else "")
                                 + ")")
            L_.append(f"| {ind} | " + " | ".join(cases) + " |")
        n_cfg = {cfg: s["tableau"][cfg]["runs_valides"] for cfg in c["configurations"]}
        L_ += ["", "Runs valides par configuration : "
               + ", ".join(f"{k} {v}" for k, v in n_cfg.items())
               + (" : nombres differents, comparer seulement les ecarts apparies ci-dessous."
                  if len(set(n_cfg.values())) > 1 else "."), "",
               "## Comparaisons appariees par graine", "",
               "| Comparaison | Indicateur | Graines | Ecarts par graine | Ecart moyen | Paires |",
               "|---|---|---|---|---|---|"]
        for x in s["comparaisons"]:
            L_.append(f"| {x['comparaison']} ({x['variable']}) | {x['indicateur']} | "
                      f"{x['graines_appariees']} | {[_fmt(e) for e in x['ecarts_par_graine']]} | "
                      f"{_fmt(x['ecart_moyen'])} | {x['n_paires']} |")
        t = s["trace"]
        L_ += ["", "## Classement des sens (commun a tous les runs analyses)", "",
               f"- Modele : {t['modele_embeddings']} ; algorithme : {t['algorithme']}.",
               f"- Parametres : {t['parametres']} ; critere : {t['critere_nombre_de_groupes']}.",
               f"- Groupes : {t['nombre_de_groupes']} (structure "
               f"{'retenue' if t['structure_retenue'] else 'NON retenue : indices non interpretables'}) ;"
               f" silhouettes {t['silhouettes']}.",
               f"- Descriptions traitees : {t['descriptions_traitees']} ({t['textes_distincts']} "
               f"textes distincts) ; cases exclues : {t['cases_exclues']}.",
               "- Les cases exclues (agents a regles, pionnieres sans decision ce jour-la, "
               "decisions invalides) ne sont jamais une grappe : `sens_par_jour.csv` les compte "
               "jour par jour.", "",
               "## Sens apres abandon (par configuration, k jours apres l'abandon)", "",
               "| Configuration | k | Abandons | Meme grappe | Autre grappe | Manquant | "
               "Part meme grappe | Similarite moyenne |", "|---|---|---|---|---|---|---|---|"]
        for cfg, ls in s["abandons_resume"].items():
            for l in ls:
                L_.append(f"| {cfg} | {l['k']} | {l['abandons']} | {l.get('meme_grappe', 0)} | "
                          f"{l.get('autre_grappe', 0)} | {l.get('manquant', 0)} | "
                          f"{_fmt(l['part_meme_grappe'])} | {_fmt(l['similarite_moyenne'])} |")
    L_ += ["", "## Predictions (PREDICTIONS_V2.md, lu sans modification)", ""]
    if c.get("_exploratoire"):
        L_.append("Aucune : " + c["_exploratoire"] + ". PREDICTIONS_V2.md n'est ni lu ni rempli.")
    elif s.get("predictions_erreur"):
        L_.append(f"Predictions illisibles : {s['predictions_erreur']}")
    elif s.get("predictions"):
        L_ += ["| Configuration | Champ | Prediction | Mesure (moyenne [min ; max]) | Ecart |",
               "|---|---|---|---|---|"]
        for p in s["predictions"]:
            if p["statut"] != "comparee":
                L_.append(f"| {p['configuration']} | {p['champ']} | {p['prediction'] or '-'} | "
                          f"{p['statut']} | - |")
            elif "observe" in p:
                L_.append(f"| {p['configuration']} | {p['champ']} | {p['prediction']} | "
                          f"{p['observe']} | {'accord' if p['accord'] else 'desaccord'} |")
            else:
                L_.append(f"| {p['configuration']} | {p['champ']} | {p['prediction']} | "
                          f"{_fmt(p['moyenne_observee'])} [{_fmt(p['min_observe'])} ; "
                          f"{_fmt(p['max_observe'])}] | {_fmt(p['ecart'])} |")
    if "tableau" in s:
        L_ += ["", "## Figures", "", "`figures/1_adoption.png`, `2_indice_sens.png`, "
               "`3_adoption_et_sens.png`, `4_figure_populaire.png`, `5_temoin.png` ; "
               "les donnees de chaque figure sont dans les CSV a cote."]
    with open(os.path.join(sortie, "RAPPORT.md"), "x", encoding="utf-8") as f:
        f.write("\n".join(L_) + "\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--campagne", default=os.path.join(RACINE, "config", "campagne_v2.json"))
    p.add_argument("--predictions", default=os.path.join(RACINE, "PREDICTIONS_V2.md"))
    p.add_argument("--modele-embedding", default="bge-m3")
    p.add_argument("--annotateur", default="qwen2.5:7b")
    p.add_argument("--sans-etiquettes", action="store_true")
    p.add_argument("--juge", default=None,
                   help="modele du juge de fidelite a l'aveugle (defaut : aucun, attentes claires seulement)")
    p.add_argument("--permutations", type=int, default=1000)
    p.add_argument("--kmax", type=int, default=8)
    p.add_argument("--seuil-silhouette", type=float, default=0.25)
    p.add_argument("--sortie", default=None)
    p.add_argument("--exploratoire", action="store_true",
                   help="campagne lancee avec --exploratoire : mention au rapport et sur les "
                        "figures ; les predictions ne sont ni lues ni comparees")
    a = p.parse_args(argv)
    c = L.charger(a.campagne)
    if a.exploratoire:
        c["_exploratoire"] = L.mention_exploratoire(c["graines"])
        a.predictions = None
    sortie = a.sortie or os.path.join(RACINE, "resultats", "v2",
                                      f"analyse_{datetime.now():%Y%m%d_%H%M%S}")
    if os.path.exists(sortie):
        raise SystemExit(f"{sortie} existe deja : une analyse n'ecrase jamais une autre.")
    classer_sens.verifier_modele(a.modele_embedding)
    modele = info_modele(a.modele_embedding)
    annot = None if a.sans_etiquettes else classer_sens.annotateur_ollama(a.annotateur)
    juge = fidelite_roles.juge_ollama(a.juge) if a.juge else None
    s = analyser(c, classer_sens.plongeur_ollama(a.modele_embedding), modele, annot, juge,
                 a.permutations, a.kmax, a.seuil_silhouette, a.predictions)
    ecrire(s, c, sortie, modele)
    print(("Analyse complete" if s["complet"] else PROVISOIRE)
          + f" : {len(s['valides'])} run(s) valide(s) sur {len(s['inventaire'])}.")
    manquants = [f"{cfg}{g} ({v['statut']})" for (cfg, g), v in s["inventaire"].items()
                 if v["statut"] != "valide"]
    if manquants:
        print("Manquants ou invalides : " + ", ".join(manquants))
    print(f"Ecrit dans {sortie}")
    return s


if __name__ == "__main__":
    main()
