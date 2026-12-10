"""Phase 4.3 : phenomenes collectifs, mesures sur la projection (graphe_social.py).

Aucune fonction ici ne conclut a une causalite. Chaque phenomene est decoupe en
niveaux de preuve distincts, jamais fondus :

  exposition    l'agent a RECU un contenu (lecture, replique, observation) qui
                porte la valeur, dans la fenetre precedant sa decision ;
  adoption      sa decision valide prend la valeur, alors que sa decision valide
                precedente ne l'avait pas (une decision en incident est une
                valeur manquante : l'agent garde son etat, il ne choisit pas) ;
  attribution   le moteur A REGLES cite lui-meme, dans decision.v2.sources, un
                contenu qui porte la valeur : c'est son mecanisme, connu par
                construction, pas une decouverte de l'analyse ;
  association   l'adoption est plus frequente apres exposition que sans : une
                association temporelle, avec ses facteurs de confusion
                (homophilie, exposition commune au campus, profil) ;
  causalite     seulement par contraste experimental (ombres, conditions
                tirees au hasard, interventions) : voir
                documentation/phase4/PROTOCOLE_EXPERIMENTAL.md.

Une lecture n'est pas une adhesion ; une transmission n'est pas une croyance.

Exposition MESURABLE : seulement si une perception de l'agent est ecrite au pas
de sa decision. En v1, un agent a regles n'ecrit aucune perception : ce qu'il a
recu n'est pas connu, et son adoption n'est ni exposee ni non exposee (None).
Elle sort des parts d'exposition et de l'association.

Valeurs suivies : un sens (categorie de decision) ou le ruban (porte = vrai).
Sens porte par un contenu :
  v2  la categorie ecrite dans publication.v2 et replique.v1 ;
  v1  publication.v1 n'a pas de categorie : on prend la categorie DECLAREE par
      l'auteur a sa decision du meme pas. C'est une jointure, marquee
      "categorie_auteur" ; le texte lui-meme n'est pas interprete.
"""
import math
import random
from collections import Counter, defaultdict

import reseaux as R
import statistiques as S

JOUR = 1440
FENETRE_JOURS = 3      # fenetre de perception du moteur v2 (ephemere/campus.py)
RUBAN = "ruban"


# --------------------------------------------------------------------------
# Etats declares

def trajectoires(proj):
    """agent -> [(t_sim, seq, porte, categorie)] des seules decisions VALIDES."""
    tr = defaultdict(list)
    for t, seq, agent, porte, cat, valide, _ in proj.etats:
        if valide:
            tr[agent].append((t, seq, porte, cat))
    for a in tr:
        tr[a].sort(key=lambda x: (x[0], x[1]))
    return tr


def _avant(traj, seq):
    """Derniere decision valide de seq strictement inferieur, ou None."""
    dernier = None
    for x in traj:
        if x[1] >= seq:
            break
        dernier = x
    return dernier


def etat_au(proj, t_fin):
    """Sens et ruban DECLARES de chaque agent a la fin de [.., t_fin) : derniere
    decision valide. Un agent sans decision valide n'a pas d'etat (None)."""
    r = {}
    for a, traj in trajectoires(proj).items():
        d = [x for x in traj if x[0] < t_fin]
        if d:
            r[a] = {"porte": d[-1][2], "categorie": d[-1][3]}
    return r


def _categorie_contenus(proj):
    """seq d'une publication ou d'un message -> (categorie, origine)."""
    tr = trajectoires(proj)
    r = {}
    for n in proj.noeuds.values():
        if n["genre"] not in ("publication", "message"):
            continue
        if n.get("categorie") is not None:
            r[n["id"]] = (n["categorie"], "ecrite")
            continue
        d = None
        for x in tr.get(n.get("auteur"), []):
            if x[0] <= n["t_sim"] and x[1] < n["id"]:
                d = x
        r[n["id"]] = (d[3], "categorie_auteur") if d else (None, "inconnue")
    return r


