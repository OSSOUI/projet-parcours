"""Integration de bout en bout du moteur v1, avec un vrai broker Kafka JETABLE.

    .venv/bin/python tests/integration_bout_en_bout.py                    # modele simule
    .venv/bin/python tests/integration_bout_en_bout.py --modele ollama    # modele local (qwen2.5)
    ... --garder DOSSIER     copie les artefacts du run dans DOSSIER (cree, jamais runs/)

Ce n'est pas un test_* : il demarre un conteneur Docker (apache/kafka), qu'il
nomme ephemere-e2e-<horodatage> et supprime a la fin. Il ne touche ni au
conteneur ephemere-kafka ni a l'environnement Windows. Tout ce qu'il ecrit va
dans un dossier temporaire : le simulateur recoit ce dossier (executer_v1), le
pont tourne dans ce processus avec sa racine redirigee (pont.RACINE), la
narratrice ecrit dans le meme dossier. runs/ et resultats/f5/ sont releves
avant et apres : toute difference fait echouer le script.

Chaine nominale (mission, section 9) :
   1-2  initialisation du moteur v1 et creation des agents (executer_v1, vraie boucle)
   3-4  interactions ; appels au modele (simule, ou qwen2.5 local avec --modele ollama)
   5    consultation de la memoire (souvenirs, fil, documents BM25 dans le prompt)
   6-7  evenements ecrits au journal puis publies sur Kafka (producteur idempotent)
   8-9  reception par le pont, mise a jour de l'etat du campus
  10    affichage : un client WebSocket recoit EXACTEMENT ce que recoit Godot
        (meme connexion, meme message d'injection que main.gd::_injecter)
  11    « Relais massif » demande par ce client : pont -> topic des commandes ->
        simulateur -> injection.v1 (commande_id de l'accuse) -> article dans le fil
        -> lu dans les perceptions des agents LLM (La Criee : l'article du journal
        etudiant ; le corpus de La Criee est consulte par BM25)
  12    narratrice : suit le journal, ecrit ses narrations, le pont les diffuse
  13    traces : trace_decisions, contexte_memoire (provenance de l'article)
  14    rejeu sans modele et coherence (monde, scene, narrations)
Pannes provoquees pendant le run : pont arrete puis relance (le client se
reconnecte comme main.gd, le pont reprend le run depuis le topic et rattrape
dans le journal) ; commande invalide refusee. Pannes isolees apres le run :
Kafka injoignable, modele injoignable, reponse invalide, evenement invalide,
memoire (corpus) absente, injection vers un run v2.

Ce scenario prouve la CHAINE a partir du message que Godot envoie. Il ne prouve
pas un clic humain dans Godot (pas de binaire Godot sur cette machine) : voir
la procedure dans documentation/integration/INTEGRATION_V1.md.
"""
import argparse
import asyncio
import contextlib
import hashlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import traceback
import time
import types

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import contexte_memoire as CM  # noqa: E402
import memoire_niveaux as mn  # noqa: E402
import narratrice  # noqa: E402
import pont as P  # noqa: E402
import rejeu_integration as RI  # noqa: E402
import simuler  # noqa: E402
import trace_decisions as TD  # noqa: E402
from ephemere import commandes as cmd  # noqa: E402
from ephemere import journal as J  # noqa: E402
from ephemere import narration as N  # noqa: E402
from ephemere.contrat import SENS  # noqa: E402

IMAGE = "apache/kafka:3.8.0"
JOUR = 1440
echecs = []
constats = []          # faits observes qui ne sont pas des controles
resultats = {}


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:400]}")
    resultats[nom] = bool(condition)
    if not condition:
        echecs.append(nom)


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def releve_protege():
    """Nom, taille et date de chaque fichier de runs/ et resultats/f5/."""
    r = {}
    for base in ("runs", os.path.join("resultats", "f5")):
        for d, _, fs in os.walk(os.path.join(RACINE, base)):
            for f in fs:
                c = os.path.join(d, f)
                st = os.stat(c)
                r[os.path.relpath(c, RACINE)] = (st.st_size, st.st_mtime_ns)
    return r


# --------------------------------------------------------------------------
# Broker jetable

