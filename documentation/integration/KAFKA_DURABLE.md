# Kafka durable (Phase 2.2)

Le journal `runs/<run>.jsonl` fait foi. Le topic Kafka `ephemere.evenements` en est une **copie**. Cette copie peut toujours être complétée depuis le journal ; à l'inverse, le journal ne dépend jamais de Kafka.

## Ce qui garantit la durabilité

| Mécanisme | Où | Effet |
|---|---|---|
| Écriture d'abord dans le journal, publication ensuite | `ephemere/journal.py` (inchangé) | Un événement perdu par Kafka existe toujours dans le journal. |
| Producteur idempotent : `enable_idempotence=True`, `acks="all"`, `retries=5`, `max_in_flight=1` | `ephemere/bus.py`, `connecter()` | Pas de doublon ni d'inversion d'ordre lors d'un renvoi après une erreur passagère. |
| Pertes comptées | `Bus.fermer()` → rapport `kafka.json` | Le run indique combien d'événements n'ont pas été confirmés (`sans_reponse`). |
| Topics à rétention infinie (`retention.ms=-1`, `retention.bytes=-1`) | `kafka_durable.py topics` | Kafka ne supprime plus les événements au bout de 7 jours (sa valeur par défaut). |
| Republication depuis le journal | `kafka_durable.py republier` | Tout événement absent du topic y est remis, mot pour mot, avec la même clé. |

Identité d'un événement : `(run, seq)`, également écrite `run#seq`. Seuls les journaux dont les événements portent `seq` (contrat 1.9.0 et suivants) sont republiés. Sans `seq`, un consommateur ne pourrait pas reconnaître un doublon.

## Commandes

```bash
python3 kafka_durable.py topics                     # crée les topics absents (rétention infinie), signale un écart sur les autres
python3 kafka_durable.py topics --corriger          # idem, et aligne la rétention des topics existants
python3 kafka_durable.py etat runs/<run>.jsonl      # compare journal et topic, ne publie rien
python3 kafka_durable.py republier --simuler runs/<run>.jsonl   # liste ce qui serait publié
python3 kafka_durable.py republier runs/<run>.jsonl             # publie les manquants
python3 kafka_durable.py republier runs/<run>.jsonl --json bilan.json
```

**À savoir.** Un run lancé avec `--kafka` sur un broker neuf crée lui-même les deux topics : `ephemere.evenements` par le bus, `ephemere.commandes` par le lecteur de commandes. Il les crée avec la rétention par défaut du broker, 7 jours. Il faut donc lancer `topics` **avant** le premier run, ce qui les crée avec la bonne rétention, ou `topics --corriger` **après**. L'essai sur vrai broker du 9/12 l'a vérifié.

L'adresse du broker se donne avec `--kafka HOTE:PORT` ; elle vaut `localhost:9092` par défaut. Le code de sortie est 1 si un run reste incomplet dans le topic ou si un topic n'a pas la rétention voulue.

`etat` classe chaque événement dans une de ces catégories :

- **présent** : il est dans le topic, identique au journal ;
- **manquant** : il est absent du topic ;
- **divergent** : même `seq` que dans le journal, mais contenu différent ; il n'est jamais écrasé et doit être examiné à la main ;
- **doublon** : il est présent plusieurs fois ; c'est compté, pas corrigé ;
- **étranger** : sa `seq` n'existe pas dans le journal.

## Publier un run v2

Avant la Phase 2, l'option `--kafka` était ignorée par le modèle social v2. Elle fonctionne maintenant pour v1 comme pour v2 :

```bash
python3 simuler.py --modele-social v2 --kafka localhost:9092 ...
```

Le bus est ouvert avant le premier événement. Si le broker est injoignable au démarrage, le run échoue tout de suite, comme en v1.

## Essais faits avec un vrai broker

Ces essais ont été faits le 9/12 sur Mac, avec `apache/kafka:3.8.0` jetable. Aucun d'entre eux n'a modifié le journal.

| Scénario | Résultat |
|---|---|
| Run v2 normal | 666/666 événements publiés, dans l'ordre, clé = run. |
| Broker coupé 12 s pendant le run | 658/658 événements, dans l'ordre, aucun doublon (le producteur idempotent a absorbé la coupure). |
| Broker détruit puis recréé vide | 658 événements republiés depuis le journal ; une seconde republication en publie 0. |
| Broker arrêté jusqu'après la fin du run | 173/666 dans le topic, 493 `sans_reponse` dans `kafka.json` ; la republication en a remis 493, le topic était alors complet, et une seconde republication en a publié 0. |

## Limites connues

1. **Ordre des offsets.** Après une republication, les événements manquants arrivent à la fin du topic. L'ordre des offsets n'est donc plus celui des `seq`. Un consommateur qui relit le topic doit trier par `seq`. Le pont le supporte : il ignore les événements déjà vus et rattrape les trous dans le journal. `verifier_kafka` mesure la livraison en direct : sur un topic republié, il compterait les événements republiés comme des désordres. Il ne faut donc pas l'utiliser sur un topic republié.
2. **Pas de volume pour le broker.** Les fichiers Docker de l'essai RTX 5090 n'ont pas été modifiés. Le broker perd donc son contenu quand le conteneur est supprimé. Ce n'est pas une perte de données, puisque `republier` reconstruit le topic depuis les journaux, mais c'est un geste à faire après chaque redémarrage. Ajouter un volume relève d'une décision sur les fichiers Docker.
3. **Bruit à la sortie.** Quand le broker est absent à la fin du run, kafka-python peut afficher une trace `KafkaTimeoutError` à la fermeture du processus. Elle vient du nettoyage `atexit` de la bibliothèque. `Bus.fermer` a déjà compté les pertes et le rapport est exact.
4. **`localhost` et IPv6.** Si le port du broker n'est publié que sur `127.0.0.1` et que `localhost` se résout en `::1`, kafka-python échoue avec `Invalid file object: None`. Il faut alors publier le port sur toutes les interfaces ou donner `--kafka 127.0.0.1:9092`. C'est à vérifier sur Windows.
5. **Topic des commandes.** `ephemere.commandes` reçoit la même rétention. Les commandes de la scène sont déjà archivées dans le journal (P4), donc elles ne sont pas republiées.

## Tests

- `tests/test_kafka_v2.py` (17 vérifications, sans réseau). Le journal v2 est identique avec et sans Kafka. Les événements publiés sont égaux au journal, dans l'ordre, avec la clé = run. Les pertes sont comptées. Le modèle v1 n'a pas changé.
- `tests/test_kafka_durable.py` (24 vérifications, sans réseau). Couvre la lecture du journal, la commande `etat`, la republication (idempotence, divergent jamais écrasé, `--simuler`), la configuration du producteur et l'administration des topics.