def expositions(proj, valeur):
    """agent -> [(t_sim, de, genre, origine)] : chaque reception d'un contenu
    portant la valeur (un sens, ou RUBAN pour une personne vue le portant)."""
    r = defaultdict(list)
    if valeur == RUBAN:
        for a in proj.aretes.values():
            if a["type"] in ("A_OBSERVE", "A_VU_PORTER") and a["attributs"].get("porte"):
                r[a["vers"]].append((a["t_sim"], a["de"], "observation", "observee"))
        for a in r:
            r[a].sort(key=lambda x: (x[0], str(x[1])))
        return r
    cats = _categorie_contenus(proj)
    for a in proj.aretes.values():
        if a["type"] == "A_LU" and a["ref_seq"] in cats:
            c, origine = cats[a["ref_seq"]]
            if c == valeur:
                r[a["vers"]].append((a["t_sim"], a["de"], "lecture", origine))
        elif a["type"] == "A_REPONDU" and a["attributs"].get("categorie") == valeur:
            r[a["vers"]].append((a["t_sim"], a["de"], "replique", "ecrite"))
    for a in r:
        r[a].sort(key=lambda x: (x[0], str(x[1])))
    return r


def _soutient(arete, valeur):
    """Une source declaree soutient-elle l'adoption de cette valeur ?

    Un contenu dont la categorie est la valeur ; ou, pour ringard, une
    observation (regle 3 : les porteurs repoussoirs). decision.v2.sources
    melange les sources du sens percu et du sens personnel : une source de meme
    categorie peut appuyer le sens percu ; cette limite est documentee.
    """
    at = arete["attributs"]
    return at.get("categorie") == valeur or (valeur == "ringard" and at.get("genre") == "observation")


# --------------------------------------------------------------------------
# A. Diffusion et B. influence

def adoptions(proj, valeur, fenetre_jours=FENETRE_JOURS):
    """Les adoptions de la valeur, chacune avec ses niveaux de preuve."""
    tr = trajectoires(proj)
    initial = {n["id"]: n.get("porte_initial") for n in proj.noeuds.values()
               if n["genre"] == "agent"}
    expo = expositions(proj, valeur)
    sources = defaultdict(list)
    for a in proj.aretes.values():
        if a["type"] == "SOURCE_DECLAREE":
            sources[a["seq"]].append(a)
    lignes = []
    for agent, traj in sorted(tr.items()):
        prec = None
        for t, seq, porte, cat in traj:
            tient = porte if valeur == RUBAN else cat == valeur
            if prec is None:
                avant = initial.get(agent) if valeur == RUBAN else None
            else:
                avant = prec[2] if valeur == RUBAN else prec[3] == valeur
            prec = (t, seq, porte, cat)
            if not tient or avant is None or avant:
                continue
            vus = [e for e in expo.get(agent, []) if t - fenetre_jours * JOUR < e[0] <= t]
            attrib = [s for s in sources.get(seq, []) if _soutient(s, valeur)]
            mesurable = (agent, t) in proj.perceptions
            lignes.append({
                "agent": agent, "t_sim": t, "seq": seq, "jour": t // JOUR,
                "exposition_mesurable": mesurable,
                "exposee": bool(vus) if mesurable or vus else None,
                "expositeurs": sorted({str(e[1]) for e in vus if e[1]}),
                "premiere_exposition": vus[0][0] if vus else None,
                "origines_exposition": sorted({e[3] for e in vus}),
                "attribuee": bool(attrib), "parents_declares": sorted({s["de"] for s in attrib}),
            })
    return lignes


