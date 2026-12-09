"""Phase 2.2 : Kafka durable, sans reseau (topic et producteur simules).

    python3 tests/test_kafka_durable.py

  1. lecture du journal : seq = numero de ligne, ligne incomplete ignoree,
     journal sans seq refuse ;
  2. etat journal / topic : manquants, doublons, divergents, etrangers ;
  3. republication : seuls les manquants, dans l'ordre des seq, cle = run,
     valeur = la ligne du journal mot pour mot ; idempotente ; un divergent
     n'est jamais ecrase ; --simuler ne publie rien ; le journal ne bouge pas ;
  4. producteur du bus : idempotent, acks=all, ordre garanti ; brut=True
     envoie les octets tels quels ;
  5. topics : creation avec retention infinie, ecart signale puis corrige.
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import simuler  # noqa: E402
from ephemere import bus as bus_mod  # noqa: E402
import kafka_durable as kd  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {detail}")
    if not condition:
        echecs.append(nom)


class Topic:
    """Topic simule : liste de (cle, octets). Le lecteur et le producteur le partagent."""

    def __init__(self):
        self.messages = []

    def lecteur(self, run):
        sortie = []
        for i, (cle, valeur) in enumerate(self.messages):
            if cle != run:
                continue
            try:
                sortie.append((i, json.loads(valeur)))
            except ValueError:
                sortie.append((i, None))
        return sortie

    def ajouter(self, cle, evt):
        self.messages.append((cle, json.dumps(evt, ensure_ascii=False).encode("utf-8")))


class Futur:
    def add_errback(self, f):
        return self


class Producteur:
    def __init__(self, topic):
        self.topic, self.envois = topic, []

    def send(self, topic, key, value):
        self.envois.append((topic, key, value))
        self.topic.messages.append((key, value))
        return Futur()

    def flush(self, timeout=None):
        pass


def sha(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


with tempfile.TemporaryDirectory() as tmp:
    args = simuler.analyser(["--modele-social", "v2", "--tout-regles", "--jours", "5",
                             "--graine", "3", "--energie", "non", "--nom", "kd_v2"])
    with contextlib.redirect_stdout(io.StringIO()):
        simuler.executer_v2(args, dossier=tmp)
    chemin = os.path.join(tmp, "kd_v2.jsonl")
    empreinte = sha(chemin)

    print("1. Lecture du journal")
    run, lignes = kd.lire_journal(chemin)
    verifier("run lu dans le journal", run == "kd_v2")
    verifier("seq = numero de ligne", [s for s, _, _ in lignes] == list(range(len(lignes))))
    verifier("texte = ligne du fichier, mot pour mot",
             [t for _, _, t in lignes] == open(chemin, encoding="utf-8").read().splitlines())
    incomplet = os.path.join(tmp, "incomplet.jsonl")
    with open(incomplet, "w", encoding="utf-8") as f:
        f.write("\n".join(t for _, _, t in lignes[:5]) + "\n" + lignes[5][2][:30])
    verifier("ligne incomplete en fin de fichier ignoree", len(kd.lire_journal(incomplet)[1]) == 5)
    ancien = os.path.join(tmp, "ancien.jsonl")
    with open(ancien, "w", encoding="utf-8") as f:
        for _, e, _ in lignes[:3]:
            f.write(json.dumps({k: v for k, v in e.items() if k != "seq"}) + "\n")
    try:
        kd.lire_journal(ancien)
        verifier("journal sans seq refuse", False)
    except kd.JournalSansSeq:
        verifier("journal sans seq refuse", True)

    print("2. Etat journal / topic")
    t = Topic()
    for s, e, _ in lignes:
        if s not in (2, 7, 8):
            t.ajouter(run, e)
    t.ajouter(run, lignes[4][1])                                   # doublon
    t.ajouter(run, {**lignes[5][1], "t_sim": -1})                  # divergent (deja vu : doublon)
    t.ajouter("autre_run", lignes[0][1])                           # autre cle : ignore
    t.ajouter(run, {**lignes[0][1], "seq": 10 ** 6})              # seq inconnu : etranger
    t.messages.append((run, b"pas du json"))                       # illisible : etranger
    e = kd.etat(lignes, t.lecteur(run))
    verifier("manquants exacts", e["manquants"] == [2, 7, 8], e["manquants"])
    verifier("doublons comptes (meme seq, deja vu)", e["doublons"] == 2, e["doublons"])
    verifier("etrangers comptes", e["etrangers"] == 2, e["etrangers"])
    verifier("incomplet", not e["complet"])
    t2 = Topic()
    for s, e2, _ in lignes:
        t2.ajouter(run, {**e2, "t_sim": -1} if s == 3 else e2)
    e2 = kd.etat(lignes, t2.lecteur(run))
    verifier("divergent detecte (contenu different pour un seq)", e2["divergents"] == [3]
             and not e2["complet"], e2)

    print("3. Republication")
    p = Producteur(t)
    b = kd.republier(chemin, "simule", producteur=p, lecteur=t.lecteur, simuler=True)
    verifier("--simuler : rien publie", b["republies"] == 0 and not p.envois)
    b = kd.republier(chemin, "simule", producteur=p, lecteur=t.lecteur)
    verifier("seuls les manquants republies, dans l'ordre des seq",
             [json.loads(v)["seq"] for _, _, v in p.envois] == [2, 7, 8], p.envois)
    verifier("cle = run, topic des evenements",
             {(tp, k) for tp, k, _ in p.envois} == {(bus_mod.TOPIC, run)})
    verifier("valeur = ligne du journal, mot pour mot",
             [v for _, _, v in p.envois] == [lignes[s][2].encode("utf-8") for s in (2, 7, 8)])
    verifier("complet apres republication", b["apres"]["complet"] and not b["apres"]["manquants"],
             b["apres"])
    n = len(p.envois)
    b = kd.republier(chemin, "simule", producteur=p, lecteur=t.lecteur)
    verifier("idempotente : la seconde fois ne publie rien", b["republies"] == 0 and len(p.envois) == n)
    p2 = Producteur(t2)
    b = kd.republier(chemin, "simule", producteur=p2, lecteur=t2.lecteur)
    verifier("un divergent n'est jamais ecrase", not p2.envois and b["apres"]["divergents"] == [3])
    verifier("le journal n'a pas bouge", sha(chemin) == empreinte)

print("4. Producteur du bus")
capture = {}


class FauxKafkaProducer:
    def __init__(self, **kw):
        capture.update(kw)


import kafka  # noqa: E402
vrai = kafka.KafkaProducer
kafka.KafkaProducer = FauxKafkaProducer
try:
    bus_mod.connecter("simule:9092")
    verifier("idempotent, acks=all, une requete en vol",
             capture.get("enable_idempotence") is True and capture.get("acks") == "all"
             and capture.get("max_in_flight_requests_per_connection") == 1)
    verifier("serialisation JSON par defaut",
             capture["value_serializer"]({"a": "é"}) == '{"a": "é"}'.encode("utf-8"))
    capture.clear()
    bus_mod.connecter("simule:9092", brut=True)
    verifier("brut=True : aucune serialisation", capture.get("value_serializer") is None)
finally:
    kafka.KafkaProducer = vrai

print("5. Topics")


class Admin:
    def __init__(self, existants):
        self.configs = existants          # {topic: {cle: valeur}}
        self.crees, self.modifies = [], []

    def list_topics(self):
        return list(self.configs)

    def create_topics(self, nouveaux):
        for n in nouveaux:
            self.crees.append(n.name)
            self.configs[n.name] = dict(n.topic_configs)

    def describe_configs(self, ressources):
        class Rep:
            pass
        r = Rep()
        r.resources = [(0, "", 2, ress.name,
                        [(k, v, False, False, False) for k, v in self.configs[ress.name].items()])
                       for ress in ressources]
        return [r]

    def alter_configs(self, ressources):
        for ress in ressources:
            self.modifies.append(ress.name)
            self.configs[ress.name].update(ress.configs)


a = Admin({})
r = kd.assurer_topics("simule", admin=a)
verifier("topics absents crees avec retention infinie",
         sorted(a.crees) == sorted(kd.TOPICS) and all(v["etat"] == "cree" for v in r.values())
         and all(a.configs[t]["retention.ms"] == "-1" for t in kd.TOPICS), r)
a = Admin({t: {"retention.ms": "604800000", "retention.bytes": "-1", "cleanup.policy": "delete"}
           for t in kd.TOPICS})
r = kd.assurer_topics("simule", admin=a)
verifier("retention de 7 jours signalee, rien modifie sans --corriger",
         all(v["etat"] == "non_conforme" for v in r.values()) and not a.modifies, r)
r = kd.assurer_topics("simule", corriger=True, admin=a)
verifier("--corriger aligne la retention", all(v["etat"] == "corrige" for v in r.values())
         and all(a.configs[t]["retention.ms"] == "-1" for t in kd.TOPICS), r)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
