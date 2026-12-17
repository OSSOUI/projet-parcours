"""Lot 5 de la V2 : resume par run, manifeste, agregation multi-graines,
fidelite des roles, fichier de predictions. Aucun appel au modele.

Lancer : .venv/bin/python tests/test_v2_metriques.py
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import agreger_v2                                     # noqa: E402
import fidelite_roles                                 # noqa: E402
import simuler                                        # noqa: E402
from client_simule import ClientSimule                # noqa: E402
from ephemere import metriques_v2                     # noqa: E402

CONFIG_V1 = os.path.join(RACINE, "config", "tessaline.json")
CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
echecs = []
DOSSIER = tempfile.mkdtemp()


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def run(nom, argv, client=None):
    a = simuler.analyser(argv + ["--energie", "non", "--nom", nom])
    return simuler.executer_v1(a, dossier=DOSSIER, client=client)


print("1. Resume : pic, jour du pic, declin, niveau final")
R = {"points": 0.20, "jours": 3}
s = list(enumerate([0.1, 0.3, 0.5, 0.7, 0.45, 0.45, 0.4, 0.4]))
r = metriques_v2.resume_serie(s, R)
verifier("pic 0.7 au jour 3", r["pic"] == 0.7 and r["jour_pic"] == 3)
verifier("declin au jour 4 (25 points sous le pic, 3 releves)", r["jour_declin"] == 4, r)
verifier("niveau final", r["niveau_final"] == 0.4)
s = list(enumerate([0.1, 0.7, 0.45, 0.45, 0.6, 0.6, 0.6]))
verifier("baisse tenue 2 releves seulement : pas de declin",
         metriques_v2.resume_serie(s, R)["jour_declin"] is None)
s = list(enumerate([0.1, 0.7, 0.55, 0.55, 0.55]))
verifier("15 points sous le pic : pas de declin", metriques_v2.resume_serie(s, R)["jour_declin"] is None)
s = list(enumerate([0.1, 0.7, 0.4, 0.4]))
verifier("run fini avant 3 releves de baisse : null",
         metriques_v2.resume_serie(s, R)["jour_declin"] is None)
s = list(enumerate([0.1, 0.5, 0.2, 0.5, 0.3, 0.3, 0.3]))
r = metriques_v2.resume_serie(s, R)
verifier("pic ex aequo : le premier ; une baisse non tenue ne compte pas",
         r["jour_pic"] == 1 and r["jour_declin"] == 4, r)
verifier("regle configurable (10 points, 2 releves)",
         metriques_v2.resume_serie(list(enumerate([0.1, 0.7, 0.55, 0.55])),
                                   {"points": 0.1, "jours": 2})["jour_declin"] == 2)
verifier("regle lue dans la config V2", metriques_v2.regle_declin(
    json.load(open(CONFIG_V2))) == {"points": 0.2, "jours": 3})

print("2. Manifeste et resume d'un run V2 ; rien de nouveau pour un run V1")
base = ["--agents", "8", "--jours", "4", "--config", CONFIG_V2]
ch = run("v2_llm", base + ["--graine", "5"], client=ClientSimule(graine=5))
b = ch.rsplit(".jsonl", 1)[0]
m = json.load(open(b + ".manifeste.json"))
res = json.load(open(b + ".resume.json"))
verifier("manifeste : commit, config, graines, options, modeles, contrat",
         all(k in m for k in ("git_commit", "config_sha256", "graines", "options", "modeles",
                              "version_contrat", "empreinte_prompt"))
         and m["version_contrat"] == "1.12.0" and m["graines"]["run"] == 5)
verifier("empreinte de la config = sha256 du fichier",
         m["config_sha256"] == "sha256:" + hashlib.sha256(open(CONFIG_V2, "rb").read()).hexdigest())
verifier("empreinte du prompt V2 differente de celle du prompt V1",
         m["empreinte_prompt"] != simuler.EMPREINTE_PROMPT)
verifier("resume = recalcul depuis le journal",
         {k: res[k] for k in ("pic", "jour_pic", "jour_declin", "niveau_final")}
         == {k: v for k, v in metriques_v2.resume_run(ch).items()
             if k in ("pic", "jour_pic", "jour_declin", "niveau_final")})
verifier("condition sans graine ni nom", "graine" not in m["condition"]
         and "nom" not in m["condition"])
ch1 = run("v1_regles", ["--tout-regles", "--agents", "8", "--jours", "3", "--graine", "5",
                        "--config", CONFIG_V1])
verifier("run V1 : ni manifeste ni resume (sorties V1 inchangees)",
         not os.path.exists(ch1.replace(".jsonl", ".manifeste.json"))
         and not os.path.exists(ch1.replace(".jsonl", ".resume.json")))

import rejeu_complet                                  # noqa: E402
rj = rejeu_complet.rejouer(ch)
verifier("run V2 (LLM simule) : rejeu identique", rj.get("statut") == "identique", rj)

print("3. Agregation multi-graines")
journaux = []
regles = ["--tout-regles", "--agents", "20", "--jours", "15", "--config", CONFIG_V2]
for g in (1, 2, 3):
    journaux.append(run(f"complet_sync_g{g}", regles + ["--graine", str(g), "--lassitude-proba"]))
    journaux.append(run(f"sans_lassitude_g{g}", regles + ["--graine", str(g)]))
    journaux.append(run(f"complet_async_g{g}", regles + ["--graine", str(g), "--lassitude-proba",
                                                         "--mode", "asynchrone"]))
conds = agreger_v2.agreger(agreger_v2.charger(journaux))
verifier("3 conditions de 3 graines", len(conds) == 3 and all(len(c["runs"]) == 3 for c in conds))
verifier("min <= moyenne <= max", all(
    c[x]["min"] <= c[x]["moyenne"] <= c[x]["max"] for c in conds for x in agreger_v2.MESURES
    if c[x]["n"]))
verifier("toutes comparables (meme config, corpus, prompts, commit)",
         all(c["comparable"] for c in conds))
paires = agreger_v2.comparer(conds)
verifier("comparaisons : avec/sans lassitude et synchrone/asynchrone",
         sorted(p["option"] for p in paires) == ["lassitude_proba", "mode"], paires)
autre = json.load(open(journaux[0].replace(".jsonl", ".manifeste.json")))
autre["config_sha256"] = "sha256:" + "0" * 64
faux = os.path.join(DOSSIER, "faux_g9")
shutil.copy(journaux[0].replace(".jsonl", ".resume.json"), faux + ".resume.json")
with open(faux + ".manifeste.json", "w") as f:
    json.dump(autre, f)
conds = agreger_v2.agreger(agreger_v2.charger(journaux + [faux + ".jsonl"]))
verifier("config differente dans une condition : non comparable, signale",
         any(not c["comparable"] and "config_sha256" in c["ecarts_identite"] for c in conds))

print("4. Fidelite des roles (juge simule), sans rien forcer")
avant = {j: hashlib.sha256(open(j, "rb").read()).hexdigest() for j in journaux[:3]}
r = fidelite_roles.mesurer(journaux[:3])
regles_l = [l for l in r["lignes"] if l["moteur"] == "regles"]
verifier("agents a regles : conformes a leur regle declaree",
         regles_l and all(l["score"] == 1.0 for l in regles_l), regles_l)
verifier("journaux non modifies par la mesure", avant == {
    j: hashlib.sha256(open(j, "rb").read()).hexdigest() for j in journaux[:3]})
vus = []


def juge(personnalite, d):
    vus.append(fidelite_roles.consigne_juge(personnalite, d))
    return ("oui", "partiellement", "non")[len(vus) % 3]


journal_llm = run("v2_llm_fid", base + ["--graine", "6"], client=ClientSimule(graine=6))
r = fidelite_roles.mesurer([journal_llm], juge=juge)
verifier("decisions ambivalentes jugees", r["juges"] > 0 and r["juges"] == r["a_juger"])
noms = {e["agent"] for e in metriques_v2.lire(journal_llm) if e["schema"] == "decision.v1"}
verifier("juge a l'aveugle : ni prenom, ni moteur, ni profil dans ce qu'il lit",
         not any(re.search(rf"\b{n}\b", c, re.I) for c in vus for n in noms)
         and not any("llm_" in c or "regles" in c or "refractaire" in c for c in vus))
verifier("profils sous le seuil listes", all(l["score"] < r["seuil"] for l in r["sous_le_seuil"])
         and r["seuil"] == 0.7)
claires = [l for l in r["lignes"] if l["mesure"] == "attente_claire" and l["moteur"] != "regles"]
verifier("refractaire variante 0 (LLM) : attente claire mesuree, pas jugee",
         all(l["profil"] == "refractaire" and l["variante"] == 0 for l in claires))

print("5. Predictions : question, protocole, champs et hypotheses")
from ephemere import predictions_v2                          # noqa: E402
texte = open(os.path.join(RACINE, "PREDICTIONS_V2.md"), encoding="utf-8").read()
verifier("question de recherche en tete", texte.index("## Question de recherche") < 100
         and "Comment les personnalités, la perception et la mémoire influencent-elles "
             "l'émergence et la disparition d'une pratique et de son sens ?" in texte)
p = predictions_v2.lire(os.path.join(RACINE, "PREDICTIONS_V2.md"))
verifier("A, B, C : les cinq champs de prediction presents", sorted(p) == ["A", "B", "C"]
         and all(list(v) == list(predictions_v2.CHAMPS) for v in p.values()))
verifier("deux hypotheses (lassitude A/B, memoire A/C)",
         "### Hypothese 1 : effet de la lassitude (A contre B)" in texte
         and "### Hypothese 2 : effet de la memoire (A contre C)" in texte)
verifier("note sur l'interaction", "Il ne mesure pas l'interaction entre ces deux "
                                   "mécanismes." in texte)
hyps = re.findall(r"^### (H\d+)", texte, re.M)
verifier("annexe : hypotheses H1..H8 du lot 5", hyps == [f"H{i}" for i in range(1, 9)])
champs = re.findall(r"^- Resultat :(.*)$", texte, re.M)
verifier("annexe : aucun resultat ecrit", len(champs) == 8 and all(not v.strip() for v in champs))

shutil.rmtree(DOSSIER)
print()
print("ECHEC" if echecs else "OK", f"({len(echecs)} echec(s))" if echecs else "")
sys.exit(1 if echecs else 0)
