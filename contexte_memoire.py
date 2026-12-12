"""Phase 3, finalisation : constructeur de contexte memoire, HORS du moteur.

Utilise seulement hors simulation et en rejeu (decision du 12/12 : la memoire
reste independante du moteur). Aucun appel au modele, aucune ecriture sauf le
fichier demande (--jsonl, creation exclusive). Le journal fait foi : le
contexte se deduit de la projection memoire_niveaux.Projection.

    python3 contexte_memoire.py runs/<run>.jsonl --agent ines --jour 3   # un contexte en clair
    python3 contexte_memoire.py runs/<run>.jsonl --rejeu                 # coherence sur tout le run
    python3 contexte_memoire.py runs/<run>.jsonl --rejeu --jsonl F       # traces (creation exclusive)

Chaine (voir documentation/phase3/FINALISATION_P3.md) :

  journal -> Projection (elements L1-L3 avec provenance run#seq)
          -> controle de provenance (sans provenance : jamais presente)
          -> Recuperateur (rag_memoire : lisible() sur chaque candidat)
          -> seconde verification lisible() de chaque element retenu
          -> statut epistemique de chaque element (ci-dessous)
          -> contexte destine a UN agent + trace des elements presentes

Un element retrouve n'est jamais presente comme vrai. Chaque element porte un
STATUT et un drapeau `verifie` :

  observe              ce que l'agent a vu lui-meme (porteurs de son groupe)   verifie
  souvenir_individuel  ses propres decisions (ce qu'il a fait)                 verifie
  rapporte             ce qu'un autre agent lui a dit (message prive, replique) non verifie
  souvenir_collectif   connaissance de groupe (L2 : chartes, messages de groupe) non verifie
  public               fil du campus, La Criee, scene (L3)                     non verifie
  inconnu              origine inconnue : JAMAIS presente, comptee dans la trace

`verifie` dit seulement que l'agent en est la source directe : son souvenir
peut etre date (marque "remplace") et ce qu'il a vu peut avoir change depuis.

L'influence d'un element sur une decision n'est jamais etablie ici : on releve
seulement les mots communs entre la raison donnee et les elements presentes
(association lexicale). La causalite demande une experience controlee.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402
import rag_memoire as rm  # noqa: E402
from ephemere import rag  # noqa: E402

JOUR = mn.JOUR
STATUTS = {
    "observe": ("tu l'as vu toi-meme", True),
    "souvenir_individuel": ("ton souvenir", True),
    "rapporte": ("on te l'a dit, non verifie", False),
    "souvenir_collectif": ("connaissance de ton groupe, non verifiee", False),
    "public": ("information publique, non verifiee", False),
    "inconnu": ("origine inconnue", False),
}
AVERTISSEMENT = ("Ce qui suit est ce dont tu te souviens ou ce qu'on t'a rapporte : "
                 "cela peut etre inexact, incomplet ou depasse.")
MOTS_MIN_INFLUENCE = 2


def a_provenance(el):
    """Un evenement du journal (run#seq) ou un passage du corpus explique l'element."""
    return el is not None and bool(el.get("source")) and bool(el.get("id"))


def statut(el):
    """Statut epistemique d'un element de memoire (voir le module)."""
    if not a_provenance(el):
        return "inconnu"
    n, nat = el["niveau"], el["nature"]
    if n == "L1":
        return {"decision": "souvenir_individuel", "observation": "observe"}.get(nat, "rapporte")
    if n == "L2":
        return "souvenir_collectif"
    if n == "L3":
        return "public"
    return "inconnu"


def _heure(t):
    return f"J{t // JOUR + 1:02d} {t % JOUR // 60:02d}:{t % 60:02d}" if t is not None else ""


class Constructeur:
    """Construit le contexte memoire d'UN agent a un instant, avec sa trace.

    recuperateur : rag_memoire.Recuperateur (configuration au choix, C0_journal
                   pour reproduire le prompt reel) ; None = composant memoire
                   indisponible.
    passages     : corpus (memoire_niveaux.corpus) ; vide = corpus indisponible.
    """

    def __init__(self, recuperateur, passages):
        self.rec = recuperateur
        self.passages = passages or {}

    def construire(self, lecteur, t_sim, proj, nouveaux=(), requete_enregistree=None,
                   elements=None):
        ctx = proj.ctx
        agent = ctx.agents.get(lecteur)
        if agent is None:
            raise KeyError(f"agent inconnu : {lecteur}")
        elements = rm._elements(proj) if elements is None else list(elements)
        filtres = Counter()
        composants = {"souvenirs": "disponible", "documents": "disponible", "fil": "disponible",
                      "observation": "disponible"}
        # 1. provenance : un element sans provenance n'est jamais presente
        avec_prov = []
        for el in elements:
            if not a_provenance(el):
                filtres["sans provenance"] += 1
            else:
                avec_prov.append(el)
        # 2. recuperation (controle d'acces dans le recuperateur)
        retenus, requete = [], None
        if self.rec is None:
            composants["souvenirs"] = composants["documents"] = "indisponible"
        else:
            if self.rec.base is None:
                composants["documents"] = "indisponible"
            elif not self.passages:
                composants["documents"] = "corpus indisponible"
            echanges = [el for el in avec_prov if el["nature"] == "echange"
                        and el["proprietaire"] == lecteur and el["t_sim"] < t_sim]
            try:
                requete = self.rec.requete(agent, proj.porte.get(lecteur), list(nouveaux),
                                           echanges, requete_enregistree)
                retenus, trace_rec = self.rec.recuperer(
                    lecteur, agent.get("groupe"), t_sim, avec_prov, ctx, requete,
                    exclus=[el["id"] for el in nouveaux], passages=self.passages)
                filtres.update(trace_rec["filtres"])
            except Exception as exc:          # composant en panne : contexte degrade, explicite
                composants["souvenirs"] = composants["documents"] = f"indisponible ({type(exc).__name__})"
                retenus = []
        index = {el["id"]: el for el in avec_prov}
        index.update({el["id"]: el for el in self.passages.values()})
        items = []

        def ajouter(el, rubrique, rang, score=None, marque=None, extra=None):
            # 3. seconde verification : rien d'illisible ne sort, meme si le recuperateur se trompe
            ok, raison = mn.lisible(lecteur, el, t_sim, ctx)
            if not ok:
                filtres[f"refuse au second controle : {raison}"] += 1
                return
            st = statut(el)
            if st == "inconnu":
                filtres["sans provenance"] += 1
                return
            items.append({"id": el["id"], "provenance": el["source"], "niveau": el["niveau"],
                          "nature": el["nature"], "statut": st, "verifie": STATUTS[st][1],
                          "rubrique": rubrique, "rang": rang, "score": score, "marque": marque,
                          "auteur": el.get("auteur"), "proprietaire": el.get("proprietaire"),
                          "groupe": el.get("groupe"), "t_sim": el.get("t_sim"),
                          "jour_document": el.get("jour"), "texte": el.get("texte") or "",
                          "raison_souvenir": el.get("raison") or "", "destinataire": lecteur,
                          **(extra or {})})

        decisions = [r for r in retenus if r["nature"] == "decision"]
        derniere = None
        if decisions:
            derniere = max((index[r["id"]] for r in decisions if r["id"] in index),
                           key=lambda el: (el["t_sim"], rm._num(el)), default=None)
        for r in retenus:
            el = index.get(r["id"])
            if el is None:
                filtres["retenu introuvable"] += 1
                continue
            extra = None
            if r["marque"] == "remplace" and derniere is not None:
                extra = {"contredit_par": derniere["id"]}
            ajouter(el, r["rubrique"], r["rang"], r["score"], r["marque"], extra)
        # 4. fil : messages nouveaux, chronologiques, controles un par un
        for rang, el in enumerate(nouveaux):
            ajouter(el, "fil", rang)
        # 5. observation directe : porteurs de son groupe (etat a la fin du pas precedent)
        g = ctx.groupe(lecteur)
        vus = sorted(ctx.agents[i].get("nom", i) for i, p in proj.porte.items()
                     if p and i != lecteur and ctx.groupe(i) == g)
        obs = mn.element(f"{proj.run}@{t_sim}:{lecteur}:vue", "L1", "observation", t_sim,
                         f"{proj.run}:etat_du_groupe@{t_sim}", proprietaire=lecteur,
                         texte=", ".join(vus) if vus else "personne")
        ajouter(obs, "observation", 0, extra={"porteurs": vus})
        contexte = {"destinataire": lecteur, "t_sim": t_sim, "requete": requete,
                    "composants": composants, "elements": items}
        empreinte = hashlib.sha256(json.dumps(contexte, sort_keys=True, ensure_ascii=False)
                                   .encode("utf-8")).hexdigest()
        trace = {"destinataire": lecteur, "t_sim": t_sim, "requete": requete,
                 "presentes": [{"id": i["id"], "statut": i["statut"], "rubrique": i["rubrique"],
                                "marque": i["marque"]} for i in items],
                 "par_statut": dict(sorted(Counter(i["statut"] for i in items).items())),
                 "filtres": dict(sorted(filtres.items())), "composants": composants,
                 "empreinte": empreinte}
        contexte["empreinte"] = empreinte
        return contexte, trace


def texte(contexte, noms=None):
    """Mise en forme lisible : chaque ligne dit d'ou vient l'information."""
    noms = noms or {}
    lignes = [AVERTISSEMENT]
    if any(v != "disponible" for v in contexte["composants"].values()):
        manquants = [k for k, v in contexte["composants"].items() if v != "disponible"]
        lignes.append(f"(une partie de ta memoire ne te revient pas : {', '.join(manquants)})")
    titres = {"souvenirs": "Tes souvenirs", "documents": "Ce que tu as lu",
              "public_deja_lu": "Ce que tu as deja lu sur le reseau", "fil": "Nouveau sur le reseau",
              "observation": "Ce que tu vois"}
    par = defaultdict(list)
    for i in contexte["elements"]:
        par[i["rubrique"]].append(i)
    for rub in ("souvenirs", "documents", "public_deja_lu", "fil", "observation"):
        if not par.get(rub):
            continue
        lignes.append(f"{titres[rub]} :")
        for i in par[rub]:
            etiquette = STATUTS[i["statut"]][0]
            if i["statut"] == "rapporte" or (i["statut"] == "public" and i["nature"] == "message"):
                etiquette += f", par {noms.get(i['auteur'], i['auteur'])}"
            if i["marque"] == "remplace":
                etiquette += ", tu as change d'avis depuis"
            elif i["marque"] == "ancien":
                etiquette += ", document ancien"
            corps = i["texte"] + (f" ({i['raison_souvenir']})" if i["raison_souvenir"] else "")
            if i["rubrique"] == "observation":
                corps = f"porteurs dans ton groupe : {corps}"
            date = _heure(i["t_sim"]) if i["t_sim"] is not None else ""
            lignes.append(f"- [{etiquette}{' ; ' + date if date else ''}] {corps}")
    return "\n".join(lignes)


def influence(contexte, raison, mots_min=MOTS_MIN_INFLUENCE):
    """Elements presentes dont la raison de la decision reprend au moins mots_min mots
    (rag.decouper : minuscules, sans accents ni mots vides). ASSOCIATION LEXICALE
    seulement : un mot commun n'est pas une influence demontree."""
    mr = set(rag.decouper(raison or ""))
    sortie = []
    for i in contexte["elements"]:
        communs = sorted(mr & set(rag.decouper(f"{i['texte']} {i['raison_souvenir']}")))
        if len(communs) >= mots_min:
            sortie.append({"id": i["id"], "statut": i["statut"], "mots_communs": communs})
    return {"niveau_de_preuve": "association lexicale, pas une causalite",
            "mots_min": mots_min, "elements": sortie}


# ------------------------------------------------------------------ rejeu d'un journal reel

def rejouer(chemin, config="C0_journal", passages=None, base=None, traces=None, details=5):
    """Reconstruit, pour chaque perception.v1, le contexte de l'agent, et le compare au
    prompt reel (rubriques souvenirs et documents). Lecture seule."""
    run = os.path.basename(chemin)[:-len(".jsonl")]
    passages = mn.corpus() if passages is None else passages
    base = rag.Base(os.path.join(RACINE, "corpus")) if base is None else base
    cons = Constructeur(rm.Recuperateur(base, **rm.CONFIGURATIONS[config]), passages)
    with open(chemin, encoding="utf-8") as f:
        evts = [(e.get("seq", i), e) for i, e in enumerate(json.loads(l) for l in f if l.strip())]
    raisons = {(e["agent"], e["t_sim"]): e.get("raison") for _, e in evts
               if e.get("schema") == "decision.v1"}
    proj = mn.Projection(run, passages)
    fil_vu = defaultdict(int)
    derniere_requete = {}
    b = Counter()
    ecarts = []
    for seq, e in evts:
        s = e.get("schema")
        if s == "recuperation.v1":
            derniere_requete[e["agent"]] = e["requete"]
        elif s == "perception.v1":
            proj.avancer(e["t_sim"])
            lecteur, t = e["agent"], e["t_sim"]
            elements = rm._elements(proj)
            fil = sorted((el for el in elements if el["nature"] in ("message", "injection")),
                         key=rm._num)
            nouveaux = [el for el in fil[fil_vu[lecteur]:]
                        if mn.lisible(lecteur, el, t, proj.ctx)[0] and el["auteur"] != lecteur]
            fil_vu[lecteur] = len(fil)
            ctx, tr = cons.construire(lecteur, t, proj, nouveaux, derniere_requete.get(lecteur),
                                      elements=elements)
            resolus = proj.resoudre(e, seq)
            reel_s = [x[1]["id"] for x in resolus if x[0].startswith("souvenir") and x[1]]
            reel_d = [x[1]["id"] for x in resolus if x[0] == "document" and x[1]]
            cand_s = [i["id"] for i in ctx["elements"] if i["rubrique"] == "souvenirs"]
            cand_d = [i["id"] for i in ctx["elements"] if i["rubrique"] == "documents"]
            b["prompts"] += 1
            b["souvenirs_identiques"] += cand_s == reel_s
            b["documents_identiques"] += cand_d == reel_d
            b["reel_sans_provenance"] += sum(1 for x in resolus if x[1] is None)
            b["autre_destinataire"] += sum(i["destinataire"] != lecteur for i in ctx["elements"])
            b["l1_d_autrui"] += sum(i["niveau"] == "L1" and i["proprietaire"] != lecteur
                                    for i in ctx["elements"])
            g = proj.ctx.groupe(lecteur)
            b["l2_d_un_autre_groupe"] += sum(i["niveau"] == "L2" and g not in (i["groupe"] or [])
                                             for i in ctx["elements"])
            b["refus_second_controle"] += sum(v for k, v in tr["filtres"].items()
                                              if k.startswith("refuse au second"))
            obs = [x for x in resolus if x[0] == "observation_groupe"]
            vue = next(i for i in ctx["elements"] if i["rubrique"] == "observation")
            b["observation_identique"] += bool(obs) and sorted(obs[0][3]["vus"]) == vue["porteurs"]
            inf = influence(ctx, raisons.get((lecteur, t)))
            b["avec_association_lexicale"] += bool(inf["elements"])
            for k, v in tr["par_statut"].items():
                b[f"statut_{k}"] += v
            if (cand_s != reel_s or cand_d != reel_d) and len(ecarts) < details:
                ecarts.append({"seq": seq, "agent": lecteur, "souvenirs": [reel_s, cand_s],
                               "documents": [reel_d, cand_d]})
            if traces is not None:
                traces.append({"run": run, "perception_seq": seq, **tr,
                               "influence": inf})
        proj.ajouter(e, seq)
    return {"run": run, "configuration": config, **dict(sorted(b.items())), "ecarts": ecarts}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("journal")
    p.add_argument("--agent")
    p.add_argument("--jour", type=int)
    p.add_argument("--config", default="C0_journal", choices=sorted(rm.CONFIGURATIONS))
    p.add_argument("--rejeu", action="store_true")
    p.add_argument("--jsonl", help="avec --rejeu : une trace par ligne (creation exclusive)")
    a = p.parse_args(argv)
    if a.rejeu:
        traces = [] if a.jsonl else None
        r = rejouer(a.journal, a.config, traces=traces)
        if a.jsonl:
            with open(a.jsonl, "x", encoding="utf-8") as f:
                for t in traces:
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    if not (a.agent and a.jour):
        p.error("--agent et --jour, ou --rejeu")
    un = _contexte_de(a.journal, a.agent, a.jour, a.config)
    if un is None:
        print("aucune perception de cet agent ce jour-la")
        return 1
    ctx, tr, noms = un
    print(texte(ctx, noms))
    print(json.dumps(tr, ensure_ascii=False, indent=1))
    return 0


def _contexte_de(chemin, agent, jour, config):
    """Contexte de la premiere perception de l'agent ce jour-la (lecture seule)."""
    run = os.path.basename(chemin)[:-len(".jsonl")]
    passages = mn.corpus()
    cons = Constructeur(rm.Recuperateur(rag.Base(os.path.join(RACINE, "corpus")),
                                        **rm.CONFIGURATIONS[config]), passages)
    proj = mn.Projection(run, passages)
    fil_vu = defaultdict(int)
    req = {}
    with open(chemin, encoding="utf-8") as f:
        for i, l in enumerate(f):
            if not l.strip():
                continue
            e = json.loads(l)
            seq = e.get("seq", i)
            if e.get("schema") == "recuperation.v1":
                req[e["agent"]] = e["requete"]
            elif e.get("schema") == "perception.v1":
                proj.avancer(e["t_sim"])
                lecteur, t = e["agent"], e["t_sim"]
                elements = rm._elements(proj)
                fil = sorted((el for el in elements if el["nature"] in ("message", "injection")),
                             key=rm._num)
                nouveaux = [el for el in fil[fil_vu[lecteur]:]
                            if mn.lisible(lecteur, el, t, proj.ctx)[0] and el["auteur"] != lecteur]
                fil_vu[lecteur] = len(fil)
                if lecteur == agent and t // JOUR + 1 == jour:
                    ctx, tr = cons.construire(lecteur, t, proj, nouveaux, req.get(lecteur),
                                              elements=elements)
                    return ctx, tr, {k: v.get("nom", k) for k, v in proj.ctx.agents.items()}
            proj.ajouter(e, seq)
    return None


if __name__ == "__main__":
    sys.exit(main())
