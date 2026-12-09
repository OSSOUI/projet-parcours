# Phase 2 : socle événementiel (étapes 2.0, 2.1, 2.2, 2.3, 2.5)

Décisions de cadrage, du 9/12 :

- le journal JSONL reste la source de vérité et SQLite reste le stockage ;
- pas de PostgreSQL, pgvector, MinIO ni Pydantic ;
- le comportement du simulateur n'est modifié qu'avec une preuve de non-régression.

## Ce qui a changé, fichier par fichier

| Fichier | Étape | Nature |
|---|---|---|
| `reference_phase2.py` | 2.0 | Nouveau. Harnais de non-régression. |
| `resultats/phase2/reference_2_0.json` | 2.0 | Référence relevée avant toute modification. |
| `simuler.py` | 2.1 | `executer_v2` ouvre le bus Kafka si `--kafka` est donné. Auparavant l'option était ignorée en v2. |
| `ephemere/bus.py` | 2.2 | Producteur idempotent (`enable_idempotence=True`) et option `brut` pour republier les lignes du journal telles quelles. |
| `kafka_durable.py` | 2.2 | Nouveau. Commandes `topics`, `etat`, `republier`. Voir [KAFKA_DURABLE.md](KAFKA_DURABLE.md). |
| `schema_json.py`, `schemas/evenements-1.11.0.schema.json` | 2.3 | Nouveau. Schéma JSON généré depuis `ephemere/contrat.py`. |
| `interactions_sociales.py` | 2.5 | Nouveau. Dérive les interactions des événements existants. |
| `historique.py` | 2.5 | Ajout des tables `interactions` et `liens`, et de l'option `--base`. |
| `resultats/phase2/historique_avant_2_5.json` | 2.5 | Empreintes de la base F5 avant modification. |
| `tests/test_kafka_v2.py`, `test_kafka_durable.py`, `test_schema_json.py`, `test_interactions.py` | 2.1–2.5 | Nouveaux tests : 17, 24, 10 et 24 vérifications. |

Les outils d'infrastructure sont placés à la racine, hors de `ephemere/`. L'empreinte du moteur (`simuler.py` et `ephemere/*.py`) utilisée par les rejeux ne bouge donc que pour les deux fichiers réellement modifiés.

## 2.0 Référence de non-régression

```bash
python3 reference_phase2.py --comparer    # environ 1 min, sans modèle ni réseau
```

Le harnais relève et compare les éléments suivants :

- **Tests** : les 25 tests et leurs vérifications.
- **Rejeu P0** : 35 identiques, 5 non rejouables, 1 hérité.
- **Empreintes** : prompts, contrat et fichiers du moteur.
- **Contrat** : le verdict de `contrat.verifier` sur 259 494 événements de 183 journaux.
- **Comportement** : cinq runs à règles (v1, v1 asynchrone, v2) exécutés dans une copie temporaire du code.
- **Données** : le SHA-256 des 590 fichiers de `runs/`.

Une seule différence de comportement, de verdict ou de fichier fait échouer la comparaison. Contrôle négatif : activer `--lassitude-suiveurs` est bien détecté.

**Résultat après 2.5 : aucune régression.** Seules des remarques attendues apparaissent : 4 tests nouveaux, et `simuler.py` et `ephemere/bus.py` modifiés. Les comportements v1 et v2 et les 590 fichiers de `runs/` sont inchangés.

Deux tests échouaient déjà avant la Phase 2 : `test_contrat` et `test_journal` attendaient exactement 182 journaux, mais `runs/` en contient 183 à cause de `essai_docker_mac_regles`, le run d'essai Docker du 9/12. À la validation finale, le compte fixe a été remplacé par une liste nommée (`tests/journaux_proteges.json`) : chaque journal protégé doit être présent, un journal ajouté est accepté et contrôlé. Les 26 fichiers de test passent. Le détail est dans `resultats/phase2/validation_finale_phase2.md` §5.1.

## 2.1 Kafka pour le modèle v2

Avec `--kafka`, le run v2 publie chaque événement après l'avoir écrit dans le journal, avec la même clé (le run) qu'en v1. Le journal produit est identique avec et sans Kafka. Le test le vérifie avec un producteur simulé, et un vrai broker a confirmé un run de 666 événements publiés complets et dans l'ordre.

## 2.2 Kafka durable

Voir [KAFKA_DURABLE.md](KAFKA_DURABLE.md). En résumé :

- le producteur est idempotent ;
- les topics ont une rétention infinie ;
- la republication depuis le journal est idempotente et n'écrase jamais un message divergent.

Avec un broker arrêté jusqu'après la fin du run, 173 événements sur 666 sont arrivés. La republication en a remis 493 ; une seconde republication n'en a remis aucun.

