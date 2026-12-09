"""Phase 3, etape 2 : la recuperation (RAG), mesuree puis proposee. Aucun appel au modele.

    python3 rag_memoire.py --mesurer             # le RAG actuel, depuis les journaux
    python3 rag_memoire.py --evaluer             # le recuperateur candidat, hors ligne
    python3 rag_memoire.py --echantillon F.csv   # paires a juger en aveugle (creation exclusive)
    ... --json F                                 # bilan detaille (creation exclusive)

1. MESURE DU RAG ACTUEL (etape A de la decision du 8/12 : mesurer avant de
   modifier). Lu dans recuperation.v1 et perception.v1 : nombre de recherches,
   requetes et listes de resultats distinctes, recherches vides, exposition aux
   documents (seuil de 30 % de la decision D4), part des chartes (L2), age des
   documents, accord entre recuperation.v1 et ce que le prompt a montre.
   La PERTINENCE ne se mesure pas sans jugements humains (F2, non annotes au
   9/12) : elle n'est pas estimee ici.

2. RECUPERATEUR CANDIDAT (non branche au moteur). Il cherche dans la MEMOIRE
   lisible par l'agent a l'instant de la decision, L1 a L3, et seulement
   celle-la : chaque candidat passe par memoire_niveaux.lisible. Les messages
   NOUVEAUX du fil restent montres a part, dans l'ordre chronologique, comme
   aujourd'hui : ils ne sont pas recuperes (ils servent a la requete) ; le
   recuperateur ne voit que les messages deja lus et les documents.
     requete     l'angle du profil (comme aujourd'hui), plus la situation : les
                 messages nouveaux du fil et les echanges recents (aujourd'hui,
                 la requete ne depend que du profil et de l'etat) ;
     classement  BM25 sur les candidats lisibles du moment, par rubrique ;
     rubriques   souvenirs (L1), connaissances de groupe (L2), public (L3) :
                 quotas fixes, pour que le prompt reste borne et que chaque
                 rubrique garde sa provenance et son niveau ;
     continuite  la derniere decision de l'agent est toujours retenue ;
     obsolete    un souvenir de decision remplace par une decision posterieure
                 de geste contraire est marque "remplace" (il reste date, il
                 n'est pas cache) ; un document de plus de 365 jours est marque
                 "ancien" ;
     trace       pour chaque resultat : provenance, niveau, nature, score,
                 rang, et les comptes de candidats filtres par raison.
   Il est deterministe : memes journaux, memes resultats.
"""
import argparse
import csv
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402
from ephemere import rag  # noqa: E402
from ephemere.agents_llm import choisir_souvenirs, requete_de  # noqa: E402
from ephemere.monde import memoriser  # noqa: E402

JOUR = mn.JOUR
ANCIEN_JOURS = 365


# ------------------------------------------------------------------ 1. mesure de l'existant

