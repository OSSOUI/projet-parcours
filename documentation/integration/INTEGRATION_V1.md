# Intégration de bout en bout — moteur v1

Date : 12/12/2026. Branche `integration/docker-essai`, base `d692261`. Rien n'est commité.

## 1. Ce qui a été fait

Un scénario unique, `tests/integration_bout_en_bout.py`, fait tourner toute la chaîne v1
dans un dossier temporaire :

- un broker Kafka jetable (`apache/kafka:3.8.0`), sur un port libre, supprimé à la fin ;
- le vrai moteur `simuler.executer_v1`, appelé sans modification, avec 10 agents dont 3 LLM, sur 6 jours ;
- le vrai pont (`pont.py`) : WebSocket, lecture Kafka, veille et diffusion des narrations ;
- la vraie narratrice (`narratrice.suivre`) ;
- un client témoin à la place de Godot. Il reçoit ce que reçoit `main.gd` et envoie au pont
  exactement le message de `main.gd::_injecter`.

Le scénario coupe aussi le pont au jour 4, le relance, puis rejoue tout sans modèle.

Aucun fichier du gel n'est modifié (16/16 empreintes identiques). Rien n'est écrit dans `runs/` ni
dans `resultats/f5/`. Le script le vérifie lui-même, avant et après.

Deux exécutions ont été faites :

| Mode | Modèle | Contrôles | Événements | Durée du run | Pièce |
|---|---|---|---|---|---|
| simulé | modèle déterministe local, latence 0,35 s | **44/44** | 96 | 4,6 s | `resultats/integration/e2e_v1_simule.txt` |
| réel | qwen2.5:3b (agents), qwen2.5:7b (narratrice), Ollama local | **43/43** | 97 | 129 s | `resultats/integration/e2e_v1_ollama.txt` |

Le mode simulé compte un contrôle de plus : il vérifie que le texte injecté figure dans les consignes
envoyées au modèle. En mode réel, cette preuve passe par les perceptions journalisées.

Le scénario simulé nominal a aussi été relancé 4 fois de suite : 4 succès sur 4.

```
.venv/bin/python tests/integration_bout_en_bout.py                    # simulé, pannes comprises
.venv/bin/python tests/integration_bout_en_bout.py --modele ollama    # qwen local
```

Le script exige Docker et l'image `apache/kafka:3.8.0`. Il ne touche pas au conteneur
`ephemere-kafka`.

## 2. La chaîne des 14 étapes et ses preuves

| # | Étape | Preuve observée dans le scénario |
|---|---|---|
| 1 | Initialisation du moteur | `run.v2` et `population.v1` en tête du journal |
| 2 | Création des agents | 10 agents, dont 3 LLM (ines, karim, sofia) et 7 à règles |
| 3 | Interactions | décisions LLM et décisions à règles dans le même run |
| 4 | Appel LLM si nécessaire | chaque décision LLM est précédée de sa `perception.v1` |
| 5 | Consultation de la mémoire | des prompts contiennent des souvenirs, le fil et des documents (La Criée) |
| 6 | Création d'un événement | journal JSONL validé, `bilan.v1` sans rejet ni violation C6 |
| 7 | Publication Kafka | le topic contient les mêmes événements que le journal, un par un, mêmes seq |
| 8 | Réception par le pont | après la relance, le pont a appliqué tous les événements, sans trou |
| 9 | Mise à jour du suivi | l'état final du pont donne le même taux d'adoption que le dernier relevé |
| 10 | Affichage (flux de la scène) | le client reçoit les événements en direct et se reconnecte après la coupure |
| 11 | La Criée | les documents du corpus sont présentés dans les prompts. Le Relais massif ajoute un article au fil (§4) |
| 12 | Narratrice | 6 narrations écrites pendant le run, toutes sources existantes, rejeu à 0 écart |
| 13 | Traces | une trace par décision LLM. Contextes mémoire rejoués identiques aux prompts, 0 fuite, 0 élément sans provenance |
| 14 | Rejeu et cohérence | monde, scène et narrations rejoués sans modèle : `rejeu_integration.identique` est vrai |

## 3. Scénarios d'erreur

Chaque panne est provoquée isolément, dans un dossier temporaire.

