"""F4 : le consommateur (pont + campus) face a des messages mal formes.

    python3 tests/test_pont_rejets.py

Un evenement mal forme ne doit ni arreter le pont, ni corrompre l'etat, ni
passer inapercu :

  1. chaque cas demande est rejete avec sa raison : decision.v1 sans porte,
     publication.v1 sans texte, indicateurs.v1 incomplet, JSON illisible,
     version de schema inconnue (decision.v9, en-tete en contrat 9.0.0), plus
     un message qui n'est pas un objet, des octets non UTF-8 et un seq non entier ;
  2. melanges au flux d'un vrai run, ils laissent l'etat final identique a celui
     du journal propre : invalides isoles, evenements suivants traites ;
  3. chaque rejet est annonce en console, compte (par raison) dans les
     indicateurs envoyes a la scene et dans runs/<run>.pont_rejets.jsonl,
     et le bilan runs/<run>.pont.json les reprend ;
  4. un evenement rejete a la place du vrai (meme seq) ne declenche pas de
     rattrapage en boucle, et la suite du run est appliquee ;
  5. lignes illisibles d'un fichier rejoue ou du journal de rattrapage :
     rejetees une a une, les autres lues ;
  6. message illisible de la scene : accuse d'erreur, pas d'exception ;
  7. un evenement valide n'est pas modifie par la validation, l'historique
     entier passe sans rejet (verifie a part : 183 journaux, 0 rejet) ;
  8. le rejeu de la scene (rejeu_integration) compte les rejets et ne se dit
     plus identique s'il y en a ; un saut de rejeu garde les compteurs.

Le run est simule dans un dossier temporaire (regles seulement, aucun modele) ;
le pont y ecrit ses fichiers (RACINE detournee). runs/ n'est ni lu ni modifie.
"""
import asyncio
import contextlib
import io
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import pont as P  # noqa: E402
import rejeu_integration as R  # noqa: E402
import simuler as sim  # noqa: E402
from ephemere import contrat  # noqa: E402
from ephemere.campus import Campus  # noqa: E402

echecs = []
NOM = "f4_rejets"
COMPTEURS = ("doublons_ecartes", "evenements_manquants", "delai_traitement_ms",
             "evenements_rejetes", "rejets_du_run", "rejets_par_raison", "dernier_rejet")


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:400]}")
    if not condition:
        echecs.append(nom)


def etat(campus):
    """L'instantane sans les compteurs de reception ni l'horodatage du traitement."""
    i = campus.instantane()
    i["indicateurs"] = {k: v for k, v in i["indicateurs"].items() if k not in COMPTEURS}
    return json.loads(json.dumps(i, default=str))


def pont_neuf(racine):
    P.RACINE = racine
    return P.Pont(Campus(en_direct=False))


def envoyer(p, messages):
    """messages : dicts (deja lus) ou octets (tels que Kafka les livre). Sortie
    console capturee et renvoyee."""
    sortie = io.StringIO()

    async def go():
        for m in messages:
            if isinstance(m, (bytes, str)):
                await p.recevoir_brut(m, NOM, "test")
            else:
                await p.diffuser(dict(m) if isinstance(m, dict) else m, NOM, origine="test")
    with contextlib.redirect_stdout(sortie):
        asyncio.run(go())
        p.ecrire_bilan()
    return sortie.getvalue()


def lignes(chemin):
    if not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