def mesurer_actuel(chemins):
    """Le RAG tel qu'il a tourne : recuperation.v1 et perception.v1 de chaque run."""
    recherches, vides, resultats = 0, 0, Counter()
    requetes, listes = Counter(), Counter()
    requetes_par_cle = defaultdict(set)          # (profil, porte) -> requetes
    exposes, prompts, age = 0, 0, []
    expose_l2, prompts_l2_possibles = 0, 0
    par_document = Counter()
    desaccords = 0
    passages = mn.corpus()
    for chemin in chemins:
        agents, porte = {}, {}
        derniere_rec = {}
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                e = json.loads(ligne)
                s = e.get("schema")
                if s in ("population.v1", "population.v2"):
                    agents = {a["id"]: a for a in e["agents"]}
                    porte = {a["id"]: bool(a.get("porte")) for a in e["agents"]}
                elif s == "recuperation.v1":
                    recherches += 1
                    r = e.get("resultats") or []
                    vides += not r
                    resultats[len(r)] += 1
                    requetes[e["requete"]] += 1
                    listes[tuple((d["id"], d["numero"]) for d in r)] += 1
                    a = agents.get(e["agent"], {})
                    requetes_par_cle[(a.get("profil"), porte.get(e["agent"]))].add(e["requete"])
                    derniere_rec[e["agent"]] = [(d["id"], d["numero"]) for d in r]
                elif s == "decision.v1":
                    porte[e["agent"]] = bool(e["porte"])
                elif s == "perception.v1":
                    prompts += 1
                    docs = [(d["id"], d["numero"]) for d in e.get("documents") or []]
                    if e["agent"] in derniere_rec and derniere_rec[e["agent"]] != docs:
                        desaccords += 1
                    exposes += bool(docs)
                    jour = e["t_sim"] // JOUR + 1
                    g = agents.get(e["agent"], {}).get("groupe")
                    if any(el["niveau"] == "L2" and g in el["groupe"] for el in passages.values()):
                        prompts_l2_possibles += 1
                        expose_l2 += any(passages.get(d, {}).get("niveau") == "L2" for d in docs)
                    for d in docs:
                        par_document[d[0]] += 1
                        el = passages.get(d)
                        if el is not None:
                            age.append(jour - el["jour"])
    age.sort()
    return {
        "runs": len(chemins), "recherches": recherches, "prompts": prompts,
        "recherches_vides": vides, "part_vides": round(vides / recherches, 3) if recherches else None,
        "resultats_par_recherche": dict(sorted(resultats.items())),
        "requetes_distinctes": len(requetes), "listes_de_resultats_distinctes": len(listes),
        "requetes_par_profil_et_etat_max": max((len(v) for v in requetes_par_cle.values()), default=0),
        "exposition_documents": round(exposes / prompts, 3) if prompts else None,
        "exposition_chartes_L2_si_membre": (round(expose_l2 / prompts_l2_possibles, 3)
                                            if prompts_l2_possibles else None),
        "documents_les_plus_vus": par_document.most_common(9),
        "age_documents_jours": ({"median": age[len(age) // 2], "min": age[0], "max": age[-1],
                                 "part_plus_d_un_an": round(sum(a > ANCIEN_JOURS for a in age)
                                                            / len(age), 3)} if age else None),
        "perception_differente_de_recuperation": desaccords,
    }


# ------------------------------------------------------------------ 2. recuperateur candidat

def mots(el):
    """Ce que le prompt montre de l'element : le texte, et la raison d'une decision."""
    return rag.decouper(f"{el.get('texte') or ''} {el.get('raison') or ''}")


# Un facteur a la fois : chaque configuration ne change qu'une chose par rapport a C0,
# sauf C4 qui les cumule. C0_journal rejoue la requete ENREGISTREE : il doit redonner
# exactement le prompt reel, ce qui valide le rejeu hors ligne lui-meme.
CONFIGURATIONS = {
    "C0_journal":   dict(requete="journal",   souvenirs="recence",    public_deja_lu=0),
    "C0_actuel":    dict(requete="profil",    souvenirs="recence",    public_deja_lu=0),
    "C1_requete":   dict(requete="situation", souvenirs="recence",    public_deja_lu=0),
    "C2_souvenirs": dict(requete="profil",    souvenirs="pertinence", public_deja_lu=0),
    "C3_public":    dict(requete="profil",    souvenirs="recence",    public_deja_lu=2),
    "C4_complet":   dict(requete="situation", souvenirs="pertinence", public_deja_lu=2),
}


def bm25(mots_requete, candidats, k1=1.5, b=0.75):
    """Scores BM25 de candidats [(element, mots)] ; l'IDF est calculee sur ces candidats."""
    n = len(candidats)
    if not n or not mots_requete:
        return [0.0] * n
    longueurs = [len(m) for _, m in candidats]
    moyenne = sum(longueurs) / n or 1
    df = Counter()
    for _, m in candidats:
        df.update(set(m))
    scores = []
    for (_, m), lg in zip(candidats, longueurs):
        total = 0.0
        for q in set(mots_requete):
            f = m.count(q)
            if f:
                idf = math.log(1 + (n - df[q] + 0.5) / (df[q] + 0.5))
                total += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * lg / moyenne))
        scores.append(total)
    return scores


def _num(el):
    """Ordre du journal d'un element (seq de sa provenance)."""
    try:
        return int(str(el["source"]).rsplit("#", 1)[1])
    except (IndexError, ValueError):
        return -1


