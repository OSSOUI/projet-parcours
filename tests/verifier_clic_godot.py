"""Preuve d'un clic humain sur "Relais massif" dans la scene Godot (moteur v1).

Lecture seule : confronte le journal d'un run v1 a la trace EPHEMERE_TRACE que
main.gd ecrit pendant la demonstration. Rien n'est ecrit, rien n'est lance.

    .venv/bin/python tests/verifier_clic_godot.py runs/<run>.jsonl <trace_godot>.jsonl

Depuis la refonte du 17/12, main.gd trace chaque demande d'injection au moment
ou elle part, avec son origine, puis l'accuse du pont (meme "ref", plus le
commande_id), puis l'injection.v1 recue (meme commande_id, meme "ref").
Chaque injection relais_massif du journal est classee :

  clic_humain        demande partie d'un clic sur le bouton, bouton gauche vu
                     enfonce par le moteur d'entrees de Godot, dans une fenetre ;
  clic_simule        un evenement de clic remis a la scene par un programme
                     (banc de test) : le moteur d'entrees ne voit aucun bouton ;
  demande_programme  appel direct de la scene, sans clic ;
  autre_client       source scene_godot mais commande_id inconnu de cette trace
                     (un autre client du pont, ou une autre scene) ;
  autre_source       source autre que scene_godot (outil, test, simulation) ;
  trace_sans_demande trace anterieure a la refonte : le clic n'y est pas note.

La verification passe si une injection relais_massif est classee clic_humain
et si toute la chaine se tient : demande -> accuse -> injection.v1 au journal
-> reception par la scene -> perception par les agents LLM.

Limites, a consigner avec le resultat : un clic injecte au niveau du systeme
(outil d'automatisation de la souris) passe par le moteur d'entrees comme un
vrai clic, et le fichier de trace n'est ni signe ni horodate par un tiers. La
trace etablit l'origine dans la scene, pas l'identite de la personne ; une
validation manuelle (observateur, capture video) reste la preuve d'un clic
humain.
"""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import commandes as cmd  # noqa: E402
from ephemere import journal as J  # noqa: E402

TYPES_DEMANDE = ("clic_humain", "clic_simule", "demande_programme")


def classer(injection, trace):
    """Classe une injection.v1 d'apres la trace de la scene. Renvoie (classe, chaine)."""
    demandes = {t["ref"]: t for t in trace if t.get("type") in TYPES_DEMANDE and t.get("ref")}
    if injection.get("source") != "scene_godot":
        return "autre_source", {}
    if not demandes:
        return "trace_sans_demande", {}
    cid = injection.get("commande_id")
    accuse = next((t for t in trace if t.get("type") == "accuse" and cid is not None
                   and t.get("commande_id") == cid and t.get("ref") in demandes), None)
    if accuse is None:
        return "autre_client", {}
    demande = demandes[accuse["ref"]]
    if demande.get("nature") != injection.get("nature"):
        return "autre_client", {"demande": demande, "accuse": accuse}
    chaine = {"demande": demande, "accuse": accuse}
    recu = next((t for t in trace if t.get("schema") == "injection.v1" and t.get("commande_id") == cid), None)
    if recu is not None:
        chaine["recu"] = recu
    classe = demande["type"]
    if classe == "clic_humain" and not (demande.get("origine") == "clic_souris"
                                        and demande.get("input_bouton_enfonce") is True
                                        and demande.get("affichage") not in (None, "headless")):
        classe = "clic_simule"   # incoherent : ne compte pas comme humain
    return classe, chaine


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
    classes = [(e, *classer(e, trace)) for e in inj]
    for e, c, _ in classes:
        print(f"    seq {e.get('seq')} ({e.get('t_sim_lisible')}) : {c}")
    humain = [(e, ch) for e, c, ch in classes if c == "clic_humain"]
    ok("une injection relais_massif vient d'un clic humain trace par la scene", humain,
       ", ".join(sorted({c for _, c, _ in classes})))
    if not humain:
        if any(c == "trace_sans_demande" for _, c, _ in classes):
            print("\ntrace anterieure a la refonte du 17/12 : le clic n'y est pas note.")
        return False
    i0, chaine = humain[0]
    d = chaine["demande"]
    ok("chaine : demande -> accuse (meme ref) -> commande_id de l'injection",
       chaine["accuse"]["ref"] == d["ref"] and chaine["accuse"].get("ok") is True, chaine["accuse"])
    ok("demande du meme run, partie avant l'application",
       d.get("run") in (run, "") and int(d.get("t_sim_affiche", 0)) <= i0["t_sim"], d)
    ok("appliquee, venue du pont (source scene_godot, commande_id du pont)",
       i0.get("statut") == "appliquee" and not str(i0.get("commande_id", "local-")).startswith("local-"), i0)
    ok("minute affichee par la scene au moment de la demande, anterieure a l'application",
       i0.get("t_sim_scene") is not None and i0["t_sim_scene"] <= i0["t_sim"], i0.get("t_sim_scene"))
    ok("article ecrit dans l'evenement", i0.get("details", {}).get("texte") == cmd.TEXTE_RELAIS)
    recu = chaine.get("recu")
    ok(f"la scene Godot a recu cet evenement (seq {i0.get('seq')}), relie a la demande",
       recu is not None and recu.get("seq") == i0.get("seq") and recu.get("ref") == d["ref"], recu)

    pop = next(e for e in evts if e["schema"] == "population.v1")
    llm = {a["id"] for a in pop["agents"] if a["moteur"] != "regles"}
    lus = {p["agent"] for p in evts if p["schema"] == "perception.v1" and p["t_sim"] >= i0["t_sim"]
           and any(m.get("auteur") == "_injection" and m.get("texte") == cmd.TEXTE_RELAIS
                   for m in p.get("messages") or [])}
    ok(f"propagation : article percu par {len(lus)}/{len(llm)} agents LLM", llm and lus == llm,
       sorted(llm - lus))
    print("\nlimite : un clic fabrique au niveau du systeme passe pour humain et la trace n'est "
          "pas signee ; joindre une validation manuelle (observateur ou video).")
    return all(c for _, c in res)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sys.exit(0 if verifier(sys.argv[1], sys.argv[2]) else 1)
