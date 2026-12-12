# Phase 2 : finalisation (12 décembre 2026)

Suite de [PHASE2_SOCLE.md](PHASE2_SOCLE.md) et de `resultats/phase2/validation_finale_phase2.md` (validée avec réserves le 9/12). Point de départ : `documentation/architecture/AUDIT_GENERAL_P2_P5.md` §4.

**Conclusion.**
- La réserve 1 (idempotence) est **levée** : elle a été provoquée isolément, avec un témoin qui prouve que la provocation est réelle.
- La réserve 4 (ordre après republication) a révélé une **anomalie du pont**, **corrigée et testée**.
- Les réserves 2 et 3 restent ouvertes **par décision** : elles concernent l'environnement Windows, auquel on ne touche pas.
- Aucun fichier gelé, aucune donnée historique ni aucune référence n'est modifié.

## 1. Ce qui a changé

| Fichier | Nature |
|---|---|
| `pont.py` | Correction : rattrapage du **début** d'un run (voir §3, réserve 4) |
| `tests/test_pont_rattrapage.py` | Nouveau : 9 vérifications, sans broker |
| `tests/integration_idempotence_kafka.py` | Nouveau : provocation de la réserve 1 avec un vrai broker jetable (8 vérifications). Ce n'est pas un `test_*` : il démarre un conteneur |
| `resultats/phase2/validation/finalisation_p2_*` | Sorties brutes : idempotence, essai Kafka complet, comparaison à la référence 2.0 |

`pont.py` ne fait pas partie des 16 fichiers gelés de Q1 et Q2, ni de l'empreinte du moteur (`simuler.py` et `ephemere/*.py`) suivie par `reference_phase2`.

## 2. Les dix points de la mission

| Point | Preuve actuelle (12/12) | Verdict |
|---|---|---|
| 1. Journal et intégrité | `test_journal`, `test_contrat` ; `reference_phase2 --comparer` : verdict du contrat identique sur les 183 journaux, SHA-256 de `runs/` inchangés | Conforme |
| 2. Publication Kafka | Essai complet sur broker jetable, parties A et B : v2 666/666, v1 493/493, ordre des offsets = ordre des `seq`, `kafka.json` sans perte | Conforme |
| 3. Réception et consommation | `test_campus`, `test_rejeu`, **`test_pont_rattrapage`** (nouveau) | Conforme après correction |
| 4. Rejeu depuis les journaux | `test_rejeu`, `test_rejeu_complet`, rejeu P0 de la référence (35 identiques, 5 non rejouables, 1 hérité, inchangé) | Conforme |
| 5. Reprise après interruption | Essai complet, F (pause de 12 s, absorbée sans perte) et G (broker arrêté jusqu'après la fin : 510 non confirmés comptés, republiés, seconde republication nulle) ; pont relancé : cas 3 et 4 de `test_pont_rattrapage` | Conforme |
| 6. Republication et idempotence | Essai complet, parties D et G ; **`integration_idempotence_kafka`** (nouveau) | Conforme ; réserve 1 levée |
| 7. Validation des contrats | `test_contrat` (11 parties), `test_schema_json` ; schéma = contrat sur 259 846 événements | Conforme ; schéma plus tolérant sur 4 points (réserve 5, inchangée) |
| 8. Cohérence des stockages historiques | Tables `interactions` et `liens` = projection Phase 4 sur 183/183 ; `resultats/f5/` non reconstruit, donc intact | Conforme |
| 9. Erreurs et événements invalides | `test_journal` (rejets isolés, sans consommer de `seq`), `test_contrat` (schéma non hashable refusé), décision non conforme rejetée avec incident écrit, commandes invalides refusées au pont (`test_rejeu_complet`) | Conforme |
| 10. Traçabilité de bout en bout | `run#seq` du journal jusqu'au topic, au pont (`.traitement.jsonl`, `.pont.json`) et aux narrations (sources `run#seq`) | Conforme. La preuve complète simulateur → Godot est l'étape d'intégration (v1), pas la Phase 2 |

## 3. Réserves

### Réserve 1 : idempotence non provoquée isolément → **levée**

`tests/integration_idempotence_kafka.py` place un relais TCP entre le producteur et un broker jetable (`apache/kafka:3.8.0`, conteneur `p2-idempotence-<horodatage>`, supprimé à la fin). Le broker annonce l'adresse du relais, donc tout le trafic y passe. Le relais reconnaît les requêtes Produce (clé d'API 0). Il laisse le broker **écrire** le premier lot, puis **avale son accusé** et coupe la connexion : c'est le cas exact « accusé perdu, puis renvoi ».

| Partie | Producteur | Attendu | Obtenu |
|---|---|---|---|
| A. Témoin | Même configuration, **sans** idempotence | Un doublon, sinon la provocation n'a pas eu lieu | **6 messages pour 5** : le renvoi a bien été écrit deux fois |
| B. Projet | `ephemere.bus.connecter` (idempotent, `acks=all`, une requête en vol) | Chaque message une fois, dans l'ordre | **5 messages, `seq` 0 à 4**, une réponse avalée |
| C. Projet | `ephemere.bus.Bus` | Bilan exact | Publiés = confirmés = 5, 0 perdu, 0 sans réponse ; topic sans doublon |

Exécuté deux fois le 12/12, avec le même résultat (`resultats/phase2/validation/finalisation_p2_idempotence.txt`).