def attribution_intergroupe(proj, valeurs=("ringard", "cercle_creatif"),
                            fenetre_jours=FENETRE_JOURS):
    """Part des adoptions ATTRIBUEES dont une source soutenante vient d'un autre groupe.

    Niveau de preuve : attribution par le moteur (decision.v2.sources), jamais
    une influence inferee. Une adoption est intergroupe si au moins une source
    qui la soutient (_soutient) a un emetteur d'un autre groupe que l'adoptant ;
    une source sans emetteur connu ou sans groupe (injection) n'est pas comptee
    comme intergroupe. Denominateur : les adoptions attribuees ; None s'il est nul.
    """
    groupe = {n["id"]: n.get("groupe") for n in proj.noeuds.values() if n["genre"] == "agent"}
    sources = defaultdict(list)
    for a in proj.aretes.values():
        if a["type"] == "SOURCE_DECLAREE":
            sources[a["seq"]].append(a)
    total, inter = 0, 0
    par_valeur, par_genre = {}, Counter()
    for valeur in valeurs:
        n_v, i_v = 0, 0
        for l in adoptions(proj, valeur, fenetre_jours):
            if not l["attribuee"]:
                continue
            g_ad = groupe.get(l["agent"])
            dehors = [s for s in sources.get(l["seq"], []) if _soutient(s, valeur)
                      and g_ad is not None and groupe.get(s["de"]) is not None
                      and groupe.get(s["de"]) != g_ad]
            n_v += 1
            if dehors:
                i_v += 1
                for genre in sorted({s["attributs"].get("genre") for s in dehors}):
                    par_genre[genre] += 1
        par_valeur[valeur] = {"attribuees": n_v, "intergroupes": i_v,
                              "part": i_v / n_v if n_v else None}
        total += n_v
        inter += i_v
    return {"valeurs": list(valeurs), "attribuees": total, "intergroupes": inter,
            "part": inter / total if total else None, "par_valeur": par_valeur,
            "par_genre": dict(par_genre)}


def _profondeurs(lignes, cle_parents, cle_sortie):
    """Profondeur de cascade : 1 + celle du parent a sa derniere adoption anterieure ;
    un parent qui tenait deja la valeur sans adoption observee est une racine (0)."""
    par_agent = defaultdict(list)
    prof = {}
    for i, l in enumerate(sorted(lignes, key=lambda x: (x["t_sim"], x["seq"]))):
        d = 0
        for p in l[cle_parents]:
            ant = [(t, s, k) for (t, s, k) in par_agent[p] if (t, s) < (l["t_sim"], l["seq"])]
            d = max(d, 1 + (prof[ant[-1][2]] if ant else 0))
        prof[i] = d
        par_agent[l["agent"]].append((l["t_sim"], l["seq"], i))
        l[cle_sortie] = d
    return lignes


def diffusion(proj, valeur, fenetre_jours=FENETRE_JOURS):
    """Diffusion d'une valeur : portee, profondeur, delais, vitesse, chemins.

    Deux cascades, jamais confondues : par EXPOSITION (qui a recu la valeur
    avant d'adopter) et par ATTRIBUTION du moteur (runs a regles v2).
    """
    lignes = adoptions(proj, valeur, fenetre_jours)
    expo = expositions(proj, valeur)
    _profondeurs(lignes, "expositeurs", "profondeur_exposition")
    _profondeurs(lignes, "parents_declares", "profondeur_attribuee")
    par_jour = Counter(l["jour"] for l in lignes)
    total = len(lignes)
    t50 = None
    if total:
        cumul = 0
        for j in sorted(par_jour):
            cumul += par_jour[j]
            if cumul >= total / 2:
                t50 = j
                break
    delais = [(l["t_sim"] - l["premiere_exposition"]) / JOUR for l in lignes if l["exposee"]]
    chemins = Counter()
    for l in lignes:
        for p in l["parents_declares"]:
            chemins[(p, l["agent"])] += 1
    return {
        "valeur": valeur, "fenetre_jours": fenetre_jours,
        "agents_exposes": len([a for a, e in expo.items() if e]),
        "adoptions": total,
        "adoptions_exposition_mesurable": sum(l["exposee"] is not None for l in lignes),
        "adoptions_exposees": sum(l["exposee"] is True for l in lignes),
        "adoptions_attribuees": sum(l["attribuee"] for l in lignes),
        "adoptions_sans_exposition": sum(l["exposee"] is False for l in lignes),
        "adoptions_non_mesurables": sum(l["exposee"] is None for l in lignes),
        "agents_adoptants": len({l["agent"] for l in lignes}),
        "profondeur_max_exposition": max((l["profondeur_exposition"] for l in lignes), default=0),
        "profondeur_max_attribuee": max((l["profondeur_attribuee"] for l in lignes), default=0),
        "delai_median_jours": _mediane(delais),
        "adoptions_par_jour": dict(sorted(par_jour.items())),
        "jour_mi_diffusion": t50,
        "aretes_attribuees": len(chemins),
        "lignes": lignes,
    }