| Panne demandée | Ce qui est provoqué | Comportement observé | Nature |
|---|---|---|---|
| Kafka indisponible | adresse de broker injoignable | arrêt immédiat (SystemExit), aucun journal, aucun appel | refus explicite |
| Modèle indisponible | `ClientLLM` réel pointé vers un port fermé | run complet, incidents écrits, décisions `valide=False`, l'agent garde son état | **mode dégradé** |
| Réponse LLM invalide | réponse non exploitable | incident écrit, décision non valide, réponse brute conservée | **mode dégradé** |
| Événement invalide | champ de type faux | isolé dans `.rejets.jsonl`, absent du journal | rejet |
| Mémoire indisponible | corpus absent | run complet, aucun document présenté, rien d'inventé | **mode dégradé** |
| Interruption du pont | arrêt au jour 4, relance sur le même port | rattrapage complet et reconnexion du client | reprise |
| Redémarrage d'un composant | même cas, pour le pont | idem | reprise |
| Injection en v2 | demande envoyée à un run v2 | refusée avec un accusé explicite, rien publié | refus explicite |

Un run en mode dégradé n'est pas un run nominal. Les incidents et les décisions `valide=False`
restent dans le journal : un tel run ne doit pas servir de mesure sans le signaler.

Deux composants n'ont pas été redémarrés dans ce scénario : le simulateur en cours de run et Kafka.
Le comportement du pont face à un trou de séquence est couvert par
`tests/integration_idempotence_kafka.py` (finalisation P2).

## 4. Relais massif dans le moteur v1

### Ce qui est prouvé

1. Le client envoie au pont `{"type":"injection","nature":"relais_massif","details":{}}`.
   C'est le message exact de `godot/main.gd::_injecter`, celui du bouton « Relais massif ».
2. Le pont répond par un accusé positif portant un `commande_id`.
3. La commande figure dans le topic `ephemere.commandes`, adressée à ce run.
4. Le journal contient **une seule** `injection.v1`, avec ce même `commande_id`. Elle est appliquée
   et porte le texte de l'article et le nombre d'agents touchés (10).
5. La chronologie réelle est cohérente : l'heure de la demande précède l'heure de la réception.
   La minute affichée par la scène au moment de la demande est conservée (`t_sim_scene`).
6. **Propagation** : l'article figure dans la perception des 3 agents LLM, à leur décision suivante.
7. La scène reçoit l'événement `injection.v1` (bandeau) et le repère sur la courbe.
8. Une commande inconnue est refusée par le pont. Rien n'arrive au journal ni au topic.
9. Le rejeu sans modèle refait l'injection et retrouve le même monde.

**Latence mesurée en mode réel.** La scène voyait J2 (t_sim 2880). L'injection a été appliquée
à J4 (t_sim 5760), 21 s plus tard en temps réel.

L'explication est la suivante. Le clic est arrivé pendant le calcul du pas J3, qui attendait les
appels LLM. Les commandes ne sont lues qu'au début du pas suivant (règle D3). Il y a donc un pas de
latence, ce qui est conforme à la conception : l'injection n'est jamais appliquée au milieu d'un pas.

### Ce qui n'est pas prouvé ici

- **Aucun clic humain dans Godot.** Godot n'est pas installé sur cette machine. La demande vient du
  client témoin, qui envoie le même message.
- Le pont marque `source: "scene_godot"` pour **toute** demande reçue par WebSocket.
- La trace `EPHEMERE_TRACE` de `main.gd` note les messages reçus, mais pas les clics.

### Procédure pour la preuve du clic humain (à faire par l'étudiante)

1. Démarrer Kafka, le pont (`pont.py`, **sans** `--sans-injections`) et un run v1 avec `--kafka`.
2. Lancer Godot avec `EPHEMERE_TRACE=<fichier>.jsonl`. Godot doit être **le seul client** du pont :
   le pont affiche « 1 client(s) ». Noter ce fait dans le cahier.
3. Cliquer sur « Relais massif » à partir du jour 2. Faire une capture du bandeau vert de l'accusé.
4. À la fin du run, lancer le vérificateur. Il est en lecture seule.

   ```
   .venv/bin/python tests/verifier_clic_godot.py runs/<run>.jsonl <fichier>.jsonl
   ```

