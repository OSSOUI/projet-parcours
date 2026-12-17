"""Lot 2 de la V2 : perception imparfaite, seuil des suiveurs, lassitude
probabiliste, influence de la figure populaire. Aucun appel au modele.

Lancer : .venv/bin/python tests/test_v2_dynamique.py
"""
import copy
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import simuler                                                    # noqa: E402
from client_simule import ClientSimule                            # noqa: E402
from ephemere import population                                   # noqa: E402
from ephemere.monde import Monde                                  # noqa: E402
from ephemere.perception_v2 import PerceptionV2                   # noqa: E402
from ephemere.regles_ephemere_v2 import (ReglesEphemereV2, lire_lassitude,  # noqa: E402
                                         probabilite_lassitude)
from ephemere.regles_v1 import Regles                             # noqa: E402

CONFIG_V1 = os.path.join(RACINE, "config", "tessaline.json")
CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
with open(CONFIG_V2, encoding="utf-8") as f:
    CV2 = json.load(f)
PARAMS = CV2["ephemere_v2"]["perception"]
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def agent(i, profil, groupe, porte=False, seuil=0.3, moteur="regles", minutes_porte=0):
    return {"id": f"a{i}", "nom": f"A{i}", "profil": profil, "groupe": groupe,
            "porte": porte, "seuil": seuil, "moteur": moteur, "categorie": "aucun_sens",
            "sens": "", "memoire": [], "minutes_porte": minutes_porte,
            "derniere_decision": 0, "vu_jusqu_a": 0, "personnalite": ""}


def run(argv, client=None):
    with tempfile.TemporaryDirectory() as d:
        a = simuler.analyser(argv + ["--energie", "non", "--nom", "t"])
        ch = simuler.executer_v1(a, dossier=d, client=client)
        with open(ch, encoding="utf-8") as f:
            evts = [json.loads(l) for l in f]
    return evts


def decisions(evts):
    return [(e["t_sim"], e["agent"], e["porte"], e["categorie"])
            for e in evts if e["schema"] == "decision.v1"]


print("1. Bornes de la probabilite de lassitude")
params = lire_lassitude(CV2)["suiveur"]
ps = [probabilite_lassitude(params, j, s) for j in range(0, 200) for s in (False, True)]
verifier("p dans [0, p_max] pour 0..199 jours", all(0 <= p <= params["p_max"] for p in ps))
verifier("p atteint p_max quand le port dure", max(ps) == params["p_max"])
neg = dict(params, base=-5.0)
verifier("p borne a 0 si la formule est negative", probabilite_lassitude(neg, 0, False) == 0.0)
verifier("sans meneur augmente p", probabilite_lassitude(params, 1, True)
         > probabilite_lassitude(params, 1, False))
for manque in ("base", "p_max"):
    c = copy.deepcopy(CV2)
    del c["ephemere_v2"]["lassitude_proba"]["profils"]["suiveur"][manque]
    try:
        lire_lassitude(c)
        verifier(f"cle {manque} manquante refusee", False)
    except SystemExit:
        verifier(f"cle {manque} manquante refusee", True)

print("2. Seuil minimal des suiveurs (V2 seulement)")
seuils = [a["seuil"] for g in range(30)
          for a in population.construire(CONFIG_V2, 20, g)[0] if a["profil"] == "suiveur"]
verifier("V2 : seuils des suiveurs >= 0.15", min(seuils) >= 0.15, min(seuils))
seuils_v1 = [a["seuil"] for g in range(30)
             for a in population.construire(CONFIG_V1, 20, g)[0] if a["profil"] == "suiveur"]
verifier("V1 : des seuils sous 0.15 existent toujours", min(seuils_v1) < 0.15)

print("3. Observations coherentes avec le monde")
agents, _ = population.construire(CONFIG_V2, 20, 5)
for i, a in enumerate(agents):
    a["porte"] = i % 3 == 0
    a["minutes_porte"] = 2880 if a["porte"] else 0
monde = Monde(agents, CV2.get("perception"))
perc = PerceptionV2(PARAMS, graine=5)
coherent = True
for a in agents:
    for t in (1440, 1500, 2880):
        o = perc.observer(a, monde, t)
        reels = {x["id"] for x in agents if x["porte"]}
        groupe = {x["id"] for x in agents if x["groupe"] == a["groupe"] and x["id"] != a["id"]}
        coherent &= set(o["porteurs_groupe"]) == reels & groupe
        coherent &= set(o["groupe"]) == groupe
        coherent &= len(o["contacts"]) == min(PARAMS["contacts_campus"],
                                              sum(x["groupe"] != a["groupe"] for x in agents))
        coherent &= all(monde.agents[c]["groupe"] != a["groupe"] for c in o["contacts"])
        coherent &= set(o["porteurs_contacts"]) == reels & set(o["contacts"])
        coherent &= set(o["meneurs_vus"]) <= reels
        coherent &= all(monde.agents[m]["profil"] in ("pionnier", "figure_populaire")
                        for m in o["meneurs_vus"])
