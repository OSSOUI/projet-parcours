# Validation finale de la Phase 2 (9 décembre 2026)

**Conclusion : VALIDÉE AVEC RÉSERVES.**

Les cinq étapes (2.0, 2.1, 2.2, 2.3, 2.5) ont été vérifiées sur le code réel. 2.1 et 2.2 l'ont été avec un vrai broker Kafka, et 2.3 avec une bibliothèque JSON Schema indépendante. La comparaison complète à la référence 2.0 ne signale aucune régression. Les réserves sont listées au §6 : ce sont des limites connues et documentées, plus une vérification qui n'a pas été faite isolément. Aucune ne remet en cause une interface dont la Phase 3 dépend.

## 1. Objet vérifié

| | |
|---|---|
| Branche | `integration/docker-essai` (aucun changement de branche) |
| Commit | `3957609` (`395760930972218944573985de2ddebfd948c43f`), plus les modifications non commitées de la Phase 2 |
| Fichiers suivis modifiés | `ephemere/bus.py`, `ephemere/contrat.py` (correction §5.2), `historique.py`, `simuler.py`, `tests/test_contrat.py`, `tests/test_journal.py` |
| Opérations Git | Aucun commit, push, merge, reset, rebase ni changement de branche |
| Fichiers non touchés | `runs/` (590 fichiers, SHA-256 identiques à la référence), `resultats/f5/`, `resultats/phase2/reference_2_0.json` et `historique_avant_2_5.json`, fichiers Docker de l'essai Windows, conteneur `ephemere-kafka` |
| Machine | Mac (Darwin 27.2), Python du `.venv` du projet, Docker Desktop, `apache/kafka:3.8.0` jetable |

## 2. Commandes exécutées

```bash
git branch --show-current; git rev-parse HEAD; git status --short

# 2.0 et ensemble des tests
.venv/bin/python reference_phase2.py --comparer --rapport <scratch>/comparaison.json
.venv/bin/python tests/test_reference_phase2.py              # témoins négatifs de 2.0

# 2.1 et 2.2 avec un vrai broker (projet Compose « p3valid », port 29092, conteneur p3-kafka-test)
docker compose -p p3valid -f <scratch>/kafka-validation.yml up -d --wait
.venv/bin/python tests/integration_kafka_phase2.py --kafka localhost:29092 \
    --conteneur p3-kafka-test --rapport <scratch>/kafka_validation.json
docker compose -p p3valid -f <scratch>/kafka-validation.yml down

# 2.3 : sans puis avec la bibliothèque jsonschema (environnement virtuel jetable, hors projet)
.venv/bin/python tests/test_schema_json.py
<scratch>/venv-jsonschema/bin/python tests/test_schema_json.py    # jsonschema 4.26.0
.venv/bin/python schema_json.py --verifier

# 2.5
.venv/bin/python tests/test_interactions.py
```

Les sorties brutes sont conservées dans `resultats/phase2/validation/` :

- `comparaison_20261209.txt` : comparaison avant les corrections du §5 ;
- `comparaison_finale_20261209.txt` : comparaison après ces corrections ;
- `kafka_reel_20261209.{txt,json}` : essai sur vrai broker ;
- `schema_json_sans_bibliotheque.txt` : test du schéma dans le `.venv` du projet.

## 3. Résultats de la comparaison à la référence 2.0

| Élément | Référence 2.0 | Après la Phase 2 et les corrections | Verdict |
|---|---|---|---|
| Fichiers de `runs/` | 590, SHA-256 relevés | 590, identiques ; rien de modifié pendant le relevé | Identique |
| Verdicts du contrat | 183 journaux, 259 494 événements conformes | Mêmes empreintes de verdicts, journal par journal | Identique |
| Rejeu P0 | 35 identiques, 5 non rejouables, 1 hérité | Identique | Identique |
| Empreintes | Prompt des agents `ceb1fc47a4f9…`, prompt de la narratrice, contrat 1.11.0 | Identiques | Identique |
| Comportement (5 runs à règles) | v1 g42, v1 g100, v1 asynchrone g7, v2 g3, v2 g100 | Mêmes empreintes | Identique |
| Tests | 21 fichiers ; 2 en échec (`test_contrat`, `test_journal` : 182 journaux attendus) | 26 fichiers, **tous à code 0**, 1 014 vérifications réussies | 2 tests corrigés, 5 nouveaux |
| Fichiers du moteur | — | `bus.py`, `contrat.py` et `simuler.py` modifiés | Remarque attendue |

