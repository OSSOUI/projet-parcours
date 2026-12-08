"""Rejeu complet des runs archives (P7), avec P3 (archive), P4 (temps, latences, V5),
P5 (injections) et P6 (reponses brutes). Tests d'acceptation 4 a 7 de l'analyse.

Aucun appel au modele et aucun acces reseau : le vrai ClientLLM tourne, mais son
envoi HTTP (_poster) est remplace par un serveur factice deterministe, et son
horloge par une horloge virtuelle (latences, pauses et nouvelles tentatives
reproductibles). urllib.request.urlopen leve une erreur pendant tout le test.
Les runs sont ecrits dans des dossiers temporaires, jamais dans runs/.

    python3 tests/test_rejeu_complet.py
"""
import asyncio
import contextlib
import copy
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import types
import urllib.error
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import pont  # noqa: E402
import rejeu_complet as RC  # noqa: E402
import simuler  # noqa: E402
from ephemere import archive, commandes as cmd, contrat, llm  # noqa: E402
from ephemere.campus import Campus  # noqa: E402
from ephemere.contrat import SENS  # noqa: E402
from ephemere.horloge import MINUTES_PAR_JOUR as JOUR, Horloge  # noqa: E402
from ephemere.journal import Journal  # noqa: E402
from ephemere.monde import Monde  # noqa: E402
from ephemere.regles_v1 import Regles  # noqa: E402

echecs = []
RUNS = os.path.join(RACINE, "runs")


def verifier(nom, condition, detail=""):
    print(f"  {'ok  ' if condition else 'ECHEC'} {nom}")
    if not condition:
        echecs.append(nom)
        if detail != "":
            print(f"        {str(detail)[:900]}")


# ------------------------------------------------------------------ monde factice

class Temps:
    """Horloge virtuelle du client : sleep et _poster la font avancer."""

    def __init__(self):
        self.t = 1000.0

    def perf_counter(self):
        return self.t

    def sleep(self, s):
        self.t += s


TEMPS = Temps()
APPELS_RESEAU = []
LONG = "le ruban veut dire que nous sommes ensemble dans le groupe " * 80   # > 4000 car.


def interdit(*a, **k):
    APPELS_RESEAU.append(a[0] if a else None)
    raise urllib.error.URLError("reseau interdit pendant le test")