verifier("porteurs vus = porteurs reels, contacts hors groupe, meneurs reels", coherent)
a0 = agents[0]
verifier("memes contacts dans la journee", perc.contacts(a0, monde, 1440)
         == perc.contacts(a0, monde, 2000))
jours = {tuple(perc.contacts(a0, monde, j * 1440)) for j in range(10)}
verifier("contacts renouveles d'un jour a l'autre", len(jours) > 1)
verifier("un appel au meme instant relit l'observation", perc.observer(a0, monde, 2880)
         is perc.observer(a0, monde, 2880))
verifier("observation precedente = la derniere avant t",
         perc.precedente(a0, 2880)["t_sim"] == 1500)
monde.poids_campus = 0
verifier("campus coupe : aucun contact", perc.contacts(a0, monde, 4320) == [])
monde.poids_campus = 0.6

print("4. Flux de hasard separes")
ag1, _ = population.construire(CONFIG_V2, 20, 9)
ag2, _ = population.construire(CONFIG_V2, 20, 9)
m1, m2 = Monde(ag1), Monde(ag2)
p_bruit = PerceptionV2(PARAMS, 9)
p_sans = PerceptionV2(dict(PARAMS, bruit_sigma=0.0), 9)
verifier("le bruit ne change pas les contacts tires",
         all(p_bruit.contacts(a, m1, t) == p_sans.contacts(b, m2, t)
             for a, b in zip(ag1, ag2) for t in (0, 1440, 7200)))
verifier("le bruit est reproductible", p_bruit.bruit(ag1[0], 1440) == p_bruit.bruit(ag2[0], 1440))
pk = PerceptionV2(dict(PARAMS, contacts_campus=6), 9)
verifier("changer k ne change pas le bruit", pk.bruit(ag1[3], 2880) == p_bruit.bruit(ag1[3], 2880))
bornes = all(0 <= PerceptionV2(dict(PARAMS, bruit_sigma=2.0), g).percu_regles(a, m1, 1440) <= 1
             for g in range(20) for a in ag1)
verifier("perception bruitee bornee a [0, 1] (sigma = 2)", bornes)

print("5. Pas d'abandon simultane de tous les suiveurs (scenarios simules)")
tous, total, abandons = 0, 0, 0
for g in range(200):
    ags = [agent(i, "suiveur", "residence_a", porte=True, seuil=0.15, minutes_porte=5 * 1440)
           for i in range(10)]
    m = Monde(ags)
    m.perception_v2 = PerceptionV2(PARAMS, g)
    r = ReglesEphemereV2(g, lassitude={"suiveur": params})
    ds = [r.decider(a, m, 7200) for a in ags]
    n = sum(not d["porte"] and d.get("lassitude", {}).get("abandon") for d in ds)
    tous += n == 10
    abandons += n
    total += 10
p_attendu = probabilite_lassitude(params, 5, True)
verifier("aucun pas ou les 10 suiveurs quittent ensemble (200 graines)", tous == 0, tous)
verifier(f"taux d'abandon proche de p = {p_attendu:.2f}",
         abs(abandons / total - p_attendu) < 0.06, abandons / total)
d = r.decider(ags[0], m, 7200)
verifier("meme graine, meme instant : meme tirage", d == r.decider(ags[0], m, 7200))

print("6. Figure populaire, dans les deux sens")
def percu_suiveur(etat_figure):
    ags = [agent(0, "suiveur", "g1"), agent(1, "suiveur", "g1", porte=True),
           agent(2, "suiveur", "g1"), agent(3, "suiveur", "g2", porte=True),
           agent(4, "suiveur", "g2"), agent(5, "suiveur", "g3"),
           agent(6, "figure_populaire", "g3",
                 porte=etat_figure == "porte",
                 minutes_porte=0 if etat_figure == "jamais" else 1440)]
    m = Monde(ags)
    return PerceptionV2(dict(PARAMS, bruit_sigma=0.0), 1).percu_regles(ags[0], m, 1440)
jamais, porte, enleve = percu_suiveur("jamais"), percu_suiveur("porte"), percu_suiveur("a_enleve")
verifier("elle porte : la perception monte", porte > jamais, (jamais, porte))
verifier("elle a enleve : la perception baisse", enleve < jamais, (jamais, enleve))

