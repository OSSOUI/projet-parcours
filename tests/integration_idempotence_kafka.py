"""Phase 2 (finalisation), reserve 1 : idempotence du producteur, provoquee isolement.

    .venv/bin/python tests/integration_idempotence_kafka.py

Le cas exact : le broker ECRIT un lot, mais son accuse ne revient jamais au
producteur. Le producteur, qui croit l'envoi perdu, renvoie le lot. Sans
idempotence, le topic contient alors le message deux fois ; avec, le broker
reconnait le renvoi (identifiant de producteur et numero de sequence) et ne
l'ecrit pas une seconde fois.

Montage : un relais TCP entre le producteur et un broker jetable. Le broker
annonce l'adresse du relais, donc tout le trafic y passe. Le relais lit le
protocole Kafka juste assez pour reconnaitre les requetes Produce (cle d'API 0)
et leur numero de correlation ; il avale la PREMIERE reponse Produce, puis
coupe la connexion, comme un reseau qui tombe apres l'ecriture.

  A. temoin, producteur NON idempotent (meme configuration sinon) : le renvoi
     doit produire un doublon. Sans doublon ici, la provocation n'a pas eu lieu
     et l'essai echoue (il ne prouverait rien) ;
  B. producteur du projet (ephemere.bus.connecter : idempotent, acks=all, une
     requete en vol) : aucun doublon, chaque message une fois, dans l'ordre ;
  C. Bus du projet par le meme relais : bilan publies = confirmes, aucune perte.

Ce n'est pas un tests/test_*.py : il demarre un conteneur Docker. Il cree un
broker au nom unique (p2-idempotence-<horodatage>), refuse un nom existant, et
le supprime a la fin. Il ne touche ni a ephemere-kafka, ni a l'essai Windows,
ni a runs/.
"""
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import bus  # noqa: E402

IMAGE = "apache/kafka:3.8.0"
PORT_BROKER, PORT_RELAIS = 29192, 29193
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def lire_trame(sock):
    """Une trame Kafka : entier de 4 octets (taille), puis le corps. None a la fermeture."""
    tete = b""
    while len(tete) < 4:
        bout = sock.recv(4 - len(tete))
        if not bout:
            return None
        tete += bout
    taille = struct.unpack(">i", tete)[0]
    corps = b""
    while len(corps) < taille:
        bout = sock.recv(min(65536, taille - len(corps)))
        if not bout:
            return None
        corps += bout
    return tete + corps


class Relais(threading.Thread):
    """Relais TCP qui avale la premiere reponse Produce, puis coupe la connexion."""

    def __init__(self, port_ecoute, port_broker):
        super().__init__(daemon=True)
        self.port_broker = port_broker
        self.serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.serveur.bind(("127.0.0.1", port_ecoute))
        self.serveur.listen(16)
        self.armer()

    def armer(self):
        self.a_avaler = True
        self.avalees = 0
        self.produce = 0

    def run(self):
        while True:
            try:
                client, _ = self.serveur.accept()
            except OSError:
                return
            broker = socket.create_connection(("127.0.0.1", self.port_broker))
            correlations = set()
            threading.Thread(target=self._montant, args=(client, broker, correlations),
                             daemon=True).start()
            threading.Thread(target=self._descendant, args=(broker, client, correlations),
                             daemon=True).start()

    def _montant(self, client, broker, correlations):
        try:
            while (t := lire_trame(client)) is not None:
                cle_api, _version, correlation = struct.unpack(">hhi", t[4:12])
                if cle_api == 0:
                    correlations.add(correlation)
                    self.produce += 1
                broker.sendall(t)
        except OSError:
            pass
        finally:
            for s in (client, broker):
                with _silence():
                    s.close()

    def _descendant(self, broker, client, correlations):
        try:
            while (t := lire_trame(broker)) is not None:
                correlation = struct.unpack(">i", t[4:8])[0]
                if correlation in correlations and self.a_avaler:
                    # Le broker a ecrit le lot ; le producteur n'en saura rien.
                    self.a_avaler = False
                    self.avalees += 1
                    break
                client.sendall(t)
        except OSError:
            pass
        finally:
            for s in (client, broker):
                with _silence():
                    s.shutdown(socket.SHUT_RDWR)
                    s.close()

    def fermer(self):
        self.serveur.close()


class _silence:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return True