def _mediane(x):
    if not x:
        return None
    x = sorted(x)
    n = len(x)
    return x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2


def association(proj, valeur, fenetre_jours=FENETRE_JOURS, tirages=2000, graine=0):
    """Adoption apres exposition contre adoption sans exposition, par decision.

    Unite d'observation : une decision valide d'un agent qui ne tenait pas la
    valeur, et dont la perception est ecrite (exposition mesurable) ; unite de tirage du bootstrap : l'AGENT (ses decisions sont liees).
    C'est une association temporelle, pas un effet causal.
    """
    tr = trajectoires(proj)
    expo = expositions(proj, valeur)
    initial = {n["id"]: n.get("porte_initial") for n in proj.noeuds.values()
               if n["genre"] == "agent"}
    par_agent = defaultdict(list)          # agent -> [(expose, adopte)]
    for agent, traj in tr.items():
        prec = None
        for t, seq, porte, cat in traj:
            if prec is None:
                avant = initial.get(agent) if valeur == RUBAN else None
            else:
                avant = prec[2] if valeur == RUBAN else prec[3] == valeur
            tient = porte if valeur == RUBAN else cat == valeur
            prec = (t, seq, porte, cat)
            if avant is None or avant or (agent, t) not in proj.perceptions:
                continue
            e = any(t - fenetre_jours * JOUR < x[0] <= t for x in expo.get(agent, []))
            par_agent[agent].append((e, bool(tient)))

    def difference(agents):
        n = Counter()
        for a in agents:
            for e, ad in par_agent[a]:
                n[(e, ad)] += 1
        ne, nn = n[(True, True)] + n[(True, False)], n[(False, True)] + n[(False, False)]
        if ne == 0 or nn == 0:
            return None
        return n[(True, True)] / ne - n[(False, True)] / nn

    agents = sorted(par_agent)
    tout = Counter((e, ad) for a in agents for e, ad in par_agent[a])
    ne, nn = tout[(True, True)] + tout[(True, False)], tout[(False, True)] + tout[(False, False)]
    r = {"valeur": valeur, "fenetre_jours": fenetre_jours, "agents": len(agents),
         "decisions": ne + nn, "exposees": ne, "non_exposees": nn,
         "p_adoption_exposees": tout[(True, True)] / ne if ne else None,
         "p_adoption_non_exposees": tout[(False, True)] / nn if nn else None,
         "interpretation": "association temporelle ; confusion possible (homophilie, campus, "
                           "profil) ; pas un effet causal"}
    if agents:
        b = S.bootstrap_grappes(agents, difference, tirages=tirages, graine=graine)
        r["difference"] = b["estimation"]
        r["intervalle_95"] = b["intervalle"]
        r["tirages_valides"] = b["tirages_valides"]
    return r


# --------------------------------------------------------------------------
# C. Polarisation

def _js(p, q):
    """Divergence de Jensen-Shannon en bits (0 = memes distributions, 1 = disjointes)."""
    cles = set(p) | set(q)
    sp, sq = sum(p.values()), sum(q.values())
    pp = {k: p.get(k, 0) / sp for k in cles}
    qq = {k: q.get(k, 0) / sq for k in cles}
    m = {k: (pp[k] + qq[k]) / 2 for k in cles}

    def kl(a):
        return sum(a[k] * math.log2(a[k] / m[k]) for k in cles if a[k] > 0)

    return (kl(pp) + kl(qq)) / 2


def ei_index(g, groupe):
    """Indice E-I de Krackhardt : (externes - internes) / total, -1 = tout interne."""
    e = i = 0
    for u, v, w in g.aretes():
        if groupe.get(u) is None or groupe.get(v) is None:
            continue
        if groupe[u] == groupe[v]:
            i += w
        else:
            e += w
    return (e - i) / (e + i) if e + i else None