# Elle porte, mais la mode ne prend pas : personne d'autre ne porte, et les
# suiveurs ont des seuils (0.45, borne haute de la V2) au-dessus de ce que son
# seul poids peut donner. A 0.4, un tirage de bruit a 2,5 sigma (graine 4) suffit
# a allumer une cascade : c'est un comportement du modele, pas une erreur.
def suiveurs_qui_suivent(graine, seuil):
    ags = [agent(i, "suiveur", f"g{i % 3}", seuil=seuil) for i in range(9)]
    ags.append(agent(9, "figure_populaire", "scene", porte=True, minutes_porte=1440))
    m = Monde(ags)
    m.perception_v2 = PerceptionV2(PARAMS, graine)
    r = ReglesEphemereV2(graine)
    for jour in range(1, 8):
        ds = [(a, r.decider(a, m, jour * 1440)) for a in ags if a["profil"] == "suiveur"]
        for a, dd in ds:
            a["porte"] = dd["porte"]
    return sum(a["porte"] for a in ags if a["profil"] == "suiveur")
hauts = [suiveurs_qui_suivent(g, 0.45) for g in range(20)]
verifier("figure seule porteuse, seuils 0.45 : aucun suiveur ne suit (20 graines, 7 jours)",
         max(hauts) == 0, hauts)
bas = [suiveurs_qui_suivent(g, 0.2) for g in range(20)]
verifier("meme scene, seuils 0.2 : la figure entraine les suiveurs", min(bas) > 0, bas)

print("7. V1 inchangee, options exclusives")
args_v1 = simuler.analyser(["--tout-regles"])
cfg_v1 = json.load(open(CONFIG_V1, encoding="utf-8"))
verifier("tessaline.json : regles V1", type(simuler.fabriquer_regles(args_v1, cfg_v1)) is Regles)
for argv, cfg, nom in ((["--lassitude-proba"], cfg_v1, "--lassitude-proba sans bloc de config"),
                       (["--lassitude-proba", "--lassitude-suiveurs"], CV2,
                        "--lassitude-proba avec --lassitude-suiveurs")):
    try:
        simuler.fabriquer_regles(simuler.analyser(argv), cfg)
        verifier(f"refuse : {nom}", False)
    except SystemExit:
        verifier(f"refuse : {nom}", True)
verifier("V2 sans --lassitude-proba : pas de lassitude probabiliste",
         simuler.fabriquer_regles(simuler.analyser([]), CV2).lassitude == {})

print("8. Runs courts a regles : reproductibles, graine par graine")
base = ["--tout-regles", "--agents", "20", "--jours", "12", "--config", CONFIG_V2]
r1 = decisions(run(base + ["--graine", "3", "--lassitude-proba"]))
r2 = decisions(run(base + ["--graine", "3", "--lassitude-proba"]))
r3 = decisions(run(base + ["--graine", "4", "--lassitude-proba"]))
verifier("meme graine : memes decisions", r1 == r2)
verifier("autre graine : autres decisions", r1 != r3)
ra = decisions(run(base + ["--graine", "3", "--mode", "asynchrone", "--lassitude-proba"]))
rb = decisions(run(base + ["--graine", "3", "--mode", "asynchrone", "--lassitude-proba"]))
verifier("asynchrone : meme graine, memes decisions", ra == rb)

print("9. Agents LLM : ce qu'ils voient (client simule)")
client = ClientSimule(graine=3)
evts = run(["--agents", "8", "--jours", "3", "--graine", "3", "--config", CONFIG_V2],
           client=client)
consignes = [c for _, _, c in client.consignes]
verifier("des appels ont eu lieu", len(consignes) > 0)
verifier("aucun compteur du campus entier",
         not any("etudiants sur" in c for c in consignes))
verifier("ligne d'observation du jour",
         all("personnes que tu as croisees hors de ton groupe" in c
             or "tu n'as croise personne" in c for c in consignes))
verifier("la tendance vient de ses propres observations",
         any("a ton passage precedent" in c for c in consignes))
verifier("la figure populaire est visible de tous les LLM",
         all("que tout le campus connait" in c for (_, _, c) in client.consignes
             if "figure populaire du groupe" not in c))
# Meme liste que tests/test_v2_tirage.py : noms des sens et mots qui les signalent.
mots = ("foule", "tendance", "banal", "ringard", "ironi", "dans le coup", "depasse",
        "cercle creatif", "style", "suivre")
gabarit = PerceptionV2.texte_campus.__code__.co_consts
textes = " ".join(c for c in gabarit if isinstance(c, str)).lower()
verifier("aucun mot de la liste des sens dans les textes ajoutes",
         not [m for m in mots if m in textes], [m for m in mots if m in textes])
llm_lassitude = [e for e in evts if e["schema"] == "decision.v1" and e["moteur"] != "regles"
                 and "lassitude" in (e.get("raison") or "")]
verifier("rien n'impose la lassitude aux LLM", not llm_lassitude)

print()
print("ECHEC" if echecs else "OK", f"({len(echecs)} echec(s))" if echecs else "")
sys.exit(1 if echecs else 0)