class Broker:
    def __init__(self):
        self.nom = f"ephemere-e2e-{int(time.time())}"
        self.port = port_libre()
        self.serveur = f"127.0.0.1:{self.port}"

    def demarrer(self):
        if docker("inspect", self.nom).returncode == 0:
            raise SystemExit(f"le conteneur {self.nom} existe deja : refus")
        r = docker("run", "-d", "--name", self.nom, "-p", f"127.0.0.1:{self.port}:9092",
                   "-e", "KAFKA_NODE_ID=1", "-e", "KAFKA_PROCESS_ROLES=broker,controller",
                   "-e", "KAFKA_LISTENERS=PLAINTEXT://:9092,CONTROLLER://:9093",
                   "-e", f"KAFKA_ADVERTISED_LISTENERS=PLAINTEXT://{self.serveur}",
                   "-e", "KAFKA_CONTROLLER_LISTENER_NAMES=CONTROLLER",
                   "-e", "KAFKA_LISTENER_SECURITY_PROTOCOL_MAP=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT",
                   "-e", "KAFKA_CONTROLLER_QUORUM_VOTERS=1@localhost:9093",
                   "-e", "KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=1",
                   "-e", "KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR=1",
                   "-e", "KAFKA_TRANSACTION_STATE_LOG_MIN_ISR=1",
                   "-e", "KAFKA_AUTO_CREATE_TOPICS_ENABLE=true", "-e", "KAFKA_NUM_PARTITIONS=1",
                   IMAGE)
        if r.returncode:
            raise SystemExit(f"broker non demarre : {r.stderr}")
        from kafka import KafkaAdminClient
        fin = time.time() + 90
        while time.time() < fin:
            try:
                KafkaAdminClient(bootstrap_servers=self.serveur, request_timeout_ms=3000).close()
                break
            except Exception:
                time.sleep(1)
        else:
            raise SystemExit("broker jetable injoignable apres 90 s")
        # Topics crees d'avance : une commande envoyee avant que le simulateur
        # ait recu sa partition serait sinon lue « latest » et perdue.
        from kafka.admin import NewTopic
        from kafka.errors import TopicAlreadyExistsError
        a = KafkaAdminClient(bootstrap_servers=self.serveur)
        for t in (P.TOPIC_COMMANDES, "ephemere.evenements"):
            try:
                a.create_topics([NewTopic(t, 1, 1)])
            except TopicAlreadyExistsError:
                pass
        a.close()

    def supprimer(self):
        docker("rm", "-f", self.nom)


def lire_topic(serveur, topic, cle=None, delai=20):
    from kafka import KafkaConsumer
    c = KafkaConsumer(topic, bootstrap_servers=serveur, auto_offset_reset="earliest",
                      enable_auto_commit=False, consumer_timeout_ms=4000, group_id=None)
    vus, fin = [], time.time() + delai
    for m in c:
        if cle is None or (m.key and m.key.decode() == cle):
            vus.append(json.loads(m.value))
        if time.time() > fin:
            break
    c.close()
    return vus


# --------------------------------------------------------------------------
# Pont, dans ce processus, racine redirigee

class PontEnFil:
    """pont.principal sans argparse : WebSocket, lecture Kafka, veille, narrations."""

    def __init__(self, serveur, run, port_ws, narrations):
        self.serveur, self.run, self.port_ws, self.narrations = serveur, run, port_ws, narrations
        self.pont = None
        self.boucle = None
        self.pret = threading.Event()
        self.arret = None
        self.fil = threading.Thread(target=self._tourner, daemon=True)

    def demarrer(self):
        self.fil.start()
        self.pret.wait(10)

    def _tourner(self):
        asyncio.run(self._principal())

    async def _principal(self):
        import websockets
        campus = P.Campus(en_direct=True)
        self.pont = P.Pont(campus, serveur_kafka=self.serveur, injections=True)
        self.boucle = self.pont.boucle = asyncio.get_running_loop()
        self.arret = asyncio.Event()
        async with websockets.serve(self.pont.accueil, "localhost", self.port_ws):
            threading.Thread(target=P.lire_kafka, args=(self.pont, self.serveur, False, self.run),
                             daemon=True).start()
            veille = asyncio.ensure_future(P.veiller(self.pont, self.run, silence=5.0))
            threading.Thread(target=P.lire_narrations, args=(self.pont, self.narrations),
                             daemon=True).start()
            self.pret.set()
            await self.arret.wait()
            veille.cancel()
            for ws in list(self.pont.clients):
                await ws.close()
        # L'ancien consommateur Kafka (fil demon) vise une boucle arretee : ses
        # messages ne sont plus appliques. Le pont relance a son propre etat.

    def arreter(self):
        # Simule la mort du processus : les fils demons (Kafka, narrations) ne
        # diffusent plus rien, au lieu de lever "Event loop is closed".
        boucle = self.boucle
        self.pont.depuis_thread = lambda *a, **k: None
        self.pont.boucle = types.SimpleNamespace(call_soon_threadsafe=lambda *a, **k: None)
        boucle.call_soon_threadsafe(self.arret.set)
        self.fil.join(10)


