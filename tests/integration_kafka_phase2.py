"""Phases 2.1 et 2.2 avec un VRAI broker Kafka (pas de producteur simule).

    python3 tests/integration_kafka_phase2.py --kafka localhost:29092 --conteneur p3-kafka-test

Ce n'est pas un tests/test_*.py : il lui faut un broker dedie, jetable, que
l'on peut couper. Ne JAMAIS le pointer sur le broker de l'essai Windows ni sur
un broker qui porte des donnees : il cree, coupe et relance le conteneur nomme.

Tout run est execute dans une COPIE temporaire du code : runs/ n'est pas ecrit.
Chaque execution prend des noms de run uniques (horodates).

  A. run v2 avec --kafka : topic complet, ordre des offsets = ordre des seq,
     cle = run, contenu = journal ; journal identique a la reference 2.0 et au
     meme run sans Kafka ; kafka.json sans perte ;
  B. run v1 avec --kafka : idem (compatibilite v1) ;
  C. topics : retention par defaut signalee, corrigee, puis conforme ;
  D. perte partielle (trous au milieu) : detectee, republiee, seconde
     republication nulle, aucun doublon ; l'ordre des offsets n'est PLUS celui
     des seq (limite documentee) ;
  E. message divergent : jamais ecrase, run declare incomplet ;
  F. coupure de 12 s pendant un run (docker pause) : absorbee par le producteur ;
  G. broker arrete jusqu'apres la fin du run : pertes comptees dans kafka.json,
     republication complete, seconde republication nulle, journal inchange.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import kafka_durable as kd  # noqa: E402
import reference_phase2 as ref  # noqa: E402

echecs = []
mesures = {}


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {detail}")
    if not condition:
        echecs.append(nom)


RALENTI = """import os, sys, time
from ephemere import bus
_publier = bus.Bus.publier
def publier(self, evt):
    time.sleep(float(os.environ.get("RALENTI_S", "0")))
    return _publier(self, evt)