Ce vérificateur a été testé sur le run réel conservé. Avec une trace qui contient l'événement, il
réussit. Avec la même trace privée de l'événement, il échoue.

Pour tracer aussi le clic, il faudrait ajouter une ligne `_tracer` dans `_injecter` de `main.gd`.
Ce n'est pas fait : il faut d'abord l'accord de l'étudiante.

### Constat sur l'affichage

L'article injecté **n'apparaît pas dans le fil affiché** par la scène. La raison :
`ephemere/campus.py` range l'injection dans les repères de courbe, pas dans le fil. Godot montre
donc un bandeau « injection : relais massif » et un repère, mais pas le texte de l'article.

Le texte se trouve dans l'événement que reçoit la scène. Les agents le lisent bien dans leur fil.
Sur ce point, l'interface est en retrait par rapport au moteur. Ce n'est pas une erreur de
transmission.

## 5. Narratrice : faits et interprétations

Run réel, qwen2.5:7b, 6 narrations :

- statuts : 1 valide et 5 partielles ;
- mesures : 7 vérifiées, aucune rejetée ;
- interprétations : 1 acceptée, 5 rejetées par le contrôle (« source hors sujet », « nombre dans
  une lecture ») ;
- aucune affirmation inventée n'est présentée comme constat ;
- le rejeu sans modèle donne 0 écart.

**Limite.** La narratrice ignore les événements `injection.v1` : `ephemere/narration.py` ne les
lit pas. Le Relais massif n'apparaît donc jamais comme constat dans le récit. Une seule
interprétation, rejetée, mentionne « le ruban au poignet ».

## 6. Audit des composants (mission §8)

| Composant | Constat |
|---|---|
| Moteur v1 | Tourne sans modification et écrit un journal valide. Il est déterministe au rejeu, injection comprise. |
| Agents / LLM | 3 agents LLM et 7 à règles cohabitent. Les réponses invalides ou absentes produisent un repli explicite, jamais une décision inventée. |
| Kafka / pont | Topic identique au journal. Rattrapage complet après une coupure. En direct, délai médian de 32 ms. La moyenne de 12 s vient du rattrapage, pas du flux en direct. |
| Journal (scène) | Le client reçoit les événements et l'état, se reconnecte, et retrouve l'adoption du dernier relevé. |
| La Criée | Documents du corpus présentés aux agents, avec leur provenance. Aucun nouvel écran (décision validée). |
| Narratrice | Pas d'événement inventé, constats et hypothèses séparés. Ignore les injections. |
| Interface « Relais massif » | Chaîne prouvée jusqu'à la propagation, avec le message exact de Godot. Clic humain non démontré (§4). |
| Mémoire P3 | Reste hors moteur. Le constructeur rejoue les contextes réels, 0 fuite. L2 et L3 sont statiques. |

## 7. Limites du moteur v2

- Le moteur v2 ignore les injections. Le pont les refuse avec un accusé (vérifié dans le
  scénario). `main.gd` désactive aussi les boutons quand le run est v2 (lu dans le code,
  `_injections_possibles`, non exécuté ici).
- Le moteur v2 n'a pas d'agent LLM : les étapes 4 et 5 ne s'y appliquent pas.
- Le moteur v2 sert à Q1/Q2. Sa chaîne Kafka, pont et rejeu a été validée en P2. Ce scénario ne
  l'exerce pas de bout en bout.

## 8. Matrice des fonctionnalités

Légende : I = Implémenté, TU = Testé unitairement, TI = Testé en intégration, TBE = Testé de bout en
bout, VE = Validé expérimentalement, NR = Non réalisé.