**Limite :** c'est le broker qui déduplique. L'essai prouve que **notre configuration** l'active, et que le cas se produit vraiment sans elle. Il ne teste pas Kafka lui-même au-delà de ce cas.

### Réserve 2 : essais sur Mac, pas sur Windows → **non corrigée, par décision**

L'environnement RTX 5090 ne se touche pas. **Risque réel :** sous Windows, `localhost` peut se résoudre en IPv6 alors que le port est lié à `127.0.0.1` ; la connexion échoue alors avant le premier appel au modèle (le run s'arrête proprement, rien n'est perdu). **Contournement**, déjà dans `KAFKA_DURABLE.md` : `--kafka 127.0.0.1:9092`. Les deux essais de ce jour utilisent exactement cette forme d'adresse (`127.0.0.1:29092`, `127.0.0.1:29193`) : elle fonctionne avec le client du projet.

### Réserve 3 : broker Windows sans volume → **non corrigée, par décision**

Les fichiers Docker de l'essai ne se touchent pas. **Risque réel :** un broker recréé est vide. Il n'y a **aucune perte de données** : le journal fait foi, et `kafka_durable.py republier` reconstitue le topic (essai complet, partie G : 510 événements republiés, topic complet). Le seul effet : un pont relancé sur un broker neuf doit attendre la republication, ou se servir du journal (§ réserve 4).

### Réserve 4 : ordre des offsets après republication → **anomalie trouvée et corrigée**

L'ordre reste différent par construction : les manquants arrivent à la fin du topic. La question était de savoir si un consommateur s'en accommode.

**Constat.** Le pont rattrapait dans le journal les trous **au milieu** d'un run, mais pas son **début**. Quand le premier message reçu d'un run n'est pas le `seq` 0, l'état était faux, et rien ne le signalait. C'est le cas d'un broker absent au lancement puis d'une republication, ou d'un pont lancé en cours de run :
- pas d'en-tête, donc un modèle social erroné ;
- pas de population ni de réseau ;
- les événements republiés ensuite étaient écartés comme doublons ;
- 0 rattrapé, 0 manquant compté.

**Correction** (`Pont.diffuser`, 17 lignes) :
- au premier message d'un run dont le `seq` est supérieur à 0, le début est repris dans le journal, comme les trous du milieu ;
- si le journal est inaccessible, les événements manquants sont **comptés** dans `manquants_non_rattrapes` (bilan `.pont.json`) au lieu de disparaître.

**Preuve** (`tests/test_pont_rattrapage.py`, run v2 à règles simulé dans un dossier temporaire) :

| Cas | Avant la correction | Après |
|---|---|---|
| Trou au milieu, republié à la fin | Campus identique à la référence | Identique (30 rattrapés, 30 doublons écartés) |
| **Début manquant, republié à la fin** | **Campus faux** (modèle social, liens, agents, historique, indicateurs) ; 0 rattrapé | **Identique** (40 rattrapés, 40 doublons) |
| **Début manquant, journal inaccessible** | **0 manquant déclaré** | **40 manquants déclarés**, dans le campus et dans le bilan |
| Chaque message reçu deux fois | Identique | Identique (n doublons écartés) |

Le contrôle « avant » a été obtenu en exécutant le même test contre la version commitée de `pont.py` (`git show HEAD:pont.py`, lecture seule) : 3 vérifications échouent, les 6 autres passent.

**`verifier_kafka.py` n'est pas concerné.** Il écoute le topic depuis sa fin, **avant** de lancer un run neuf sous un nom unique : une republication d'anciens runs ne peut pas entrer dans sa mesure. La phrase de `kafka_durable.py` (« il ne s'emploie pas sur un topic republié ») reste juste et suffit.

### Réserves 5 à 7 : inchangées, par construction

Schéma plus tolérant que le contrat (le contrat reste l'autorité) ; 33 lectures non rattachées, venant des injections D3 du 28/10 sans texte enregistré (données historiques, non corrigeables) ; P0 avec 5 runs non rejouables et 1 hérité.

## 4. Vérifications d'intégrité

| Contrôle | Résultat |
|---|---|
| Suite `tests/test_*.py` | **37 fichiers sur 37** au code 0 (36, plus `test_pont_rattrapage`) |
| `tests/integration_kafka_phase2.py` sur broker jetable `p2-final-<horodatage>` | **31 vérifications sur 31** ; conteneur supprimé ensuite |
| `tests/integration_idempotence_kafka.py` | **8 vérifications sur 8**, deux fois |
| `reference_phase2.py --comparer` | **Aucune régression**. Remarques déjà présentes le 9/12 (fichiers du moteur modifiés par rapport à la référence 2.0 lors de la Phase 2) ; 60 fichiers apparus dans `runs/` : les journaux A/A du 9/12 (`runs/p4_aa/`) ; aucun fichier de `runs/` modifié ni disparu |
| 16 empreintes de `resultats/phase4/GEL_Q1_Q2.md` | **16 identiques** |
| `resultats/f5/`, `resultats/phase2/reference_2_0.json`, `historique_avant_2_5.json` | Non touchés |
| Conteneurs | Seuls des brokers jetables créés et supprimés par les essais ; `ephemere-kafka` et les fichiers Docker de l'essai Windows non touchés |
