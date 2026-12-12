"""Phase 5 : transformation, evolution et declin, mesures sur la projection.

Module d'ANALYSE seule : il lit la projection (graphe_social.py), reutilise sans
les modifier reseaux.py et phenomenes.py, et n'ecrit que le fichier de sortie
demande (--sortie, creation exclusive). Ni moteur, ni embeddings, ni modele.

Les definitions sont dans documentation/phase5/INDICATEURS_P5.md ; ce module
les applique. Rappels :
  - les groupes sont FIXES et le reseau declare (reseau.v1) est STATIQUE : ce
    qui evolue, ce sont les sens declares et les INTERACTIONS ;
  - une transformation est un CHANGEMENT DE CATEGORIE (six categories), jamais
    une difference de texte ;
  - un signal (SEUILS) est une lecture conventionnelle, pas un test ; aucune
    inference n'est faite entre periodes d'un meme run (fenetres autocorrelees) ;
  - une baisse d'activite seule n'est pas un declin structurel.

    python3 transformation.py runs/p4_aa/p4_aa_n50_g900.jsonl
    python3 transformation.py JOURNAL --detail --sortie /tmp/p5.json
"""
import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict

import graphe_social as GS
import phenomenes as P
import reseaux as R

JOUR = 1440
TYPES = ("A_LU", "A_ENVOYE", "A_REPONDU", "A_OBSERVE", "A_VU_PORTER")
GENRES_CONTENU = ("message", "publication")

# Conventions de lecture fixees AVANT les tests (INDICATEURS_P5.md, section 7).
SEUILS = {
    "convergence_entropie": -0.5,       # bits, fin - debut
    "convergence_dominante": 0.6,       # part dominante au dernier jour
    "divergence_entropie": 0.5,         # bits, fin - debut
    "polarisation_exces": 0.2,          # exces de divergence entre groupes, dernier jour
    "polarisation_hausse": 0.3,         # bits, divergence brute fin - debut
    "polarisation_intra": 0.3,          # bits, entropie globale - intra-groupe, dernier jour
    "rupture_js": 0.3,                  # bits, JS entre deux jours consecutifs
    "baisse_activite": 0.7,             # activite fin <= 0.7 x debut
    "fragmentation_geante": -0.2,       # part geante, fin - debut
    "fragmentation_composantes": 1.0,   # composantes des actifs, fin - debut
    "hausse_isolement": 0.2,            # part d'isoles, fin - debut
    "perte_cohesion": -0.2,             # cohesion interne, fin - debut
}
SEUIL_SUIVI = 0.3                       # Jaccard, comme reseaux.suivre_communautes


# --------------------------------------------------------------------------
# Outils

def _moyenne(x):
    x = [v for v in x if v is not None]
    return sum(x) / len(x) if x else None


def _entropie(compte):
    n = sum(compte.values())
    if not n:
        return None
    return -sum(c / n * math.log2(c / n) for c in compte.values() if c) + 0.0


def _gini(valeurs):
    x = sorted(valeurs)
    n, s = len(x), sum(x)
    if n == 0 or s == 0:
        return None
    return 2 * sum((i + 1) * v for i, v in enumerate(x)) / (n * s) - (n + 1) / n


def _jaccard(a, b):
    if not a and not b:
        return None
    return len(a & b) / len(a | b)


def theil_sen(serie):
    """Mediane des pentes entre toutes les paires de points definis ; None si < 2."""
    pts = [(i, y) for i, y in enumerate(serie) if y is not None]
    pentes = [(y2 - y1) / (x2 - x1) for k, (x1, y1) in enumerate(pts) for x2, y2 in pts[k + 1:]]
    return P._mediane(pentes)


