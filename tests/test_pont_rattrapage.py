"""Phase 2 (finalisation) : le pont face a un topic incomplet, republie ou renvoye.

    python3 tests/test_pont_rattrapage.py

Kafka livre au moins une fois, et apres une republication (kafka_durable.py
republier) les evenements manquants arrivent APRES les autres : l'ordre des
offsets n'est plus celui des seq (reserve 4 de la Phase 2). Le pont doit
reconstruire le meme campus que la lecture du journal dans l'ordre.

  1. reference : le journal dans l'ordre ;
  2. trou au milieu, manquants republies a la fin ;
  3. debut manquant (broker absent au lancement), republie a la fin ;
  4. debut manquant et journal inaccessible : le manque est compte et ecrit
     dans le bilan du pont, jamais silencieux ;
  5. chaque message recu deux fois (renvoi du producteur) : doublons ecartes.

Un run v2 a regles de 12 agents et 3 jours est simule dans un dossier
temporaire ; le pont y ecrit ses fichiers (RACINE detournee). runs/ n'est ni
lu ni modifie.
"""
import asyncio
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import pont as P  # noqa: E402
import simuler as sim  # noqa: E402
from ephemere.campus import Campus  # noqa: E402

echecs = []
NOM = "p2_rattrapage"
COMPTEURS = ("doublons_ecartes", "evenements_manquants", "delai_traitement_ms")


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def etat(campus):
    """L'instantane sans les compteurs de reception (ils different par construction)."""
    i = campus.instantane()
    i["indicateurs"] = {k: v for k, v in i["indicateurs"].items() if k not in COMPTEURS}
    return i


def recevoir(ordre, racine):
    P.RACINE = racine
    p = P.Pont(Campus(en_direct=False))

    async def go():
        for e in ordre:
            await p.diffuser(dict(e), NOM)
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(go())
        p.ecrire_bilan()
    return p


avant_runs = sorted(os.listdir(os.path.join(RACINE, "runs")))
with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(os.path.join(tmp, "runs"))
    with contextlib.redirect_stdout(io.StringIO()):
        sim.executer_v2(sim.analyser(["--modele-social", "v2", "--tout-regles", "--agents", "12",
                                      "--jours", "3", "--graine", "5", "--nom", NOM,
                                      "--energie", "non"]), dossier=os.path.join(tmp, "runs"))
    journal = os.path.join(tmp, "runs", f"{NOM}.jsonl")
    empreinte = hashlib.sha256(open(journal, "rb").read()).hexdigest()
    evts = [json.loads(l) for l in open(journal, encoding="utf-8")]
    n = len(evts)

    print("1. reference : journal dans l'ordre")
    ref = recevoir(evts, tmp)
    verifier("tous les evenements appliques, aucun rattrapage", ref.campus.vus == n
             and ref.rattrapes == 0 and ref.campus.doublons == 0 and ref.campus.trous == 0)

    print("2. trou au milieu, republie a la fin")
    p = recevoir(evts[:20] + evts[50:] + evts[20:50], tmp)
    verifier("meme campus que la reference", etat(p.campus) == etat(ref.campus))
    verifier("30 rattrapes du journal, 30 republies ecartes comme doublons, aucun trou",
             (p.rattrapes, p.campus.doublons, p.campus.trous) == (30, 30, 0),
             (p.rattrapes, p.campus.doublons, p.campus.trous))

    print("3. debut manquant, republie a la fin")
    p = recevoir(evts[40:] + evts[:40], tmp)
    verifier("meme campus que la reference (en-tete, population, reseau repris)",
             etat(p.campus) == etat(ref.campus),
             [k for k in etat(ref.campus) if etat(ref.campus)[k] != etat(p.campus).get(k)])
    verifier("40 rattrapes, 40 doublons, aucun trou", (p.rattrapes, p.campus.doublons,
             p.campus.trous) == (40, 40, 0), (p.rattrapes, p.campus.doublons, p.campus.trous))

    print("4. debut manquant, journal inaccessible")
    with tempfile.TemporaryDirectory() as vide:
        os.makedirs(os.path.join(vide, "runs"))
        p = recevoir(evts[40:], vide)
        bilan = json.load(open(os.path.join(vide, "runs", f"{NOM}.pont.json")))
    verifier("40 evenements comptes manquants, dans le campus et dans le bilan du pont",
             p.campus.trous == 40 and bilan["manquants_non_rattrapes"] == 40
             and bilan["rattrapes_du_journal"] == 0, bilan)

    print("5. chaque message recu deux fois")
    p = recevoir([e for e in evts for _ in (0, 1)], tmp)
    verifier("meme campus, n doublons ecartes", etat(p.campus) == etat(ref.campus)
             and p.campus.doublons == n and p.rattrapes == 0, p.campus.doublons)

    print("6. garde-fous")
    verifier("le journal n'est pas modifie",
             hashlib.sha256(open(journal, "rb").read()).hexdigest() == empreinte)
verifier("runs/ du depot inchange (aucun fichier ajoute ni retire)",
         sorted(os.listdir(os.path.join(RACINE, "runs"))) == avant_runs)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