La seule ligne `ECHEC` qui reste vient de `test_coherence_v2` : un échec attendu et documenté (« ECHEC ATTENDU : le v2 réduit ne retrouve pas v1 »), avec un code de sortie 0. Il existait déjà avant la Phase 2.

## 4. Vérification étape par étape

### 2.0 Référence de non-régression

**La référence est exploitable.** Elle se relit, et comparée à elle-même elle ne signale aucune régression.

**Elle détecte réellement les écarts.** `tests/test_reference_phase2.py` (nouveau, 16 vérifications) le montre par des témoins négatifs, sans toucher ni à `runs/` ni à la référence :

- **Comparateur nourri de copies altérées de la référence.** Il signale une régression dans les 12 cas :
  - fichier de `runs/` modifié, supprimé, ou modifié pendant le relevé ;
  - verdict du contrat ;
  - statut P0 ;
  - empreinte du prompt ;
  - version du contrat ;
  - comportement v1 ;
  - comportement v2 ;
  - test qui casse, qui disparaît, ou nouveau test en échec.
- **Comportement rejoué dans une copie du code :**
  - sans option, les 5 empreintes sont égales à la référence ;
  - avec `--lassitude-suiveurs`, les 3 runs v1 changent et les 2 runs v2 ne changent pas, ce qui est attendu pour une option propre à v1 ;
  - avec une autre graine, les 5 runs changent.

### 2.1 Publication Kafka en v2 (vrai broker)

| Vérification | Résultat |
|---|---|
| Run v2 publié | 666/666 événements dans le topic, 0 doublon, 0 étranger |
| Clé Kafka | Le topic est lu par clé : les 666 messages portent la clé du run, et aucun message d'un autre run ne s'y mêle |
| Ordre | Ordre des offsets = ordre des `seq` |
| Rapport du producteur | `kafka.json` : 666 confirmés, 0 perdu |
| Journal avec et sans Kafka | Identique, hors champ `run` (le nom). Le témoin sans Kafka, sous le nom de référence, a exactement l'empreinte de la référence 2.0 |
| Compatibilité v1 | Run v1 : 493/493, dans l'ordre, 0 perte ; journal identique à son témoin |

**Constat corrigé dans le script de validation, pas dans le code.** Une première comparaison a échoué. La cause était le champ `run` (le nom du run), qui figure dans chaque événement : deux runs identiques sous deux noms n'ont donc pas la même empreinte complète. Un essai sous le nom de référence, avec Kafka, donne exactement l'empreinte de la référence.

### 2.2 Durabilité Kafka (vrai broker)