class Recuperateur:
    """Recuperation de memoire L1-L3, sous controle d'acces, avec provenance et trace.

    requete         "journal" (celle enregistree), "profil" (agents_llm.requete_de,
                    le code actuel), "situation" (profil + messages nouveaux et
                    echanges recents) ;
    souvenirs       "recence" (choisir_souvenirs, regle actuelle) ou "pertinence"
                    (BM25 dans la MEME memoire disponible, MEME nombre de souvenirs,
                    derniere decision toujours gardee) ;
    public_deja_lu  nombre de messages du fil DEJA lus rappeles par pertinence
                    (0 = comme aujourd'hui).
    Les documents passent par rag.Base.chercher, comme aujourd'hui (k = 3).
    """

    def __init__(self, base, requete="profil", souvenirs="recence", public_deja_lu=0,
                 k_documents=3, k_souvenirs=4, score_minimum=0.3):
        self.base, self.mode_requete, self.mode_souvenirs = base, requete, souvenirs
        self.public_deja_lu, self.k_documents, self.k_souvenirs = public_deja_lu, k_documents, k_souvenirs
        self.score_minimum = score_minimum

    def requete(self, agent, porte, nouveaux, echanges, enregistree=None):
        if self.mode_requete == "journal":
            return enregistree or ""
        base = requete_de({**agent, "porte": porte})
        if self.mode_requete == "profil":
            return base
        situation = " ".join([m.get("texte") or "" for m in nouveaux[-3:]]
                             + [m.get("texte") or "" for m in echanges[-2:]])
        return f"{base} {situation}".strip()

    def recuperer(self, lecteur, groupe, t_sim, elements, ctx, requete, exclus=(), passages=None):
        """Renvoie (retenus, trace). retenus : [{id, niveau, nature, rubrique, score, rang,
        marque, raison}]. Tout retenu est lisible par construction (et revérifie par l'evaluation)."""
        filtres, lisibles, exclus = Counter(), [], set(exclus)
        for el in elements:
            if el["nature"] == "document":
                continue                      # les documents passent par rag.Base
            ok, raison = mn.lisible(lecteur, el, t_sim, ctx)
            if not ok:
                filtres[raison] += 1
            elif el["id"] in exclus:
                filtres["deja montre (fil)"] += 1
            elif el["nature"] in ("message", "injection") and el["auteur"] == lecteur:
                filtres["son propre message"] += 1
            else:
                lisibles.append(el)
        retenus = []
        mq = rag.decouper(requete)

        # Souvenirs (L1) : la memoire disponible est celle du moteur (memoriser elague).
        l1 = sorted((el for el in lisibles if el["niveau"] == "L1" and el["nature"] != "observation"),
                    key=lambda el: (el["t_sim"], _num(el)))
        memoire = []
        for el in l1:
            memoire = memoriser(memoire, {"genre": "decision" if el["nature"] == "decision" else "echange",
                                          "t_sim": el["t_sim"], "fait": el["texte"], "_el": el})
        dispo = [m["_el"] for m in memoire]
        decisions = [el for el in dispo if el["nature"] == "decision"]
        derniere = decisions[-1] if decisions else None
        etat = {}
        if derniere is not None:
            courant = "ne pas" not in derniere["texte"]
            etat = {el["id"]: "remplace" for el in decisions
                    if ("ne pas" not in el["texte"]) != courant}
        recents = [(None, m["_el"]) for m in choisir_souvenirs({"memoire": memoire})]
        if self.mode_souvenirs == "recence":
            choisis = recents
        else:
            # Meme NOMBRE de souvenirs que la regle actuelle : seul le CHOIX change
            # (sinon la taille du prompt varierait avec le facteur etudie). La derniere
            # decision est toujours gardee ; le reste par score BM25, puis par recence.
            notes = bm25(mq, [(el, mots(el)) for el in dispo])
            classes = sorted(zip(notes, dispo), key=lambda x: (-x[0], -x[1]["t_sim"], -_num(x[1])))
            choisis = [(None, derniere)] if derniere is not None else []
            for score, el in classes:
                if len(choisis) >= len(recents):
                    break
                if el is not derniere:
                    choisis.append((score, el))
            choisis.sort(key=lambda x: (x[1]["t_sim"], _num(x[1])))   # ordre chronologique, comme aujourd'hui
        for rang, (score, el) in enumerate(choisis):
            retenus.append(self._ligne(el, "souvenirs", score, rang, etat.get(el["id"]),
                                       "continuite" if el is derniere and score is None
                                       and self.mode_souvenirs == "pertinence" else self.mode_souvenirs))

        # Documents (L2 chartes, L3 corpus public) : rag.Base, regle actuelle.
        for rang, d in enumerate(self.base.chercher(requete, t_sim // JOUR + 1, groupe,
                                                    k=self.k_documents) if self.base else []):
            el = (passages or {}).get((d["id"], d["numero"]))
            if el is None:
                filtres["document hors corpus courant"] += 1
                continue
            marque = "ancien" if t_sim // JOUR + 1 - el["jour"] > ANCIEN_JOURS else None
            retenus.append(self._ligne(el, "documents", d["score"], rang, marque, "bm25"))

        # Memoire publique : messages du fil deja lus, rappeles par pertinence.
        if self.public_deja_lu:
            pub = [el for el in lisibles if el["nature"] in ("message", "injection")]
            notes = bm25(mq, [(el, mots(el)) for el in pub])
            classes = sorted(zip(notes, pub), key=lambda x: (-x[0], -x[1]["t_sim"], x[1]["id"]))
            k = 0
            for score, el in classes:
                if k >= self.public_deja_lu or score < self.score_minimum:
                    break
                retenus.append(self._ligne(el, "public_deja_lu", score, k, None, "bm25"))
                k += 1
        trace = {"requete": requete, "candidats_lisibles": len(lisibles), "filtres": dict(filtres),
                 "retenus": len(retenus)}
        return retenus, trace

    @staticmethod
    def _ligne(el, rubrique, score, rang, marque, raison):
        return {"id": el["id"], "niveau": el["niveau"], "nature": el["nature"], "rubrique": rubrique,
                "score": None if score is None else round(score, 3), "rang": rang, "marque": marque,
                "raison": raison}


