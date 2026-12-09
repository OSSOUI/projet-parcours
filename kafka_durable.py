"""Kafka durable (Phase 2.2) : topics a retention infinie, etat et republication.

    python3 kafka_durable.py topics                       # cree ou verifie les topics
    python3 kafka_durable.py topics --corriger            # aligne une retention differente
    python3 kafka_durable.py etat runs/<run>.jsonl ...    # journal contre topic, sans rien publier
    python3 kafka_durable.py republier runs/<run>.jsonl ...         # publie les manquants
    python3 kafka_durable.py republier --simuler runs/<run>.jsonl   # dit ce qui serait publie

Le journal n'est jamais modifie : il est la source de verite, le topic en est la
copie completee. Republier deux fois ne publie rien la seconde fois.
Code de sortie 1 si un run n'est pas complet dans le topic a la fin, ou si un
topic n'a pas la retention voulue.
Voir documentation/integration/KAFKA_DURABLE.md.

Le journal runs/<run>.jsonl reste la source de verite. Le topic en est une COPIE
que l'on peut toujours completer : tout evenement absent du topic (broker coupe
pendant le run, topic perdu, nouveau broker) est republie depuis le journal,
avec la meme cle (le run) et le meme contenu, mot pour mot.

Ce module ne touche jamais au journal, et le simulateur ne l'appelle pas : il
sert apres coup (ou pendant, depuis un autre processus).

Identite d'un evenement : (run, seq). Le topic peut contenir des doublons
(un producteur qui renvoie apres une erreur passagere) ; ils sont comptes, pas
republies. Apres republication, l'ORDRE DES OFFSETS n'est plus celui des seq
(les manquants arrivent a la fin) : un consommateur qui relit le topic doit
ordonner par seq. Le pont s'en accommode (doublons ignores, trous rattrapes dans
le journal) ; verifier_kafka, qui mesure la livraison EN DIRECT, compterait les
republies comme des desordres : il ne s'emploie pas sur un topic republie.

Seuls les journaux dont les evenements portent seq (contrat 1.9.0 et suivants)
sont republies : sans seq, un consommateur ne pourrait pas reconnaitre un doublon.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ephemere.bus import TOPIC  # noqa: E402

TOPIC_COMMANDES = "ephemere.commandes"
# Configuration voulue : rien n'est efface (ni par l'age, ni par la taille),
# pas de compaction (un journal d'evenements n'a pas de "derniere valeur par cle").
CONFIG_TOPICS = {"retention.ms": "-1", "retention.bytes": "-1", "cleanup.policy": "delete"}
TOPICS = (TOPIC, TOPIC_COMMANDES)


class JournalSansSeq(ValueError):
    """Un journal anterieur au contrat 1.9.0 : ses evenements n'ont pas de seq."""


