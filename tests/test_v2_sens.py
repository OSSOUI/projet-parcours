"""Lot 4 de la V2 : contrat 1.12 (sens libre, categorie "autre"), prompt V2,
memoire du sens, compatibilite du pont, classement a posteriori.
Aucun appel au modele (LLM, plongeur et annotateur simules).

Lancer : .venv/bin/python tests/test_v2_sens.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import classer_sens                                          # noqa: E402
import simuler                                               # noqa: E402
from client_simule import ClientSimule                       # noqa: E402
from ephemere import agents_llm, contrat                     # noqa: E402
from ephemere.campus import Campus                           # noqa: E402

CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def decision(**extra):
    e = {"schema": "decision.v1", "run": "r", "t_sim": 1440, "t_sim_lisible": "J02 00:00",
         "t_emission": "2026-12-17T10:00:00.000", "t_traitement": None, "agent": "ines", "porte": True,
         "categorie": "tendance", "sens": "x", "raison": "y", "moteur": "llm_grand",
         "valide": True}
    e.update(extra)
    return e


print("1. Contrat 1.12 : ajouts seuls")
verifier("V1 ecrit toujours 1.11.0, la V2 1.12.0",
         contrat.VERSION_CONTRAT == "1.11.0" and contrat.VERSION_CONTRAT_V2 == "1.12.0")
verifier("V1 : decision sans sens_libre, liste fermee", contrat.verifier(decision())[0])
verifier("V1 : 'autre' refuse sans sens_libre",
         not contrat.verifier(decision(categorie="autre"))[0])
verifier("V2 : 'autre' accepte avec sens_libre",
         contrat.verifier(decision(categorie="autre", sens_libre="un fil entre nous"))[0])
verifier("V2 : sens_libre null (agent a regles) accepte",
         contrat.verifier(decision(sens_libre=None, moteur="regles"))[0])
verifier("V2 : plus de 15 mots refuse",
         not contrat.verifier(decision(sens_libre=" ".join(["mot"] * 16)))[0])
verifier("V2 : sens_libre d'un autre type refuse", not contrat.verifier(decision(sens_libre=3))[0])
ind = {"schema": "indicateurs.v1", "run": "r", "t_sim": 1440, "t_sim_lisible": "J02",
       "t_emission": "2026-12-17T10:00:00.000", "t_traitement": None, "taux_adoption": 0.2, "porteurs": [],
       "part_sens_dominant": 0.5, "sens_dominant": "autre",
       "repartition_sens": {**{s: 0 for s in contrat.SENS}, "autre": 4}}
verifier("indicateurs V2 : dominant 'autre' accepte", contrat.verifier(ind)[0])
ind1 = dict(ind, repartition_sens={s: 0 for s in contrat.SENS})
verifier("indicateurs V1 : dominant 'autre' refuse", not contrat.verifier(ind1)[0])

print("2. Reponse V2 : description d'abord, categorie facultative")
r, n, _ = agents_llm.preparer_v2({"sens_libre": " ".join(f"m{i}" for i in range(20)),
                                  "porte": True})
verifier("coupe a 15 mots", len(r["sens_libre"].split()) == 15 and r["_sens_libre_tronque"])
verifier("categorie absente -> autre, omise", r["categorie"] == "autre" and r["categorie_omise"])
r, n, _ = agents_llm.preparer_v2({"sens_libre": "un signe", "porte": True, "categorie": "Autre"})
verifier("'Autre' -> autre, non omise", r["categorie"] == "autre" and not r["categorie_omise"])
verifier("sens = sens_libre", r["sens"] == "un signe")
_, n, _ = agents_llm.preparer_v2({"porte": True, "categorie": "tendance"})
verifier("sens_libre absent -> incident", n == "sens_libre_absent")
r, n, _ = agents_llm.preparer_v2({"sens_libre": "ok", "porte": True, "categorie": "licorne"})
verifier("categorie inventee : refusee par detecter_derive",
         agents_llm.detecter_derive(r, contrat.SENS_V2)[0] == "categorie_hors_liste")
c2 = agents_llm.CONSIGNE_V2
partie_json = c2[c2.index("Reponds par un objet JSON"):]
verifier("prompt V2 : sens_libre demande avant porte et categorie",
         partie_json.index('"sens_libre"') < partie_json.index('"porte"')
         < partie_json.index('"categorie"'))
verifier("prompt V2 : categorie facultative", "facultatif" in partie_json)
ancien = subprocess.run(["git", "show", "soutenance-v1:ephemere/agents_llm.py"], cwd=RACINE,
                        capture_output=True, text=True, check=True).stdout
consigne_v1 = re.search(r'CONSIGNE = """(.*?)"""', ancien, re.S).group(1)
verifier("prompt V1 (CONSIGNE) identique a soutenance-v1", agents_llm.CONSIGNE == consigne_v1)
verifier("debut de la consigne V2 = celui de la V1", c2.startswith(
    agents_llm.CONSIGNE[:agents_llm.CONSIGNE.index("Reponds par un objet JSON")]))

print("3. Run court V2, LLM simule : evenements, memoire du sens")
dossier = tempfile.mkdtemp()
client = ClientSimule(graine=2)
a = simuler.analyser(["--agents", "8", "--jours", "5", "--graine", "2", "--config", CONFIG_V2,
                      "--energie", "non", "--nom", "v2sens"])
chemin = simuler.executer_v1(a, dossier=dossier, client=client)
with open(chemin, encoding="utf-8") as f:
    evts = [json.loads(l) for l in f]
entete = evts[0]
dec = [e for e in evts if e["schema"] == "decision.v1"]
llm = [e for e in dec if e["moteur"] != "regles"]
verifier("en-tete : version_ephemere v2, contrat 1.12.0, memoire_sens",
         entete.get("version_ephemere") == "v2" and entete["version_contrat"] == "1.12.0"
         and entete["memoire_sens"] is True)
verifier("aucun evenement rejete", not os.path.exists(chemin.replace(".jsonl", ".rejets.jsonl")))
verifier("LLM : sens_libre ecrit", all(e["sens_libre"] for e in llm if e["valide"]))
verifier("regles : sens_libre null", all(e["sens_libre"] is None for e in dec
                                         if e["moteur"] == "regles"))
verifier("'autre' et categorie omise apparaissent", any(e["categorie"] == "autre" for e in llm)
         and any(e.get("categorie_omise") for e in llm))
verifier("indicateurs : 'autre' compte",
         all("autre" in e["repartition_sens"] for e in evts if e["schema"] == "indicateurs.v1"))
avec_histo = [c for _, _, c in client.consignes if "jour apres jour" in c]
verifier("memoire du sens active par defaut en V2 (historique dans le prompt)", avec_histo)
lignes = [l for c in avec_histo for l in c.splitlines() if "jour apres jour" in l]
jours = [re.findall(r"jour (\d+) :", l) for l in lignes]
verifier("un sens par jour, jours distincts et croissants",
         all(j == sorted(set(j), key=int) for j in jours))
verifier("au plus 5 jours d'historique", all(len(j) <= 5 for j in jours))
perc = [e for e in evts if e["schema"] == "perception.v1" and e["vue"].get("historique_sens")]
verifier("historique du sens trace dans perception.v1.vue", perc)

print("4. Pont : evenements V1 et V2")
camp = Campus(valider=True)
for e in evts:
    camp.appliquer(dict(e), cle="v2sens")
verifier("V2 : aucun rejet au pont", camp.rejets == 0, camp.dernier_rejet)
etat = camp.instantane()
verifier("V2 : sens_libre dans l'etat envoye a Godot",
         any(a.get("sens_libre") for a in etat["agents"]))
v1 = os.path.join(RACINE, "runs", "configAL_sync_25j_g1.jsonl")
camp1 = Campus(valider=True)
with open(v1, encoding="utf-8") as f:
    for l in f:
        camp1.appliquer(json.loads(l), cle="v1")
verifier("V1 (configAL_sync_25j_g1) : aucun rejet au pont", camp1.rejets == 0)
verifier("V1 : repartition sans 'autre'",
         "autre" not in camp1.instantane()["indicateurs"]["repartition_sens"])
godot = open(os.path.join(RACINE, "godot", "main.gd"), encoding="utf-8").read()
verifier("Godot lit decision.v1 (schema inchange en V2)", '"decision.v1"' in godot)
verifier("Godot : categorie inconnue -> couleur par defaut (pas de plantage)",
         "COULEURS.get(ev[\"categorie\"], DOUX)" in godot)
try:
    simuler.fabriquer_decideurs([{"id": "x", "moteur": "llm_grand", "profil": "suiveur"}],
                                simuler.analyser(["--ombres", "sans_social", "--config",
                                                  CONFIG_V2]),
                                json.load(open(CONFIG_V2)), client=ClientSimule())
    verifier("--ombres refuse en V2", False)
except SystemExit:
    verifier("--ombres refuse en V2", True)

print("5. Classement a posteriori (plongeur et annotateur simules)")
rng = np.random.default_rng(0)
centres = np.eye(8)[:3] * 5
blocs = np.vstack([c + rng.normal(0, 0.3, (12, 8)) for c in centres])
et, k, scores, retenu = classer_sens.regrouper(blocs, kmax=6, seuil=0.25)
verifier("3 grappes separees : k = 3 retenu", k == 3 and retenu, (k, scores))
verifier("chaque grappe = un bloc", len({tuple(et[i:i + 12]) for i in (0, 12, 24)}) == 3
         and all(len(set(et[i:i + 12])) == 1 for i in (0, 12, 24)))
bruit = rng.normal(0, 1, (30, 8))
_, k, scores, retenu = classer_sens.regrouper(bruit, kmax=6, seuil=0.5)
verifier("bruit sans structure au seuil 0,5 : rien de retenu", not retenu and k == 1, scores)
d = classer_sens.distances_cosinus(blocs)
verifier("silhouette dans [-1, 1]", -1 <= classer_sens.silhouette(d, et) <= 1)

entrees = classer_sens.lire_sens([chemin])
verifier("lecture : une description par agent et par jour",
         len(entrees) == len({(r, j, a) for r, j, a, _ in entrees}) and entrees)
vus = []


def plonger(textes):
    # Un vecteur par texte, reproductible : les textes qui partagent un mot se ressemblent.
    mots = sorted({m for t in textes for m in t.split()})
    return np.array([[1.0 if m in t.split() else 0.0 for m in mots] for t in textes])


def annotateur(textes):
    vus.append(list(textes))
    return "etiquette simulee"


res = classer_sens.classer(entrees, plonger, annotateur, kmax=4, seuil=0.0)
verifier("annotateur a l'aveugle : il ne recoit que des textes du run",
         all(isinstance(t, str) and t in {x for *_, x in entrees} for v in vus for t in v))
verifier("indice de sens partage dans ]0, 1]", all(0 < v <= 1 for v in res["indice"].values()))
sortie = tempfile.mkdtemp()
classer_sens.ecrire(res, sortie)
verifier("sorties ecrites", all(os.path.exists(os.path.join(sortie, f)) for f in (
    "grappes.json", "sens_par_jour.csv", "indice_sens_partage.csv")))
try:
    classer_sens.verifier_modele("modele-qui-n-existe-pas")
    verifier("modele d'embedding absent : arret avec la commande", False)
except SystemExit as e:
    verifier("modele d'embedding absent : arret avec la commande", "ollama pull" in str(e)
             or "ne repond pas" in str(e), str(e))

print("6. Schema JSON 1.12.0 (V2) ; 1.11.0 inchange")
import schema_json                                           # noqa: E402
with open(schema_json.chemin_schema("1.12.0"), encoding="utf-8") as f:
    texte_112 = f.read()
verifier("schemas/evenements-1.12.0.schema.json a jour",
         texte_112 == schema_json.texte(schema_json.generer("1.12.0")))
with open(schema_json.chemin_schema(), encoding="utf-8") as f:
    verifier("schemas/evenements-1.11.0.schema.json inchange",
             f.read() == schema_json.texte(schema_json.generer()))
s112 = json.loads(texte_112)
erreurs = [schema_json.valider(e, s112) for e in evts]
verifier("evenements du run V2 conformes au schema 1.12.0", not any(erreurs),
         next((x for x in erreurs if x), None))

print()
print("ECHEC" if echecs else "OK", f"({len(echecs)} echec(s))" if echecs else "")
sys.exit(1 if echecs else 0)