avant_runs = sorted(os.listdir(os.path.join(RACINE, "runs")))
with tempfile.TemporaryDirectory() as tmp:
    runs = os.path.join(tmp, "runs")
    os.makedirs(runs)
    with contextlib.redirect_stdout(io.StringIO()):
        sim.executer_v1(sim.analyser(["--tout-regles", "--agents", "8", "--jours", "3",
                                      "--graine", "5", "--nom", NOM, "--energie", "non"]),
                        dossier=runs)
    journal = os.path.join(runs, f"{NOM}.jsonl")
    E = lignes(journal)
    reference = pont_neuf(tmp)
    envoyer(reference, E)
    REF = etat(reference.campus)
    os.remove(os.path.join(runs, f"{NOM}.pont.json"))

    decision = next(e for e in E if e["schema"] == "decision.v1")
    releve = next(e for e in E if e["schema"] == "indicateurs.v1" and e["t_sim"] > 0)
    publication = {k: decision[k] for k in ("run", "t_sim", "t_sim_lisible", "t_emission",
                                            "t_traitement", "agent")}
    publication.update(schema="publication.v1", texte="vu au foyer", portee="campus",
                       destinataire=None)
    sans = lambda e, *champs: {k: v for k, v in e.items() if k not in champs + ("seq",)}

    print("1. Chaque cas est rejete avec sa raison")
    verifier("la publication de reference est valide",
             contrat.verifier(dict(publication))[0], contrat.verifier(dict(publication)))
    CAS = {
        "decision.v1 sans porte": (sans(decision, "porte"), "champ absent : porte"),
        "publication.v1 sans texte": (sans(publication, "texte"), "champ absent : texte"),
        "indicateurs.v1 incomplet": (sans(releve, "taux_adoption"), "champ absent : taux_adoption"),
        "indicateurs.v1 mal type": ({**sans(releve), "taux_adoption": "70 %"}, "taux_adoption"),
        "JSON illisible": (b'{"schema": "decision.v1", "agent": "le', "JSON illisible"),
        "octets non UTF-8": (b"\xff\xfe\x00", "JSON illisible"),
        "version de schema inconnue (decision.v9)": ({**sans(decision), "schema": "decision.v9"},
                                                     "schema inconnu : 'decision.v9'"),
        "en-tete en contrat 9.0.0": ({**sans(E[0]), "version_contrat": "9.0.0"},
                                     "version majeure inconnue"),
        "schema absent": (sans(decision, "schema"), "schema inconnu : None"),
        "message qui n'est pas un objet": (b"[1, 2, 3]", "n'est pas un objet (list)"),
        "seq non entier": ({**decision, "seq": "12"}, "seq : str"),
    }
    for nom, (message, attendu) in CAS.items():
        p = pont_neuf(tmp)
        envoyer(p, E[:4])
        avant = etat(p.campus)
        console = envoyer(p, [message])
        r = p.campus.dernier_rejet or {}
        verifier(f"{nom} : rejete ({r.get('raison')})",
                 p.campus.rejets == 1 and attendu in str(r.get("raison")), r)
        verifier(f"{nom} : etat inchange, annonce en console",
                 etat(p.campus) == avant and "[pont] evenement rejete" in console, console)

    print("\n2. Melanges a un vrai run : isoles, la suite est traitee, etat final identique")
    os.remove(os.path.join(runs, f"{NOM}.pont_rejets.jsonl"))   # traces de la partie 1
    mauvais = [m for m, _ in CAS.values()]
    flux = E[:3] + mauvais[:5] + E[3:12] + mauvais[5:] + E[12:]
    p = pont_neuf(tmp)
    console = envoyer(p, flux)
    verifier("etat final identique au journal propre", etat(p.campus) == REF)
    verifier("chaque evenement valide applique une fois", p.campus.vus == len(E),
             (p.campus.vus, len(E)))
    verifier("aucun manquant, aucun doublon invente",
             p.campus.trous == 0 and p.campus.doublons == 0 and p.rattrapes == 0,
             (p.campus.trous, p.campus.doublons, p.rattrapes))

    print("\n3. Chaque rejet est compte et trace, jamais silencieux")
    n = len(CAS)
    i = p.etat()["indicateurs"]
    verifier(f"{n} rejets dans les indicateurs envoyes a la scene",
             i["evenements_rejetes"] == n and i["rejets_du_run"] == n, i["evenements_rejetes"])
    verifier("compte par raison", sum(i["rejets_par_raison"].values()) == n
             and i["rejets_par_raison"].get("champ absent") == 3, i["rejets_par_raison"])
    verifier("dernier rejet expose a la scene", i["dernier_rejet"]["raison"].startswith("seq"),
             i["dernier_rejet"])
    verifier(f"{n} annonces en console", console.count("[pont] evenement rejete") == n)
    trace = lignes(os.path.join(runs, f"{NOM}.pont_rejets.jsonl"))
    verifier(f"{n} lignes dans runs/{NOM}.pont_rejets.jsonl", len(trace) == n, len(trace))
    verifier("chaque ligne dit quoi, d'ou, quand et pourquoi",
             all({"raison", "origine", "schema", "seq", "t_reception", "run"} <= set(t)
                 for t in trace))
    verifier("le texte d'un JSON illisible est garde (extrait)",
             any("extrait" in t and "agent" in t["extrait"] for t in trace))
    bilan = json.load(open(os.path.join(runs, f"{NOM}.pont.json"), encoding="utf-8"))
    verifier("le bilan du pont reprend les rejets",
             bilan["evenements_rejetes"] == n and bilan["dont_json_illisible"] == 2
             and bilan["evenements_appliques"] == len(E), bilan)
    os.remove(os.path.join(runs, f"{NOM}.pont_rejets.jsonl"))

    print("\n4. Rejete a la place du vrai (meme seq) : pas de rattrapage en boucle")
    k = E.index(decision)
    p = pont_neuf(tmp)
    console = envoyer(p, E[:k] + [{**decision, "porte": "oui"}] + E[k + 1:])
    verifier("rejete, puis toute la suite appliquee",
             p.campus.rejets == 1 and p.campus.vus == len(E) - 1, (p.campus.rejets, p.campus.vus))
    verifier("son seq compte comme traite : rien repris du journal, aucun trou",
             p.rattrapes == 0 and p.campus.trous == 0 and p.campus.dernier_seq == E[-1]["seq"])
    verifier("la decision perdue reste visible : l'etat differe du journal propre",
             etat(p.campus) != REF)

    print("\n5. Lignes illisibles d'un fichier rejoue ou du journal de rattrapage")
    abime = os.path.join(runs, "abime.jsonl")
    with open(abime, "w", encoding="utf-8") as f:
        for j, e in enumerate(E):
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
            if j == 5:
                f.write('{"schema": "decision.v1",\n')
    p = pont_neuf(tmp)
    with contextlib.redirect_stdout(io.StringIO()) as console:
        lus = P.lire_fichier(p, abime, NOM)
    verifier("fichier : la ligne illisible est rejetee, les autres lues",
             len(lus) == len(E) and p.illisibles == 1 and p.campus.rejets == 1, len(lus))
    verifier("fichier : le rejet est annonce", "fichier ligne 6" in console.getvalue())
    sauf = journal + ".sauf"
    os.replace(journal, sauf)
    with open(journal, "w", encoding="utf-8") as f:
        for j, e in enumerate(E):
            f.write("pas du json\n" if j == 8 else json.dumps(e, ensure_ascii=False) + "\n")
    p = pont_neuf(tmp)
    envoyer(p, E[:7] + E[11:])   # seq 7 a 10 absents de "Kafka" : repris du journal
    verifier("rattrapage : la ligne illisible rejetee, les trois autres reprises",
             p.rattrapes == 3 and p.illisibles == 1 and p.campus.vus == len(E) - 1,
             (p.rattrapes, p.illisibles, p.campus.vus))
    os.replace(sauf, journal)

    print("\n6. Message illisible de la scene")

    class Scene:
        def __init__(self):
            self.recu = []

        async def send(self, m):
            self.recu.append(json.loads(m))

    s = Scene()
    p = pont_neuf(tmp)
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(p.recevoir("{pas du json", s))
        asyncio.run(p.recevoir("[1]", s))
    verifier("deux accuses d'erreur, pas d'exception",
             len(s.recu) == 2 and all(a["type"] == "accuse" and not a["ok"] for a in s.recu), s.recu)

    print("\n7. Un evenement valide n'est pas modifie par la validation")
    c = Campus(en_direct=False)
    for e in E[:3]:
        c.appliquer(dict(e), NOM)
    entier = {**sans(releve), "seq": 3, "taux_adoption": 0, "part_sens_dominant": 1}
    sortie = c.appliquer(entier, NOM)
    verifier("accepte, entiers non convertis (la verification porte sur une copie)",
             sortie is entier and type(entier["taux_adoption"]) is int and c.rejets == 0)
    verifier("validation desactivable pour les evenements construits a la main",
             Campus(valider=False).appliquer({"schema": "injection.v1", "t_sim": 0}, "x")
             is not None)

    print("\n8. Rejeu de la scene et saut de rejeu")
    verifier("journal propre : 0 rejet, identique a chaque releve",
             R.rejouer_scene(E)["rejetes"] == 0 and R.rejouer_scene(E)["identique_a_chaque_releve"])
    r = R.rejouer_scene(E[:5] + [sans(decision, "porte")] + E[5:])
    verifier("un evenement invalide est compte par le rejeu de la scene",
             r["rejetes"] == 1 and r["rejets_par_raison"] == {"champ absent": 1}, r["rejetes"])
    verifier("et la scene n'est plus declaree identique",
             not R.identique({"monde": {"monde_identique": True, "ombres_memes_cles_et_reel": True},
                              "narrations": {"rejoue": False}, "scene": r}))
    p = pont_neuf(tmp)
    flux = E[:5] + [sans(decision, "porte")] + E[5:]
    p.rejeu = {"cle": NOM, "evenements": flux, "i": len(flux), "pause": True,
               "narrations": [], "n": 0, "jours": 3}
    envoyer(p, flux)

    async def sauter():
        await p.positionner(1)
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(sauter())
    verifier("apres un saut, le rejet deja compte n'est ni oublie ni recompte",
             p.campus.rejets == 1 and p.campus.dernier_rejet is not None, p.campus.rejets)

verifier("runs/ du depot intact", sorted(os.listdir(os.path.join(RACINE, "runs"))) == avant_runs)
P.RACINE = RACINE

print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec.")
    sys.exit(1)
print("Toutes les verifications passent.")