def _elements(proj):
    """Elements crees par le journal jusqu'ici (memoire_niveaux.Projection)."""
    sortie = list(proj.decisions.values())
    for liste in list(proj.echanges.values()) + list(proj.messages.values()):
        sortie.extend(liste)
    return sortie


def evaluer(chemins, config="C4_complet", echantillon=None):
    """Rejoue chaque decision LLM reelle avec une configuration, hors ligne, et la compare
    au prompt reel. Rien n'est appele, rien n'est ecrit."""
    passages = mn.corpus()
    base = rag.Base(os.path.join(RACINE, "corpus"))
    rec = Recuperateur(base, **CONFIGURATIONS[config])
    b = Counter()
    requetes, listes = set(), set()
    marques, recouvrement, illisibles = Counter(), [], []
    for chemin in chemins:
        run = os.path.basename(chemin)[:-len(".jsonl")]
        proj = mn.Projection(run, passages)
        fil_vu = defaultdict(int)
        derniere_requete = {}
        with open(chemin, encoding="utf-8") as f:
            for i, ligne in enumerate(f):
                e = json.loads(ligne)
                seq = e.get("seq", i)
                s = e.get("schema")
                if s == "recuperation.v1":
                    derniere_requete[e["agent"]] = e["requete"]
                elif s == "perception.v1":
                    proj.avancer(e["t_sim"])
                    lecteur, t = e["agent"], e["t_sim"]
                    a = proj.ctx.agents[lecteur]
                    elements = _elements(proj)
                    fil = sorted((el for el in elements if el["nature"] in ("message", "injection")),
                                 key=_num)
                    nouveaux = [el for el in fil[fil_vu[lecteur]:]
                                if mn.lisible(lecteur, el, t, proj.ctx)[0] and el["auteur"] != lecteur]
                    fil_vu[lecteur] = len(fil)
                    echanges = [el for el in elements if el["nature"] == "echange"
                                and el["proprietaire"] == lecteur and el["t_sim"] < t]
                    q = rec.requete(a, proj.porte.get(lecteur), nouveaux, echanges,
                                    derniere_requete.get(lecteur))
                    retenus, _ = rec.recuperer(lecteur, a["groupe"], t, elements, proj.ctx, q,
                                               exclus=[el["id"] for el in nouveaux], passages=passages)
                    resolus = proj.resoudre(e, seq)
                    reel_s = [x[1]["id"] for x in resolus if x[0].startswith("souvenir") and x[1]]
                    reel_d = [x[1]["id"] for x in resolus if x[0] == "document" and x[1]]
                    cand_s = [r["id"] for r in retenus if r["rubrique"] == "souvenirs"]
                    cand_d = [r["id"] for r in retenus if r["rubrique"] == "documents"]
                    b["prompts"] += 1
                    b["souvenirs_identiques"] += cand_s == reel_s
                    b["documents_identiques"] += cand_d == reel_d
                    b["reel_souvenirs"] += len(reel_s)
                    b["reel_documents"] += len(reel_d)
                    for r in retenus:
                        b[f"cand_{r['rubrique']}"] += 1
                        marques[r["marque"]] += 1
                    b["avec_document"] += bool(cand_d)
                    b["derniere_decision_presente"] += (
                        not proj.decisions or any(r["nature"] == "decision" and r["marque"] is None
                                                  for r in retenus if r["rubrique"] == "souvenirs")
                        or not any(el["nature"] == "decision" and el["proprietaire"] == lecteur
                                   and el["t_sim"] < t for el in elements))
                    reel = set(reel_s + reel_d)
                    cand = set(cand_s + cand_d)
                    if reel or cand:
                        recouvrement.append(len(reel & cand) / len(reel | cand))
                    requetes.add(q)
                    listes.add(tuple(r["id"] for r in retenus))
                    index = {el["id"]: el for el in elements}
                    index.update({el["id"]: el for el in passages.values()})
                    for r in retenus:
                        if not mn.lisible(lecteur, index[r["id"]], t, proj.ctx)[0]:
                            illisibles.append((run, seq, r["id"]))
                    if echantillon is not None:
                        echantillon.append({"run": run, "seq": seq, "agent": lecteur,
                                            "profil": a["profil"], "jour": t // JOUR + 1,
                                            "reel": reel_s + reel_d,
                                            "candidat": [r["id"] for r in retenus], "requete": q})
                proj.ajouter(e, seq)
    n = b["prompts"] or 1
    return {
        "configuration": config, "options": CONFIGURATIONS[config], "prompts": b["prompts"],
        "identique_au_prompt_reel": {"souvenirs": round(b["souvenirs_identiques"] / n, 4),
                                     "documents": round(b["documents_identiques"] / n, 4)},
        "requetes_distinctes": len(requetes), "listes_distinctes": len(listes),
        "par_prompt": {"reel": {"souvenirs": round(b["reel_souvenirs"] / n, 2),
                                "documents": round(b["reel_documents"] / n, 2)},
                       "candidat": {k[5:]: round(v / n, 2) for k, v in sorted(b.items())
                                    if k.startswith("cand_")}},
        "exposition_documents": round(b["avec_document"] / n, 3),
        "marques": {str(k): v for k, v in marques.items()},
        "recouvrement_moyen_avec_le_reel": (round(sum(recouvrement) / len(recouvrement), 3)
                                            if recouvrement else None),
        "retenus_illisibles": len(illisibles), "exemples_illisibles": illisibles[:5],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--mesurer", action="store_true")
    g.add_argument("--evaluer", action="store_true", help="toutes les configurations")
    g.add_argument("--echantillon", metavar="CSV", help="paires C0_actuel / C4_complet a juger")
    p.add_argument("--json")
    p.add_argument("journaux", nargs="*")
    a = p.parse_args(argv)
    chemins = a.journaux or mn.runs_llm()
    if a.mesurer:
        sortie = mesurer_actuel(chemins)
    elif a.evaluer:
        sortie = {c: evaluer(chemins, c) for c in CONFIGURATIONS}
    else:
        actuel, complet = [], []
        evaluer(chemins, "C0_actuel", echantillon=actuel)
        evaluer(chemins, "C4_complet", echantillon=complet)
        paires = [{**x, "reel": x["candidat"], "candidat": y["candidat"]}
                  for x, y in zip(actuel, complet)]
        sortie = ecrire_echantillon(paires, a.echantillon)
    print(json.dumps(sortie, ensure_ascii=False, indent=1))
    if a.json:
        with open(a.json, "x", encoding="utf-8") as f:
            json.dump(sortie, f, ensure_ascii=False, indent=1)
    return 0


def ecrire_echantillon(paires, chemin, n=40, graine=20261209):
    """Paires (C0_actuel, C4_complet) a juger EN AVEUGLE : l'ordre A/B est tire au sort et
    la cle est ecrite a part. Ni ce script ni Claude ne remplissent les jugements."""
    hasard = random.Random(graine)
    choisies = hasard.sample(paires, min(n, len(paires)))
    cle = []
    with open(chemin, "x", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ligne", "run", "jour", "agent", "profil", "A", "B",
                    "plus utile (A / B / egal)", "commentaire"])
        for i, x in enumerate(choisies):
            inverse = hasard.random() < 0.5
            a, b = (x["candidat"], x["reel"]) if inverse else (x["reel"], x["candidat"])
            w.writerow([i, x["run"], x["jour"], x["agent"], x["profil"],
                        " | ".join(a), " | ".join(b), "", ""])
            cle.append({"ligne": i, "A": "C4_complet" if inverse else "C0_actuel"})
    with open(chemin + ".cle.json", "x", encoding="utf-8") as f:
        json.dump({"graine": graine, "cle": cle}, f, indent=1)
    return {"ecrit": chemin, "paires": len(choisies)}


if __name__ == "__main__":
    sys.exit(main())
