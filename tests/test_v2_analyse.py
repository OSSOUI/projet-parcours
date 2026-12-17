"""Lot 10 de la V2 : script d'analyse de la campagne.

Cas testes : campagne complete simulee, campagne incomplete (deux graines sur
trois), run invalide, predictions non renseignees, predictions renseignees
(valeurs de test dans une copie), et vrais runs courts (le run de validation
du lot 9.4 et les runs reels du lot 5). Plongeur d'embeddings simule : aucun appel
au modele. Toutes les campagnes simulees sont dans un dossier temporaire.

Lancer : .venv/bin/python tests/test_v2_analyse.py
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import analyser_campagne_v2 as A                             # noqa: E402
import lancer_campagne_v2 as L                               # noqa: E402
import simuler                                               # noqa: E402
from client_simule import ClientSimule                       # noqa: E402
from ephemere import predictions_v2 as P                     # noqa: E402

echecs = []
TMP = tempfile.mkdtemp()
MODELE = {"nom": "plongeur-simule", "digest": None}


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def plonger(textes):
    """Trois directions selon le premier mot, plus un peu de variation par texte."""
    axes = {"un": 0, "une": 0, "rien": 1, "juste": 1}
    v = np.zeros((len(textes), 5))
    for i, t in enumerate(textes):
        v[i, axes.get(t.split()[0].lower(), 2)] = 1.0
        h = hashlib.sha256(t.encode()).digest()
        v[i, 3:] = [h[0] / 2550, h[1] / 2550]
    return v


CHAMP = (r"^(- (?:Pic|Jour du pic|Jour du déclin|Niveau final|"
         r"Indice de sens partagé au jour 25) :).*$")


def predictions(valeur):
    texte = open(os.path.join(RACINE, "PREDICTIONS_V2.md"), encoding="utf-8").read()
    texte = re.sub(CHAMP, (r"\1 " + valeur) if valeur else r"\1", texte, flags=re.M)
    chemin = os.path.join(TMP, f"pred_{len(os.listdir(TMP))}.md")
    open(chemin, "w", encoding="utf-8").write(texte)
    return chemin


def campagne(nom, graines, jours=4, agents=8):
    c = copy.deepcopy(L.charger(os.path.join(RACINE, "config", "campagne_v2.json")))
    c["dossier"] = os.path.join(TMP, nom)
    c["graines"] = list(graines)
    c["commun"]["agents"], c["commun"]["jours"] = agents, jours
    return c


def executer_simule(argv, journal_console):
    args = simuler.analyser(argv + ["--energie", "non"])
    open(journal_console, "x").write("simule\n")
    with contextlib.redirect_stdout(io.StringIO()):
        simuler.executer_v1(args, dossier=args.dossier,
                            client=ClientSimule(graine=args.graine, p_porte=0.55))
    return 0


def remplir(c, graines=None):
    with contextlib.redirect_stdout(io.StringIO()):
        L.lancer(c, predictions("1"), graines=graines, autoriser_arbre_modifie=True,
                 executer=executer_simule)


def analyser(c, pred, nom):
    with contextlib.redirect_stdout(io.StringIO()):
        s = A.analyser(c, plonger, MODELE, permutations=50, chemin_predictions=pred)
        sortie = os.path.join(TMP, "sorties", nom)
        A.ecrire(s, c, sortie, MODELE)
    return s, sortie


def lire(chemin):
    return open(chemin, encoding="utf-8").read()


vraies = os.path.join(RACINE, "PREDICTIONS_V2.md")
empreinte = hashlib.sha256(open(vraies, "rb").read()).hexdigest()

print("1. Lecture et comparaison des predictions")
verifier("45 % -> 0,45 ; 0,45 -> 0,45", P.interpreter("45 %", "Pic") == {"forme": "nombre", "valeur": 0.45}
         and P.interpreter("0,45", "Pic")["valeur"] == 0.45)
verifier("jour : 12 reste 12", P.interpreter("12", "Jour du pic")["valeur"] == 12)
verifier("intervalle 0,3 - 0,5", P.interpreter("0,3 - 0,5", "Niveau final")
         == {"forme": "intervalle", "bas": 0.3, "haut": 0.5})
verifier("null et texte", P.interpreter("null", "Jour du déclin")["forme"] == "null"
         and P.interpreter("vers le milieu", "Jour du pic")["forme"] == "texte")
vide = P.comparer("", "Pic", [0.5, 0.6])
verifier("prediction vide : « prédiction non renseignée », aucun calcul",
         vide["statut"] == P.NON_RENSEIGNEE and "ecart" not in vide and "moyenne_observee" not in vide)
x = P.comparer("0,5", "Pic", [0.6, 0.7])
verifier("nombre : ecart = moyenne mesuree - prediction", x["ecart"] == 0.15
         and x["moyenne_observee"] == 0.65)
verifier("intervalle : dedans -> ecart 0", P.comparer("0,6 - 0,7", "Pic", [0.6, 0.7])["ecart"] == 0)
verifier("null predit contre declins", P.comparer("null", "Jour du déclin", [None, 9])["accord"]
         is False and P.comparer("null", "Jour du déclin", [None, None])["accord"] is True)
verifier("texte : non compare", P.comparer("tot", "Jour du pic", [3])["statut"]
         == "prediction non numerique : non comparee")

print("2. Campagne complete (2 graines x 3 configurations, simulee)")
c = campagne("complete", (1, 2))
remplir(c)
s, sortie = analyser(c, predictions("0,5"), "complete")
verifier("analyse complete, 6 runs valides", s["complet"] and len(s["valides"]) == 6)
verifier("tableau : n = 2 par configuration", all(s["tableau"][k]["runs_valides"] == 2 for k in "ABC"))
verifier("tableau : moyenne, min, max, n pour chaque indicateur",
         all(set(s["tableau"][k][i]) >= {"moyenne", "min", "max", "n"}
             for k in "ABC" for i in A.INDICATEURS))
verifier("fidelite par moteur presente (regles)", s["tableau"]["A"]["fidelite_regles"]["n"] == 2)
verifier("comparaisons A - B et A - C sur 2 graines appariees",
         {x["comparaison"] for x in s["comparaisons"]} == {"A - B", "A - C"}
         and all(x["graines_appariees"] == [1, 2] for x in s["comparaisons"]))
verifier("un seul classement pour les 6 runs", sorted(s["trace"]["runs"])
         == sorted(x["run"] for x in s["par_run"].values()) and len(s["trace"]["runs"]) == 6)
attendus = ["RAPPORT.md", "runs.csv", "tableau_configurations.csv", "comparaisons_appariees.csv",
            "predictions_comparaison.csv", "sens_par_jour.csv", "sens_apres_abandon.csv",
            "sens_apres_abandon_resume.csv", "h5_similarites.csv", "classement_sens.json",
            "affectations_sens.csv", "influence.json", "influence_evenements.csv",
            "versions.json", "inventaire_runs.csv"]
verifier("tous les fichiers ecrits", all(os.path.exists(os.path.join(sortie, f)) for f in attendus),
         [f for f in attendus if not os.path.exists(os.path.join(sortie, f))])
figs = ["1_adoption.png", "2_indice_sens.png", "3_adoption_et_sens.png",
        "4_figure_populaire.png", "5_temoin.png"]
verifier("cinq figures PNG non vides", all(
    os.path.getsize(os.path.join(sortie, "figures", f)) > 10000 for f in figs))
rap = lire(os.path.join(sortie, "RAPPORT.md"))
verifier("rapport : COMPLETE, sans mention provisoire", "COMPLETE" in rap and "PROVISOIRE" not in rap)
comp = list(__import__("csv").DictReader(open(os.path.join(sortie, "predictions_comparaison.csv"),
                                                encoding="utf-8")))
verifier("predictions renseignees : 15 comparaisons avec ecart",
         len(comp) == 15 and all(r["statut"] == "comparee" for r in comp)
         and all(r["ecart"] != "" for r in comp if r["champ"] != "Jour du déclin"), comp[:2])
trace = json.load(open(os.path.join(sortie, "classement_sens.json"), encoding="utf-8"))
verifier("trace du classement : modele, algorithme, parametres, k, exclusions",
         all(k in trace for k in ("modele_embeddings", "algorithme", "parametres",
                                  "nombre_de_groupes", "critere_nombre_de_groupes",
                                  "descriptions_traitees", "cases_exclues")))
ver = json.load(open(os.path.join(sortie, "versions.json"), encoding="utf-8"))
verifier("versions des dependances", all(ver.get(k) for k in ("python", "numpy", "matplotlib")))
try:
    with contextlib.redirect_stdout(io.StringIO()):
        A.ecrire(s, c, sortie, MODELE)
    ecrase = True
except FileExistsError:
    ecrase = False
verifier("une analyse n'ecrase jamais une autre (dossier existant refuse)", not ecrase)

print("3. Predictions non renseignees")
s2, sortie2 = analyser(c, predictions(""), "sans_pred")
verifier("15 champs : « prédiction non renseignée », aucun ecart",
         all(p["statut"] == P.NON_RENSEIGNEE and "ecart" not in p for p in s2["predictions"]))
verifier("rapport : « prédiction non renseignée » affiche",
         lire(os.path.join(sortie2, "RAPPORT.md")).count(P.NON_RENSEIGNEE) == 15)

print("4. Campagne incomplete : deux graines sur trois")
c3 = campagne("deux_sur_trois", (1, 2, 3))
remplir(c3, graines=[1, 2])
s3, sortie3 = analyser(c3, predictions("1"), "deux_sur_trois")
verifier("provisoire, 6 runs valides sur 9", not s3["complet"] and len(s3["valides"]) == 6)
verifier("graine 3 : trois emplacements absents",
         all(s3["inventaire"][(k, 3)]["statut"] == "absent" for k in "ABC"))
rap3 = lire(os.path.join(sortie3, "RAPPORT.md"))
verifier("rapport : ANALYSE PROVISOIRE et graines representees [1, 2]",
         "ANALYSE PROVISOIRE" in rap3 and "graines representees : [1, 2]" in rap3)
tab3 = lire(os.path.join(sortie3, "tableau_configurations.csv"))
verifier("tableau marque provisoire a chaque ligne",
         all("PROVISOIRE" in l for l in tab3.splitlines()[1:]))
verifier("statistiques sur 2 runs par configuration", all(
    s3["tableau"][k]["runs_valides"] == 2 for k in "ABC"))

print("5. Run invalide et nombres de runs differents")
c4 = campagne("invalide", (1, 2))
remplir(c4)
j = os.path.join(L.dossier_de(c4), "v2C_sync_4j_g2.jsonl")
lignes = open(j, encoding="utf-8").read().splitlines(True)
open(j, "w", encoding="utf-8").writelines(lignes[:-1])        # bilan retire : run non termine
s4, sortie4 = analyser(c4, predictions("1"), "invalide")
inv = s4["inventaire"][("C", 2)]
verifier("C2 invalide, avec sa raison", inv["statut"] == "invalide"
         and any("bilan" in r for e in inv["essais"] for r in e["raisons"]))
verifier("C2 exclu de toutes les statistiques", ("C", 2) not in s4["par_run"]
         and s4["tableau"]["C"]["runs_valides"] == 1 and not s4["complet"])
ac = [x for x in s4["comparaisons"] if x["comparaison"] == "A - C"]
verifier("A - C seulement sur la graine appariee 1", all(x["graines_appariees"] == [1] for x in ac))
rap4 = lire(os.path.join(sortie4, "RAPPORT.md"))
verifier("rapport : nombres differents signales", "nombres differents" in rap4
         and "invalide" in rap4)

print("6. Vrais runs courts")
val = os.path.join(RACINE, "resultats", "v2", "validation_courte")
if os.path.exists(os.path.join(val, "v2A_validation_2j_g1.manifeste.json")):
    c5 = campagne("validation", (1,), jours=2, agents=20)
    # Le run 9.4 a ete fait avec la config d'avant le 17/12 au soir (personnalites
    # de Nora et Karim, durees 60/30/0) : on le valide contre CETTE config, extraite
    # de Git, et on verifie a part qu'il est refuse contre la config actuelle.
    ancienne = os.path.join(TMP, "tessaline_ephemere_v2_avant_17dec.json")
    with open(ancienne, "wb") as f:
        f.write(subprocess.run(["git", "show", "a511171:config/tessaline_ephemere_v2.json"],
                               cwd=RACINE, capture_output=True, check=True).stdout)
    c5_actuelle = copy.deepcopy(c5)
    d5 = L.dossier_de(c5)
    os.makedirs(d5)
    for suf in (".jsonl", ".manifeste.json", ".resume.json"):
        shutil.copy(os.path.join(val, "v2A_validation_2j_g1" + suf),
                    os.path.join(d5, "v2A_sync_2j_g1" + suf))
    # 17/12 au soir : la config a change (personnalites, durees). L'analyse relit les
    # personnalites dans la config ACTUELLE et refuse un run dont l'empreinte de
    # config differe : c'est le comportement attendu, verifie ici.
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            analyser(c5_actuelle, predictions(""), "validation")
        msg5 = ""
    except SystemExit as e:
        msg5 = str(e)
    except Exception as e:          # noqa: BLE001
        msg5 = str(e)
    ok_act, r_act, _ = L.valider_run(c5_actuelle, d5, "v2A_sync_2j_g1", "A", 1,
                                     L.verifier_configurations(c5_actuelle)["A"])
    verifier("run reel 9.4 contre la config actuelle : refuse (empreinte de config)",
             not ok_act and any("empreinte de config" in r for r in r_act), r_act)
else:
    verifier("run reel 9.4 present (resultats/v2/validation_courte)", False)
cc = copy.deepcopy(L.charger(os.path.join(RACINE, "config", "campagne_v2.json")))
cc.update(config="config/tessaline_ephemere_v2_court.json", dossier=os.path.join(TMP, "courts"),
          graines=[1])
cc["commun"].update(agents=5, jours=3)
os.makedirs(cc["dossier"])
for suf in (".jsonl", ".manifeste.json", ".resume.json"):
    shutil.copy(os.path.join(RACINE, "resultats", "v2", "runs_courts", "v2_court_sync_g1" + suf),
                os.path.join(cc["dossier"], "v2A_sync_3j_g1" + suf))
s6, _ = analyser(cc, predictions(""), "courts")
raisons = [r for e in s6["inventaire"][("A", 1)]["essais"] for r in e["raisons"]]
verifier("run reel du lot 5 : refuse (manifeste ecrit avant la correction du chemin du "
         "corpus), raison donnee", s6["inventaire"][("A", 1)]["statut"] == "invalide"
         and any("corpus" in r for r in raisons), raisons)

verifier("PREDICTIONS_V2.md jamais modifie",
         hashlib.sha256(open(vraies, "rb").read()).hexdigest() == empreinte)
shutil.rmtree(TMP)
print(f"\n{'OK' if not echecs else 'ECHEC'} ({len(echecs)} echec(s))")
sys.exit(1 if echecs else 0)