## 2.3 Schéma JSON du contrat

```bash
python3 schema_json.py --verifier    # le schéma versionné est-il à jour ? (code 1 sinon)
python3 schema_json.py --ecrire      # le régénère après un changement de contrat.py
```

Le schéma est au format JSON Schema draft 2020-12 et décrit le régime 1.x. Il fait 61 Ko et contient 22 définitions. Il est **généré** depuis les tables de `contrat.py` et ne s'édite jamais à la main.

Le schéma a été confronté à `contrat.verifier` de deux façons :

- sur 259 846 événements réels (journaux et narrations), les verdicts sont identiques ;
- sur 1 888 événements modifiés volontairement, les verdicts sont aussi identiques.

Un contrôle indépendant a été fait avec la bibliothèque `jsonschema` 4.26, installée dans un environnement jetable : ses verdicts sont identiques. Elle n'est pas ajoutée au projet.

Ce que le schéma n'exprime pas est listé dans `x-ephemere.non_exprime` :

- les invariants temporels I1 à I6 ;
- le régime 2.x ;
- le format ISO des heures ;
- deux cas entier/flottant (`5` et `5.0`), où le schéma est **plus tolérant** que le contrat.

`contrat.verifier` reste donc la seule autorité ; le schéma sert aux consommateurs externes (Godot, outils).

Un défaut existait déjà avant la Phase 2 : `contrat.verifier` levait une `TypeError` au lieu de refuser l'événement quand `schema` était une liste ou un objet. Le `Journal` remontait l'exception au lieu d'isoler l'événement. Il est corrigé à la validation finale par une ligne, sans changer aucun verdict sur les journaux existants (`validation_finale_phase2.md` §5.2).

## 2.5 Interactions sociales dérivées

Le simulateur n'écrit rien de nouveau. Chaque interaction est une arête orientée **dans le sens de l'influence**, de l'émetteur vers le récepteur, et garde le `seq` de l'événement qui l'atteste.

| Type | Source | Sens |
|---|---|---|
| `lecture` | Messages et publications réellement présents dans la perception (`perception.v1`/`v2`) | auteur → lecteur |
| `observation` | `perception.v2.observations` | personne vue → observateur |
| `message_prive` | Publication de portée « personne » | auteur → destinataire |
| `replique` | `replique.v1` | agent → destinataire |
| `liens` (table à part) | `reseau.v1` | relation, pas interaction |

```bash
python3 interactions_sociales.py runs/<run>.jsonl    # bilan d'un run
python3 historique.py --construire                    # tables interactions et liens comprises
python3 historique.py --base /tmp/h.sqlite --construire   # ailleurs (essais)
```

**Mesures sur les 183 journaux.**

| Interaction | Nombre |
|---|---:|
| lecture | 315 099 |
| observation | 436 459 |
| message_prive | 3 251 |
| replique | 26 |
| liens (table à part) | 5 402 |

Chaque compte est égal au nombre d'éléments sources dans les journaux.

Sur les 315 099 lectures, 315 066 sont rattachées à la publication lue. Aucune n'est ambiguë. Les 33 lectures non rattachées sont toutes des injections D3 du run `demo_d3_direct_llm_106`, antérieures à P5, dont le texte n'a pas été enregistré. Elles ne sont pas devinées.

**Projection F5.** Les six tables d'origine et les résultats des 9 requêtes sont identiques, à l'empreinte près, à ceux d'avant 2.5. La construction passe d'environ 3 s à 8 s. `resultats/f5/` n'a pas été reconstruit : la base et les CSV versionnés sont intacts. La prochaine commande `--construire` ajoutera les deux tables.

Exemple de requête, à lancer à la main. Elle n'est pas dans `requetes/`, pour ne pas modifier `--toutes` :

```sql
SELECT emetteur, recepteur, COUNT(*) AS n
FROM interactions WHERE run = ? AND type = 'lecture'
GROUP BY emetteur, recepteur ORDER BY n DESC LIMIT 20;
```

## Points ouverts (décisions de l'étudiante)

Les anciens points 1 (`TypeError` de `contrat.verifier`) et 2 (tests à 182 journaux) sont réglés à la validation finale du 9/12.

1. Faut-il ajouter un volume au broker dans les fichiers Docker de l'essai ? Ils n'ont pas été touchés.
2. Sur Windows, si `localhost` se résout en IPv6 et que les ports sont liés à `127.0.0.1`, il faudra utiliser `--kafka 127.0.0.1:9092`.
3. Faut-il ajouter une requête `interactions` à `requetes/`, sachant que `--toutes` écrirait alors un nouveau CSV dans `resultats/f5/` ?
