"""Preuve d'un clic humain sur "Relais massif" dans la scene Godot (moteur v1).

Lecture seule : confronte le journal d'un run v1 a la trace EPHEMERE_TRACE que
main.gd ecrit pendant la demonstration. Rien n'est ecrit, rien n'est lance.

    .venv/bin/python tests/verifier_clic_godot.py runs/<run>.jsonl <trace_godot>.jsonl

Ce que la verification etablit :
  1. le journal contient une injection.v1 relais_massif appliquee, venue du pont
     (source scene_godot, commande_id du pont, minute affichee par la scene) ;
  2. la scene Godot a recu cet evenement precis (meme run, meme seq dans sa trace) ;
  3. l'article a atteint la perception des agents LLM a leur decision suivante.

Ce qu'elle n'etablit PAS : le pont marque "scene_godot" toute demande recue par
WebSocket, et la trace de main.gd ne note pas les clics. Que la demande vienne
d'un clic dans Godot repose donc sur une condition d'experience a consigner :
Godot etait le seul client connecte au pont (le pont l'affiche : "N client(s)").
"""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import commandes as cmd  # noqa: E402
from ephemere import journal as J  # noqa: E402


def verifier(chemin_journal, chemin_trace):
    evts = J.lire(chemin_journal)
    trace = [json.loads(l) for l in open(chemin_trace, encoding="utf-8") if l.strip()]
    run = evts[0].get("run")
    res = []

    def ok(nom, cond, detail=""):
        res.append((nom, bool(cond)))
        print(f"  {'ok  ' if cond else 'ECHEC'} {nom}" + (f"  [{detail}]" if not cond and detail else ""))

    ok("journal d'un run v1", evts[0].get("modele_social", "v1") != "v2", evts[0].get("modele_social"))
    inj = [e for e in evts if e["schema"] == "injection.v1" and e.get("nature") == "relais_massif"]
    ok(f"{len(inj)} injection(s) relais_massif au journal", inj)
    if not inj:
        return False
    i0 = inj[0]
    ok("appliquee, venue du pont (source scene_godot, commande_id du pont)",
       i0.get("statut") == "appliquee" and i0.get("source") == "scene_godot"
       and not str(i0.get("commande_id", "local-")).startswith("local-"), i0)
    ok("minute affichee par la scene au moment de la demande, anterieure a l'application",
       i0.get("t_sim_scene") is not None and i0["t_sim_scene"] <= i0["t_sim"], i0.get("t_sim_scene"))
    ok("article ecrit dans l'evenement", i0.get("details", {}).get("texte") == cmd.TEXTE_RELAIS)

    recu = [t for t in trace if t.get("schema") == "injection.v1" and t.get("seq") == i0.get("seq")
            and t.get("run") in (run, "")]
    ok(f"la scene Godot a recu cet evenement (seq {i0.get('seq')}) d'apres sa trace", recu)
    ok("la trace Godot couvre le run (meme nom de run)", any(t.get("run") == run for t in trace))

    pop = next(e for e in evts if e["schema"] == "population.v1")
    llm = {a["id"] for a in pop["agents"] if a["moteur"] != "regles"}
    lus = {p["agent"] for p in evts if p["schema"] == "perception.v1" and p["t_sim"] >= i0["t_sim"]
           and any(m.get("auteur") == "_injection" and m.get("texte") == cmd.TEXTE_RELAIS
                   for m in p.get("messages") or [])}
    ok(f"propagation : article percu par {len(lus)}/{len(llm)} agents LLM", llm and lus == llm,
       sorted(llm - lus))
    print("\nlimite : le clic lui-meme n'est pas trace par main.gd ; consigner que Godot etait "
          "le seul client du pont.")
    return all(c for _, c in res)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sys.exit(0 if verifier(sys.argv[1], sys.argv[2]) else 1)