def assortativite_nulle(g, attribut, tirages=999, graine=0):
    """Assortativite observee et p d'une permutation des etiquettes entre agents
    (distribution des etiquettes et graphe gardes)."""
    obs = R.assortativite(g, attribut)
    if obs is None:
        return {"observee": None, "p": None}
    cles = sorted(k for k, v in attribut.items() if v is not None)
    vals = [attribut[k] for k in cles]
    rng = random.Random(graine)
    au_moins = 0
    for _ in range(tirages):
        rng.shuffle(vals)
        r = R.assortativite(g, dict(zip(cles, vals)))
        au_moins += r is not None and r >= obs - 1e-12
    return {"observee": obs, "p": (1 + au_moins) / (1 + tirages), "tirages": tirages}


def divergence_nulle(sens, groupe, taille_min_groupe=2, tirages=199, graine=0):
    """Divergence JS moyenne entre groupes, observee et sous permutation des
    agents entre groupes (tailles des groupes et sens gardes). La divergence de
    distributions empiriques est biaisee vers le haut quand les groupes sont
    petits : seul l'exces sur le hasard se lit comme une separation."""
    def moyenne(affectation):
        par = defaultdict(Counter)
        for a, c in sens.items():
            if affectation.get(a):
                par[affectation[a]][c] += 1
        gros = sorted(g for g, c in par.items() if sum(c.values()) >= taille_min_groupe)
        d = [_js(par[x], par[y]) for i, x in enumerate(gros) for y in gros[i + 1:]]
        return sum(d) / len(d) if d else None

    obs = moyenne(groupe)
    if obs is None:
        return {"observee": None}
    agents = sorted(a for a in sens if groupe.get(a))
    etiquettes = [groupe[a] for a in agents]
    rng = random.Random(graine)
    nuls = []
    for _ in range(tirages):
        rng.shuffle(etiquettes)
        nuls.append(moyenne(dict(zip(agents, etiquettes))))
    moy = sum(nuls) / len(nuls)
    return {"observee": obs, "hasard_moyenne": moy, "exces": obs - moy,
            "p": (1 + sum(x >= obs - 1e-12 for x in nuls)) / (1 + tirages), "tirages": tirages}