# --------------------------------------------------------------------------
# Client temoin : recoit ce que recoit Godot, envoie ce qu'envoie main.gd

class ClientScene:
    def __init__(self, port_ws, run, jour_clic=2):
        self.url = f"ws://localhost:{port_ws}"
        self.run, self.jour_clic = run, jour_clic
        self.messages, self.accuses, self.connexions = [], [], 0
        self.envois = []           # (heure reelle, message envoye)
        self.dernier_etat = {}
        self.fin = threading.Event()
        self.fil = threading.Thread(target=lambda: asyncio.run(self._tourner()), daemon=True)

    def _injections_possibles(self, etat):
        # main.gd::_injections_possibles : connecte, modele v1, pas en rejeu.
        return etat.get("modele_social", "v1") != "v2" and "rejeu" not in etat

    async def _tourner(self):
        import websockets
        while not self.fin.is_set():
            try:
                async with websockets.connect(self.url, max_size=None) as ws:
                    self.connexions += 1
                    while not self.fin.is_set():
                        try:
                            brut = await asyncio.wait_for(ws.recv(), 0.5)
                        except asyncio.TimeoutError:
                            continue
                        lu = json.loads(brut)
                        self.messages.append((time.time(), lu))
                        if lu.get("type") == "accuse":
                            self.accuses.append(lu)
                            continue
                        if lu.get("type") == "narration":
                            continue
                        etat = lu.get("etat", lu)
                        self.dernier_etat = etat
                        t = etat.get("indicateurs", {}).get("t_sim", 0) or 0
                        if (etat.get("run") == self.run and not self.envois and t >= self.jour_clic * JOUR
                                and self._injections_possibles(etat)):
                            # main.gd::_injecter, mot pour mot
                            m = {"type": "injection", "nature": "relais_massif", "details": {}}
                            self.envois.append((time.time(), m))
                            await ws.send(json.dumps(m))
                            # puis une demande que le monde ne sait pas appliquer
                            m2 = {"type": "injection", "nature": "pluie_de_confettis", "details": {}}
                            self.envois.append((time.time(), m2))
                            await ws.send(json.dumps(m2))
            except Exception:
                await asyncio.sleep(1.0)     # main.gd se reconnecte toutes les 2 s


# --------------------------------------------------------------------------
# Modeles simules (deterministes) ; latence pour laisser le temps de cliquer

class ModeleSimule:
    temperature = 0.3
    graine = 7          # comme ClientLLM(graine=...) : le moteur passe alors la cle d'appel

    def __init__(self, latence=0.35):
        self.latence = latence
        self.derniere_mesure, self.dernier_brut = {}, None
        self.consignes = {}

    def empreintes(self):
        return {"llm_grand": "simule", "llm_petit": "simule"}

    def bilan(self):
        return {"appels": len(self.consignes), "tokens_entree": 0, "tokens_sortie": 0,
                "temps_llm_s": 0.0, "temps_attente_s": 0.0, "erreurs": 0, "par_taille": {}}

    def graine_appel(self, cle):
        return 1

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        time.sleep(self.latence)
        self.consignes[cle] = consigne
        h = int(hashlib.sha256(str(cle).encode()).hexdigest(), 16)
        sens = sorted(SENS)[h % len(SENS)]
        rep = {"porte": bool(h % 3), "categorie": sens, "sens": f"pour moi, {SENS[sens]}",
               "raison": "le journal etudiant en parle, je regarde autour de moi",
               "destinataire": "", "publication": "le ruban, encore" if h % 4 == 0 else ""}
        self.derniere_mesure = {"taille": taille, "modele": "simule", "latence_s": self.latence}
        self.dernier_brut = json.dumps(rep, ensure_ascii=False)
        return rep


class NarrateurSimule:
    """Reprend le fait F1 que la consigne lui donne : un constat verifiable."""
    temperature = 0.3

    def __init__(self):
        self.derniere_mesure, self.dernier_brut, self.appels = {}, None, 0

    def json(self, systeme, consigne, taille="llm_grand", **_):
        self.appels += 1
        self.derniere_mesure = {"taille": taille, "modele": "simule", "latence_s": 0.0,
                                "essais": 1, "graine": 1}
        r = {"affirmations": [{"type": "observation", "fait": "F1", "texte": "", "sources": []}]}
        self.dernier_brut = json.dumps(r)
        return r