def tiers(serie):
    """Moyennes du premier et du dernier tiers, leur difference et la pente ;
    None sous 3 points definis."""
    x = [y for y in serie if y is not None]
    if len(x) < 3:
        return {"points": len(x), "debut": None, "fin": None, "difference": None,
                "pente_theil_sen": None}
    k = max(1, len(x) // 3)
    d, f = sum(x[:k]) / k, sum(x[-k:]) / k
    return {"points": len(x), "debut": d, "fin": f, "difference": f - d,
            "pente_theil_sen": theil_sen(serie)}


def _groupes(proj):
    return {n["id"]: n.get("groupe") for n in proj.noeuds.values()
            if n["genre"] == "agent" and not n.get("inconnu")}


def jours(proj):
    """Jours du run : ceux des decisions et ceux des interactions observees."""
    js = {t // JOUR for t, *_ in proj.etats if t is not None}
    b = R.bornes(proj)
    if b:
        js |= set(range(b[0], b[1] + 1))
    return list(range(min(js), max(js) + 1)) if js else []


def _valides(proj):
    return {seq: bool(v) for _, seq, _, _, _, v, _ in proj.etats}


# --------------------------------------------------------------------------
# A. Categories de sens

def etats_par_jour(proj, liste_jours):
    """jour -> agent -> (categorie, porte) a la fin du jour (derniere decision valide)."""
    tr = P.trajectoires(proj)
    r = {}
    for d in liste_jours:
        fin = (d + 1) * JOUR
        e = {}
        for a, traj in tr.items():
            der = None
            for x in traj:
                if x[0] >= fin:
                    break
                der = x
            if der is not None:
                e[a] = (der[3], der[2])
        r[d] = e
    return r


def series_sens(proj, tirages=199, graine=0, taille_min_groupe=2):
    """Par jour : repartition, entropie, dominante, JS avec la veille, taux de
    changement, divergence entre groupes, entropie intra-groupe."""
    lj = jours(proj)
    groupe = _groupes(proj)
    etats = etats_par_jour(proj, lj)
    serie, prec = [], None
    for d in lj:
        sens = {a: c for a, (c, _) in etats[d].items()}
        rep = Counter(sens.values())
        ligne = {"jour": d, "agents_avec_etat": len(sens), "repartition": dict(sorted(rep.items())),
                 "entropie": _entropie(rep)}
        if rep:
            dom = sorted(rep.items(), key=lambda x: (-x[1], x[0]))[0]
            ligne["dominante"], ligne["part_dominante"] = dom[0], dom[1] / len(sens)
        else:
            ligne["dominante"] = ligne["part_dominante"] = None
        if prec is not None and rep and prec[1]:
            ligne["js_veille"] = P._js(prec[1], rep)
            communs = [a for a in sens if a in prec[0]]
            ligne["taux_changement"] = (sum(sens[a] != prec[0][a] for a in communs) / len(communs)
                                        if communs else None)
        else:
            ligne["js_veille"] = ligne["taux_changement"] = None
        par = defaultdict(Counter)
        for a, c in sens.items():
            if groupe.get(a):
                par[groupe[a]][c] += 1
        gros = sorted(g for g, c in par.items() if sum(c.values()) >= taille_min_groupe)
        div = [P._js(par[x], par[y]) for i, x in enumerate(gros) for y in gros[i + 1:]]
        ligne["divergence_groupes"] = _moyenne(div)
        ligne["entropie_intra_groupe"] = _moyenne([_entropie(par[g]) for g in gros])
        ligne["repartition_par_groupe"] = {g: dict(sorted(par[g].items())) for g in sorted(par)}
        serie.append(ligne)
        prec = (sens, rep)
    nulle = None
    if lj and tirages:
        sens_fin = {a: c for a, (c, _) in etats[lj[-1]].items()}
        nulle = P.divergence_nulle(sens_fin, groupe, taille_min_groupe, tirages, graine)
    return {"serie": serie, "divergence_nulle_dernier_jour": nulle}


def episodes(proj):
    """Suites maximales de decisions valides de meme categorie, par agent.

    fin = veille du jour de la decision qui change de categorie, ou dernier
    jour du run si l'episode est en cours (sa duree n'est alors qu'une borne).
    """
    lj = jours(proj)
    dernier = lj[-1] if lj else None
    eps = []
    for a, traj in sorted(P.trajectoires(proj).items()):
        cur = None
        for t, _, _, c in traj:
            j = t // JOUR
            if cur is None:
                cur = [c, j]
            elif c != cur[0]:
                eps.append({"agent": a, "categorie": cur[0], "debut": cur[1], "fin": j - 1,
                            "duree": j - cur[1], "suivante": c, "en_cours": False})
                cur = [c, j]
        if cur is not None:
            eps.append({"agent": a, "categorie": cur[0], "debut": cur[1], "fin": dernier,
                        "duree": dernier - cur[1] + 1, "suivante": None, "en_cours": True})
    return eps


def resume_episodes(eps, lj):
    trans = Counter((e["categorie"], e["suivante"]) for e in eps if not e["en_cours"])
    par_cat = {}
    for c in sorted({e["categorie"] for e in eps}):
        finis = [e["duree"] for e in eps if e["categorie"] == c and not e["en_cours"]]
        par_cat[c] = {"episodes": sum(e["categorie"] == c for e in eps),
                      "abandons": len(finis), "persistance_mediane_jours": P._mediane(finis),
                      "en_cours": sum(e["categorie"] == c and e["en_cours"] for e in eps)}
    return {"episodes": len(eps), "abandons": sum(trans.values()),
            "transitions": {f"{a} -> {b}": n for (a, b), n in sorted(trans.items())},
            "par_categorie": par_cat}


def vie_categories(serie):
    """Premier et dernier jour ou une categorie est tenue ; disparue si tenue
    puis tenue par personne au dernier jour."""
    r = {}
    if not serie:
        return r
    cats = sorted({c for l in serie for c in l["repartition"]})
    for c in cats:
        tenue = [l["jour"] for l in serie if l["repartition"].get(c)]
        r[c] = {"premier_jour": tenue[0], "dernier_jour": tenue[-1],
                "jours_tenue": len(tenue), "disparue": not serie[-1]["repartition"].get(c)}
    return r


# --------------------------------------------------------------------------
# B. Information : transmissions et trajectoires

def contenus(proj):
    """seq -> contenu (message ou publication) : auteur, t_sim, categorie."""
    return {n["id"]: {"seq": n["id"], "genre": n["genre"], "auteur": n.get("auteur"),
                      "t_sim": n.get("t_sim"), "categorie": n.get("categorie"),
                      "ident": n.get("id_publication")}
            for n in proj.noeuds.values() if n["genre"] in GENRES_CONTENU}


def sens_percus(evenements):
    """seq d'une decision.v2 -> sens_percu (absent de la projection, lu dans le flux)."""
    return {e["seq"]: e.get("sens_percu") for e in evenements
            if e.get("schema") == "decision.v2" and e.get("sens_percu") is not None}


def transmissions(proj, percus=None):
    """Aretes SOURCE_DECLAREE dont la source est un contenu a categorie, rattachees
    a une decision VALIDE. Les observations n'ont pas de categorie : exclues.

    Le contenu est retrouve par son identifiant (id_source) : pour une source
    VUE, le ref_seq de l'arete est le seq de la perception, pas du contenu.

    nature : "fidele" (categorie du contenu = categorie de la decision) ;
    "appui_sens_percu" (elle differe, mais egale le sens_percu de la decision :
    en v2, decision.v2.sources cite aussi les sources du sens PERCU, ce n'est
    pas une transformation) ; "changement" sinon ; "inconnue" si le sens percu
    n'est pas connu (projection seule) et que les categories different."""
    valide = _valides(proj)
    par_ident = {c["ident"]: s for s, c in contenus(proj).items() if c["ident"] is not None}
    r = []
    for a in proj.liste_aretes():
        at = a["attributs"]
        if (a["type"] != "SOURCE_DECLAREE" or at.get("genre") not in GENRES_CONTENU
                or at.get("categorie") is None or not valide.get(a["seq"])):
            continue
        r.append({"t_sim": a["t_sim"], "jour": a["t_sim"] // JOUR, "seq_decision": a["seq"],
                  "de": a["de"], "vers": a["vers"],
                  "contenu": par_ident.get(at.get("id_source")),
                  "categorie_contenu": at["categorie"],
                  "categorie_decision": at.get("categorie_decision"),
                  "declarant": at.get("declarant"),
                  "sens_percu": None if percus is None else percus.get(a["seq"])})
        t = r[-1]
        if t["categorie_decision"] == t["categorie_contenu"]:
            t["nature"] = "fidele"
        elif percus is None:
            t["nature"] = "inconnue"
        elif t["sens_percu"] == t["categorie_contenu"]:
            t["nature"] = "appui_sens_percu"
        else:
            t["nature"] = "changement"
    return r


def resume_transmissions(trs, groupe, partition_de_jour=None):
    if not trs:
        return {"transmissions": 0, "fidelite": None, "natures": {}, "part_changements": None,
                "transformations": {},
                "part_intergroupe": None, "part_intercommunautes": None}
    fideles = sum(t["categorie_decision"] == t["categorie_contenu"] for t in trs)
    tf = Counter((t["categorie_contenu"], t["categorie_decision"]) for t in trs
                 if t["categorie_decision"] != t["categorie_contenu"])
    inter = [groupe.get(t["de"]) != groupe.get(t["vers"]) for t in trs
             if groupe.get(t["de"]) and groupe.get(t["vers"])]
    icom = []
    if partition_de_jour is not None:
        for t in trs:
            p = partition_de_jour(t["jour"])
            if p and t["de"] in p and t["vers"] in p:
                icom.append(p[t["de"]] != p[t["vers"]])
    nat = Counter(t["nature"] for t in trs)
    connus = len(trs) - nat["inconnue"]
    return {"transmissions": len(trs), "fidelite": fideles / len(trs),
            "natures": dict(sorted(nat.items())),
            "part_changements": nat["changement"] / connus if connus and not nat["inconnue"] else None,
            "transformations": {f"{a} -> {b}": n for (a, b), n in sorted(tf.items())},
            "part_intergroupe": sum(inter) / len(inter) if inter else None,
            "part_intercommunautes": sum(icom) / len(icom) if icom else None}


def trajectoire_information(proj, seq_contenu, trs=None, conts=None, fenetre_jours=P.FENETRE_JOURS,
                            dernier_jour=None):
    """Chemin d'un contenu : niveau 1 = decideurs qui le citent ; niveau k+1 =
    decideurs qui citent un contenu emis par un agent de niveau k APRES sa
    decision de niveau k. Jamais en remontant le temps ; un agent, une fois."""
    trs = transmissions(proj) if trs is None else trs
    conts = contenus(proj) if conts is None else conts
    if dernier_jour is None:
        lj = jours(proj)
        dernier_jour = lj[-1] if lj else None
    c0 = conts.get(seq_contenu)
    if c0 is None:
        return None
    par_contenu = defaultdict(list)
    for t in trs:
        par_contenu[t["contenu"]].append(t)
    par_auteur = defaultdict(list)
    for c in conts.values():
        par_auteur[c["auteur"]].append(c)
    atteints, niveaux = {c0["auteur"]: 0}, {}
    frontiere = [(c0["seq"], 0)]
    transfo, derive, derniere, changements, inconnues = 0, 0, None, 0, 0
    while frontiere:
        suivante = []
        for seq, k in sorted(frontiere):
            for t in sorted(par_contenu.get(seq, []), key=lambda x: (x["t_sim"], x["seq_decision"])):
                if t["vers"] in atteints:
                    continue
                atteints[t["vers"]] = k + 1
                niv = niveaux.setdefault(k + 1, {"agents": 0, "categories": Counter()})
                niv["agents"] += 1
                niv["categories"][t["categorie_decision"]] += 1
                transfo += t["categorie_decision"] != t["categorie_contenu"]
                changements += t["nature"] == "changement"
                inconnues += t["nature"] == "inconnue"
                derive += t["categorie_decision"] != c0["categorie"]
                derniere = t["jour"] if derniere is None else max(derniere, t["jour"])
                for c in par_auteur.get(t["vers"], []):
                    if c["seq"] > t["seq_decision"]:
                        suivante.append((c["seq"], k + 1))
        frontiere = suivante
    portee = len(atteints) - 1
    return {"contenu": seq_contenu, "auteur": c0["auteur"], "categorie": c0["categorie"],
            "jour": c0["t_sim"] // JOUR, "portee": portee,
            "profondeur": max(niveaux) if niveaux else 0,
            "niveaux": {k: {"agents": v["agents"], "categories": dict(sorted(v["categories"].items()))}
                        for k, v in sorted(niveaux.items())},
            "transformations": transfo,
            "changements_hors_sens_percu": None if inconnues else changements,
            "ecarts_a_l_origine": derive,
            "dernier_jour": derniere,
            "interrompue": (None if not portee or dernier_jour is None
                            else dernier_jour - derniere > fenetre_jours)}


def resume_informations(proj, trs, conts, dernier_jour, fenetre_jours=P.FENETRE_JOURS):
    reprises = sorted({t["contenu"] for t in trs})
    trajs = [trajectoire_information(proj, s, trs, conts, fenetre_jours, dernier_jour)
             for s in reprises if s in conts]
    trajs = [t for t in trajs if t]
    r = {"contenus": len(conts), "contenus_repris": len(trajs),
         "part_jamais_repris": (1 - len(trajs) / len(conts)) if conts else None}
    if trajs:
        r.update(portee_mediane=P._mediane([t["portee"] for t in trajs]),
                 portee_max=max(t["portee"] for t in trajs),
                 profondeur_max=max(t["profondeur"] for t in trajs),
                 part_profondeur_2_ou_plus=sum(t["profondeur"] >= 2 for t in trajs) / len(trajs),
                 part_transformees=sum(t["transformations"] > 0 for t in trajs) / len(trajs),
                 part_changees_hors_sens_percu=(
                     None if any(t["changements_hors_sens_percu"] is None for t in trajs)
                     else sum(t["changements_hors_sens_percu"] > 0 for t in trajs) / len(trajs)),
                 part_interrompues=sum(bool(t["interrompue"]) for t in trajs) / len(trajs))
        plus = sorted(trajs, key=lambda t: (-t["portee"], -t["profondeur"], t["contenu"]))[0]
        r["plus_large"] = plus
    return r


# --------------------------------------------------------------------------
# C. Structures d'interaction par fenetre

def interactions(proj, types=TYPES):
    """(t_sim, de, vers) des interactions observees entre agents connus, dans
    l'ordre de la projection (comme reseaux.graphe_agents)."""
    connus = set(proj.agents())
    return [(a["t_sim"], a["de"], a["vers"]) for a in proj.liste_aretes()
            if a["type"] in types and a["de"] in connus and a["vers"] in connus
            and a["t_sim"] is not None]


def fenetres(proj, largeur_jours=1):
    lj = jours(proj)
    if not lj:
        return []
    return [(j, min(j + largeur_jours, lj[-1] + 1)) for j in range(lj[0], lj[-1] + 1, largeur_jours)]


def _communautes(gu):
    lv = R.louvain(gu)
    if lv["partition"] is None:
        return [], None
    return [frozenset(c) for c in lv["communautes"] if len(c) >= 2], lv["modularite"]


def _cohesion(gu, comms):
    """Densite interne moyenne et conductance moyenne des communautes (>= 2)."""
    if not comms:
        return None, None
    deg = {u: sum(gu.succ[u].values()) for u in gu.noeuds}
    vol_tot = sum(deg.values())
    dens, cond = [], []
    for c in comms:
        internes = sum(1 for u in c for v in gu.succ[u] if v in c and u < v)
        dens.append(internes / (len(c) * (len(c) - 1) / 2))
        cut = sum(w for u in c for v, w in gu.succ[u].items() if v not in c)
        vol = sum(deg[u] for u in c)
        m = min(vol, vol_tot - vol)
        if m > 0:
            cond.append(cut / m)
        elif vol > 0:
            cond.append(0.0)
    return _moyenne(dens), _moyenne(cond)


def suivre(listes_comms, seuil=SEUIL_SUIVI):
    """Suivi avec identifiants persistants. continuation (1 <-> 1) : l'identifiant
    est garde ; fusion, scission, naissance : nouvel identifiant (parents notes)."""
    ids, prochains = [], 0
    etapes = []
    for i, comms in enumerate(listes_comms):
        courant = {}
        if i == 0:
            for c in comms:
                courant[c] = f"C{prochains}"
                prochains += 1
            ids.append(courant)
            continue
        avant = listes_comms[i - 1]
        lien = [(a, b) for a in avant for b in comms if len(a & b) / len(a | b) >= seuil]
        succ, pred = defaultdict(list), defaultdict(list)
        for a, b in lien:
            succ[a].append(b)
            pred[b].append(a)
        ev = Counter()
        detail = []
        for a in avant:
            if not succ[a]:
                ev["disparition"] += 1
                detail.append({"type": "disparition", "id": ids[i - 1][a], "taille": len(a)})
            elif len(succ[a]) > 1:
                ev["scission"] += 1
        for b in comms:
            ps = pred[b]
            if not ps:
                typ, parents = "naissance", []
            elif len(ps) == 1 and len(succ[ps[0]]) == 1:
                courant[b] = ids[i - 1][ps[0]]
                ev["continuation"] += 1
                continue
            elif len(ps) > 1:
                typ, parents = "fusion", sorted(ids[i - 1][a] for a in ps)
            else:
                typ, parents = "scission", [ids[i - 1][ps[0]]]
            if typ != "scission":
                ev[typ] += 1
            courant[b] = f"C{prochains}"
            prochains += 1
            detail.append({"type": typ, "id": courant[b], "parents": parents, "taille": len(b)})
        ids.append(courant)
        etapes.append({"fenetre": i, "evenements": dict(sorted(ev.items())),
                       "detail": sorted(detail, key=lambda x: (x["type"], x["id"]))})
    return ids, etapes


def structures(proj, largeur_jours=1, types=TYPES):
    """Indicateurs de structure par fenetre, suivi des communautes, relations."""
    agents = proj.agents()
    n = len(agents)
    groupe = _groupes(proj)
    fen = fenetres(proj, largeur_jours)
    inter = interactions(proj, types)
    lignes, comms_par_fen, paires_par_fen, graphes = [], [], [], []
    for debut, fin in fen:
        go = R.Graphe(agents, oriente=True)
        for t, de, vers in inter:
            if debut * JOUR <= t < fin * JOUR:
                go.ajouter(de, vers, 1.0)
        gu = go.non_oriente()
        st = R.structure(gu)
        comms, q = _communautes(gu)
        coh, cond = _cohesion(gu, comms)
        paires = {(u, v) for u, v, _ in gu.aretes()}
        actifs = st["noeuds"] - st["isoles"]
        par_groupe = {}
        for g in sorted({x for x in groupe.values() if x}):
            touche = interne = 0.0
            for u, v, w in gu.aretes():
                gu_, gv = groupe.get(u), groupe.get(v)
                if g in (gu_, gv):
                    touche += w
                    interne += w if gu_ == gv else 0.0
            par_groupe[g] = interne / touche if touche else None
        ligne = {"debut": debut, "fin": fin, "activite": st["poids_total"] + go.boucles,
                 "agents_actifs": actifs, "part_isoles": st["isoles"] / n if n else None,
                 "aretes": st["aretes"], "densite": st["densite"],
                 # Sans interaction, la forme du reseau n'est pas definie (None) :
                 # passer de 0 a 1 composante est une emergence, pas une fragmentation.
                 "composantes": st["composantes"] - st["isoles"] if st["aretes"] else None,
                 "part_geante": st["plus_grande_composante"] / n if st["aretes"] and n else None,
                 "modularite": q, "communautes": len(comms),
                 "cohesion_interne": coh, "conductance": cond,
                 "gini_influence": _gini([sum(go.succ[u].values()) for u in agents]),
                 "persistance_relations": (_jaccard(paires_par_fen[-1], paires)
                                           if paires_par_fen else None),
                 "part_interne_par_groupe": par_groupe}
        lignes.append(ligne)
        comms_par_fen.append(comms)
        paires_par_fen.append(paires)
        graphes.append(go)
    ids, etapes = suivre(comms_par_fen)
    # partitions et instabilite (1 - ARI) entre fenetres consecutives
    partitions = [{u: ids[i][c] for c in comms for u in c} for i, comms in enumerate(comms_par_fen)]
    for i, l in enumerate(lignes):
        l["communautes_suivies"] = sorted(
            ({"id": ids[i][c], "taille": len(c)} for c in comms_par_fen[i]), key=lambda x: x["id"])
        if i == 0:
            l["instabilite_ari"] = l["mobilite"] = None
            continue
        a, b = partitions[i - 1], partitions[i]
        cp = R.comparer_partitions(a, b) if a and b else {"ari": None}
        l["instabilite_ari"] = None if cp["ari"] is None else 1 - cp["ari"]
        continues = set(ids[i - 1][c] for c in comms_par_fen[i - 1]) & set(ids[i].values())
        suivis = [u for u in a if a[u] in continues and u in b]
        l["mobilite"] = sum(b[u] != a[u] for u in suivis) / len(suivis) if suivis else None
    # trajectoires des communautes suivies
    traj_comm = defaultdict(list)
    for i, comms in enumerate(comms_par_fen):
        for c in comms:
            gu = graphes[i].non_oriente()
            dens, _ = _cohesion(gu, [c])
            traj_comm[ids[i][c]].append({"fenetre": i, "taille": len(c), "cohesion_interne": dens})
    # relations
    presence = defaultdict(list)
    for i, ps in enumerate(paires_par_fen):
        for p in ps:
            presence[p].append(i)
    k = max(1, len(fen) // 3)
    rel = []
    for p, idx in sorted(presence.items()):
        long, cur = 1, 1
        for x, y in zip(idx, idx[1:]):
            cur = cur + 1 if y == x + 1 else 1
            long = max(long, cur)
        rel.append({"paire": list(p), "premiere": idx[0], "derniere": idx[-1],
                    "fenetres": len(idx), "plus_longue_presence": long,
                    "perdue": (len(fen) >= 3 and idx[0] < k and idx[-1] < len(fen) - k)})
    debut_actives = [r for r in rel if r["premiere"] < k] if len(fen) >= 3 else []
    resume_rel = {"paires": len(rel),
                  "presence_mediane": P._mediane([r["fenetres"] for r in rel]),
                  "plus_longue_presence_max": max((r["plus_longue_presence"] for r in rel), default=None),
                  "part_durables": (sum(r["fenetres"] * 2 >= len(fen) for r in rel) / len(rel)
                                    if rel else None),
                  "part_perdues": (sum(r["perdue"] for r in debut_actives) / len(debut_actives)
                                   if debut_actives else None)}
    return {"fenetres": lignes, "suivi": etapes, "partitions": partitions,
            "trajectoires_communautes": dict(sorted(traj_comm.items(),
                                                    key=lambda x: int(x[0][1:]))),
            "relations": resume_rel, "relations_detail": rel, "graphes": graphes}


# --------------------------------------------------------------------------
# D. Stabilite, declin et signaux

INDICATEURS_STRUCTURE = ("activite", "agents_actifs", "part_isoles", "densite", "composantes",
                         "part_geante", "modularite", "communautes", "cohesion_interne",
                         "conductance", "gini_influence", "persistance_relations",
                         "instabilite_ari", "mobilite")
INDICATEURS_SENS = ("entropie", "part_dominante", "js_veille", "taux_changement",
                    "divergence_groupes", "entropie_intra_groupe")


def stabilite(sens, struct):
    r = {"sens": {k: tiers([l[k] for l in sens["serie"]]) for k in INDICATEURS_SENS},
         "structure": {k: tiers([l[k] for l in struct["fenetres"]]) for k in INDICATEURS_STRUCTURE}}
    ev = Counter()
    for e in struct["suivi"]:
        ev.update({k: v for k, v in e["evenements"].items() if k != "continuation"})
    r["evenements_communautes_hors_continuation"] = dict(sorted(ev.items()))
    return r


def signaux(sens, struct, stab, seuils=SEUILS):
    """Lectures conventionnelles (pas des tests) ; None quand non defini."""
    s = seuils
    ss, st = stab["sens"], stab["structure"]
    serie = sens["serie"]
    der = serie[-1] if serie else {}

    def diff(bloc, k):
        return bloc[k]["difference"]

    def cmp(x, op, seuil):
        if x is None:
            return None
        return x <= seuil if op == "<=" else x >= seuil

    d_ent = diff(ss, "entropie")
    conv = cmp(d_ent, "<=", s["convergence_entropie"])
    if conv is not None and der.get("part_dominante") is not None:
        conv = conv and der["part_dominante"] >= s["convergence_dominante"]
    nulle = sens.get("divergence_nulle_dernier_jour") or {}
    pol = None
    if (nulle.get("exces") is not None and diff(ss, "divergence_groupes") is not None
            and der.get("entropie") is not None and der.get("entropie_intra_groupe") is not None):
        pol = (nulle["exces"] >= s["polarisation_exces"]
               and diff(ss, "divergence_groupes") >= s["polarisation_hausse"]
               and der["entropie_intra_groupe"] <= der["entropie"] - s["polarisation_intra"])
    jours_rupture = [l["jour"] for l in serie if l["js_veille"] is not None
                     and l["js_veille"] >= s["rupture_js"]]
    act = st["activite"]
    # Sans activite au debut, il n'y a rien a perdre : non defini.
    baisse = (None if not act["debut"] else act["fin"] <= s["baisse_activite"] * act["debut"])
    frag_g = cmp(diff(st, "part_geante"), "<=", s["fragmentation_geante"])
    frag_c = cmp(diff(st, "composantes"), ">=", s["fragmentation_composantes"])
    frag = None if frag_g is None and frag_c is None else bool(frag_g) or bool(frag_c)
    iso = cmp(diff(st, "part_isoles"), ">=", s["hausse_isolement"])
    coh = cmp(diff(st, "cohesion_interne"), "<=", s["perte_cohesion"])
    parts = [x for x in (frag, iso, coh) if x is not None]
    declin = any(parts) if parts else None
    return {"convergence": conv,
            "divergence_sens": cmp(d_ent, ">=", s["divergence_entropie"]),
            "polarisation": pol,
            "rupture": (None if len(serie) < 2 else bool(jours_rupture)),
            "jours_rupture": jours_rupture,
            "baisse_activite": baisse, "fragmentation": frag, "hausse_isolement": iso,
            "perte_cohesion": coh, "declin_structurel": declin,
            "baisse_activite_seule": (None if baisse is None or declin is None
                                      else baisse and not declin)}


# --------------------------------------------------------------------------
# E. Trajectoires

def trajectoires_agents(proj, struct, largeur_jours=1):
    """agent -> par fenetre : categorie et port a la fin, interactions entrantes
    et sortantes, communaute suivie (None hors communaute), isole."""
    fen = [(l["debut"], l["fin"]) for l in struct["fenetres"]]
    etats = etats_par_jour(proj, [f - 1 for _, f in fen])
    r = {}
    for a in proj.agents():
        lignes = []
        for i, (debut, fin) in enumerate(fen):
            g = struct["graphes"][i]
            e = etats[fin - 1].get(a)
            sortant, entrant = sum(g.succ[a].values()), sum(g.pred[a].values())
            lignes.append({"fenetre": i, "debut": debut,
                           "categorie": e[0] if e else None, "porte": e[1] if e else None,
                           "sortant": sortant, "entrant": entrant,
                           "communaute": struct["partitions"][i].get(a),
                           "isole": sortant + entrant == 0})
        r[a] = lignes
    return r


def trajectoires_groupes(sens, struct):
    grp = sorted({g for l in sens["serie"] for g in l["repartition_par_groupe"]}
                 | {g for l in struct["fenetres"] for g in l["part_interne_par_groupe"]})
    r = {}
    for g in grp:
        r[g] = {"sens": [{"jour": l["jour"],
                          "repartition": l["repartition_par_groupe"].get(g, {}),
                          "entropie": _entropie(Counter(l["repartition_par_groupe"].get(g, {})))}
                         for l in sens["serie"]],
                "part_interne": [l["part_interne_par_groupe"].get(g) for l in struct["fenetres"]]}
    return r


def comparer_periodes(serie, cle, a, b):
    """Moyennes de deux intervalles [i, j) d'une serie et leur difference :
    DESCRIPTIF seulement (fenetres d'un meme run autocorrelees, aucun test)."""
    ma = _moyenne([l[cle] for l in serie[a[0]:a[1]]])
    mb = _moyenne([l[cle] for l in serie[b[0]:b[1]]])
    return {"indicateur": cle, "periode_a": list(a), "periode_b": list(b), "moyenne_a": ma,
            "moyenne_b": mb, "difference": None if ma is None or mb is None else mb - ma,
            "statut": "descriptif"}


# --------------------------------------------------------------------------
# Analyse d'un run

def analyser_projection(proj, largeur_jours=1, types=TYPES, tirages=199, graine=0,
                        seuils=SEUILS, detail=False, percus=None):
    groupe = _groupes(proj)
    lj = jours(proj)
    sens = series_sens(proj, tirages, graine)
    eps = episodes(proj)
    struct = structures(proj, largeur_jours, types)
    fen = struct["fenetres"]

    def partition_de_jour(j):
        if not fen:
            return None
        i = (j - fen[0]["debut"]) // largeur_jours
        return struct["partitions"][i] if 0 <= i < len(fen) else None

    trs = transmissions(proj, percus)
    conts = contenus(proj)
    stab = stabilite(sens, struct)
    r = {"run": proj.run, "agents": len(proj.agents()),
         "jours": [lj[0], lj[-1]] if lj else None,
         "parametres": {"largeur_jours": largeur_jours, "types": list(types),
                        "tirages_nul": tirages, "graine": graine, "seuils": dict(seuils),
                        "seuil_suivi": SEUIL_SUIVI},
         "sens": {"serie": [{k: v for k, v in l.items() if k != "repartition_par_groupe"}
                            for l in sens["serie"]],
                  "divergence_nulle_dernier_jour": sens["divergence_nulle_dernier_jour"],
                  "episodes": resume_episodes(eps, lj), "vie_categories": vie_categories(sens["serie"])},
         "information": {"transmissions": resume_transmissions(trs, groupe, partition_de_jour),
                         "trajectoires": resume_informations(proj, trs, conts,
                                                             lj[-1] if lj else None)},
         "structure": {"fenetres": [{k: v for k, v in l.items()} for l in fen],
                       "suivi": struct["suivi"],
                       "trajectoires_communautes": struct["trajectoires_communautes"],
                       "relations": struct["relations"]},
         "stabilite": stab,
         "signaux": signaux(sens, struct, stab, seuils)}
    if detail:
        r["detail"] = {"episodes": eps, "transmissions": trs,
                       "agents": trajectoires_agents(proj, struct, largeur_jours),
                       "groupes": trajectoires_groupes(sens, struct),
                       "relations": struct["relations_detail"]}
    return r


def analyser_evenements(evenements, run=None, **kw):
    """Projection d'un flux (seq obligatoires) et sens percus lus dans le meme flux."""
    return analyser_projection(GS.projeter(evenements, run), percus=sens_percus(evenements), **kw)


def analyser_journal(chemin, **kw):
    """Lecture seule : projection du journal et sens percus des decisions v2."""
    evts = list(GS.J.lire(chemin))
    proj = GS.projeter_journal(chemin)
    return analyser_projection(proj, percus=sens_percus(evts), **kw)


def _texte(r):
    s = r["signaux"]
    st = r["stabilite"]["structure"]
    lignes = [f"run {r['run']} : {r['agents']} agents, jours {r['jours']}"]
    for k in ("activite", "part_geante", "part_isoles", "cohesion_interne", "communautes",
              "instabilite_ari"):
        t = st[k]
        if t["debut"] is not None:
            lignes.append(f"  {k:<22} debut {t['debut']:.3f}  fin {t['fin']:.3f}  "
                          f"pente {t['pente_theil_sen']:.4f}")
    tr = r["information"]["transmissions"]
    lignes.append(f"  transmissions {tr['transmissions']}, fidelite {tr['fidelite']}")
    lignes.append("  signaux : " + ", ".join(f"{k}={v}" for k, v in s.items() if k != "jours_rupture"))
    return "\n".join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("journal")
    ap.add_argument("--largeur", type=int, default=1, help="largeur des fenetres en jours")
    ap.add_argument("--types", nargs="+", default=list(TYPES))
    ap.add_argument("--tirages", type=int, default=199, help="modele nul de divergence")
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--detail", action="store_true", help="trajectoires par agent, groupe, relation")
    ap.add_argument("--sortie", help="fichier JSON a CREER (jamais ecrase)")
    a = ap.parse_args(argv)
    r = analyser_journal(a.journal, largeur_jours=a.largeur, types=tuple(a.types),
                         tirages=a.tirages, graine=a.graine, detail=a.detail)
    if a.sortie:
        with open(a.sortie, "x", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True, default=str)
            f.write("\n")
    print(_texte(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