def poster_factice(self, url, corps):
    """Reponse deterministe, fonction de la graine et du prompt. Avance l'horloge."""
    texte = corps["messages"][1]["content"]
    h = int(hashlib.sha256(f"{corps.get('seed')}|{texte}".encode()).hexdigest(), 16)
    TEMPS.t += 0.4 + (h % 4000) / 100          # 0,4 a 40 s
    APPELS_RESEAU.append("poster")
    if h % 23 == 0:
        raise urllib.error.HTTPError(url, 500, "panne", {}, None)
    if h % 29 == 0:
        raise urllib.error.URLError("coupure")
    if h % 31 == 0 or ("en prive" in texte and h % 4 == 0):
        return {"oups": "x" * 5000}               # reponse malformee, plus de 4000 car.
    sens = sorted(SENS)[h % len(SENS)]
    noms = re.search(r"Dans ton groupe il y a : ([^.]*)\.", texte)
    dest = noms.group(1).split(", ")[0] if noms and h % 3 == 0 else ""
    rep = {"porte": bool(h % 2), "categorie": sens if h % 37 else "licorne",
           "sens": LONG if h % 17 == 0 else f"pour moi, {SENS[sens]}",
           "raison": "je regarde ce que font mes amis du groupe",
           "publication": "le ruban me plait toujours autant" if h % 4 == 0 else "",
           "destinataire": dest, "texte": "je pense que le ruban nous rassemble encore"}
    return {"choices": [{"message": {"content": json.dumps(rep, ensure_ascii=False)}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20}}


llm.time = types.SimpleNamespace(perf_counter=TEMPS.perf_counter, sleep=TEMPS.sleep)
llm.ClientLLM._poster = poster_factice
urllib.request.urlopen = interdit


class Message:
    def __init__(self, valeur):
        self.value = valeur


class Conso:
    """Topic des commandes : chaque message devient lisible a sa minute simulee."""

    def __init__(self, messages):
        self.messages = sorted(messages, key=lambda m: m[0])
        self.journal = None

    def poll(self, timeout_ms=0, max_records=20):
        t = self.journal.horloge.minutes
        prets = [m for m in self.messages if m[0] <= t][:max_records]
        self.messages = [m for m in self.messages if m not in prets]
        return {"p0": [Message(v) for _, v in prets]} if prets else {}


class EcouteTest(cmd.Ecoute):
    def lier(self, journal):
        self.conso.journal = journal


def commande(nature, details=None, run=None, ident=None, t_scene=None):
    c = {"nature": nature, "details": details or {}, "source": "scene_godot",
         "commande_id": ident, "run": run, "t_demande_reel": "2026-12-08T10:00:00.000",
         "t_sim_scene": t_scene}
    return json.dumps({k: v for k, v in c.items() if v is not None}).encode()


def lancer(dossier, nom, options, messages=None):
    """Un run v1 par simuler.executer_v1, config et corpus copies dans dossier."""
    donnees = os.path.join(dossier, "donnees")
    if not os.path.exists(donnees):
        os.makedirs(os.path.join(donnees, "config"))
        shutil.copy(os.path.join(RACINE, "config", "tessaline.json"),
                    os.path.join(donnees, "config"))
        shutil.copytree(os.path.join(RACINE, "corpus"), os.path.join(donnees, "corpus"))
    args = simuler.analyser(["--nom", nom, "--energie", "non",
                             "--config", os.path.join(donnees, "config", "tessaline.json"),
                             "--corpus", os.path.join(donnees, "corpus")] + options)
    ecoute = None if messages is None else EcouteTest(None, run=nom, conso=Conso(messages))
    with contextlib.redirect_stdout(io.StringIO()):
        return simuler.executer_v1(args, dossier=os.path.join(dossier, "runs"), ecoute=ecoute)


def lire(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f]


def strict_2(evs):
    """Chaque evenement passe-t-il le regime strict 2.x (en-tete passe en 2.0.0) ?"""
    tete = dict(evs[0], version_contrat="2.0.0")
    ok, raison = contrat.verifier(copy.deepcopy(tete))
    if not ok:
        return f"en-tete : {raison}"
    reg = contrat.regime(tete)
    for e in evs[1:]:
        ok, raison = contrat.verifier(copy.deepcopy(e), reg)
        if not ok:
            return f"seq {e['seq']} {e['schema']} : {raison}"
    return None


def invariants(evs, mode, mps=5.0):
    """Invariants temporels (test d'acceptation 5). Renvoie la liste des violations."""
    tete, fautes = evs[0], []
    jours = tete["jours"]
    t_prec = 0
    for e in evs:
        if e["t_sim"] < t_prec:
            fautes.append(f"t_sim recule a seq {e['seq']}")
        t_prec = e["t_sim"]
        if e["schema"] == "decision.v1":
            if not e["t_decision"] <= e["t_effet"] == e["t_sim"]:
                fautes.append(f"decision seq {e['seq']} : t_decision/t_effet")
            if mode == "synchrone" and e["t_decision"] != e["t_sim"]:
                fautes.append(f"decision seq {e['seq']} : synchrone avec reflexion")
            if mode == "asynchrone" and e["reflexion_min"] != int((e["latence_s"] or 0) * mps):
                fautes.append(f"decision seq {e['seq']} : reflexion != latence x facteur")
            if (e["moteur"] == "regles") != (e["latence_s"] is None):
                fautes.append(f"decision seq {e['seq']} : latence et moteur incoherents")
        if e["schema"] == "coherence.v1" and e["violations"]:
            fautes.append(f"C6 : {e['violations']} violation(s)")
    releves = [e for e in evs if e["schema"] == "indicateurs.v1"]
    if not releves or releves[-1]["t_sim"] != jours * JOUR:
        fautes.append(f"dernier releve a {releves[-1]['t_sim'] if releves else None}, "
                      f"fin a {jours * JOUR}")
    # Releve de R apres tous les effets dates R.
    for i, e in enumerate(evs):
        if e["schema"] == "indicateurs.v1":
            apres = [x for x in evs[i + 1:] if x["t_sim"] == e["t_sim"]
                     and x["schema"] in ("decision.v1", "injection.v1", "publication.v1")]
            if apres:
                fautes.append(f"releve seq {e['seq']} avant un effet de la meme minute")
    return fautes


def copie_run(dossier_src, nom, dossier_dst, alterer=None, alterer_archive=None):
    """Copie journal, rejets et archive d'un run ; alterer(evs) modifie le journal."""
    os.makedirs(dossier_dst, exist_ok=True)
    for p in glob.glob(os.path.join(dossier_src, nom + ".*")):
        shutil.copy(p, dossier_dst)
    chemin = os.path.join(dossier_dst, f"{nom}.jsonl")
    if alterer:
        evs = lire(chemin)
        alterer(evs)
        with open(chemin, "w", encoding="utf-8") as f:
            for e in evs:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
    if alterer_archive:
        p = os.path.join(dossier_dst, f"{nom}.archive.json")
        with open(p, encoding="utf-8") as f:
            a = json.load(f)
        alterer_archive(a, p)
    return chemin


# ------------------------------------------------------------------ 1. client LLM

print("1. ClientLLM : duree complete de l'appel, echec compris (P4), reponse brute entiere (P6)")


def client_avec(reponses):
    c = llm.ClientLLM("ollama", {"llm_petit": "m"}, pause=0.5, graine=1)
    file = list(reponses)

    def poster(self, url, corps):
        duree, quoi = file.pop(0)
        TEMPS.t += duree
        if isinstance(quoi, Exception):
            raise quoi
        return quoi
    c._poster = types.MethodType(poster, c)
    return c


ok_rep = {"choices": [{"message": {"content": '{"a": 1}'}}], "usage": {}}
with contextlib.redirect_stdout(io.StringIO()):
    c = client_avec([(2.0, urllib.error.URLError("x")), (3.0, ok_rep)])
    r = c.json("s", "u", cle="k")
m = c.derniere_mesure
# pause 0,5 + 2 s (echec) + attente reseau 2 s + 3 s (succes) = 7,5 s
verifier(f"reseau puis succes : latence_s = 7,5 s, pauses et relance comprises ({m['latence_s']})",
         r == {"a": 1} and m["latence_s"] == 7.5 and m["latence_tentative_s"] == 3.0, m)
verifier("bilan de sobriete inchange : seule la tentative reussie compte (3 s)",
         c.bilan()["par_taille"]["llm_petit"]["latence_moy_s"] == 3.0)
with contextlib.redirect_stdout(io.StringIO()):
    c = client_avec([(4.0, urllib.error.HTTPError("u", 500, "x", {}, None))])
    r = c.json("s", "u", cle="k")
verifier(f"erreur HTTP : None, mais latence mesuree ({c.derniere_mesure['latence_s']} s) et echec note",
         r is None and c.derniere_mesure["latence_s"] == 4.5
         and c.derniere_mesure["echec"] == "http_500", c.derniere_mesure)
with contextlib.redirect_stdout(io.StringIO()):
    c = client_avec([(1.0, urllib.error.URLError("x"))] * 3)
    r = c.json("s", "u", cle="k")
verifier("trois echecs reseau : latence = toutes les tentatives et attentes",
         r is None and c.derniere_mesure["latence_s"] == 0.5 + 1 + 2 + 1 + 4 + 1
         and c.derniere_mesure["echec"] == "reseau", c.derniere_mesure)
gros = {"bizarre": "y" * 6000}
with contextlib.redirect_stdout(io.StringIO()):
    c = client_avec([(1.0, gros)])
    r = c.json("s", "u", cle="k")
verifier("reponse malformee : corps entier garde, sans troncature a 4000",
         r is None and len(c.dernier_brut) > 6000 and json.loads(c.dernier_brut) == gros
         and c.derniere_mesure["echec"] == "reponse_malformee")


class Explose(Exception):
    pass


c = client_avec([(5.0, Explose())])
try:
    c.json("s", "u", cle="k")
except Explose:
    pass
verifier("exception imprevue : la duree est quand meme notee", c.derniere_mesure["latence_s"] == 5.5)

# ------------------------------------------------------------------ 2. scenarios

print("\n2. Runs factices (vraie boucle, vrai client, serveur factice) puis rejeu complet")
SCENARIOS = [
    ("sync_simple_10", ["--agents", "10", "--jours", "4"], None),
    ("sync_simple_40", ["--agents", "40", "--jours", "3"], None),
    ("sync_injections_10", ["--agents", "10", "--jours", "5", "--ombres", "sans_social",
                            "sans_souvenirs"], "commandes"),
    ("sync_conversations_10", ["--agents", "10", "--jours", "4", "--conversation", "3",
                               "--tout-grand"], None),
    ("sync_conversations_40", ["--agents", "40", "--jours", "3", "--conversation", "4",
                               "--ombres", "sans_discours"], "commandes"),
    ("async_10", ["--agents", "10", "--jours", "4", "--mode", "asynchrone",
                  "--ombres", "sans_social"], "commandes"),
    ("async_40", ["--agents", "40", "--jours", "3", "--mode", "asynchrone",
                  "--releve-min", "360", "--conversation", "2"], "commandes"),
]


def messages_pour(nom):
    return [
        (100, commande("message", {"texte": "on dit que le ruban est fini"}, run=nom, ident="c1",
                       t_scene=0)),
        (1500, commande("relais_massif", run=nom, ident="c2", t_scene=1440)),
        (1500, commande("relais_massif", run=nom, ident="c2", t_scene=1440)),        # doublon
        (1600, b"{pas du json"),                                                    # illisible
        (1700, commande("tendance_rivale", run="un_autre_run", ident="c3")),         # autre run
        (1800, commande("licorne", run=nom, ident="c4")),                            # nature inconnue
        (2000, commande("tendance_rivale", run=nom, ident="c5", t_scene=999999)),    # futur : V5
        (2900, commande("cloisonnement")),                                           # sans id ni run
        (3000, commande("message", run=nom, ident="c6")),
    ]


with tempfile.TemporaryDirectory() as tmp:
    runs = os.path.join(tmp, "runs")
    produits = {}
    for nom, options, injections in SCENARIOS:
        messages = messages_pour(nom) if injections else None
        chemin = lancer(tmp, nom, options, messages)
        produits[nom] = chemin
        evs = lire(chemin)
        mode = evs[0]["mode"]
        print(f"\n  -- {nom} : {len(evs)} evenements, mode {mode}")
        verifier(f"{nom} : en-tete avec parametres et archive",
                 evs[0]["parametres"] == simuler.parametres_du_run(simuler.analyser(options))
                 and evs[0]["archive"]["fichier"] == f"{nom}.archive.json")
        raison = strict_2(evs)
        verifier(f"{nom} : tous les evenements passent le regime strict 2.x", raison is None, raison)
        fautes = invariants(evs, mode)
        verifier(f"{nom} : invariants temporels (t_decision, t_effet, reflexion, releves, C6)",
                 not fautes, fautes[:5])
        decisions = [e for e in evs if e["schema"] == "decision.v1"]
        llm_dec = [e for e in decisions if e["moteur"] != "regles"]
        echec_dec = [e for e in evs if e["schema"] == "incident.v1"
                     and (e.get("details") or {}).get("echec") and "conversation" not in e["details"]]
        verifier(f"{nom} : {len(llm_dec)} decisions LLM, toutes avec latence et reponse brute ou "
                 "echec", llm_dec and all(e["latence_s"] is not None for e in llm_dec))
        if mode == "asynchrone":
            couteux = [e for e in decisions if (e["agent"], e["t_decision"]) in
                       {(x["agent"], x["t_decision"]) for x in echec_dec}]
            verifier(f"{nom} : {len(couteux)} appels echoues ont consomme du temps simule",
                     couteux and all(e["reflexion_min"] > 0 for e in couteux))
        longs = [e for e in decisions if e["reponse_brute"] and len(e["reponse_brute"]) > 4000]
        verifier(f"{nom} : {len(longs)} reponses brutes de plus de 4000 car. gardees entieres",
                 longs and all(json.loads(e["reponse_brute"]).get("sens") == LONG
                               or "oups" in e["reponse_brute"] for e in longs))
        if "--ombres" in options:
            ombres = [e for e in evs if e["schema"] == "ombre.v1"]
            verifier(f"{nom} : {len(ombres)} ombres avec latence et reponse brute (P6)",
                     ombres and all(e["latence_s"] is not None for e in ombres)
                     and sum(e["reponse_brute"] is not None for e in ombres) > len(ombres) // 2)
        if "--conversation" in options:
            repl = [e for e in evs if e["schema"] == "replique.v1"]
            verifier(f"{nom} : {len(repl)} repliques avec latence et reponse brute (P6)",
                     repl and all(e["latence_s"] is not None for e in repl))
        if injections:
            inj = [e for e in evs if e["schema"] == "injection.v1"]
            ids = [e["commande_id"] for e in inj]
            verifier(f"{nom} : injections c1, c2, c6 et une sans id (local-<seq>), une fois chacune",
                     sorted(i for i in ids if not i.startswith("local-")) == ["c1", "c2", "c6"]
                     and sum(i.startswith("local-") for i in ids) == 1
                     and all(i == f"local-{e['seq']}" for i, e in zip(ids, inj)
                             if i.startswith("local-")), ids)
            verifier(f"{nom} : details complets (textes par defaut recopies), statut applique",
                     all(e["statut"] == "appliquee" for e in inj)
                     and all("texte" in e["details"] for e in inj
                             if e["nature"] in ("message", "relais_massif", "tendance_rivale")))
            if mode == "synchrone":
                verifier(f"{nom} : chaque injection au debut d'un pas, avant les decisions du pas",
                         all(e["t_sim"] % JOUR == 0 for e in inj)
                         and all(not any(d["t_sim"] == e["t_sim"] and d["seq"] < e["seq"]
                                         for d in decisions) for e in inj))
            with open(chemin[:-len(".jsonl")] + ".rejets.jsonl", encoding="utf-8") as f:
                rejets = [json.loads(l) for l in f]
            raisons = sorted(r["raison"].split(" :")[0] for r in rejets
                             if r.get("origine") == "commande")
            verifier(f"{nom} : 5 commandes isolees (doublon, illisible, autre run, nature, V5)",
                     len(raisons) == 5 and any("deja recue" in r for r in raisons)
                     and any("illisible" in r for r in raisons)
                     and any("destinee au run" in r for r in raisons)
                     and any("nature inconnue" in r for r in raisons)
                     and any("non appliquee" in r for r in raisons), raisons)

        # Le disque change apres le run : le rejeu doit lire l'archive, pas la copie de travail.
        with open(os.path.join(tmp, "donnees", "config", "tessaline.json"), "a") as f:
            f.write(" ")
        with open(os.path.join(tmp, "donnees", "corpus", "journal_badges.md"), "a") as f:
            f.write("\nUn ajout apres le run.\n")
        APPELS_RESEAU.clear()
        r = RC.rejouer(chemin)
        verifier(f"{nom} : rejeu complet identique ({r.get('appels_rendus')} reponses rendues, "
                 f"{r.get('injections_rendues')} injections)", r["statut"] == "identique", r)
        verifier(f"{nom} : aucun appel au modele ni au reseau pendant le rejeu",
                 APPELS_RESEAU == [], APPELS_RESEAU[:3])

    # ---------------------------------------------------------- 3. alterations detectees
    print("\n3. Ce que le rejeu detecte (sans jamais le masquer)")
    nom = "sync_injections_10"
    src = os.path.dirname(produits[nom])

    def changer_reponse(evs):
        for e in evs:
            if e["schema"] == "perception.v1" and e["reponse_brute"] and "porte" in e["reponse_brute"]:
                rep = json.loads(e["reponse_brute"])
                rep["porte"] = not rep["porte"]
                e["reponse_brute"] = json.dumps(rep, ensure_ascii=False)
                return

    def sans_perception(evs):
        i = next(i for i, e in enumerate(evs) if e["schema"] == "perception.v1")
        del evs[i]

    def sans_ombre(evs):
        i = next(i for i, e in enumerate(evs) if e["schema"] == "ombre.v1")
        del evs[i]

    def autre_injection(evs):
        e = next(e for e in evs if e["schema"] == "injection.v1" and e["nature"] == "message")
        e["details"]["texte"] = "texte modifie"

    def autre_releve(evs):
        e = [e for e in evs if e["schema"] == "indicateurs.v1"][-1]
        e["taux_adoption"] = 0.999

    cas = [("reponse brute modifiee", changer_reponse, None, "diverge"),
           ("perception supprimee", sans_perception, None, "non_rejouable"),
           ("ombre supprimee", sans_ombre, None, ("non_rejouable", "diverge")),
           ("injection modifiee", autre_injection, None, "diverge"),
           ("releve falsifie", autre_releve, None, "diverge")]

    def config_alteree(a, p):
        a["config"]["contenu"] = a["config"]["contenu"].replace("{", "{ ", 1)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(a, f)

    def archive_supprimee(a, p):
        os.remove(p)

    def corpus_altere(a, p):
        n = sorted(a["corpus"]["fichiers"])[1]
        a["corpus"]["fichiers"][n] += "x"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(a, f)

    cas += [("config de l'archive alteree", None, config_alteree, "non_rejouable"),
            ("corpus de l'archive altere", None, corpus_altere, "non_rejouable"),
            ("archive supprimee", None, archive_supprimee, "non_rejouable")]
    for i, (etiquette, alt, alt_a, attendu) in enumerate(cas):
        chemin = copie_run(src, nom, os.path.join(tmp, f"alt{i}"), alt, alt_a)
        r = RC.rejouer(chemin)
        bon = r["statut"] in (attendu if isinstance(attendu, tuple) else (attendu,))
        verifier(f"{etiquette} : {r['statut']} ({(r.get('cause') or '')[:70]})", bon, r)

    # ---------------------------------------------------------- 4. pas d'ecrasement
    print("\n4. Une experience existante n'est jamais remplacee")
    empreintes = {p: hashlib.sha256(open(p, "rb").read()).hexdigest()
                  for p in glob.glob(os.path.join(runs, "sync_simple_10.*"))}
    try:
        lancer(tmp, "sync_simple_10", ["--agents", "10", "--jours", "1"])
        refuse = False
    except SystemExit:
        refuse = True
    verifier("meme nom : refuse avant tout fichier, journal et archive intacts",
             refuse and empreintes == {p: hashlib.sha256(open(p, "rb").read()).hexdigest()
                                       for p in glob.glob(os.path.join(runs, "sync_simple_10.*"))})
    with open(os.path.join(runs, "orphelin.archive.json"), "w") as f:
        f.write("{}")
    try:
        lancer(tmp, "orphelin", ["--agents", "10", "--jours", "1"])
        refuse = False
    except SystemExit:
        refuse = True
    verifier("archive seule deja presente : run refuse", refuse
             and not os.path.exists(os.path.join(runs, "orphelin.jsonl")))
    r = RC.rejouer(os.path.join(RACINE, "runs", "demo_fumee.jsonl"))
    verifier("run anterieur a P3 : 'sans_archive', renvoye au chemin P0", r["statut"] == "sans_archive")

# ------------------------------------------------------------------ 5. V5

print("\n5. V5 : pas d'effet sans evenement conforme")


class Deraille:
    """Decideur dont la decision viole le contrat (categorie hors liste fermee)."""

    def decider(self, agent, monde, t_sim, lisible=""):
        return {"porte": not agent["porte"], "categorie": "licorne", "sens": "x", "raison": "x",
                "publication": "", "destinataire": "", "valide": True}


with tempfile.TemporaryDirectory() as d:
    from ephemere import population
    agents, config = population.construire(os.path.join(RACINE, "config", "tessaline.json"), 8, 3)
    for a in agents:
        a["moteur"] = "regles"
    avant = {a["id"]: (a["porte"], a["categorie"], a.get("derniere_decision")) for a in agents}
    cible = agents[0]["id"]
    decideurs = {a["id"]: Regles() for a in agents}
    decideurs[cible] = Deraille()
    with Journal(d, "v5", Horloge(0)) as j:
        j.ecrire("run.v2", mode="synchrone", nb_agents=8, graine=3, jours=1,
                 config="tessaline.json", version_contrat=contrat.VERSION_CONTRAT,
                 modele_social="v1")
        args = types.SimpleNamespace(jours=1, pas_min=JOUR, releve_min=JOUR, ombres=[],
                                     telemetrie=None, dialogue=None, pionnieres_simultanees=False)
        monde = Monde(agents, config.get("perception"))
        with contextlib.redirect_stdout(io.StringIO()):
            simuler.tourner_synchrone(monde, decideurs, j, j.horloge, args)
        chemin, rejets = j.chemin, j.nb_rejets
    evs = lire(chemin)
    inc = [e for e in evs if e["schema"] == "incident.v1" and e["nature"] == "evenement_non_conforme"]
    verifier("decision non conforme : rejetee, incident evenement_non_conforme ecrit",
             rejets == 1 and len(inc) == 1 and inc[0]["agent"] == cible
             and "categorie" in inc[0]["details"]["raison"], inc)
    verifier("l'etat de l'agent est inchange (port, categorie, derniere decision)",
             (monde.agents[cible]["porte"], monde.agents[cible]["categorie"],
              monde.agents[cible].get("derniere_decision")) == avant[cible])
    autres = [e for e in evs if e["schema"] == "decision.v1"]
    verifier(f"les autres agents ont decide normalement ({len(autres)} decisions, "
             "aucune de l'agent fautif)", autres and all(e["agent"] != cible for e in autres))

# ------------------------------------------------------------------ 6. pont -> simulateur

print("\n6. Commande de bout en bout, sans broker : pont -> topic -> simulateur")


class Producteur:
    def __init__(self):
        self.envois = []

    def send(self, topic, key=None, value=None):
        self.envois.append((topic, key, value))

    def flush(self, timeout=None):
        pass


campus = Campus(en_direct=False)
campus.run, campus.t_sim, campus.modele_social = "bout_en_bout", 1440, "v1"
p = pont.Pont(campus, serveur_kafka="faux:9092")
p.producteur_commandes = Producteur()
with contextlib.redirect_stdout(io.StringIO()):
    asyncio.run(p.recevoir(json.dumps({"type": "injection", "nature": "relais_massif"})))
    asyncio.run(p.recevoir(json.dumps({"type": "injection", "nature": "licorne"})))
    asyncio.run(p.recevoir(json.dumps({"type": "injection", "nature": "message",
                                       "details": "pas un objet"})))
envois = p.producteur_commandes.envois
verifier("le pont publie une seule commande (les deux invalides refusees au pont)", len(envois) == 1,
         envois)
topic, cle, valeur = envois[0]
verifier("commande : identifiant, run vise, cle Kafka = run, heure et minute de la scene",
         cle == "bout_en_bout" and valeur["run"] == "bout_en_bout"
         and len(valeur["commande_id"]) == 32 and valeur["t_sim_scene"] == 1440
         and cmd.valider_commande(valeur) is None, valeur)
with tempfile.TemporaryDirectory() as tmp:
    chemin = lancer(tmp, "bout_en_bout", ["--agents", "8", "--jours", "3", "--tout-regles"],
                    [(1500, json.dumps(valeur).encode())])
    inj = [e for e in lire(chemin) if e["schema"] == "injection.v1"]
    verifier("injection.v1 porte le meme commande_id, la minute de la scene et le texte applique",
             len(inj) == 1 and inj[0]["commande_id"] == valeur["commande_id"]
             and inj[0]["t_sim_scene"] == 1440 and inj[0]["t_sim"] == 2 * JOUR
             and inj[0]["details"]["texte"] == cmd.TEXTE_RELAIS, inj)
    r = RC.rejouer(chemin)
    verifier("ce run a regles se rejoue a l'identique, injection comprise", r["statut"] == "identique", r)

# ------------------------------------------------------------------ 7. cas limites du temps

print("\n7. Asynchrone : effet a la minute d'un releve, et injection au 2e reveil d'une minute")


class Porte:
    """Decideur a regles minimal : l'agent prend le ruban."""

    def decider(self, agent, monde, t_sim, lisible=""):
        return {"porte": True, "categorie": "tendance", "sens": SENS["tendance"],
                "raison": "x", "publication": "", "destinataire": "", "valide": True}


with tempfile.TemporaryDirectory() as d:
    from ephemere import population
    agents, config = population.construire(os.path.join(RACINE, "config", "tessaline.json"), 8, 5)
    for a in agents:
        a["moteur"], a["porte"] = "regles", False
        a["heure_reveil"], a["decalage_min"], a["cadence_min"] = 5 * JOUR, 0, 10 * JOUR
    agents[0]["heure_reveil"] = JOUR          # se reveille pile a la minute du releve de J02
    agents[1]["heure_reveil"] = 2 * JOUR      # et celui-ci pile a la fin du run
    decideurs = {a["id"]: Porte() for a in agents}
    with Journal(d, "aligne", Horloge(0)) as j:
        j.ecrire("run.v2", mode="asynchrone", nb_agents=8, graine=5, jours=2,
                 config="tessaline.json", version_contrat=contrat.VERSION_CONTRAT,
                 modele_social="v1")
        args = types.SimpleNamespace(jours=2, pas_min=JOUR, releve_min=JOUR, ombres=[],
                                     telemetrie=None, dialogue=None, minutes_par_seconde=5.0)
        import random
        with contextlib.redirect_stdout(io.StringIO()):
            simuler.tourner_asynchrone(Monde(agents, config.get("perception")), decideurs, j,
                                       j.horloge, args, random.Random(1))
        chemin = j.chemin
    evs = lire(chemin)
    sch = [(e["schema"], e["t_sim"], e.get("agent")) for e in evs]
    i_dec = sch.index(("decision.v1", JOUR, agents[0]["id"]))
    rel = [e for e in evs if e["schema"] == "indicateurs.v1"]
    r1 = next(e for e in rel if e["t_sim"] == JOUR)
    verifier("effet date R : ecrit AVANT le releve de R, et compte dans ce releve",
             i_dec < evs.index(r1) and agents[0]["id"] in r1["porteurs"], sch[:6])
    r2 = [e for e in rel if e["t_sim"] == 2 * JOUR]
    verifier("effet a la derniere minute : releve de fin present, apres lui, et le compte",
             len(r2) == 1 and agents[1]["id"] in r2[0]["porteurs"]
             and evs.index(r2[0]) > sch.index(("decision.v1", 2 * JOUR, agents[1]["id"])), sch[-6:])


class FauxJournal:
    def __init__(self):
        self.horloge, self.nb_ecrits = Horloge(0), 0


fj = FauxJournal()
e_j = RC.EcouteJournal([{"seq": 7, "t_sim": 300, "nature": "message", "details": {},
                         "source": "s", "commande_id": "x"}])
e_j.lier(fj)
fj.horloge.aller_a(300)
fj.nb_ecrits = 5
premier = e_j.recuperer()
fj.nb_ecrits = 7
second = e_j.recuperer()
verifier("injection rendue a son rang (seq 7) et non au premier reveil de la minute",
         premier == [] and [c["commande_id"] for c in second] == ["x"])
e_j = RC.EcouteJournal([{"seq": 7, "t_sim": 300, "nature": "message", "details": {},
                         "source": "s"}])
e_j.lier(fj)
fj.nb_ecrits = 8
try:
    e_j.recuperer()
    leve = False
except RC.NonRejouable:
    leve = True
verifier("injection depassee sans avoir ete rendue : NonRejouable, jamais ignoree", leve)

print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("Tout est vert.")
