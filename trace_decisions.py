"""Phase 3, etape 3 : la trace de chaque decision LLM, reconstruite du journal.

Bibliotheque standard seulement, aucun service, aucun appel au modele : elle
marche sans Langfuse, et ne peut pas changer une simulation (elle lit apres coup).

    python3 trace_decisions.py runs/<run>.jsonl                 # resume
    python3 trace_decisions.py runs/<run>.jsonl --jsonl F       # une trace par ligne (creation exclusive)
    python3 trace_decisions.py runs/<run>.jsonl --agent ines --jour 3   # une decision en clair

Une trace = ce qu'un outil comme Langfuse montrerait pour un appel, ici joint par
(agent, t_sim) dans le journal :
  prompt       empreinte du gabarit, archive (commit, prompts, corpus) de l'en-tete ;
  modele       taille, nom, temperature, graine du run et graine de l'appel
               (recalculee comme ClientLLM.graine_appel) ;
  recuperation requete et documents (recuperation.v1) ;
  memoire      chaque element injecte, avec niveau, provenance run#seq et verdict
               d'acces (memoire_niveaux) ;
  reponse      reponse brute du modele, mot pour mot ;
  decision     geste, categorie, sens, raison, validite ; incident eventuel ;
  temps        latence reelle, reflexion simulee, t_decision et t_effet ;
  ombres       les decisions temoins posees au meme instant.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import defaultdict

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402

JOUR = mn.JOUR


def graine_appel(graine_llm, cle):
    """Comme ephemere.llm.ClientLLM.graine_appel (sans importer le client)."""
    if graine_llm is None or cle is None:
        return None
    return int(hashlib.sha256(f"{graine_llm}:{cle}".encode()).hexdigest()[:8], 16)


def traces(chemin, passages=None):
    """Liste des traces des decisions LLM du run, dans l'ordre du journal."""
    run = os.path.basename(chemin)[:-len(".jsonl")]
    proj = mn.Projection(run, mn.corpus() if passages is None else passages)
    entete, sortie = None, []
    ombres = defaultdict(list)
    evts = []
    with open(chemin, encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            if ligne.strip():
                e = json.loads(ligne)
                evts.append((e.get("seq", i), e))
    for seq, e in evts:
        if e.get("schema") == "ombre.v1":
            ombres[(e["agent"], e["t_decision"])].append(
                {"seq": seq, "masque": e["masque"], "porte": e["porte"], "categorie": e["categorie"],
                 "valide": e["valide"], "incident": e["incident"], "latence_s": e.get("latence_s")})
    # 1er passage : contexte de chaque (agent, t_sim). Dans le journal, decision.v1
    # precede sa perception.v1 et sa recuperation.v1 : on ne peut pas joindre au fil.
    contexte = defaultdict(dict)
    decisions = []
    for seq, e in evts:
        s = e.get("schema") or ""
        if entete is None:
            entete = e
        cle = (e.get("agent"), e.get("t_sim"))
        if s == "recuperation.v1":
            contexte[cle]["recuperation"] = {"seq": seq, "requete": e["requete"],
                                             "resultats": e["resultats"]}
        elif s == "perception.v1":
            proj.avancer(e["t_sim"])
            contexte[cle].update(
                perception_seq=seq, reponse_brute=e.get("reponse_brute"),
                memoire=[{"rubrique": r, "id": el and el["id"], "niveau": el and el["niveau"],
                          "acces": ok, "raison": raison}
                         for r, el, (ok, raison), _ in proj.resoudre(e, seq)])
        elif s == "incident.v1":
            contexte[cle]["incident"] = {"seq": seq, "nature": e["nature"], "details": e["details"]}
        elif s == "decision.v1" and str(e.get("moteur", "")).startswith("llm"):
            decisions.append((seq, e))
        proj.ajouter(e, seq)
    # 2e passage : une trace par decision LLM.
    modeles = entete.get("modeles") or {}
    g = entete.get("graine_llm")
    for seq, e in decisions:
        c = contexte.get((e["agent"], e["t_sim"]), {})
        sortie.append({
            "trace": f"{run}#{seq}", "run": run, "agent": e["agent"], "t_sim": e["t_sim"],
            "jour": e["t_sim"] // JOUR + 1,
            "prompt": {"empreinte_gabarit": entete.get("empreinte_prompt"),
                       "archive": entete.get("archive"),
                       "definitions": entete.get("definitions"),
                       "sortie_structuree": entete.get("sortie_structuree"),
                       "memoire_sens": entete.get("memoire_sens")},
            "modele": {"taille": e["moteur"], "nom": modeles.get(e["moteur"]),
                       "temperature": entete.get("temperature"), "graine_run": g,
                       "graine_appel": graine_appel(g, f"decision:{e['agent']}:{e['t_sim']}")},
            "recuperation": c.get("recuperation"),
            "perception_seq": c.get("perception_seq"),
            "memoire": c.get("memoire", []),
            "reponse_brute": e.get("reponse_brute", c.get("reponse_brute")),
            "decision": {"seq": seq, "porte": e["porte"], "categorie": e["categorie"],
                         "sens": e["sens"], "raison": e["raison"], "valide": e["valide"]},
            "incident": c.get("incident"),
            "temps": {"latence_s": e.get("latence_s"), "reflexion_min": e.get("reflexion_min"),
                      "t_decision": e.get("t_decision"), "t_effet": e.get("t_effet")},
            "ombres": ombres.get((e["agent"], e["t_sim"]), []),
        })
    return sortie


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("journal")
    p.add_argument("--jsonl", help="une trace par ligne (creation exclusive)")
    p.add_argument("--agent")
    p.add_argument("--jour", type=int)
    a = p.parse_args(argv)
    t = traces(a.journal)
    if a.jsonl:
        with open(a.jsonl, "x", encoding="utf-8") as f:
            for x in t:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    choisies = [x for x in t if (a.agent is None or x["agent"] == a.agent)
                and (a.jour is None or x["jour"] == a.jour)]
    if a.agent or a.jour:
        print(json.dumps(choisies, ensure_ascii=False, indent=1))
    else:
        sans_rec = sum(x["recuperation"] is None for x in t)
        sans_prov = sum(1 for x in t for m in x["memoire"] if m["id"] is None and m["rubrique"] != "agregat_campus")
        print(f"{len(t)} decisions LLM tracees ; sans recuperation : {sans_rec} ; "
              f"elements de memoire sans provenance : {sans_prov} ; "
              f"avec incident : {sum(x['incident'] is not None for x in t)} ; "
              f"ombres rattachees : {sum(len(x['ombres']) for x in t)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
