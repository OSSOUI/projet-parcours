# Choix techniques

Pour chaque choix : les options envisagées, la décision retenue, et la mesure qui l'appuie. Les
mesures viennent des runs et des tests du dépôt ; la source est donnée à chaque fois. La V1 est la
version de référence ; la V2 est exploratoire (une graine, aucune prédiction enregistrée avant les runs).

## 1. Journal d'événements versionné comme source de vérité

- **Options** : état du monde en mémoire exporté à la fin ; base de données ; journal JSON Lines
  append-only vérifié par un contrat.
- **Décision** : journal `runs/<run>.jsonl`, chaque événement vérifié par `ephemere/contrat.py`
  avant écriture (un événement non conforme va dans `.rejets.jsonl`, jamais dans le journal) ;
  contrat versionné par ajouts seuls (1.11.0 pour la V1, 1.12.0 pour la V2).
- **Mesure** : `tests/test_contrat.py` relit les journaux du dépôt : 110 676 événements conformes,
  avec et sans régime strict, 6 versions de contrat coexistantes. Le rejeu reconstruit l'état depuis
  ce seul fichier (section 4).

## 2. Kafka entre le simulateur et la visualisation

- **Options** : la scène lit le fichier directement ; WebSocket direct simulateur → scène ; Kafka
  + pont.
- **Décision** : Kafka (topics `ephemere.evenements` et `ephemere.commandes`, clé = run) et un pont
  Python (`pont.py`) qui reconstruit l'état et le pousse à Godot en WebSocket. Godot ne parle pas le
  protocole Kafka ; le simulateur écrit le fichier **puis** publie, donc Kafka ne peut ni perdre ni
  modifier le journal.
- **Mesure** (exigence C7, `runs/comparaison_sync_25j_g1.traitement.jsonl`, 1 042 événements) :
  délai émission → traitement par le pont médiane 21 ms, 95e centile 31 ms, maximum 38 ms.

## 3. Taille des modèles : 7B et 3B (V1), 7B seul (V2)

- **Options** : tout en 3B (rapide), tout en 7B, mélange par rôle.
- **Décision** : V1 : 7B pour les rôles qui produisent du sens (pionniers, figure populaire,
  ironiques), 3B pour les autres agents LLM. V2 : tous les agents LLM en 7B.
- **Mesure** : test « pionnier et foule » (`tests_prompt/pionnier_foule/`, 120 appels, 118 valides) :
  le 7B suit la personnalité (abandon 0 % pour la personnalité a, 100 % pour la b, quel que soit le
  nombre de porteurs sur le campus, 3, 10 ou 17 sur 20) ; le 3B n'abandonne jamais (0 % partout) :
  il ignore la personnalité. Coût (run `comparaison_sync_25j_g1`) : latence moyenne 7,3 s (7B)
  contre 5,1 s (3B).

## 4. Rejeu sans LLM ni Kafka

- **Options** : relancer la simulation (coûteux, non déterministe sans graine) ; enregistrer des
  captures ; rejouer le journal.
- **Décision** : `pont.py --rejeu runs/<run>.jsonl` rejoue le fichier vers la même scène ; saut à
  un jour = reconstruction de l'état depuis le début du fichier jusqu'à ce jour.
- **Mesure** : vérifié depuis un clone propre du dépôt (README, « Rejeu ») ; `godot/verifier_rejeu.gd`
  contrôle que tous les événements arrivent et que l'adoption affichée égale le dernier relevé du
  journal.

## 5. Population hybride : agents à règles et agents LLM

- **Options** : tout LLM ; tout à règles ; hybride par rôle.
- **Décision** : les suiveurs sont en partie des agents à seuil (6 sur 10 en V1), sans appel au modèle
  (levier de sobriété, exigence E5) ; les rôles qui doivent produire du sens restent LLM.
- **Mesure** (`comparaison_sync_25j_g1`, 20 agents, 25 jours) : 462 décisions, dont 250 par des
  agents à règles (54 %) sans aucun appel ; 212 appels LLM, 20 min de run. Seuil des suiveurs à règles
  borné à 0,05 : avec 0,12, la mode ne s'allumait qu'une fois sur cinq (commentaire de
  `config/tessaline.json`, d'après Granovetter 1978).

## 6. Recherche documentaire : BM25 écrit à la main

- **Options** : base vectorielle avec embeddings ; BM25 d'une bibliothèque ; BM25 écrit à la main.
- **Décision** : BM25 (`ephemere/rag.py`, une soixantaine de lignes), 3 passages au plus au-dessus
  d'un score minimal, avec deux filtres appliqués **avant** le classement : la date (un document
  publié après le jour de l'agent n'existe pas pour lui, exigence C6) et le groupe (une charte n'est
  lisible que par ses membres).
- **Mesure** : corpus de 10 documents : un moteur vectoriel n'apporte rien de mesurable à cette
  taille et serait plus dur à expliquer ; chaque recherche est journalisée (`recuperation.v1` :
  requête, documents, scores), d'où la vérification de la qualité (exigence F2, `analyser.py`).
  Limite observée : la requête V1 des pionniers ramenait des articles sur des modes passées
  (exemple réel dans `resultats/soutenance/exemples.md`) ; la V2 la remplace par une requête neutre.

## 7. Mode d'exécution : synchrone par défaut, asynchrone disponible

- **Options** : synchrone (tous décident au même pas, sur l'état précédent) ; asynchrone (chacun à
  sa cadence, la latence du modèle devient du temps simulé).
- **Décision** : synchrone pour les comparaisons (reproductible) ; asynchrone disponible
  (`--mode asynchrone`). En synchrone, les pionnières se relaient (une sur deux par pas).
- **Mesure** (V1, graine 1) : synchrone 462 décisions, 1 042 événements, 20 min ; asynchrone 593
  décisions, 1 457 événements, 33 min. Pionnières simultanées : l'adoption oscillait avec une
  période de deux pas dans 13 runs sur 30 (24 sur 30 dans le témoin) ; l'alternance supprime cet
  artefact (docstring de `simuler.tourner_synchrone`). En V2, la durée simulée d'une décision est
  fixée par la config (30 min pour tous les moteurs) au lieu de dépendre de la latence réelle.

## 8. Injections : depuis la scène et programmées

- **Options** : modifier le monde depuis la scène ; commandes asynchrones vérifiées ; injections
  programmées dans la configuration.
- **Décision** : la scène envoie une commande (nature, texte, auteur) au pont, qui la publie sur
  `ephemere.commandes` ; le simulateur la lit sans bloquer, la vérifie, l'applique au pas suivant et
  la journalise (`injection.v1`). V2 : `--injection NATURE@JOUR` pour une injection reproductible.
- **Mesure** : `tests/test_v2_injection_programmee.py` : une seule injection, au début du jour dit,
  même trajectoire au rejeu ; run réel `v2A_rivale_25j_g1` : `injection.v1` à J12 00:00, source
  `programmee`, statut `appliquee`.

## 9. Visualisation : Godot 4, deux représentations du même état

- **Options** : tableau de bord web ; Godot 2D ; Godot 3D.
- **Décision** : Godot 4.7, plan 2D et campus 3D stylisé, construits depuis le même état reçu du
  pont ; tout mouvement d'agent montré correspond à un événement réel ; décor dans un nœud séparé et
  masquable ; valeurs absentes affichées « N/D ».
- **Mesure** : 50 agents (`c7_20261202_n50`) : 6,9 ms par image ; `godot/verifier_demo.gd`,
  `verifier_refonte.gd`, `verifier_2d3d.gd` passent (documentation/godot/DEMO_FINALE_17DEC.md).