| Fonctionnalité | Statut atteint | Remarque |
|---|---|---|
| Moteur v1, journal JSONL | I, TU, TI, TBE | |
| Agents LLM (qwen local) | I, TU, TBE | TBE avec qwen réel |
| Repli si modèle indisponible ou réponse invalide | I, TU, TBE | mode dégradé |
| Mémoire présentée aux agents (souvenirs, fil, documents) | I, TU, TBE | |
| Constructeur de contexte P3 (hors moteur) | I, TU, TI | rejeu sur 44 runs. Hors moteur par décision |
| Mémoire L2 / L3 dynamique | NR | conception documentée seulement |
| Publication Kafka, idempotence | I, TU, TI, TBE | |
| Pont : rattrapage et relance | I, TU, TI, TBE | |
| Scène : flux d'événements et reconnexion | I, TBE | par le client témoin, pas par Godot |
| Relais massif v1 : demande → commande → injection → propagation | I, TU, TBE | message exact de Godot. TU : `test_agents`, `test_campus`, `test_rejeu*` |
| Relais massif : clic humain dans Godot | NR | procédure et vérificateur fournis |
| Article injecté visible dans le fil de la scène | NR | bandeau et repère seulement |
| Injections en v2 | NR | refus explicite, par décision |
| Narratrice en suivi | I, TU, TBE | |
| Narratrice : constat d'injection | NR | |
| Rejeu monde, scène et narrations sans modèle | I, TU, TI, TBE | |
| Indicateurs P4 / P5 | I, TU, TI | plancher A/A. Q1/Q2 non lancés |
| Effets sociaux (Q1/Q2) | NR (VE) | aucune expérience lancée |

## 9. Diagrammes

### Architecture

```mermaid
flowchart LR
  subgraph Moteur["simuler.py (v1)"]
    M[monde + agents] --> D{décision}
    D -->|règles| R[agents à règles]
    D -->|LLM| L[qwen local]
    MEM[mémoire : souvenirs, fil, La Criée] --> L
  end
  Moteur -->|écrit| JNL[(journal JSONL)]
  Moteur -->|publie| KE[[ephemere.evenements]]
  KC[[ephemere.commandes]] -->|lu au début du pas| Moteur
  KE --> P[pont.py]
  JNL --> N[narratrice] -->|narration.jsonl| P
  P <-->|WebSocket| G[Godot main.gd]
  P -->|commande| KC
  JNL --> RJ[rejeu sans modèle]
  JNL --> CM[contexte_memoire P3, hors moteur]
```

### Flux d'un Relais massif

```mermaid
sequenceDiagram
  participant G as Godot (bouton)
  participant P as pont
  participant K as Kafka
  participant S as simulateur v1
  participant A as agents LLM
  G->>P: {"type":"injection","nature":"relais_massif"}
  P->>K: commande (commande_id, t_sim_scene)
  P-->>G: accusé (ok, commande_id)
  Note over S: pas en cours terminé
  K->>S: commande lue au début du pas suivant
  S->>S: injection.v1 au journal, article au fil
  S->>K: injection.v1
  K->>P: injection.v1
  P-->>G: bandeau + repère
  S->>A: perception contenant l'article
```

### Interactions et pannes

```mermaid
flowchart TB
  K[Kafka absent] -->|arrêt avant tout appel| X1[aucun journal]
  LL[modèle absent / réponse invalide] -->|incident, valide=False| X2[run dégradé, agent inchangé]
  E[événement invalide] --> X3[.rejets.jsonl]
  C[corpus absent] --> X4[aucun document, rien d'inventé]
  PO[pont coupé] -->|relance| X5[rattrapage complet, client reconnecté]
  V2[injection en v2] --> X6[accusé de refus]
```

## 10. Intégrité

- Gel Q1/Q2 : 16/16 empreintes identiques. Aucun fichier gelé modifié, aucun additif.
- `reference_phase2.py --comparer` : aucune régression.
  Sortie dans `resultats/phase2/validation/comparaison_phase2_apres_integration.txt`.
- `runs/` et `resultats/f5/` : aucun fichier créé ou modifié (contrôle du script et `find -newermt`).
- Suite complète : 40 fichiers `tests/test_*.py`, tous réussis.
- Conteneurs jetables `ephemere-e2e-*` : tous supprimés. `ephemere-kafka` et l'environnement
  Windows n'ont pas été touchés.
- Aucun fournisseur ni modèle changé. Aucune opération Git.

Fichiers ajoutés :

- `tests/integration_bout_en_bout.py`
- `tests/verifier_clic_godot.py`
- `resultats/integration/`
- ce document