def polarisation(proj, types=("A_LU", "A_ENVOYE", "A_REPONDU"), largeur_jours=1,
                 taille_min_groupe=2, tirages=0):
    """Par jour : repartition des sens par groupe, divergence entre groupes,
    assortativite du sens (reseau declare CONNAIT s'il existe, sinon les
    interactions de la fenetre) et indice E-I des interactions par groupe.

    Le sens est NOMINAL (six categories sans axe) : il n'y a pas d'opinion
    gauche-droite a ecarter, seulement des categories qui se regroupent ou non.
    """
    groupe = {n["id"]: n.get("groupe") for n in proj.noeuds.values()
              if n["genre"] == "agent" and not n.get("inconnu")}
    b = R.bornes(proj) or (0, 0)
    jours = sorted({t // JOUR for t, *_ in proj.etats} | set(range(b[0], b[1] + 1)))
    a_connait = any(a["type"] == "CONNAIT" for a in proj.aretes.values())
    g_connait = R.graphe_agents(proj, ("CONNAIT",), oriente=False) if a_connait else None
    serie = []
    for j in jours:
        etat = etat_au(proj, (j + 1) * JOUR)
        sens = {a: e["categorie"] for a, e in etat.items()}
        par_groupe = defaultdict(Counter)
        for a, c in sens.items():
            if groupe.get(a):
                par_groupe[groupe[a]][c] += 1
        gros = sorted(g for g, c in par_groupe.items() if sum(c.values()) >= taille_min_groupe)
        div = [_js(par_groupe[x], par_groupe[y]) for i, x in enumerate(gros) for y in gros[i + 1:]]
        gi = R.graphe_agents(proj, types, (j - largeur_jours + 1) * JOUR, (j + 1) * JOUR,
                             oriente=False)
        g_sens = g_connait if g_connait is not None else gi
        ligne = {"jour": j, "agents_avec_etat": len(sens),
                 "sens_par_groupe": {g: dict(par_groupe[g]) for g in sorted(par_groupe)},
                 "divergence_js_moyenne": sum(div) / len(div) if div else None,
                 "assortativite_sens": R.assortativite(g_sens, sens),
                 "graphe_assortativite": "CONNAIT" if g_connait is not None else "interactions",
                 "ei_groupes_interactions": ei_index(gi, groupe),
                 "ei_sens_interactions": ei_index(gi, sens)}
        if tirages:
            ligne["assortativite_sens_nulle"] = assortativite_nulle(g_sens, sens, tirages)
            ligne["divergence_js_nulle"] = divergence_nulle(sens, groupe, taille_min_groupe,
                                                            tirages)
        serie.append(ligne)
    return serie


# --------------------------------------------------------------------------
# D. Rumeur : propagation depuis un contenu precis

def propagation_depuis(proj, cle_noeud, valeur=None, fenetre_jours=None):
    """Chaines de transmission depuis un contenu (publication, message, injection).

    niveau 1 : les lecteurs du contenu ; reprise : un contenu ulterieur d'un
    agent expose dont la categorie est la valeur (v2 ecrite, v1 categorie de
    l'auteur, marquee) ; niveau k+1 : les lecteurs des reprises. La valeur d'une
    injection (texte libre) est fixee par l'analyste : c'est une interpretation.
    Les corrections et la croyance ne sont pas mesurables (aucun champ de verite).
    fenetre_jours : n'est comptee que l'adoption survenue dans ce delai apres la
    premiere exposition (None : toute adoption ulterieure, delai rapporte).
    """
    cats = _categorie_contenus(proj)
    lecteurs = defaultdict(list)          # seq du contenu -> [(t, lecteur)]
    for a in proj.aretes.values():
        if a["type"] == "A_LU" and a["cible"] is not None:
            lecteurs[a["cible"]].append((a["t_sim"], a["vers"]))
    contenus_par_auteur = defaultdict(list)
    for n in proj.noeuds.values():
        if n["genre"] in ("publication", "message"):
            contenus_par_auteur[n.get("auteur")].append(n)
    t0 = proj.noeuds[cle_noeud].get("t_sim")
    exposes = {}                           # agent -> (t, niveau, via)
    frontiere = [(cle_noeud, 0)]
    reprises = []
    vus = {cle_noeud}
    while frontiere:
        cle, niv = frontiere.pop(0)
        for t, lecteur in sorted(lecteurs.get(cle, [])):
            if lecteur not in exposes or exposes[lecteur][0] > t:
                if lecteur not in exposes:
                    exposes[lecteur] = (t, niv + 1, cle)
        if valeur is None:
            continue
        for lecteur, (t, n_l, via) in sorted(exposes.items()):
            if n_l != niv + 1 or via != cle:
                continue
            for c in contenus_par_auteur.get(lecteur, []):
                if c["t_sim"] >= t and cats.get(c["id"], (None,))[0] == valeur and c["cle"] not in vus:
                    vus.add(c["cle"])
                    reprises.append({"auteur": lecteur, "contenu": c["cle"], "t_sim": c["t_sim"],
                                     "niveau": n_l, "origine_categorie": cats[c["id"]][1]})
                    frontiere.append((c["cle"], n_l))
    adopt, delais = [], {}
    if valeur is not None:
        tr = trajectoires(proj)
        for a, (t, niv, _) in exposes.items():
            avant = [x for x in tr.get(a, []) if x[0] < t]
            if avant and avant[-1][3] == valeur:
                continue
            premiere = next((x for x in tr.get(a, []) if x[0] >= t and x[3] == valeur), None)
            if premiere is None:
                continue
            delai = (premiere[0] - t) / JOUR
            if fenetre_jours is None or delai <= fenetre_jours:
                adopt.append(a)
                delais[a] = delai
    return {"contenu": cle_noeud, "t_sim": t0, "valeur": valeur,
            "exposes": len(exposes), "par_niveau": dict(Counter(v[1] for v in exposes.values())),
            "profondeur": max((v[1] for v in exposes.values()), default=0),
            "delai_median_jours": _mediane([(v[0] - t0) / JOUR for v in exposes.values()])
            if t0 is not None else None,
            "reprises": reprises, "adoptions_apres_exposition": sorted(adopt),
            "delais_adoption_jours": dict(sorted(delais.items())), "fenetre_jours": fenetre_jours,
            "corrections": "non mesurable : le contrat n'a ni valeur de verite ni dementi",
            "croyance": "non mesurable : une lecture n'est pas une adhesion"}


# --------------------------------------------------------------------------
# E. Rivalite (seulement ce que le contrat permet)

def repulsions_declarees(proj):
    """Abandons du ruban attribues par le moteur a des porteurs d'un groupe
    d'affinite NEGATIVE (regle 3, runs a regles v2). Comportement observe :
    l'abandon ; mecanisme : la source citee ; interpretation : la rivalite.

    Les messages ne portent aucune valence (accord, hostilite) : la cooperation
    et la rivalite entre agents ne sont pas observables autrement.
    """
    ag = {n["id"]: n for n in proj.noeuds.values() if n["genre"] == "agent"}
    etats = {seq: (agent, porte, cat) for _, seq, agent, porte, cat, v, _ in proj.etats}
    tr = trajectoires(proj)
    paires, abandons = Counter(), 0
    for a in proj.aretes.values():
        if a["type"] != "SOURCE_DECLAREE" or a["attributs"].get("genre") != "observation":
            continue
        agent, porte, cat = etats.get(a["seq"], (None, None, None))
        prec = _avant(tr.get(agent, []), a["seq"])
        if cat != "ringard" or porte or not prec or not prec[2]:
            continue
        aff = (ag.get(agent, {}).get("affinites") or {})
        g_src = ag.get(a["de"], {}).get("groupe")
        if aff.get(g_src, 0) < 0:
            paires[(ag[agent].get("groupe"), g_src)] += 1
    for seq, (agent, porte, cat) in etats.items():
        prec = _avant(tr.get(agent, []), seq)
        abandons += bool(prec and prec[2] and porte is False and cat == "ringard")
    return {"abandons_ringard": abandons,
            "sources_repoussoirs": {f"{a} <- {b}": n for (a, b), n in sorted(paires.items())},
            "valence_des_interactions": "non observable dans le contrat"}


# --------------------------------------------------------------------------
# F. Communautes

def communautes(proj, types, largeur_jours=1, oriente=False):
    """Communautes des interactions par fenetre, suivies dans le temps, comparees
    aux groupes declares (NMI, ARI) ; agents de liaison (participation)."""
    groupe = {n["id"]: n.get("groupe") for n in proj.noeuds.values()
              if n["genre"] == "agent" and not n.get("inconnu")}
    ev = R.evolution(proj, types, largeur_jours, oriente=oriente)
    for f in ev["fenetres"]:
        j = f["jour"]
        g = R.graphe_agents(proj, types, j * JOUR, (j + largeur_jours) * JOUR, oriente=False)
        lv = R.louvain(g)
        if lv["partition"] is None:
            f["groupes_nmi"] = f["groupes_ari"] = None
            f["liaison"] = []
            continue
        actifs = {u for u in g.noeuds if g.succ[u]}
        c = R.comparer_partitions({u: lv["partition"][u] for u in actifs},
                                  {u: groupe[u] for u in actifs if groupe.get(u)})
        f["groupes_nmi"], f["groupes_ari"] = c["nmi"], c["ari"]
        pc = R.participation(g, lv["partition"])
        f["liaison"] = sorted(u for u, p in pc.items() if p is not None and p >= 0.5)
    g = R.graphe_agents(proj, types, oriente=False)
    lv = R.louvain(g)
    total = {"modularite": lv["modularite"], "communautes": lv["communautes"]}
    if lv["partition"] is not None:
        actifs = {u for u in g.noeuds if g.succ[u]}
        total.update(R.comparer_partitions({u: lv["partition"][u] for u in actifs},
                                           {u: groupe[u] for u in actifs if groupe.get(u)}))
    ev["ensemble"] = total
    return ev