| Vérification | Résultat |
|---|---|
| Producteur idempotent | Configuration vérifiée : `enable_idempotence`, `acks=all`, `max_in_flight=1` (`test_kafka_durable`) ; aucun doublon observé sous coupure |
| Rétention | Les deux topics, créés par le run avec 7 jours, sont signalés et pas modifiés sans `--corriger` ; ils sont alignés à `retention.ms=-1` avec `--corriger`, puis déclarés conformes. Un topic absent est créé directement avec la rétention infinie |
| Comparaison journal / topic | 68 trous (au début, au milieu, à la fin) détectés exactement |
| Republication | 68 événements republiés ; topic complet, 0 doublon ; journal inchangé (SHA-256) |
| Seconde republication | 0 événement publié ; toujours complet |
| Événement divergent | Signalé et jamais écrasé (un seul message pour ce `seq`, contenu d'origine) ; le trou voisin est comblé ; le run est déclaré incomplet |
| Coupure de 12 s pendant un run (`docker pause`) | 666/666, dans l'ordre, 0 perte, 0 doublon ; journal identique au témoin |
| Broker arrêté jusqu'après la fin du run | Run terminé, journal identique au témoin. Producteur : 141 confirmés et 525 sans réponse, soit 666 ; 525 événements manquants dans le topic. Republication de 525 événements, topic complet ; la seconde en republie 0. Journal inchangé. La commande `kafka_durable.py etat` sort avec le code 0 |
| Ordre après republication | **Les offsets ne suivent plus l'ordre des `seq`.** C'est la limite documentée, et elle est vérifiée comme telle |

**Constats du 9/12 sur vrai broker :**

- Un run lancé avec `--kafka` sur un broker neuf crée lui-même les deux topics avec la rétention de 7 jours, `ephemere.commandes` compris (par le lecteur de commandes). Il faut donc lancer `topics` avant le premier run, ou `topics --corriger` après. C'est ajouté à `KAFKA_DURABLE.md`.
- La commande `topics` sans `--corriger` crée les topics absents. La documentation disait qu'elle ne faisait que vérifier ; c'est corrigé.
- Le bus distingue `perdus` (refus confirmé) et `sans_reponse` (aucun accusé de réception). Une panne prolongée apparaît dans `sans_reponse`.

### 2.3 JSON Schema

| Vérification | Résultat |
|---|---|
| Génération | `schema_json.py --verifier` : à jour ; un `$defs` par schéma du contrat (22) |
| Événements réels | 259 846 événements (journaux et narrations) : même verdict que `contrat.verifier` |
| Mutations | 1 888 événements altérés : même verdict |
| Bibliothèque `jsonschema` 4.26.0 (environnement virtuel jetable, pas une dépendance du projet) | Le schéma respecte le méta-schéma draft 2020-12. Sur 261 737 événements (réels, mutations et cas documentés), `jsonschema` donne le même verdict que le validateur interne |
| Limites documentées | Les invariants temporels I1–I6 et les cas entier/flottant : le contrat refuse, le schéma accepte ; c'est vérifié et listé dans `x-ephemere.non_exprime` |
| Autorité | `contrat.verifier` reste l'autorité ; le schéma est plus tolérant, jamais plus strict |

Dans le `.venv` du projet, la partie 5 (contrôle par `jsonschema`) s'affiche « SAUTÉE » et n'est jamais comptée comme réussie.

### 2.5 Interactions sociales

| Vérification | Résultat |
|---|---|
| Reconstruction depuis les événements existants | 183 journaux : 315 099 lectures, 436 459 observations, 3 251 messages privés et 26 répliques. Chaque compte est égal au nombre d'éléments sources |
| Liens | 5 402, égal au nombre de liens de `reseau.v1` |
| Aucun événement nouveau | Aucun module du moteur n'importe `interactions_sociales`, `kafka_durable` ni `schema_json` ; les empreintes de comportement sont identiques |
| Lectures non rattachées | 33, toutes des injections D3 de `demo_d3_direct_llm_106` (avant P5, texte non enregistré). Elles sont gardées avec `ref_seq` vide et comptées, jamais devinées. Aucune lecture ambiguë |
| Déterminisme | La dérivation au fil et la dérivation en bloc ont la même empreinte, sur les 183 journaux |
| Tables `interactions` et `liens` | Construites dans une base temporaire ; leurs comptes sont égaux à ceux de la dérivation |
| Non-régression F5 | Les six tables historiques et les résultats des neuf requêtes sont identiques à l'empreinte d'avant 2.5. `resultats/f5/` n'est pas touché |

## 5. Anomalies préexistantes traitées

### 5.1 Tests qui attendaient 182 journaux

- **Cause.** `test_contrat` et `test_journal` comparaient le nombre de journaux à la valeur fixe 182. Le 183e journal, `essai_docker_mac_regles.jsonl` (essai Docker du 9/12), le faisait échouer. Tout futur run (E5, C5) l'aurait fait échouer de nouveau.
- **Correction.** Le compte fixe est remplacé par une liste nommée, `tests/journaux_proteges.json` : 183 journaux et 20 narrations relevés le 9/12.
  - Chaque fichier protégé doit être présent.
  - Un fichier apparu depuis le relevé est accepté et contrôlé comme les autres.
  - La liste ne se raccourcit jamais.
- **Aucun journal n'a été supprimé ni déplacé.**
- **Couverture.** Elle est plus forte qu'avant : un journal remplacé par un autre ou renommé est maintenant détecté, ce que le compte ne voyait pas. `test_contrat` passe de 153 à 154 vérifications avant l'ajout du §5.2, et `test_journal` de 85 à 87. Aucune assertion n'a été retirée.
- **Témoin négatif.** Avec un nom fictif ajouté à la liste, dans une copie hors du dépôt, le test échoue bien : « ECHEC 184 journaux protégés présents ».

### 5.2 `contrat.verifier` et un champ `schema` de type liste ou objet

- **Reproduction.** Avec `schema=["decision.v1"]` ou `{...}`, la fonction lève `TypeError`. Les autres valeurs (`5`, `None`, `True`, `""`, un nom inconnu) sont déjà refusées proprement. Le `Journal` remonte l'exception au lieu d'isoler l'événement dans `.rejets.jsonl` : un tel événement aurait arrêté le run.
- **Test ajouté avant la correction.** Section 11 de `test_contrat`, 24 vérifications : 8 valeurs × 3 régimes. Les 6 cas liste et objet échouent sur le code d'origine.
- **Correction minimale.** Une ligne dans `ephemere/contrat.py` : `if not isinstance(nom, str) or nom not in CORPS:`. Le message de refus est le même que pour tout schéma inconnu.
- **Effets vérifiés :**
  - les 24 cas sont refusés sans exception ;
  - le `Journal` isole l'événement dans `.rejets.jsonl` et le run continue ;
  - `test_schema_json` exige désormais zéro exception (il en enregistrait 66) ;
  - **aucun verdict ne change** sur les 259 494 événements des journaux : empreintes de verdicts identiques, journal par journal ;
  - P0, comportement et prompts sont identiques ;
  - la version du contrat (1.11.0) ne change pas : seul un plantage devient un refus.
- **Cette correction est indépendante de la Phase 3.**

## 6. Réserves et limites connues

1. **L'idempotence n'a pas été provoquée isolément.** La configuration est vérifiée, et aucun doublon n'apparaît sous une coupure de 12 s. En revanche, le cas exact « accusé de réception perdu, puis renvoi » n'a pas été provoqué seul, par exemple avec un proxy qui coupe la réponse.
2. **Machine de l'essai.** L'essai sur vrai broker a été fait sur Mac, avec un broker jetable, pas sur la machine Windows RTX 5090. Le risque IPv6 / `127.0.0.1` y reste à vérifier (voir `KAFKA_DURABLE.md`).
3. **Pas de volume pour le broker de l'essai Windows.** Les fichiers Docker n'ont pas été touchés. Un broker recréé est vide ; `republier` le reconstitue depuis les journaux.
4. **Ordre des offsets.** Après une republication, l'ordre des offsets n'est plus celui des `seq`. `verifier_kafka` mesure la livraison en direct et ne doit pas servir sur un topic republié.
5. **Schéma plus tolérant que le contrat** sur les invariants temporels, le régime 2.x, le format ISO des heures et les cas entier/flottant.
6. **33 lectures non rattachées** (injections D3 antérieures à P5), par construction.
7. **P0 inchangé** : 5 runs non rejouables et 1 hérité, comme dans la référence.
8. **Rien n'est commité.** La validation porte sur l'arbre de travail du 9/12.

## 7. Fichiers de la validation

| Fichier | Nature |
|---|---|
| `tests/test_reference_phase2.py` | Nouveau : témoins négatifs de 2.0 (16 vérifications) |
| `tests/integration_kafka_phase2.py` | Nouveau : essai sur vrai broker dédié (31 vérifications). Ce n'est pas un `test_*` : il coupe le conteneur qu'on lui nomme |
| `tests/journaux_proteges.json` | Nouveau : liste des journaux et narrations protégés |
| `tests/test_contrat.py`, `tests/test_journal.py` | Liste protégée à la place du compte fixe ; section 11 de `test_contrat` |
| `tests/test_schema_json.py` | Contrôle par `jsonschema` s'il est présent ; zéro exception exigée |
| `ephemere/contrat.py` | Correction d'une ligne (§5.2) |
| `documentation/integration/KAFKA_DURABLE.md` | Création des topics par le run ; sens exact de `topics` |
| `resultats/phase2/validation/` | Sorties brutes |