bus.Bus.publier = publier
import simuler
simuler.main(sys.argv[1:])   # v1 renvoie le chemin du journal : ce n'est pas un code
"""


def lancer(tmp, nom, options, kafka=None, ralenti=0.0, attendre=True):
    cmd = [sys.executable, "ralenti.py", "--energie", "non", "--nom", nom, *options]
    if kafka:
        cmd += ["--kafka", kafka]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "RALENTI_S": str(ralenti)}
    p = subprocess.Popen(cmd, cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True)
    if not attendre:
        return p
    sortie = p.communicate()[0]
    if p.returncode:
        raise SystemExit(f"run {nom} en echec :\n{sortie[-1500:]}")
    return p


def sans_nom(chemin):
    """Empreinte du journal normalise (ref.normaliser) SANS le champ run : deux runs
    identiques sous deux noms differents la partagent."""
    evts = []
    for l in open(chemin, encoding="utf-8"):
        if l.strip():
            e = ref.normaliser(json.loads(l))
            e.pop("run", None)
            evts.append(e)
    return ref.sha256_json(evts)


def temoin(tmp_ref, nom_ref, options, reference):
    """Le run sous son nom de reference, SANS Kafka, dans une autre copie du code :
    son empreinte complete doit etre celle de la reference 2.0."""
    chemin = os.path.join(tmp_ref, "runs", f"{nom_ref}.jsonl")
    if not os.path.exists(chemin):
        lancer(tmp_ref, nom_ref, options)
    verifier(f"temoin {nom_ref} sans Kafka = reference 2.0",
             ref.empreinte_run(chemin)["empreinte"]
             == reference["comportement"][nom_ref]["empreinte"])
    return sans_nom(chemin)


def sha(chemin):
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


def controle_topic(tmp, nom, serveurs, etiquette):
    chemin = os.path.join(tmp, "runs", f"{nom}.jsonl")
    run, lignes = kd.lire_journal(chemin)
    messages = kd.lire_topic(serveurs, run)
    e = kd.etat(lignes, messages)
    offsets_seq = [m[1]["seq"] for m in sorted(messages)]
    rapport = json.load(open(os.path.join(tmp, "runs", f"{nom}.kafka.json"), encoding="utf-8"))
    verifier(f"{etiquette} : {e['presents']}/{e['journal']} dans le topic, complet, "
             f"0 doublon, 0 etranger",
             e["complet"] and not e["doublons"] and not e["etrangers"]
             and e["messages"] == e["journal"], {k: e[k] for k in e if k != "manquants"})
    verifier(f"{etiquette} : ordre des offsets = ordre des seq",
             offsets_seq == [s for s, _, _ in lignes])
    verifier(f"{etiquette} : kafka.json sans perte ({rapport.get('confirmes')} confirmes)",
             rapport.get("perdus") == 0 and rapport.get("confirmes") == e["journal"], rapport)
    return e


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def attendre_broker(serveurs, limite=90):
    from kafka import KafkaAdminClient
    t0 = time.monotonic()
    while time.monotonic() - t0 < limite:
        try:
            KafkaAdminClient(bootstrap_servers=serveurs, request_timeout_ms=3000).close()
            return True
        except Exception:
            time.sleep(1)
    return False


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kafka", required=True)
    p.add_argument("--conteneur", required=True, help="conteneur du broker JETABLE (F et G)")
    p.add_argument("--rapport", help="bilan JSON (creation exclusive)")
    a = p.parse_args()
    S = a.kafka
    if not attendre_broker(S, 10):
        raise SystemExit(f"broker injoignable : {S}")
    reference = json.load(open(ref.SORTIE, encoding="utf-8"))
    suffixe = time.strftime("%H%M%S")
    options = dict(ref.COMPORTEMENT)
    v2, v1 = options["v2_regles_g3"], options["v1_regles_g42"]

    with tempfile.TemporaryDirectory(prefix="ephemere_kafka_") as tmp, \
            tempfile.TemporaryDirectory(prefix="ephemere_temoin_") as tmp_ref:
        for d in (tmp, tmp_ref):
            ref.copier_code(d)
            open(os.path.join(d, "ralenti.py"), "w").write(RALENTI)
        t_v2 = temoin(tmp_ref, "v2_regles_g3", v2, reference)
        t_v1 = temoin(tmp_ref, "v1_regles_g42", v1, reference)

        print("A. run v2 publie dans Kafka")
        nA = f"p2v2_kafka_{suffixe}"
        lancer(tmp, nA, v2, kafka=S)
        eA = controle_topic(tmp, nA, S, "v2")
        verifier("v2 : journal avec Kafka = temoin sans Kafka (hors nom du run)",
                 sans_nom(os.path.join(tmp, "runs", f"{nA}.jsonl")) == t_v2)
        mesures["A_v2"] = eA["journal"]

        print("B. run v1 publie dans Kafka")
        nB = f"p2v1_kafka_{suffixe}"
        lancer(tmp, nB, v1, kafka=S)
        eB = controle_topic(tmp, nB, S, "v1")
        verifier("v1 : journal avec Kafka = temoin sans Kafka (hors nom du run)",
                 sans_nom(os.path.join(tmp, "runs", f"{nB}.jsonl")) == t_v1)
        mesures["B_v1"] = eB["journal"]

        print("C. topics a retention infinie")
        avant = kd.assurer_topics(S)
        corr = kd.assurer_topics(S, corriger=True)
        apres = kd.assurer_topics(S)
        ev, cm = kd.TOPIC, kd.TOPIC_COMMANDES
        # Les deux topics existent deja : crees par le run (le bus pour les
        # evenements, le lecteur de commandes pour les commandes), avec la
        # retention par defaut du broker (7 jours).
        verifier("topics crees par le run (retention 7 j) : signales, pas modifies sans --corriger",
                 all(avant[t]["etat"] == "non_conforme" and "retention.ms" in avant[t]["ecarts"]
                     for t in (ev, cm)), avant)
        verifier("--corriger aligne les deux topics ; tout est conforme ensuite",
                 all(corr[t]["etat"] == "corrige" for t in (ev, cm))
                 and all(v["etat"] == "conforme" for v in apres.values())
                 and all(apres[t]["config"]["retention.ms"] == "-1" for t in apres),
                 {"corrige": corr, "apres": apres})
        neuf = f"p2.creation.{suffixe}"
        topics_sauves, kd.TOPICS = kd.TOPICS, (neuf,)
        try:
            cree = kd.assurer_topics(S)[neuf]
        finally:
            kd.TOPICS = topics_sauves
        verifier("topic absent : cree directement avec la retention infinie",
                 cree["etat"] == "cree" and cree["config"]["retention.ms"] == "-1", cree)
        mesures["C_topics"] = {t: [avant[t]["etat"], corr[t]["etat"], apres[t]["etat"]]
                               for t in avant}

        print("D. perte partielle et republication")
        from ephemere.bus import connecter
        cheminA = os.path.join(tmp, "runs", f"{nA}.jsonl")
        runA, lignesA = kd.lire_journal(cheminA)
        shaA = sha(cheminA)
        topicD = f"p2.perte.{suffixe}"
        trous = set(range(3, 10)) | set(range(200, 260)) | {len(lignesA) - 1}
        prod = connecter(S, brut=True)
        for s, _, texte in lignesA:
            if s not in trous:
                prod.send(topicD, key=runA, value=texte.encode("utf-8"))
        prod.flush(30)
        e0 = kd.etat(lignesA, kd.lire_topic(S, runA, topicD))
        verifier(f"trous detectes : {len(e0['manquants'])} manquants",
                 sorted(e0["manquants"]) == sorted(trous) and not e0["complet"])
        b1 = kd.republier(cheminA, S, topicD)
        b2 = kd.republier(cheminA, S, topicD)
        verifier(f"republication : {b1['republies']} publies, topic complet, 0 doublon",
                 b1["republies"] == len(trous) and b1["apres"]["complet"]
                 and not b1["apres"]["doublons"] and not b1["echecs"], b1["apres"])
        verifier("seconde republication : 0 publie, toujours complet sans doublon",
                 b2["republies"] == 0 and b2["apres"]["complet"] and not b2["apres"]["doublons"])
        ordre = [m[1]["seq"] for m in sorted(kd.lire_topic(S, runA, topicD))]
        verifier("limite documentee : apres republication, offsets != ordre des seq",
                 ordre != sorted(ordre) and sorted(ordre) == [s for s, _, _ in lignesA])
        verifier("journal inchange par la republication", sha(cheminA) == shaA)
        mesures["D_perte"] = {"manquants": len(trous), "republies": b1["republies"],
                              "seconde": b2["republies"]}

        print("E. message divergent")
        topicE = f"p2.divergent.{suffixe}"
        prod = connecter(S, brut=True)
        for s, evt, texte in lignesA:
            if s == 5:
                texte = json.dumps({**evt, "t_sim": evt.get("t_sim", 0) + 1}, ensure_ascii=False)
            if s != 6:
                prod.send(topicE, key=runA, value=texte.encode("utf-8"))
        prod.flush(30)
        bE = kd.republier(cheminA, S, topicE)
        msgs5 = [m for m in kd.lire_topic(S, runA, topicE) if m[1]["seq"] == 5]
        verifier("divergent signale, jamais ecrase ; le trou voisin est comble ; run incomplet",
                 bE["apres"]["divergents"] == [5] and len(msgs5) == 1
                 and msgs5[0][1]["t_sim"] != dict((s, e) for s, e, _ in lignesA)[5]["t_sim"]
                 and bE["republies"] == 1 and not bE["apres"]["complet"], bE["apres"])

        print("F. coupure de 12 s pendant le run (docker pause)")
        nF = f"p2v2_coupure_{suffixe}"
        proc = lancer(tmp, nF, v2, kafka=S, ralenti=0.03, attendre=False)
        time.sleep(5)
        verifier("pause du broker", docker("pause", a.conteneur).returncode == 0)
        time.sleep(12)
        docker("unpause", a.conteneur)
        proc.communicate()
        eF = controle_topic(tmp, nF, S, "coupure 12 s")
        verifier("coupure : journal = temoin (hors nom du run)",
                 sans_nom(os.path.join(tmp, "runs", f"{nF}.jsonl")) == t_v2)
        mesures["F_coupure"] = eF["journal"]

        print("G. broker arrete jusqu'apres la fin du run")
        nG = f"p2v2_panne_{suffixe}"
        cheminG = os.path.join(tmp, "runs", f"{nG}.jsonl")
        proc = lancer(tmp, nG, v2, kafka=S, ralenti=0.02, attendre=False)
        time.sleep(4)
        docker("stop", "-t", "5", a.conteneur)
        sortieG = proc.communicate()[0]
        shaG = sha(cheminG)
        rapportG = json.load(open(os.path.join(tmp, "runs", f"{nG}.kafka.json"), encoding="utf-8"))
        docker("start", a.conteneur)
        verifier("broker relance", attendre_broker(S))
        runG, lignesG = kd.lire_journal(cheminG)
        e0 = kd.etat(lignesG, kd.lire_topic(S, runG))
        verifier(f"run termine malgre la panne ; journal = temoin ({len(lignesG)} evenements)",
                 proc.returncode == 0 and sans_nom(cheminG) == t_v2, sortieG[-800:])
        # Le bus distingue perdus (refus ou erreur confirmes) et sans_reponse
        # (aucun accuse de reception avant la fermeture) : les deux sont des pertes.
        non_confirmes = rapportG.get("perdus", 0) + rapportG.get("sans_reponse", 0)
        verifier(f"pertes comptees : {rapportG.get('confirmes')} confirmes + {non_confirmes} "
                 f"non confirmes = {len(lignesG)} ; {len(e0['manquants'])} manquants dans le topic",
                 len(e0["manquants"]) > 0 and non_confirmes == len(e0["manquants"])
                 and rapportG.get("confirmes", 0) + non_confirmes == len(lignesG), rapportG)
        g1 = kd.republier(cheminG, S)
        g2 = kd.republier(cheminG, S)
        verifier(f"republication : {g1['republies']} publies, complet, 0 doublon",
                 g1["apres"]["complet"] and not g1["apres"]["doublons"]
                 and g1["republies"] == len(e0["manquants"]), g1["apres"])
        verifier("seconde republication : 0 publie", g2["republies"] == 0 and g2["apres"]["complet"])
        verifier("journal inchange par la republication", sha(cheminG) == shaG)
        etatcli = subprocess.run([sys.executable, os.path.join(RACINE, "kafka_durable.py"), "etat",
                                  "--kafka", S, cheminG], capture_output=True, text=True)
        verifier("CLI etat : code 0 sur le run complet", etatcli.returncode == 0,
                 etatcli.stdout[-400:] + etatcli.stderr[-400:])
        mesures["G_panne"] = {"journal": len(lignesG), "dans_topic_avant": e0["presents"],
                              "confirmes": rapportG.get("confirmes"),
                              "perdus": rapportG.get("perdus"),
                              "sans_reponse": rapportG.get("sans_reponse"),
                              "republies": g1["republies"], "seconde": g2["republies"]}

    print(f"\nmesures : {json.dumps(mesures, ensure_ascii=False)}")
    if a.rapport:
        with open(a.rapport, "x", encoding="utf-8") as f:
            json.dump({"date": time.strftime("%Y-%m-%dT%H:%M:%S"), "kafka": S,
                       "mesures": mesures, "echecs": echecs}, f, ensure_ascii=False, indent=1)
    if echecs:
        print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
        return 1
    print("\nToutes les verifications passent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
