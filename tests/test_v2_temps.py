"""Lot 3 de la V2 : temps simule des decisions fixe par la configuration,
separe de la latence reelle du modele. Aucun appel au modele (LLM simule).

Lancer : .venv/bin/python tests/test_v2_temps.py
"""
import copy
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import simuler                                  # noqa: E402
from client_simule import ClientSimule          # noqa: E402

CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
with open(CONFIG_V2, encoding="utf-8") as f:
    CV2 = json.load(f)
DUREES = CV2["ephemere_v2"]["temps_decision"]["par_moteur"]
echecs = []
REJETS = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def run(argv, config=CONFIG_V2, latence="aleatoire"):
    """Un run court, LLM simule a latence variable (non graine). Renvoie les evenements."""
    with tempfile.TemporaryDirectory() as d:
        a = simuler.analyser(argv + ["--config", config, "--energie", "non", "--nom", "t"])
        ch = simuler.executer_v1(a, dossier=d, client=ClientSimule(graine=a.graine,
                                                                   latence=latence))
        rej = ch[:-len(".jsonl")] + ".rejets.jsonl"
        if os.path.exists(rej):
            with open(rej, encoding="utf-8") as f:
                REJETS.extend(json.loads(l)["raison"] for l in f if l.strip())
        with open(ch, encoding="utf-8") as f:
            return [json.loads(l) for l in f]


def trajectoire(evts):
    """Tout ce qui se passe dans le monde simule, sans les temps reels."""
    return [(e["schema"], e["t_sim"], e.get("agent"), e.get("porte"), e.get("categorie"),
             e.get("t_decision"), e.get("reflexion_min"), e.get("taux_adoption"))
            for e in evts if e["schema"] in ("decision.v1", "indicateurs.v1", "publication.v1")]


def latences(evts):
    return [e["latence_s"] for e in evts if e["schema"] == "decision.v1"
            and e.get("latence_s") is not None]


ARGS = ["--agents", "8", "--jours", "3", "--graine", "11", "--mode", "asynchrone"]

print("1. Asynchrone V2 : meme graine, latences reelles differentes, meme trajectoire")
r1, r2 = run(ARGS), run(ARGS)
verifier("les latences reelles different d'un run a l'autre", latences(r1) != latences(r2))
verifier("la trajectoire simulee est identique", trajectoire(r1) == trajectoire(r2))
dec = [e for e in r1 if e["schema"] == "decision.v1"]
ATTENDU = {m: (0 if m == "regles" else v) for m, v in DUREES.items()}
verifier("reflexion_min = duree configuree (LLM) ; 0 pour les regles (contrat)",
         all(e["reflexion_min"] == ATTENDU[e["moteur"]] for e in dec),
         {(e["moteur"], e["reflexion_min"]) for e in dec})
verifier("des decisions des deux moteurs sont journalisees",
         {e["moteur"] for e in dec} >= {"regles", "llm_grand"}, {e["moteur"] for e in dec})
verifier("aucun evenement rejete par le contrat", REJETS == [], REJETS[:2])
verifier("les deux temps sont journalises (latence_s reelle, reflexion_min simulee)",
         all("latence_s" in e and "reflexion_min" in e for e in dec)
         and any(e["latence_s"] for e in dec if e["moteur"] != "regles"))
verifier("t_effet = t_decision + duree", all(e["t_effet"] - e["t_decision"]
                                             == ATTENDU[e["moteur"]] for e in dec))
# Meme duree par decision : l'intervalle entre deux decisions d'un agent vaut sa
# cadence de profil (modele, inchangee) + la duree de decision + un alea de +/-120
# min ; une fois la cadence retiree, il reste la meme duree pour les deux moteurs.
import statistics as _st
_pop = next(e for e in r1 if e["schema"] == "population.v1")
_prof = {a["id"]: a["profil"] for a in _pop["agents"]}
_cad = {k: v["cadence_min"] for k, v in CV2["profils"].items()}
def _surplus(m):
    par = {}
    for e in dec:
        if e["moteur"] == m:
            par.setdefault(e["agent"], []).append(e["t_effet"])
    return [b - a - _cad[_prof[ag]] for ag, ts in par.items() for a, b in zip(ts, ts[1:])]
s_r, s_l = _surplus("regles"), _surplus("llm_grand")
print(f"      intervalle moins cadence du profil : regles {_st.mean(s_r):.0f} min (n={len(s_r)}), "
      f"LLM {_st.mean(s_l):.0f} min (n={len(s_l)}) ; duree configuree {DUREES['regles']}")
verifier("regles et LLM : meme duree par decision (intervalle - cadence, a l'alea pres)",
         abs(_st.mean(s_r) - DUREES["regles"]) <= 60 and abs(_st.mean(s_l) - DUREES["llm_grand"]) <= 60)

print("2. Temoin : sans le bloc temps_decision, la latence reelle decide (V1)")
c = copy.deepcopy(CV2)
del c["ephemere_v2"]["temps_decision"]
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
    json.dump(c, f)
    sans_bloc = f.name
try:
    t1, t2 = run(ARGS, config=sans_bloc), run(ARGS, config=sans_bloc)
    verifier("sans le bloc, la trajectoire depend de la latence reelle",
             trajectoire(t1) != trajectoire(t2))

    print("3. Synchrone : le bloc temps_decision ne change rien")
    s_avec = run(["--agents", "8", "--jours", "3", "--graine", "11"], latence="fixe")
    s_sans = run(["--agents", "8", "--jours", "3", "--graine", "11"], config=sans_bloc,
                 latence="fixe")
    verifier("synchrone avec et sans le bloc : meme trajectoire",
             trajectoire(s_avec) == trajectoire(s_sans))
    verifier("synchrone : reflexion_min = 0",
             all(e["reflexion_min"] == 0 for e in s_avec if e["schema"] == "decision.v1"))
finally:
    os.unlink(sans_bloc)

print("4. Configuration")
verifier("config V2 : meme duree simulee pour tous les moteurs (regles comprises)",
         len(set(DUREES.values())) == 1 and set(DUREES) >= {"llm_grand", "regles"}, DUREES)
agents = [{"moteur": "llm_grand"}, {"moteur": "regles"}]
verifier("constante", simuler.lire_temps_decision(
    {"ephemere_v2": {"temps_decision": {"constante": 45}}}, agents)
    == {"llm_grand": 45, "regles": 45})
verifier("absent : None (V1)", simuler.lire_temps_decision({}, agents) is None)
for bloc, nom in (({"par_moteur": {"llm_grand": 60}}, "moteur sans duree"),
                  ({"constante": -1}, "duree negative")):
    try:
        simuler.lire_temps_decision({"ephemere_v2": {"temps_decision": bloc}}, agents)
        verifier(f"refuse : {nom}", False)
    except SystemExit:
        verifier(f"refuse : {nom}", True)

print()
print("ECHEC" if echecs else "OK", f"({len(echecs)} echec(s))" if echecs else "")
sys.exit(1 if echecs else 0)