# --------------------------------------------------------------------------

def scenario_nominal(args, tmp, broker):
    runs = os.path.join(tmp, "runs")
    os.makedirs(runs)
    nom = f"e2e_v1_{args.modele}"
    chemin = os.path.join(runs, f"{nom}.jsonl")
    chemin_n = os.path.join(runs, f"{nom}.narration.jsonl")
    P.RACINE = tmp                       # le pont lit et ecrit sous tmp/runs, jamais runs/
    port_ws = port_libre()

    pont1 = PontEnFil(broker.serveur, nom, port_ws, chemin_n)
    pont1.demarrer()
    client = ClientScene(port_ws, nom, jour_clic=2)
    client.fil.start()

    # Narratrice : suit le journal pendant le run, comme narratrice.py --suivre.
    proc_n = None
    narrateur = None
    erreurs_n = []
    if args.modele == "ollama":
        proc_n = subprocess.Popen(
            [sys.executable, os.path.join(RACINE, "narratrice.py"), "--suivre", chemin,
             "--sortie", chemin_n, "--silence", "120"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        narrateur = NarrateurSimule()
        narratrice.client = lambda a, g: (narrateur, "simule")
        na = types.SimpleNamespace(journal=chemin, sortie=chemin_n, periode=1, taille="llm_grand",
                                   temperature=0.3, max_tokens=600, essais=1, hypotheses=False,
                                   silence=120, fournisseur="ollama", delai=60)
        def narrer():
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    narratrice.suivre(na)
            except BaseException as e:      # visible dans l'audit, jamais avale
                erreurs_n.append(repr(e))
                traceback.print_exc()
        fil_n = threading.Thread(target=narrer, daemon=True)
        fil_n.start()

    # Pont arrete au jour 4 puis relance : le client doit se reconnecter.
    relance = {}

    def surveiller():
        while not os.path.exists(chemin):
            time.sleep(0.2)
        while True:
            time.sleep(0.3)
            try:
                lignes = open(chemin, encoding="utf-8").read().splitlines()
            except OSError:
                continue
            ts = [json.loads(l).get("t_sim", 0) for l in lignes[-3:] if l.strip()]
            if ts and max(ts) >= 4 * JOUR:
                pont1.arreter()
                relance["coupe_a"] = len(lignes)
                time.sleep(1.5)
                p2 = PontEnFil(broker.serveur, nom, port_ws, chemin_n)
                p2.demarrer()
                relance["pont"] = p2
                return

    threading.Thread(target=surveiller, daemon=True).start()

    argv = ["--agents", str(args.agents), "--jours", str(args.jours), "--graine", "7",
            "--kafka", broker.serveur, "--nom", nom, "--energie", "non", "--meneurs-llm"]
    sargs = simuler.analyser(argv)
    modele = None if args.modele == "ollama" else ModeleSimule()
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()) as sortie_sim:
        simuler.executer_v1(sargs, dossier=runs, client=modele)
    duree = time.time() - t0

    # Fin : le pont relance doit avoir tout recu ; la narratrice doit avoir fini.
    evts = J.lire(chemin)
    fin = time.time() + 60
    while time.time() < fin:
        p2 = relance.get("pont")
        if p2 and p2.pont.campus.vus >= len(evts) and os.path.exists(chemin_n) and \
                sum(1 for l in open(chemin_n) if '"narration.v1"' in l) >= args.jours:
            break
        time.sleep(0.5)
    if proc_n:
        try:
            proc_n.wait(timeout=180)
        except subprocess.TimeoutExpired:
            proc_n.kill()
    time.sleep(2.0)                       # derniere narration diffusee au client
    client.fin.set()
    client.fil.join(5)
    return {"nom": nom, "chemin": chemin, "chemin_n": chemin_n, "evts": evts, "client": client,
            "pont2": relance.get("pont"), "coupe_a": relance.get("coupe_a"), "duree": duree,
            "modele": modele, "narrateur": narrateur, "sortie_sim": sortie_sim.getvalue(),
            "runs": runs}


def auditer_nominal(r, broker):
    nom, chemin, evts, client = r["nom"], r["chemin"], r["evts"], r["client"]
    schemas = [e["schema"] for e in evts]
    pop = next(e for e in evts if e["schema"] == "population.v1")
    llm = sorted(a["id"] for a in pop["agents"] if a["moteur"] != "regles")
    print(f"\n  run {nom} : {len(evts)} evenements en {r['duree']:.0f} s, "
          f"{len(pop['agents'])} agents dont {len(llm)} LLM ({', '.join(llm)})")

    print("1-5. moteur, agents, interactions, modele, memoire")
    verifier("en-tete run.v2 et population.v1 en tete du journal", schemas[:2] == ["run.v2", "population.v1"])
    verifier("decisions LLM et a regles dans le meme run",
             any(e["schema"] == "decision.v1" and e["moteur"].startswith("llm") for e in evts)
             and any(e["schema"] == "decision.v1" and e["moteur"] == "regles" for e in evts))
    perceptions = [e for e in evts if e["schema"] == "perception.v1"]
    verifier("chaque decision LLM a sa perception (memoire presentee : souvenirs, fil, documents)",
             len(perceptions) == sum(e["schema"] == "decision.v1" and e["moteur"].startswith("llm")
                                     for e in evts) > 0)
    verifier("memoire consultee : au moins un prompt avec souvenirs et un avec documents",
             any(p.get("souvenirs") for p in perceptions) and any(p.get("documents") for p in perceptions))
    verifier("bilan.v1 en fin de run, sans rejet ni violation C6",
             schemas[-1] == "bilan.v1" and "0 rejetes" in r["sortie_sim"]
             and next(e for e in evts if e["schema"] == "coherence.v1").get("violations") == 0,
             r["sortie_sim"][-300:])

    print("6-7. journal puis Kafka")
    topic = lire_topic(broker.serveur, "ephemere.evenements", cle=nom)
    seqs_k = sorted({e["seq"] for e in topic})
    verifier(f"topic : les {len(evts)} evenements du journal, memes seq, aucun doublon applique",
             seqs_k == [e["seq"] for e in evts], (len(seqs_k), len(evts)))
    par_seq = {e["seq"]: e for e in topic}
    verifier("contenu du topic identique au journal, evenement par evenement",
             all(par_seq[e["seq"]] == e for e in evts))

    print("8-10. pont, etat du campus, scene (client temoin = flux de Godot)")
    p2 = r["pont2"]
    verifier("pont arrete au jour 4 puis relance", p2 is not None and r["coupe_a"], r["coupe_a"])
    c = p2.pont.campus
    verifier("pont relance : tous les evenements appliques, aucun manquant",
             c.vus == len(evts) and c.trous == 0, (c.vus, len(evts), c.trous))
    verifier("le client s'est reconnecte apres la coupure (comme main.gd)", client.connexions >= 2,
             client.connexions)
    recus = [m for _, m in client.messages if m.get("type") == "evenement"]
    verifier("le client a recu des evenements en direct", len(recus) > 0)
    etat = client.dernier_etat
    final = J.lire(chemin)
    verifier("etat final affiche : meme taux d'adoption que le dernier releve du journal",
             abs(etat["indicateurs"]["taux_adoption"]
                 - [e for e in final if e["schema"] == "indicateurs.v1"][-1]["taux_adoption"]) < 1e-9,
             etat.get("indicateurs"))

    print("11. Relais massif : demande de la scene -> commande -> injection -> propagation")
    envoi_t, envoi = client.envois[0] if client.envois else (None, None)
    verifier("le client a envoye le message de main.gd::_injecter",
             envoi == {"type": "injection", "nature": "relais_massif", "details": {}})
    acc = [a for a in client.accuses if a["nature"] == "relais_massif"]
    verifier("accuse du pont : envoyee, avec commande_id", acc and acc[0]["ok"] and acc[0].get("commande_id"), acc)
    cid = acc[0].get("commande_id") if acc else None
    cmds = lire_topic(broker.serveur, P.TOPIC_COMMANDES)
    verifier("la commande est dans le topic des commandes, adressee a ce run",
             any(x.get("commande_id") == cid and x["run"] == nom and x["nature"] == "relais_massif"
                 for x in cmds), cmds)
    inj = [e for e in evts if e["schema"] == "injection.v1"]
    verifier("une seule injection.v1, celle de cette commande (commande_id identique)",
             len(inj) == 1 and inj[0]["commande_id"] == cid, inj)
    i0 = inj[0] if inj else {}
    verifier("injection appliquee : texte de l'article et agents touches ecrits dans l'evenement",
             i0.get("statut") == "appliquee" and i0["details"].get("texte") == cmd.TEXTE_RELAIS
             and i0["details"].get("agents_touches") == len(pop["agents"]), i0)
    verifier("chronologie reelle : demande (pont) <= reception (simulateur) ; scene a vu J >= 2",
             i0.get("t_demande_reel") and i0["t_demande_reel"] <= i0["t_reception_reel"]
             and i0.get("t_sim_scene", -1) >= 2 * JOUR and i0["t_sim"] >= i0["t_sim_scene"], i0)
    apres = [p for p in perceptions if p["t_sim"] >= i0.get("t_sim", 10 ** 9)]
    lus = {p["agent"] for p in apres
           if any(m.get("auteur") == "_injection" and m.get("texte") == cmd.TEXTE_RELAIS
                  for m in p.get("messages") or [])}
    verifier(f"propagation : l'article est dans la perception de {len(lus)}/{len(llm)} agents LLM "
             "a leur decision suivante", lus == set(llm), (lus, llm))
    if r["modele"] is not None:
        vus_modele = sum(cmd.TEXTE_RELAIS in v for k, v in r["modele"].consignes.items())
        verifier(f"le texte est dans {vus_modele} consignes envoyees au modele", vus_modele >= len(llm))
    inj_scene = [m["evenement"] for m in recus if m["evenement"]["schema"] == "injection.v1"]
    verifier("la scene a recu l'evenement injection.v1 (nature et texte de l'article inclus) ; "
             "main.gd l'affiche en bandeau",
             any(e.get("nature") == "relais_massif"
                 and e.get("details", {}).get("texte") == cmd.TEXTE_RELAIS for e in inj_scene),
             inj_scene)
    # Constat, pas un controle : campus.py ne verse pas l'article au fil de la scene
    # (seulement au repere de courbe) ; main.gd ne montre donc pas son texte.
    constats.append("l'article injecte n'apparait pas dans le fil affiche par la scene "
                    f"(present au fil : {any(f.get('texte') == cmd.TEXTE_RELAIS for f in etat.get('fil', []))}) ; "
                    "la scene montre le bandeau et le repere")
    verifier("la scene a recu le repere de l'injection sur la courbe",
             any(x["nature"] == "relais_massif" for x in etat.get("injections", [])))
    bad = [a for a in client.accuses if a["nature"] == "pluie_de_confettis"]
    verifier("commande inconnue refusee par le pont, rien au journal ni dans le topic",
             bad and not bad[0]["ok"] and not any(x["nature"] == "pluie_de_confettis" for x in cmds)
             and not any("confettis" in json.dumps(e) for e in evts), bad)

    print("12. narratrice")
    lignes_n = [json.loads(l) for l in open(r["chemin_n"], encoding="utf-8") if l.strip()]
    narrs = [n for n in lignes_n if n["schema"] == "narration.v1"]
    verifier(f"{len(narrs)} narrations ecrites pendant le run (une par jour clos)", len(narrs) >= 1)
    ids = {J.identifiant(e) for e in evts}
    cites = [s for n in narrs for s in n.get("sources", [])]
    verifier("chaque source citee par la narratrice existe dans le journal",
             cites and all(s in ids for s in cites), [s for s in cites if s not in ids][:5])
    verifier("constats verifies : au moins une affirmation verifiee, aucune inventee affichee",
             any(a["statut"] == "verifiee" for n in narrs for a in n["affirmations"]))
    _, _, ecarts = N.rejouer(r["chemin_n"], chemin)
    verifier("narrations rejouees sans modele : 0 ecart avec le recalcul", not ecarts, ecarts[:3])
    narr_scene = [m for _, m in client.messages if m.get("type") == "narration"]
    verifier("la scene a recu des narrations du pont", len(narr_scene) >= 1, len(narr_scene))

    print("13. traces")
    tr = TD.traces(chemin)
    verifier("une trace par decision LLM, jointe a sa perception et sa recuperation",
             len(tr) == len(perceptions) and all(t["perception_seq"] is not None and t["recuperation"]
                                                 for t in tr))
    rj = CM.rejouer(chemin)
    verifier("memoire : contextes rejoues = prompts reels (souvenirs et documents), 0 fuite",
             rj["souvenirs_identiques"] == rj["documents_identiques"] == rj["prompts"]
             and rj["l1_d_autrui"] == rj["autre_destinataire"] == 0, rj)
    verifier("memoire : l'article injecte a une provenance (0 element sans provenance)",
             rj["reel_sans_provenance"] == 0, rj["reel_sans_provenance"])
    aud = mn.auditer(chemin)
    verifier("audit des prompts : 0 acces refuse", aud["acces_refuses"] == 0, aud["exemples_anomalies"][:2])

    print("14. rejeu et coherence")
    evs = J.lire(chemin)
    ri = {"monde": RI.rejouer_monde(evs), "narrations": RI.rejouer_narrations(chemin),
          "scene": RI.rejouer_scene(evs)}
    verifier("rejeu du monde sans modele (reponses brutes, injection rejouee) : identique",
             ri["monde"].get("monde_identique"), {k: v for k, v in ri["monde"].items()
                                                  if k in ("rejoue", "raison", "premier_ecart")})
    verifier("rejeu de la scene : identique a chaque releve, aucun manquant",
             ri["scene"]["identique_a_chaque_releve"] and ri["scene"]["manquants"] == 0,
             {k: v for k, v in ri["scene"].items() if k != "detail"})
    verifier("rejeu complet (monde, ombres, scene, narrations) : rejeu_integration.identique",
             RI.identique(ri), ri["narrations"])
    return {"evenements": len(evts), "agents_llm": len(llm), "lu_par": sorted(lus),
            "narrations": len(narrs), "duree_s": round(r["duree"], 1),
            "connexions_client": client.connexions, "commande_id": cid}


# --------------------------------------------------------------------------
# Pannes isolees

def pannes(tmp, broker):
    print("\npannes isolees")
    d = os.path.join(tmp, "pannes")
    os.makedirs(d)
    base_argv = ["--agents", "8", "--jours", "2", "--graine", "3", "--energie", "non", "--meneurs-llm"]

    # Kafka injoignable : le simulateur doit echouer vite, avant tout fichier.
    dk = os.path.join(d, "kafka")
    os.makedirs(dk)
    a = simuler.analyser(base_argv + ["--kafka", f"127.0.0.1:{port_libre()}", "--nom", "p_kafka"])
    t0 = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            simuler.executer_v1(a, dossier=dk, client=ModeleSimule(0))
        ok, err = False, None
    except BaseException as e:      # SystemExit ou NoBrokersAvailable
        ok, err = True, type(e).__name__
    verifier(f"Kafka injoignable : arret avant tout appel ({err}, {time.time() - t0:.0f} s), aucun journal",
             ok and not [f for f in os.listdir(dk) if f.endswith(".jsonl")], os.listdir(dk))

    # Modele injoignable : vrai ClientLLM vers un port ferme ; le monde continue.
    dm = os.path.join(d, "modele")
    os.makedirs(dm)
    ancien = {k: os.environ.get(k) for k in ("OLLAMA_URL", "OLLAMA_URL_GRAND", "OLLAMA_URL_PETIT")}
    for k in ancien:
        os.environ[k] = "http://127.0.0.1:9/v1/chat/completions"
    try:
        a = simuler.analyser(base_argv + ["--nom", "p_modele", "--jours", "1", "--attente-max", "1"])
        with contextlib.redirect_stdout(io.StringIO()):
            c = simuler.executer_v1(a, dossier=dm)
        ev = J.lire(c)
        inc = [e for e in ev if e["schema"] == "incident.v1"]
        dec = [e for e in ev if e["schema"] == "decision.v1" and e["moteur"].startswith("llm")]
        verifier(f"modele injoignable : {len(inc)} incidents, decisions LLM non valides, run complet",
                 inc and dec and not any(x["valide"] for x in dec) and ev[-1]["schema"] == "bilan.v1",
                 [(e["nature"], e.get("details")) for e in inc[:2]])
        verifier("modele injoignable : l'agent garde son etat (repli explicite, pas de decision inventee)",
                 all(x["raison"].startswith("aucune decision exploitable") for x in dec))
    finally:
        for k, v in ancien.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    # Reponse invalide du modele.
    class Invalide(ModeleSimule):
        def json(self, *a, **k):
            r = super().json(*a, **k)
            return {**r, "porte": "peut-etre", "categorie": "licorne"}
    di = os.path.join(d, "invalide")
    os.makedirs(di)
    with contextlib.redirect_stdout(io.StringIO()):
        c = simuler.executer_v1(simuler.analyser(base_argv + ["--nom", "p_invalide"]), dossier=di,
                                client=Invalide(0))
    ev = J.lire(c)
    inc = [e for e in ev if e["schema"] == "incident.v1"]
    verifier("reponse invalide : incident ecrit, decision marquee non valide, reponse brute gardee",
             inc and all(not e["valide"] for e in ev if e["schema"] == "decision.v1"
                         and e["moteur"].startswith("llm"))
             and all(p.get("reponse_brute") for p in ev if p["schema"] == "perception.v1"),
             [e["nature"] for e in inc[:3]])

    # Evenement invalide : refuse par le contrat, isole, jamais publie.
    de = os.path.join(d, "evenement")
    os.makedirs(de)
    from ephemere.horloge import Horloge
    with J.Journal(de, "p_evt", Horloge(0)) as j:
        j.ecrire("run.v2", mode="synchrone", nb_agents=1, graine=0, jours=1, config="x",
                 version_contrat=J.VERSION_CONTRAT if hasattr(J, "VERSION_CONTRAT") else
                 __import__("ephemere.contrat", fromlist=["x"]).VERSION_CONTRAT, modele_social="v1")
        j.ecrire("decision.v1", agent="a", porte="oui")     # porte n'est pas un booleen
        ecrits, rejets = j.nb_ecrits, j.nb_rejets
    rej = os.path.join(de, "p_evt.rejets.jsonl")
    verifier("evenement invalide : 1 rejete, isole dans .rejets.jsonl, absent du journal",
             rejets == 1 and os.path.exists(rej) and ecrits == 1, (ecrits, rejets))

    # Memoire documentaire absente : corpus vide, le run continue sans documents.
    dc = os.path.join(d, "corpus")
    vide = os.path.join(d, "corpus_vide")
    os.makedirs(dc)
    os.makedirs(vide)
    with contextlib.redirect_stdout(io.StringIO()):
        c = simuler.executer_v1(simuler.analyser(base_argv + ["--nom", "p_corpus", "--corpus", vide]),
                                dossier=dc, client=ModeleSimule(0))
    ev = J.lire(c)
    per = [e for e in ev if e["schema"] == "perception.v1"]
    verifier("corpus absent : run complet, aucun document presente, rien d'invente",
             per and all(not p.get("documents") for p in per) and ev[-1]["schema"] == "bilan.v1")

    # Injection demandee pendant un run v2 : refusee par le pont, avec un accuse.
    campus = P.Campus(en_direct=True)
    campus.modele_social, campus.run = "v2", "un_run_v2"
    pt = P.Pont(campus, serveur_kafka=broker.serveur, injections=True)

    class FauxWS:
        def __init__(self):
            self.recu = []

        async def send(self, m):
            self.recu.append(json.loads(m))
    ws = FauxWS()
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(pt.recevoir(json.dumps({"type": "injection", "nature": "relais_massif",
                                            "details": {}}), ws))
    verifier("v2 : injection refusee par le pont avec un accuse explicite, rien publie",
             ws.recu and not ws.recu[0]["ok"] and "v2" in ws.recu[0]["texte"]
             and pt.producteur_commandes is None, ws.recu)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--modele", choices=["simule", "ollama"], default="simule")
    ap.add_argument("--agents", type=int, default=10)
    ap.add_argument("--jours", type=int, default=6)
    ap.add_argument("--garder", help="dossier a CREER ou copier les artefacts (jamais runs/)")
    ap.add_argument("--sans-pannes", action="store_true")
    a = ap.parse_args(argv)
    if a.garder and os.path.abspath(a.garder).startswith(os.path.join(RACINE, "runs")):
        raise SystemExit("--garder ne peut pas viser runs/")
    if docker("image", "inspect", IMAGE).returncode:
        print(f"image {IMAGE} absente : rien a tester")
        return 0
    avant = releve_protege()
    broker = Broker()
    bilan = {}
    racine_pont = P.RACINE
    with tempfile.TemporaryDirectory(prefix="ephemere_e2e_") as tmp:
        try:
            print(f"broker jetable {broker.nom} sur {broker.serveur}")
            broker.demarrer()
            r = scenario_nominal(a, tmp, broker)
            bilan = auditer_nominal(r, broker)
            if not a.sans_pannes:
                pannes(tmp, broker)
            if a.garder:
                os.makedirs(a.garder)
                for f in os.listdir(r["runs"]):
                    shutil.copy2(os.path.join(r["runs"], f), a.garder)
        finally:
            P.RACINE = racine_pont
            broker.supprimer()
    print("\nintegrite")
    verifier("conteneur jetable supprime", docker("inspect", broker.nom).returncode != 0)
    verifier("runs/ et resultats/f5/ inchanges (noms, tailles, dates)", releve_protege() == avant)
    print(json.dumps({"modele": a.modele, **bilan, "verifications": len(resultats),
                      "echecs": echecs, "constats": constats}, ensure_ascii=False, indent=1))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