def demarrer_broker(nom):
    if docker("inspect", nom).returncode == 0:
        raise SystemExit(f"le conteneur {nom} existe deja : refus")
    r = docker("run", "-d", "--name", nom, "-p", f"127.0.0.1:{PORT_BROKER}:9092",
               "-e", "KAFKA_NODE_ID=1", "-e", "KAFKA_PROCESS_ROLES=broker,controller",
               "-e", "KAFKA_LISTENERS=PLAINTEXT://:9092,CONTROLLER://:9093",
               "-e", f"KAFKA_ADVERTISED_LISTENERS=PLAINTEXT://127.0.0.1:{PORT_RELAIS}",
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


def attendre_broker(serveur, delai=90):
    from kafka import KafkaAdminClient
    fin = time.time() + delai
    while time.time() < fin:
        try:
            KafkaAdminClient(bootstrap_servers=serveur, request_timeout_ms=3000).close()
            return True
        except Exception:
            time.sleep(1)
    return False


def lire(serveur, topic, attendus, delai=30):
    from kafka import KafkaConsumer
    c = KafkaConsumer(topic, bootstrap_servers=serveur, auto_offset_reset="earliest",
                      enable_auto_commit=False, consumer_timeout_ms=3000)
    vus, fin = [], time.time() + delai
    while time.time() < fin and len(vus) < attendus + 5:
        lot = c.poll(timeout_ms=1000)
        for msgs in lot.values():
            vus += [json.loads(m.value) for m in msgs]
        if not lot and len(vus) >= attendus:
            break
    c.close()
    return vus


def envoyer(producteur, topic, n, cle="p2_idem"):
    for seq in range(n):
        producteur.send(topic, key=cle, value={"run": cle, "seq": seq})
        producteur.flush(timeout=60)   # un lot par message : le premier est celui avale


def main():
    from kafka import KafkaProducer
    nom = f"p2-idempotence-{int(time.time())}"
    relais = Relais(PORT_RELAIS, PORT_BROKER)
    relais.start()
    serveur = f"127.0.0.1:{PORT_RELAIS}"
    n = 5
    print(f"broker jetable {nom} (port {PORT_BROKER}), relais {PORT_RELAIS}")
    demarrer_broker(nom)
    try:
        relais.a_avaler = False          # pas de perte pendant la mise en route
        verifier("broker joignable par le relais", attendre_broker(serveur))

        print("A. temoin : producteur non idempotent")
        relais.armer()
        temoin = KafkaProducer(bootstrap_servers=serveur, acks="all", retries=5,
                               max_in_flight_requests_per_connection=1,
                               enable_idempotence=False, key_serializer=str.encode,
                               value_serializer=lambda v: json.dumps(v).encode())
        envoyer(temoin, "p2.temoin", n)
        temoin.close(timeout=10)
        vus = lire(serveur, "p2.temoin", n)
        seqs = [v["seq"] for v in vus]
        verifier("une reponse Produce avalee", relais.avalees == 1, relais.avalees)
        verifier(f"provocation effective : le renvoi a cree un doublon ({len(seqs)} messages pour {n})",
                 len(seqs) == n + 1 and sorted(set(seqs)) == list(range(n)), seqs)

        print("B. producteur du projet (bus.connecter)")
        relais.armer()
        prod = bus.connecter(serveur)
        envoyer(prod, "p2.projet", n)
        prod.close(timeout=10)
        vus = lire(serveur, "p2.projet", n)
        seqs = [v["seq"] for v in vus]
        verifier("une reponse Produce avalee", relais.avalees == 1, relais.avalees)
        verifier(f"aucun doublon : {n} messages, chacun une fois, dans l'ordre",
                 seqs == list(range(n)), seqs)

        print("C. Bus du projet")
        relais.armer()
        b = bus.Bus(serveur, topic="p2.bus", nom_run="p2_idem_bus")
        for seq in range(n):
            b.publier({"run": "p2_idem_bus", "seq": seq})
            b.producteur.flush(timeout=60)
        bilan = b.fermer()
        vus = lire(serveur, "p2.bus", n)
        verifier("une reponse Produce avalee", relais.avalees == 1, relais.avalees)
        verifier("bilan : publies = confirmes, aucune perte, aucun sans reponse",
                 bilan["publies"] == bilan["confirmes"] == n and bilan["perdus"] == 0
                 and bilan["sans_reponse"] == 0, bilan)
        verifier("topic : chaque seq une fois", [v["seq"] for v in vus] == list(range(n)),
                 [v["seq"] for v in vus])
    finally:
        relais.fermer()
        docker("rm", "-f", nom)
        print(f"broker {nom} supprime")

    if echecs:
        print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
        return 1
    print("\nToutes les verifications passent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
