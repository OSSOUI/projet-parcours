"""Classement des injections par tests/verifier_clic_godot.classer.

1. Traces fabriquees ici (declarees comme telles) : chaque classe est reconnue, et
   aucune trace incoherente n'est acceptee comme clic humain.
2. Optionnel : la trace ecrite par la vraie scene Godot pendant le banc
   godot/verifier_refonte.gd, confrontee aux evenements de son scenario controle :
   le clic fabrique par le banc doit etre classe clic_simule, l'injection de
   l'autre client autre_client.

    .venv/bin/python tests/test_verifier_clic.py [<scenario> <trace_godot.jsonl>]
"""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

from verifier_clic_godot import classer  # noqa: E402

echecs = 0


def ok(nom, cond, detail=""):
    global echecs
    print(f"  {'ok  ' if cond else 'ECHEC'} {nom}" + (f"  [{detail}]" if not cond else ""))
    echecs += 0 if cond else 1


def demande(ref, type_, **k):
    return {"type": type_, "ref": ref, "nature": "relais_massif", "origine": "clic_souris"
            if type_ != "demande_programme" else "programme", "run": "r", "t_sim_affiche": 100, **k}


INJ = {"schema": "injection.v1", "nature": "relais_massif", "source": "scene_godot",
       "commande_id": "C1", "seq": 9, "t_sim": 120}
HUMAIN = demande("a", "clic_humain", input_bouton_enfonce=True, affichage="macOS")
ACC = {"type": "accuse", "ref": "a", "commande_id": "C1", "ok": True}
RECU = {"type": "evenement", "schema": "injection.v1", "seq": 9, "commande_id": "C1", "ref": "a"}

print("1. traces fabriquees")
c, ch = classer(INJ, [HUMAIN, ACC, RECU])
ok("clic humain complet", c == "clic_humain" and ch.get("recu") == RECU, c)
ok("clic simule", classer(INJ, [demande("a", "clic_simule", input_bouton_enfonce=False), ACC])[0] == "clic_simule")
ok("demande du programme", classer(INJ, [demande("a", "demande_programme"), ACC])[0] == "demande_programme")
ok("commande_id inconnu : autre client", classer(INJ, [HUMAIN, {**ACC, "commande_id": "C2"}])[0] == "autre_client")
ok("accuse sans demande de cette trace : autre client",
   classer(INJ, [HUMAIN, {**ACC, "ref": None}])[0] == "autre_client")
ok("source autre que la scene : autre source", classer({**INJ, "source": "client_test"}, [HUMAIN, ACC])[0] == "autre_source")
ok("trace sans demande (avant refonte)", classer(INJ, [RECU])[0] == "trace_sans_demande")
ok("nature differente : pas cette demande", classer({**INJ, "nature": "message"}, [HUMAIN, ACC])[0] == "autre_client")
for nom, faux in [("bouton non enfonce", {"input_bouton_enfonce": False}), ("affichage headless", {"affichage": "headless"}),
                  ("origine programme", {"origine": "programme"}), ("champ manquant", {"input_bouton_enfonce": None})]:
    ok(f"« clic_humain » incoherent ({nom}) refuse", classer(INJ, [{**HUMAIN, **faux}, ACC])[0] == "clic_simule")

if len(sys.argv) == 3:
    print("2. trace de la scene Godot (banc verifier_refonte, scenario controle)")
    sc, chemin = sys.argv[1], sys.argv[2]
    trace = [json.loads(l) for l in open(chemin, encoding="utf-8") if l.strip()]
    inj = json.load(open(os.path.join(sc, "etape_injection.json")))["evenement"]
    autre = json.load(open(os.path.join(sc, "etape_autre_client.json")))["evenement"]
    c, ch = classer(inj, trace)
    ok("le clic fabrique par le banc est classe clic_simule, chaine complete",
       c == "clic_simule" and "recu" in ch and ch["recu"]["ref"] == ch["demande"]["ref"], c)
    ok("l'injection de l'autre client est classee autre_source (source client_test)",
       classer(autre, trace)[0] == "autre_source")
    ok("la meme injection signee scene_godot par un autre client : autre_client",
       classer({**autre, "source": "scene_godot"}, trace)[0] == "autre_client")
    ok("aucune ligne clic_humain dans la trace du banc", not any(t.get("type") == "clic_humain" for t in trace))

print("verifier_clic : " + ("TOUT PASSE" if echecs == 0 else f"{echecs} ECHEC(S)"))
sys.exit(1 if echecs else 0)
