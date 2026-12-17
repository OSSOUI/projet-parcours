"""Lot 8 de la V2 : suivre separement l'adoption et le sens.

Ce module lit des journaux V2 et calcule, jour par jour, l'adoption (geste) et
des mesures du sens (description libre), avec un seul classement des sens commun
a tous les runs analyses ensemble. Il ne fait aucun appel au modele : le plongeur
d'embeddings et l'annotateur sont passes par l'appelant (analyser_campagne_v2.py).

Convention de jour : celle des releves et du resume (metriques_v2), jour du
releve = t_sim // 1440 (jour 0 = depart). Une decision appartient au releve qui la
suit : jour = plafond(t_sim / 1440). En synchrone, la decision prise a t_sim =
25 x 1440 et le releve de ce meme instant sont le jour 25 ; en asynchrone, une
decision de J03 11:57 compte pour le releve du jour 3. (classer_sens.lire_sens, pour H5,
numerote a partir de t_sim // 1440 + 1 : le jour lisible J02 de t_sim = 1440.)

Une case = (run, agent, jour), pour CHAQUE agent de la population et chaque jour
1..J, porteur ou non. Statut du sens d'une case :
  valide          derniere decision valide du jour avec une description libre ;
  agent_a_regles  agent a regles : il ne produit pas de sens (non applicable) ;
  invalide        l'agent LLM a repondu ce jour-la, sans decision exploitable ;
  sans_decision   l'agent LLM n'a pas decide ce jour-la (en synchrone, les
                  pionnieres se relaient : chacune decide un jour sur deux) ;
  vide            description presente mais vide apres nettoyage.
Seules les cases valides recoivent une grappe. Une case manquante n'est jamais
une grappe : elle est comptee a part, avec sa raison.
Statut du geste d'une case (releve du jour) : porte, a_abandonne (a deja porte,
ne porte plus), jamais_porte.

Mesures par (run, jour), sur les cases valides du jour (denominateur = n_valides) :
  adoption          part des agents qui portent (tous les agents, releve du jour)
  indice            part des descriptions du jour dans la plus grande grappe du jour
  diversite         entropie de Shannon des grappes du jour, en bits
  stabilite         parmi les agents dont la grappe est connue la veille ET le jour
                    meme (n_comparables), part de ceux qui gardent la meme grappe.
                    Un agent sans grappe l'un des deux jours n'est pas comparable :
                    il n'entre ni au numerateur ni au denominateur ; les cases
                    manquantes sont comptees (n_non_comparables). Aucune valeur
                    n'est reportee d'un jour sur l'autre.
Stabilite individuelle (un agent garde-t-il sa grappe ?) et indice de sens partage
(la population se concentre-t-elle dans une grappe ?) sont deux mesures differentes :
une population peut etre tres stable individuellement sans aucun sens partage.

Apres un abandon (porteur au releve j - 1, non porteur au releve j) : reference =
la derniere description valide de l'agent un jour ou il portait (au plus tard j - 1).
Pour k = 0..K jours apres l'abandon : meme grappe que la reference, autre grappe,
manquant (avec la raison), ou a_repris (il porte de nouveau : le suivi s'arrete) ;
et la similarite cosinus de la description a la reference. Une similarite qui
baisse avec k, grappe changee ou non, est lue comme un sens qui se defait.
"""
import math
from collections import Counter, defaultdict

import numpy as np

STATUTS_MANQUANTS = ("agent_a_regles", "invalide", "sans_decision", "vide")
SUIVI_ABANDON_JOURS = 5


