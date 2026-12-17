"""Lot 9 de la V2 : configurations du protocole et lanceur de campagne.

Executeur simule : chaque run est un vrai run V2 (simuler.executer_v1) avec un LLM
simule, dans un dossier temporaire, sur une campagne reduite (8 agents, 3 jours).
Les predictions remplies ici sont des valeurs de test dans une COPIE temporaire,
jamais dans PREDICTIONS_V2.md. Aucun appel au modele.

Lancer : .venv/bin/python tests/test_v2_campagne.py
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import lancer_campagne_v2 as L                               # noqa: E402
import simuler                                               # noqa: E402
from client_simule import ClientSimule                       # noqa: E402
from ephemere import predictions_v2                          # noqa: E402

echecs = []
TMP = tempfile.mkdtemp()


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def refuse(f, *a, **k):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            f(*a, **k)
    except L.Refus as e:
        return str(e)
    return None


def campagne(nom, graines=(1, 2), jours=3):
    c = L.charger(os.path.join(RACINE, "config", "campagne_v2.json"))
    c = copy.deepcopy(c)
    c["dossier"] = os.path.join(TMP, nom)
    c["graines"] = list(graines)
    c["commun"]["agents"], c["commun"]["jours"] = 8, jours
    return c


CHAMP = (r"^(- (?:Pic|Jour du pic|Jour du déclin|Niveau final|"
         r"Indice de sens partagé au jour 25) :).*$")


def predictions(remplies=True):
    """Copie temporaire de PREDICTIONS_V2.md, champs vides ou remplis de valeurs de
    test (1), quel que soit l'etat du vrai fichier."""
    texte = open(os.path.join(RACINE, "PREDICTIONS_V2.md"), encoding="utf-8").read()
    texte = re.sub(CHAMP, r"\1 1" if remplies else r"\1", texte, flags=re.M)
    chemin = os.path.join(TMP, f"pred_{int(remplies)}_{len(os.listdir(TMP))}.md")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)
    return chemin


ECHOUER = set()


def executer_simule(argv, journal_console):
    args = simuler.analyser(argv + ["--energie", "non"])
    with open(journal_console, "x", encoding="utf-8") as f:
        f.write("simule\n")
    if args.nom in ECHOUER:
        raise RuntimeError("panne simulee")
    with contextlib.redirect_stdout(io.StringIO()):
        simuler.executer_v1(args, dossier=args.dossier, client=ClientSimule(graine=args.graine))
    return 0


