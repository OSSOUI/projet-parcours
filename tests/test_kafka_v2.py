"""Phase 2.1 : publication Kafka du modele v2, sans rien changer au run.

Aucun reseau : le producteur Kafka est simule (ephemere.bus.connecter remplace).
Les runs sont ecrits dans un dossier temporaire, jamais dans runs/.

    python3 tests/test_kafka_v2.py

Ce qui est verifie :
  1. v2 sans Kafka, ecrit ailleurs que runs/ : meme comportement que la
     reference 2.0 (empreinte des evenements sans les horloges reelles) ;
  2. v2 avec Kafka : journal identique au run sans Kafka ; chaque evenement du
     journal publie une fois, dans l'ordre des seq, cle = run, topic des
     evenements ; bilan <run>.kafka.json sans perte ;
  3. v1 avec Kafka (non-regression) : memes proprietes, meme comportement que
     la reference 2.0 ;
  4. une publication qui echoue ne touche pas au journal et est comptee.
"""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import reference_phase2 as R  # noqa: E402
import simuler  # noqa: E402
from ephemere import bus as bus_mod  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {detail}")
    if not condition:
        echecs.append(nom)


class Futur:
    def __init__(self, reussit):
        self.reussit = reussit

    def add_callback(self, f):
        if self.reussit:
            f({"partition": 0})
        return self

    def add_errback(self, f):
        if not self.reussit:
            f(RuntimeError("broker simule indisponible"))
        return self


class Producteur:
    """Garde une copie de chaque envoi ; echoue pour les seq de `perdre`."""

    def __init__(self, perdre=()):
        self.envois = []
        self.perdre = set(perdre)

    def send(self, topic, key, value):
        self.envois.append((topic, key, copy.deepcopy(value)))
        return Futur(value.get("seq") not in self.perdre)

    def flush(self, timeout=None):
        pass

    def close(self, timeout=None):
        pass


class EcouteMuette:
    """Aucune commande de la scene : le run doit etre celui sans Kafka."""
    rejets = []

    def recuperer(self):
        return []


def executer(options, dossier, producteur=None, v1_ecoute=None):
    """Lance un run dans `dossier` ; renvoie (chemin du journal, producteur)."""
    args = simuler.analyser(["--energie", "non", *options])
    connecter = bus_mod.connecter
    if producteur is not None:
        bus_mod.connecter = lambda serveurs, timeout_ms=5000: producteur
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if args.modele_social == "v2":
                simuler.executer_v2(args, dossier=dossier)
            else:
                simuler.executer_v1(args, dossier=dossier, ecoute=v1_ecoute)
    finally:
        bus_mod.connecter = connecter
    return os.path.join(dossier, f"{args.nom}.jsonl")


def lignes(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def controler_publication(etiquette, chemin, producteur, nom):
    journal = lignes(chemin)
    publies = [v for _, _, v in producteur.envois]
    verifier(f"{etiquette} : chaque evenement du journal publie une fois, dans l'ordre",
             publies == journal, f"{len(publies)} publies, {len(journal)} ecrits")
    verifier(f"{etiquette} : seq publies 0..n-1 sans trou",
             [e["seq"] for e in publies] == list(range(len(journal))))
    verifier(f"{etiquette} : topic des evenements, cle = nom du run",
             {(t, k) for t, k, _ in producteur.envois} == {(bus_mod.TOPIC, nom)})
    with open(chemin[:-len(".jsonl")] + ".kafka.json", encoding="utf-8") as f:
        bilan = json.load(f)
    verifier(f"{etiquette} : bilan kafka sans perte",
             bilan["publies"] == bilan["confirmes"] == bilan["ecrits"] == len(journal)
             and bilan["perdus"] == 0 and bilan["sans_reponse"] == 0, bilan)


with open(R.SORTIE, encoding="utf-8") as f:
    REF = json.load(f)["comportement"]
OPTIONS = dict(R.COMPORTEMENT)

print("1. v2 sans Kafka, hors de runs/ : comportement de la reference 2.0")
with tempfile.TemporaryDirectory() as tmp:
    for nom in ("v2_regles_g3", "v2_regles_g100"):
        chemin = executer([*OPTIONS[nom], "--nom", nom], tmp)
        verifier(f"{nom} : empreinte identique a la reference",
                 R.empreinte_run(chemin) == REF[nom], R.empreinte_run(chemin)["empreinte"][:16])
    verifier("rien d'autre que le dossier temporaire n'a ete ecrit",
             not os.path.exists(os.path.join(R.RUNS, "v2_regles_g3.jsonl")))

print("2. v2 avec Kafka : journal identique, publication complete et ordonnee")
with tempfile.TemporaryDirectory() as tmp:
    nom = "v2_regles_g3"
    sans = executer([*OPTIONS[nom], "--nom", nom], os.path.join(tmp, "sans"))
    prod = Producteur()
    avec = executer([*OPTIONS[nom], "--nom", nom, "--kafka", "simule:9092"],
                    os.path.join(tmp, "avec"), prod)
    verifier("v2 : journal avec Kafka = journal sans Kafka (hors horloges reelles)",
             [R.normaliser(e) for e in lignes(avec)] == [R.normaliser(e) for e in lignes(sans)])
    verifier("v2 : empreinte avec Kafka = reference 2.0", R.empreinte_run(avec) == REF[nom])
    controler_publication("v2", avec, prod, nom)
    verifier("v2 : sans Kafka, aucun fichier .kafka.json",
             not os.path.exists(sans[:-len(".jsonl")] + ".kafka.json"))

print("3. v1 avec Kafka (non-regression)")
with tempfile.TemporaryDirectory() as tmp:
    nom = "v1_regles_g42"
    prod = Producteur()
    avec = executer([*OPTIONS[nom], "--nom", nom, "--kafka", "simule:9092"], tmp, prod,
                    v1_ecoute=EcouteMuette())
    verifier("v1 : empreinte avec Kafka = reference 2.0", R.empreinte_run(avec) == REF[nom],
             R.empreinte_run(avec)["empreinte"][:16])
    controler_publication("v1", avec, prod, nom)

print("4. Publication en echec : le journal ne bouge pas, la perte est comptee")
with tempfile.TemporaryDirectory() as tmp:
    nom = "v2_regles_g100"
    prod = Producteur(perdre={3, 4, 50})
    avec = executer([*OPTIONS[nom], "--nom", nom, "--kafka", "simule:9092"], tmp, prod)
    verifier("v2 : journal complet malgre les pertes", R.empreinte_run(avec) == REF[nom])
    with open(avec[:-len(".jsonl")] + ".kafka.json", encoding="utf-8") as f:
        bilan = json.load(f)
    verifier("v2 : 3 pertes comptees, seq exacts", bilan["perdus"] == 3
             and sorted(bilan["seq_perdus"]) == [3, 4, 50], bilan)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