# ------------------------------------------------------------------ journal
def lire_journal(chemin):
    """(run, [(seq, evenement, texte)]) d'un journal, dans l'ordre du fichier.

    texte : la ligne telle qu'ecrite, sans fin de ligne. Verifie que chaque
    evenement porte seq = numero de ligne et le meme run.
    """
    lignes = []
    run = None
    with open(chemin, encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            if not ligne.endswith("\n"):
                break                         # derniere ligne incomplete : jamais publiee
            if not ligne.strip():
                continue
            evt = json.loads(ligne)
            if "seq" not in evt:
                raise JournalSansSeq(f"{chemin}:{i + 1} : evenement sans seq "
                                     "(journal anterieur au contrat 1.9.0)")
            if evt["seq"] != len(lignes):
                raise ValueError(f"{chemin}:{i + 1} : seq {evt['seq']} au lieu de {len(lignes)}")
            run = run or evt.get("run")
            if evt.get("run") != run:
                raise ValueError(f"{chemin}:{i + 1} : run {evt.get('run')!r} au lieu de {run!r}")
            lignes.append((evt["seq"], evt, ligne.rstrip("\n")))
    if run is None:
        raise ValueError(f"{chemin} : journal vide")
    return run, lignes


# ------------------------------------------------------------------ topic
def lire_topic(serveurs, run, topic=TOPIC, conso=None, timeout_s=60):
    """Messages du topic dont la cle est `run` : liste de (offset, evenement ou None).

    Lit chaque partition du debut jusqu'a son offset de fin, releve AVANT la
    lecture : la fin est certaine, elle ne depend pas d'un delai d'attente.
    evenement None : message illisible (compte a part).
    """
    import time
    if conso is None:
        from kafka import KafkaConsumer
        conso = KafkaConsumer(bootstrap_servers=serveurs, enable_auto_commit=False,
                              group_id=None, api_version_auto_timeout_ms=5000)
    from kafka import TopicPartition
    partitions = conso.partitions_for_topic(topic) or set()
    tps = [TopicPartition(topic, p) for p in sorted(partitions)]
    if not tps:
        return []
    conso.assign(tps)
    conso.seek_to_beginning(*tps)
    fins = conso.end_offsets(tps)
    messages, limite = [], time.monotonic() + timeout_s
    while any(conso.position(tp) < fins[tp] for tp in tps):
        if time.monotonic() > limite:
            raise TimeoutError(f"lecture du topic {topic} inachevee apres {timeout_s} s")
        for tp, lot in conso.poll(timeout_ms=500).items():
            for m in lot:
                if m.offset >= fins[tp]:
                    continue
                if (m.key.decode("utf-8") if m.key else None) != run:
                    continue
                try:
                    messages.append((m.offset, json.loads(m.value.decode("utf-8"))))
                except (ValueError, UnicodeDecodeError):
                    messages.append((m.offset, None))
    return messages


def etat(lignes, messages):
    """Comparaison journal / topic d'un run. Rien n'est publie.

    presents   seq du journal trouves dans le topic, contenu identique ;
    manquants  seq du journal absents du topic ;
    divergents seq presents avec un contenu different du journal (anomalie) ;
    doublons   messages en trop pour un seq deja vu (renvois du producteur) ;
    etrangers  seq du topic inconnus du journal, et messages illisibles.
    """
    par_seq = {s: e for s, e, _ in lignes}
    vus, doublons, divergents, etrangers = set(), 0, set(), 0
    for _, evt in messages:
        seq = evt.get("seq") if isinstance(evt, dict) else None
        if seq not in par_seq:
            etrangers += 1
            continue
        if seq in vus:
            doublons += 1
            continue
        vus.add(seq)
        if evt != par_seq[seq]:
            divergents.add(seq)
    manquants = [s for s, _, _ in lignes if s not in vus]
    return {"journal": len(lignes), "messages": len(messages),
            "presents": len(vus) - len(divergents), "manquants": manquants,
            "divergents": sorted(divergents), "doublons": doublons, "etrangers": etrangers,
            "complet": not manquants and not divergents}


# ------------------------------------------------------------------ republication
def republier(chemin, serveurs, topic=TOPIC, producteur=None, lecteur=None, simuler=False):
    """Publie les evenements du journal absents du topic, dans l'ordre des seq.

    Idempotent : relancee, elle ne publie rien. Les divergents ne sont jamais
    republies (le topic contient deja un message pour ce seq : c'est une anomalie
    a examiner, pas un trou). Renvoie le bilan, avant et apres.

    producteur / lecteur : injectes par les tests ; sinon le producteur du bus
    (acks=all, idempotent) et lire_topic.
    """
    run, lignes = lire_journal(chemin)
    lecteur = lecteur or (lambda r: lire_topic(serveurs, r, topic))
    avant = etat(lignes, lecteur(run))
    bilan = {"run": run, "topic": topic, "avant": avant, "republies": 0, "echecs": [],
             "simule": simuler}
    if simuler or not avant["manquants"]:
        bilan["apres"] = avant
        return bilan
    if producteur is None:
        from ephemere.bus import connecter
        # La valeur est le texte du journal, deja serialise : envoye tel quel.
        producteur = connecter(serveurs, brut=True)
    a_publier = set(avant["manquants"])
    echecs = []
    for seq, evt, texte in lignes:
        if seq not in a_publier:
            continue
        futur = producteur.send(topic, key=run, value=texte.encode("utf-8"))
        futur.add_errback(lambda e, s=seq: echecs.append([s, str(e)[:200]]))
        bilan["republies"] += 1
    producteur.flush(timeout=30)
    bilan["echecs"] = echecs
    bilan["apres"] = etat(lignes, lecteur(run))
    return bilan


# ------------------------------------------------------------------ topics
def assurer_topics(serveurs, corriger=False, admin=None):
    """Cree les topics absents avec CONFIG_TOPICS ; verifie ceux qui existent.

    Un topic existant avec une autre retention est signale ; avec corriger=True,
    sa configuration est alignee (retention et nettoyage seulement). Renvoie
    {topic: {"etat": cree | conforme | non_conforme | corrige, "config": {...}}}.
    """
    from kafka.admin import ConfigResource, ConfigResourceType, NewTopic
    if admin is None:
        from kafka.admin import KafkaAdminClient
        admin = KafkaAdminClient(bootstrap_servers=serveurs, api_version_auto_timeout_ms=5000)
    existants = set(admin.list_topics())
    sortie = {}
    for t in TOPICS:
        if t not in existants:
            admin.create_topics([NewTopic(t, num_partitions=1, replication_factor=1,
                                          topic_configs=dict(CONFIG_TOPICS))])
            sortie[t] = {"etat": "cree"}
    for t in TOPICS:
        config = _config_topic(admin, t)
        ecarts = {k: config.get(k) for k, v in CONFIG_TOPICS.items() if config.get(k) != v}
        if t in sortie:
            sortie[t]["config"] = config
            if ecarts:
                sortie[t]["etat"] = "non_conforme"
                sortie[t]["ecarts"] = ecarts
            continue
        if not ecarts:
            sortie[t] = {"etat": "conforme", "config": config}
        elif corriger:
            admin.alter_configs([ConfigResource(ConfigResourceType.TOPIC, t,
                                                configs=dict(CONFIG_TOPICS))])
            sortie[t] = {"etat": "corrige", "avant": ecarts, "config": _config_topic(admin, t)}
        else:
            sortie[t] = {"etat": "non_conforme", "ecarts": ecarts, "config": config}
    return sortie


def _config_topic(admin, topic):
    from kafka.admin import ConfigResource, ConfigResourceType
    rep = admin.describe_configs([ConfigResource(ConfigResourceType.TOPIC, topic)])
    config = {}
    for r in rep:
        for ressource in getattr(r, "resources", []):
            for entree in ressource[4]:
                nom, valeur = entree[0], entree[1]
                if nom in CONFIG_TOPICS:
                    config[nom] = valeur
    return config


# ------------------------------------------------------------------ ligne de commande
def resume(e):
    return (f"journal {e['journal']}, topic {e['messages']} messages : "
            f"{e['presents']} presents, {len(e['manquants'])} manquants, "
            f"{len(e['divergents'])} divergents, {e['doublons']} doublons, "
            f"{e['etrangers']} etrangers")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("commande", choices=["topics", "etat", "republier"])
    p.add_argument("journaux", nargs="*")
    p.add_argument("--kafka", default="localhost:9092")
    p.add_argument("--corriger", action="store_true", help="topics : aligner la retention")
    p.add_argument("--simuler", action="store_true", help="republier : ne rien publier")
    p.add_argument("--json", help="ecrit le bilan dans ce fichier (creation exclusive)")
    args = p.parse_args()

    bilans, ok = {}, True
    if args.commande == "topics":
        bilans = assurer_topics(args.kafka, corriger=args.corriger)
        for t, b in bilans.items():
            print(f"{t:22s} {b['etat']:13s} {b.get('config', {})}")
            ok = ok and b["etat"] in ("cree", "conforme", "corrige")
    else:
        if not args.journaux:
            raise SystemExit("indiquer au moins un journal runs/<run>.jsonl")
        for chemin in args.journaux:
            try:
                if args.commande == "etat":
                    run, lignes = lire_journal(chemin)
                    b = {"run": run, "apres": etat(lignes, lire_topic(args.kafka, run))}
                    print(f"{run} : {resume(b['apres'])}")
                else:
                    b = republier(chemin, args.kafka, simuler=args.simuler)
                    print(f"{b['run']}")
                    print(f"  avant : {resume(b['avant'])}")
                    if not args.simuler:
                        print(f"  republies : {b['republies']}, echecs : {len(b['echecs'])}")
                    print(f"  apres : {resume(b['apres'])}")
            except JournalSansSeq as e:
                b = {"refuse": str(e)}
                print(f"{chemin} : refuse, {e}")
            bilans[chemin] = b
            ok = ok and "refuse" not in b and b["apres"]["complet"]
    if args.json:
        with open(args.json, "x", encoding="utf-8") as f:
            json.dump(bilans, f, ensure_ascii=False, indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