def lancer(c, pred, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return L.lancer(c, pred, autoriser_arbre_modifie=True, executer=executer_simule, **k)


def evenements(c):
    with open(os.path.join(L.dossier_de(c), "campagne.jsonl"), encoding="utf-8") as f:
        return [json.loads(l) for l in f]


def empreinte(chemin):
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


print("1. Predictions : refus si un champ est vide, jamais d'ecriture")
vraies = os.path.join(RACINE, "PREDICTIONS_V2.md")
avant = empreinte(vraies)
p = predictions_v2.lire(vraies)
verifier("PREDICTIONS_V2.md : structure lisible, 3 configurations x 5 champs",
         sorted(p) == ["A", "B", "C"] and all(len(v) == 5 for v in p.values()))
msg = refuse(L.lancer, campagne("x"), predictions(remplies=False), autoriser_arbre_modifie=True,
             executer=executer_simule)
verifier("le lanceur refuse avec les predictions vides", msg and "vide" in msg, msg)
verifier("aucun run lance apres un refus", not os.path.exists(os.path.join(TMP, "x")))
une_vide = predictions()
t = open(une_vide, encoding="utf-8").read().replace("- Niveau final : 1", "- Niveau final :", 1)
open(une_vide, "w", encoding="utf-8").write(t)
verifier("un seul champ vide suffit a refuser", refuse(L.verifier_predictions, une_vide))
cassee = predictions()
t = open(cassee, encoding="utf-8").read().replace("### Configuration C", "### Config C")
open(cassee, "w", encoding="utf-8").write(t)
verifier("structure cassee (configuration C absente) : refus",
         "absente" in (refuse(L.verifier_predictions, cassee) or ""))
verifier("predictions remplies : acceptees", refuse(L.verifier_predictions, predictions()) is None)
verifier("PREDICTIONS_V2.md jamais modifie", empreinte(vraies) == avant)

print("2. Configurations : ne different que par la variable etudiee")
c = campagne("cfg")
conds = L.verifier_configurations(c)
diff = lambda a, b: sorted(k for k in set(conds[a]) | set(conds[b])
                           if conds[a].get(k) != conds[b].get(k))
verifier("A contre B : lassitude_proba seulement", diff("A", "B") == ["lassitude_proba"])
verifier("A contre C : sans_memoire seulement", diff("A", "C") == ["sans_memoire"])
verifier("A : lassitude oui, memoire oui", conds["A"]["lassitude_proba"]
         and not conds["A"]["sans_memoire"])
verifier("B : lassitude non, memoire oui", not conds["B"]["lassitude_proba"]
         and not conds["B"]["sans_memoire"])
verifier("C : lassitude oui, memoire non", conds["C"]["lassitude_proba"]
         and conds["C"]["sans_memoire"])
mauvaise = campagne("cfg2")
mauvaise["configurations"]["C"]["options"] = mauvaise["configurations"]["C"]["options"] + [
    "--pas-min", "720"]
verifier("une option en plus dans C : refus", refuse(L.verifier_configurations, mauvaise))
reelle = L.charger(os.path.join(RACINE, "config", "campagne_v2.json"))
verifier("campagne reelle : graines 1 2 3, 20 agents, 25 jours, synchrone, ordre par graine",
         reelle["graines"] == [1, 2, 3] and reelle["commun"]["agents"] == 20
         and reelle["commun"]["jours"] == 25 and reelle["commun"]["mode"] == "synchrone"
         and L.plan(reelle)[:3] == [("A", 1), ("B", 1), ("C", 1)])
verifier("noms distincts v2A_sync_25j_g1, v2B..., v2C...",
         [L.nom_de(reelle, x, 1) for x in "ABC"]
         == ["v2A_sync_25j_g1", "v2B_sync_25j_g1", "v2C_sync_25j_g1"])
verifier("--kafka transmis a simuler.py", L.argv_de(reelle, "A", 1, "n", "h:9092")[-2:]
         == ["--kafka", "h:9092"])

print("3. Campagne complete (2 graines x 3 configurations)")
pred = predictions()
c = campagne("camp")
r = lancer(c, pred)
verifier("6 runs valides", len(r) == 6 and all(r.values()), r)
verifier("ordre par graine", [k for k in r] == [("A", 1), ("B", 1), ("C", 1),
                                                ("A", 2), ("B", 2), ("C", 2)])
ev = evenements(c)
fins = [e for e in ev if e["evenement"] == "fin_run"]
verifier("journal de campagne : statut, duree, erreur pour chaque run",
         len(fins) == 6 and all(e["statut"] == "valide" and "duree_s" in e and "erreur" in e
                                for e in fins))
d = L.dossier_de(c)
m = json.load(open(os.path.join(d, "v2C_sync_3j_g1.manifeste.json"), encoding="utf-8"))
verifier("manifeste de C1 : sans_memoire et lassitude_proba", m["condition"]["sans_memoire"]
         and m["condition"]["lassitude_proba"])

print("4. Reprise : un run valide est saute, rien n'est ecrase")
fichiers = {f: empreinte(os.path.join(d, f)) for f in os.listdir(d) if f != "campagne.jsonl"}
r2 = lancer(c, pred)
verifier("deuxieme lancement : tout est saute", r2 == r and sum(
    e["evenement"] == "saut" for e in evenements(c)) == 6)
verifier("aucun fichier de run modifie ni ajoute",
         {f: empreinte(os.path.join(d, f)) for f in os.listdir(d) if f != "campagne.jsonl"}
         == fichiers)

print("5. Run invalide : garde, signale, relance sous un nouveau nom")
b2 = os.path.join(d, "v2B_sync_3j_g2.jsonl")
lignes = open(b2, encoding="utf-8").read().splitlines(True)
open(b2, "w", encoding="utf-8").writelines(lignes[:len(lignes) // 2])   # run coupe en deux
coupe = empreinte(b2)
ok, raisons, _ = L.valider_run(c, d, "v2B_sync_3j_g2", "B", 2, conds["B"])
verifier("journal coupe : invalide (pas de bilan, jours manquants)", not ok
         and any("bilan" in x for x in raisons) and any("releves absents" in x for x in raisons),
         raisons)
r3 = lancer(c, pred)
verifier("B2 relance sous v2B_sync_3j_g2_r2", r3[("B", 2)] == "v2B_sync_3j_g2_r2")
verifier("le run invalide est conserve, intact", empreinte(b2) == coupe)
verifier("signale dans le journal de campagne", any(
    e["evenement"] == "run_invalide_conserve" and e["run"] == "v2B_sync_3j_g2"
    for e in evenements(c)))

print("6. Validite : un fichier present ne suffit pas")
nomA = "v2A_sync_3j_g1"
verifier("run A valide pour A", L.valider_run(c, d, nomA, "A", 1, conds["A"])[0])
ok, raisons, _ = L.valider_run(c, d, nomA, "B", 1, conds["B"])
verifier("run A presente comme B : condition refusee", not ok
         and any("condition" in x for x in raisons), raisons)
verifier("mauvaise graine refusee", not L.valider_run(c, d, nomA, "A", 2, conds["A"])[0])
plus_long = campagne("camp", jours=5)
ok, raisons, _ = L.valider_run(plus_long, d, nomA, "A", 1, conds["A"])
verifier("3 jours au lieu de 5 attendus : invalide", not ok
         and any("jours" in x for x in raisons), raisons)
verifier("journal absent : invalide", not L.valider_run(c, d, "rien", "A", 1, conds["A"])[0])
rej = os.path.join(d, nomA + ".rejets.jsonl")
open(rej, "w").write('{"x": 1}\n')
verifier("evenements rejetes : invalide", not L.valider_run(c, d, nomA, "A", 1, conds["A"])[0])
os.remove(rej)

print("7. Echec d'un run : journalise, la campagne continue")
c2 = campagne("panne", graines=(3,))
ECHOUER.add("v2B_sync_3j_g3")
r4 = lancer(c2, pred)
ECHOUER.clear()
fins = {e["run"]: e for e in evenements(c2) if e["evenement"] == "fin_run"}
verifier("B3 en echec, avec l'erreur", fins["v2B_sync_3j_g3"]["statut"] == "echec"
         and "panne simulee" in fins["v2B_sync_3j_g3"]["erreur"])
verifier("C3 lance apres l'echec et valide", r4[("C", 3)] == "v2C_sync_3j_g3"
         and fins["v2C_sync_3j_g3"]["statut"] == "valide")
r5 = lancer(c2, pred)
verifier("reprise : B3 relance sous _r2, A3 et C3 sautes", r5[("B", 3)] == "v2B_sync_3j_g3_r2"
         and r5[("A", 3)] == "v2A_sync_3j_g3")

print("8. Code change en cours de campagne : refus")
c3 = campagne("code", graines=(1, 2))
lancer(c3, pred, graines=[1])
mf = os.path.join(L.dossier_de(c3), "v2A_sync_3j_g1.manifeste.json")
m = json.load(open(mf, encoding="utf-8"))
m["git_commit"] = "0" * 40
json.dump(m, open(mf, "w", encoding="utf-8"))
msg = refuse(L.lancer, c3, pred, autoriser_arbre_modifie=True, executer=executer_simule)
verifier("commit different d'un run valide : refus avant A2", msg and "commit" in msg, msg)
verifier("A2 non lance", not L.existe(L.dossier_de(c3), "v2A_sync_3j_g2"))
with contextlib.redirect_stdout(io.StringIO()):
    r8 = L.lancer(c3, pred, autoriser_arbre_modifie=True, executer=executer_simule,
                  accepter_code_different=True)
verifier("--accepter-code-different : A2 lance, ecart journalise",
         r8.get(("A", 2)) and any(e["evenement"] == "code_different_accepte"
                                  for e in evenements(c3)))
garde = L.etat_git
L.etat_git = lambda: {"commit": "x", "propre": False}
verifier("arbre Git modifie sans autorisation : refus",
         "arbre Git" in (refuse(L.lancer, campagne("sale"), pred, executer=executer_simule) or ""))
L.etat_git = garde

print("9. --exploratoire : predictions vides admises, jamais ecrites, mention au manifeste")
ce = L.charger(os.path.join(RACINE, "config", "campagne_v2_exploratoire.json"))
ce = copy.deepcopy(ce)
ce["dossier"] = os.path.join(TMP, "explo")
ce["commun"]["agents"], ce["commun"]["jours"] = 8, 13
vide = predictions(remplies=False)
avant = empreinte(vide)
verifier("sans --exploratoire : predictions vides refusees", refuse(
    L.lancer, ce, vide, autoriser_arbre_modifie=True, executer=executer_simule) is not None)
re_ = lancer(ce, vide, exploratoire=True)
verifier("3 runs lances dans l'ordre A, B, A_rivale",
         [e["configuration"] for e in evenements(ce) if e["evenement"] == "debut_run"]
         == ["A", "B", "A_rivale"], evenements(ce))
verifier("les 3 runs sont valides", all(re_.values()),
         [e.get("raisons") for e in evenements(ce) if e["evenement"] == "fin_run"])
verifier("PREDICTIONS (copie vide) inchange", empreinte(vide) == avant)
mention = "campagne exploratoire : aucune prediction enregistree avant les runs, 1 graine"
verifier("mention exacte (1 graine)", L.mention_exploratoire([1]) == mention)
for n in re_.values():
    m = json.load(open(os.path.join(L.dossier_de(ce), n + ".manifeste.json"), encoding="utf-8"))
    verifier(f"{n} : mention au manifeste", m.get("campagne_exploratoire") == mention)
ma = json.load(open(os.path.join(L.dossier_de(ce), re_[("A_rivale", 1)] + ".manifeste.json"),
                    encoding="utf-8"))
verifier("A_rivale : injection programmee dans la condition du manifeste",
         ma["condition"].get("injection") == ["tendance_rivale@12"], ma.get("condition"))
mA = json.load(open(os.path.join(L.dossier_de(ce), re_[("A", 1)] + ".manifeste.json"),
                    encoding="utf-8"))
verifier("A : pas de cle injection dans la condition (runs anterieurs comparables)",
         "injection" not in mA["condition"])
verifier("debut de campagne : mention au journal",
         evenements(ce)[0].get("exploratoire") == mention)
print("10. --pas-apres : un run qui n'a pas demarre a l'heure n'est pas lance")
from datetime import datetime as _dt, time as _t
cp = copy.deepcopy(ce)
cp["dossier"] = os.path.join(TMP, "heure")
rp = lancer(cp, vide, exploratoire=True, pas_apres=_t(21, 45),
            maintenant=lambda: _dt(2026, 12, 17, 21, 50))
verifier("aucun run lance apres l'heure", not any(rp.values())
         and [e["evenement"] for e in evenements(cp)].count("non_lance") == 3)

shutil.rmtree(TMP)
print(f"\n{'OK' if not echecs else 'ECHEC'} ({len(echecs)} echec(s))")
sys.exit(1 if echecs else 0)