def lire_run(evenements, nom=None):
    """Les cases d'un run : {'run', 'jours', 'agents', 'cases', 'adoption'}.

    cases[(agent, jour)] = {statut, texte, porte, statut_port}."""
    entete = next((e for e in evenements if e.get("schema") in ("run.v1", "run.v2")), {})
    run = nom or entete.get("run")
    pop = next(e for e in evenements if e.get("schema") == "population.v1")
    agents = {a["id"]: a for a in pop["agents"]}
    porteurs, adoption = {}, {}
    for e in evenements:
        if e.get("schema") == "indicateurs.v1":
            porteurs[e["t_sim"] // 1440] = set(e.get("porteurs") or [])
            adoption[e["t_sim"] // 1440] = e["taux_adoption"]
    jours = sorted(j for j in porteurs if j >= 1)
    decisions = defaultdict(list)
    for e in evenements:
        if e.get("schema") == "decision.v1":
            # Une decision appartient au releve qui la suit : jour = plafond(t / 1440).
            # En synchrone (t = j x 1440), c'est j ; en asynchrone, une decision de
            # J03 11:57 compte pour le releve du jour 3.
            decisions[(e["agent"], -(-e["t_sim"] // 1440))].append(e)
    cases = {}
    deja = {a: a in porteurs.get(0, set()) for a in agents}
    for j in jours:
        for aid, a in agents.items():
            porte = aid in porteurs[j]
            statut_port = "porte" if porte else ("a_abandonne" if deja[aid] else "jamais_porte")
            deja[aid] = deja[aid] or porte
            if a["moteur"] == "regles":
                statut, texte = "agent_a_regles", None
            else:
                ds = decisions.get((aid, j), [])
                valides = [d for d in ds if d.get("valide", True) and d.get("sens_libre") is not None]
                if valides:
                    texte = valides[-1]["sens_libre"].strip()
                    statut = "valide" if texte else "vide"
                    texte = texte or None
                elif ds:
                    statut, texte = "invalide", None
                else:
                    statut, texte = "sans_decision", None
            cases[(aid, j)] = {"statut": statut, "texte": texte, "porte": porte,
                               "statut_port": statut_port}
    return {"run": run, "jours": jours, "agents": agents, "cases": cases,
            "adoption": adoption, "porteurs": porteurs}


def textes_valides(runs):
    """Tous les textes valides des runs, et le bilan des exclusions par raison."""
    textes, exclus = [], Counter()
    for r in runs:
        for c in r["cases"].values():
            if c["statut"] == "valide":
                textes.append(c["texte"])
            else:
                exclus[c["statut"]] += 1
    return textes, dict(exclus)


def entropie_bits(compte):
    n = sum(compte.values())
    return round(-sum(v / n * math.log2(v / n) for v in compte.values() if v), 4) if n else None


def mesures_jour(run, grappe_de):
    """Lignes par jour d'un run : adoption, indice, diversite, stabilite, comptes."""
    lignes = []
    cases = run["cases"]
    for j in run["jours"]:
        du_jour = {a: cases[(a, j)] for a in run["agents"]}
        g = {a: grappe_de[c["texte"]] for a, c in du_jour.items() if c["statut"] == "valide"}
        compte = Counter(g.values())
        n = len(g)
        manquants = Counter(c["statut"] for c in du_jour.values() if c["statut"] != "valide")
        ligne = {"run": run["run"], "jour": j, "adoption": run["adoption"].get(j),
                 "agents": len(du_jour), "n_valides": n,
                 **{f"n_{s}": manquants.get(s, 0) for s in STATUTS_MANQUANTS},
                 "grappes_presentes": len(compte),
                 "indice_sens_partage": round(max(compte.values()) / n, 4) if n else None,
                 "grappe_majoritaire": compte.most_common(1)[0][0] if n else None,
                 "diversite_bits": entropie_bits(compte)}
        if j - 1 in run["jours"]:
            veille = {a: grappe_de[cases[(a, j - 1)]["texte"]] for a in run["agents"]
                      if cases[(a, j - 1)]["statut"] == "valide"}
            comparables = [a for a in g if a in veille]
            llm = [a for a, x in run["agents"].items() if x["moteur"] != "regles"]
            ligne.update({"n_comparables": len(comparables),
                          "n_non_comparables": len(llm) - len(comparables),
                          "stabilite_individuelle": (round(sum(g[a] == veille[a]
                                                               for a in comparables)
                                                           / len(comparables), 4)
                                                     if comparables else None)})
        else:
            ligne.update({"n_comparables": 0, "n_non_comparables": None,
                          "stabilite_individuelle": None})
        lignes.append(ligne)
    return lignes


def apres_abandon(run, grappe_de, vecteur_de, suivi=SUIVI_ABANDON_JOURS):
    """Un enregistrement par abandon d'un agent LLM, avec le devenir de son sens."""
    sortie = []
    cases, porteurs = run["cases"], run["porteurs"]
    for aid, a in sorted(run["agents"].items()):
        if a["moteur"] == "regles":
            continue
        for j in run["jours"]:
            if not (aid in porteurs.get(j - 1, set()) and aid not in porteurs[j]):
                continue
            ref = next(((d, cases[(aid, d)]["texte"]) for d in range(j - 1, 0, -1)
                        if (aid, d) in cases and cases[(aid, d)]["porte"]
                        and cases[(aid, d)]["statut"] == "valide"), None)
            suivi_k = []
            for k in range(suivi + 1):
                c = cases.get((aid, j + k))
                if c is None:
                    suivi_k.append({"k": k, "etat": "fin_du_run"})
                    continue
                if k > 0 and c["porte"]:
                    suivi_k.append({"k": k, "etat": "a_repris"})
                    break
                if c["statut"] != "valide":
                    suivi_k.append({"k": k, "etat": "manquant", "raison": c["statut"]})
                    continue
                if ref is None:
                    suivi_k.append({"k": k, "etat": "sans_reference",
                                    "grappe": grappe_de[c["texte"]]})
                    continue
                u, v = vecteur_de[ref[1]], vecteur_de[c["texte"]]
                sim = float(np.dot(u, v) / max(np.linalg.norm(u) * np.linalg.norm(v), 1e-12))
                meme = grappe_de[c["texte"]] == grappe_de[ref[1]]
                suivi_k.append({"k": k, "etat": "meme_grappe" if meme else "autre_grappe",
                                "grappe": grappe_de[c["texte"]], "similarite": round(sim, 4),
                                "texte": c["texte"]})
            sortie.append({"run": run["run"], "agent": aid, "profil": a["profil"],
                           "jour_abandon": j,
                           "reference": ({"jour": ref[0], "texte": ref[1],
                                          "grappe": grappe_de[ref[1]]} if ref else None),
                           "suivi": suivi_k})
    return sortie


def resumer_abandons(abandons, suivi=SUIVI_ABANDON_JOURS):
    """Par k : comptes meme_grappe / autre_grappe / manquant / a_repris / fin, et
    similarite moyenne a la reference (sur les cases valides seulement)."""
    lignes = []
    for k in range(suivi + 1):
        etats = Counter()
        sims = []
        for ab in abandons:
            e = next((x for x in ab["suivi"] if x["k"] == k), None)
            if e is None:
                etats["a_repris_avant"] += 1
                continue
            etats[e["etat"]] += 1
            if "similarite" in e:
                sims.append(e["similarite"])
        valides = etats["meme_grappe"] + etats["autre_grappe"]
        lignes.append({"k": k, "abandons": len(abandons), **dict(etats),
                       "part_meme_grappe": round(etats["meme_grappe"] / valides, 4)
                       if valides else None,
                       "similarite_moyenne": round(float(np.mean(sims)), 4) if sims else None,
                       "n_similarites": len(sims)})
    return lignes


ALGORITHME = ("classification ascendante hierarchique, lien moyen (UPGMA), distance cosinus "
              "(classer_sens.regrouper)")
CRITERE_K = ("k = argmax de la silhouette moyenne sur k = 2..kmax ; si cette silhouette "
             "est sous le seuil, un seul groupe (aucune structure retenue)")


def classement_commun(runs, plonger, modele, kmax=8, seuil=0.25, annotateur=None, graine=0):
    """UN SEUL classement pour toutes les descriptions valides de tous les runs donnes
    (toutes configurations et graines reunies) : un modele d'embeddings, un algorithme,
    un jeu de parametres. Jamais un classement par configuration ou par graine : les
    grappes sont donc comparables entre A, B et C.

    Unite classee : le texte distinct (deux descriptions identiques ont la meme
    grappe, ou qu'elles soient). L'annotateur eventuel ne voit que les textes d'une
    grappe, melanges (classer_sens.annoter) : ni run, ni graine, ni configuration.

    Renvoie (grappe_de, vecteur_de, trace) ; trace contient tout ce qu'il faut pour
    refaire le classement, sauf les versions des dependances (ajoutees par l'appelant)."""
    import classer_sens
    textes, exclus = textes_valides(runs)
    distincts = sorted(set(textes))
    vecteurs = plonger(distincts) if distincts else np.zeros((0, 1))
    etiquettes, k, scores, retenu = classer_sens.regrouper(vecteurs, kmax, seuil)
    grappe_de = dict(zip(distincts, (int(e) for e in etiquettes)))
    vecteur_de = dict(zip(distincts, vecteurs))
    grappes = defaultdict(list)
    for t in textes:
        grappes[grappe_de[t]].append(t)
    noms = classer_sens.annoter(grappes, annotateur, graine) if annotateur else {}
    affectations = [{"run": r["run"], "agent": a, "jour": j, "texte": c["texte"],
                     "grappe": grappe_de[c["texte"]]}
                    for r in runs for (a, j), c in sorted(r["cases"].items(), key=lambda x: (x[0][1], x[0][0]))
                    if c["statut"] == "valide"]
    trace = {"modele_embeddings": modele, "algorithme": ALGORITHME,
             "parametres": {"kmax": kmax, "seuil_silhouette": seuil, "graine_annotateur": graine,
                            "unite": "texte distinct, non pondere par sa frequence",
                            "lot_embeddings": classer_sens.LOT_EMBEDDINGS},
             "critere_nombre_de_groupes": CRITERE_K,
             "silhouettes": {str(c): round(v, 4) for c, v in scores.items()},
             "structure_retenue": retenu, "nombre_de_groupes": k,
             "runs": [r["run"] for r in runs],
             "descriptions_traitees": len(textes), "textes_distincts": len(distincts),
             "cases_exclues": exclus,
             "raisons_exclusion": {
                 "agent_a_regles": "agent a regles : aucun texte, sens non applicable",
                 "invalide": "decision inexploitable ce jour-la (pas de description)",
                 "sans_decision": "aucune decision ce jour-la (alternance des pionnieres)",
                 "vide": "description vide apres nettoyage"},
             "grappes": {str(g): {"etiquette": noms.get(g), "effectif": len(v),
                                  "textes_distincts": len(set(v)),
                                  "exemples": Counter(v).most_common(5)}
                         for g, v in sorted(grappes.items())},
             "affectations": affectations}
    return grappe_de, vecteur_de, trace
