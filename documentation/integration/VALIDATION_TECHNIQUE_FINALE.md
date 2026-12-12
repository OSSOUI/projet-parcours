# Validation technique finale d'Éphémère — audit de clôture

Date : 12/12/2026. Branche `integration/docker-essai`, HEAD `d692261`.

Cet audit est en lecture seule. Ce rapport est le seul fichier écrit dans le dépôt.

> **Ce rapport ne valide rien expérimentalement.** Aucune expérience Q1/Q2 n'a été lancée. Les
> effets sociaux, l'effet de la mémoire et l'effet du Relais massif sur l'adoption restent à mesurer.

## 1. Périmètre et méthode

**Rapports examinés :**

- `FINALISATION_P2.md`
- `FINALISATION_P3.md`
- `VERIFICATION_P4.md`, avec `VALIDATION_PHASE4.md` pour son seul changement local
- `GEL_Q1_Q2_ADDITIF_A1.md`
- `INDICATEURS_P5.md`
- `VALIDATION_P5.md`
- `INTEGRATION_V1.md`

Chaque affirmation vérifiable a été confrontée au code et aux fichiers de résultats.

| Vérification | Comment | Effet sur le dépôt |
|---|---|---|
| État Git | `status`, `log`, `diff`, `rev-parse`, `ls-files`, `merge-base` | aucun : lecture seule |
| Gel Q1/Q2 | SHA-256 des 16 fichiers listés comparés au manifeste. `git diff HEAD` sur chacun. SHA-256 du manifeste | aucun |
| Données protégées | `git diff HEAD -- runs resultats/f5`. Fichiers ignorés : `find -newermt 2026-12-10` | aucun |
| Empreintes citées dans les rapports | recalcul des 17 empreintes de fichiers citées | aucun |
| Mesures | relecture de `calibrage_aa_final.json`, `additif_a1_aa.json` et `plancher_aa_p5.json`, comparée aux nombres des rapports. `transformation.SEUILS` comparé au JSON | aucun : aucune donnée recalculée ni réécrite |
| Dépendances | carte des `import` de tout le dépôt (hors `.venv` et `runs/`) | aucun |
| Suite de tests | 40 fichiers `tests/test_*.py`, exécutés dans un **clone APFS** du dépôt (scratchpad). Les 4 tests qui lisent l'historique Git ont reçu `GIT_DIR` vers le dépôt réel, en lecture seule | aucun : `runs/` réel non touché |
| Non-régression | `reference_phase2.py --comparer`, dans le clone | aucun |
| Limites v2, Relais massif | lecture de `pont.py`, `godot/main.gd`, `ephemere/campus.py`, `ephemere/narration.py` | aucun |

**Non refait pendant cet audit :**

- Le scénario de bout en bout et l'essai d'idempotence Kafka : ils lancent un broker. Les preuves
  sont celles du 12/12, conservées dans `resultats/integration/` et `resultats/phase2/validation/`.
- Les croisements networkx de P4 : ils exigent un environnement à part.
- Le clic dans Godot : Godot n'est pas installé.
- L'environnement Windows : interdit.

## 2. Phases et statuts

Légende : I = Implémenté, TU = Testé unitairement, TI = Testé en intégration, TBE = Testé de bout en
bout, VE = Validé expérimentalement.

| Phase | Contenu | I | TU | TI | TBE | VE | Verdict technique du rapport | Confirmé par l'audit |
|---|---|---|---|---|---|---|---|---|
| P2 Socle événementiel | journal, contrat, Kafka, pont, rejeu | oui | oui | oui (broker jetable) | oui en v1 | sans objet | conforme, réserves 2, 3 et 5 ouvertes | **oui** |
| P3 Mémoire | L1–L4, RAG, traces, constructeur de contexte | oui, **hors moteur** | oui (52 contrôles pour le constructeur) | rejeu sur 44 runs | contexte rejoué dans le scénario v1 | **non** | finalisée techniquement, hors moteur | **oui** |
| P4 Émergence | graphe social, réseaux, phénomènes, statistiques, gel Q1/Q2 | oui | oui | A/A sur 60 runs, croisements | sans objet (analyse) | **non** : Q1/Q2 non lancées | prête à lancer, A1 traitée par l'additif | **oui, avec réserves éditoriales (§5)** |
| P5 Transformation | `transformation.py`, analyse seule | oui | oui (63 contrôles, 6 mutants) | plancher A/A sur 60 runs | sans objet | **non** | validée techniquement, limites §7 | **oui** |
| Intégration v1 | moteur → Kafka → pont → scène → narratrice → rejeu | oui | sans objet | oui | **oui, sans Godot** | **non** | chaîne prouvée, clic humain non démontré | **oui** |

## 3. Dépendances et intégration réelle

### 3.1 Qui importe quoi (relevé du code, 12/12)

| Composant | Importe | Importé par | Dans le moteur ? |
|---|---|---|---|
| `simuler.py` et `ephemere/*` (moteur v1 et v2) | — | pont, narratrice, outils | **c'est le moteur** |
| `pont.py` (modifié en P2, non gelé) | `ephemere` | tests, `demo_integration` | non : il consomme Kafka |
| `narratrice.py` / `ephemere/narration.py` | `ephemere` | tests | non : il lit le journal |
| `memoire_niveaux.py` | `ephemere.rag` | `contexte_memoire`, `rag_memoire`, `trace_decisions`, tests | **non** |
| `rag_memoire.py` | `memoire_niveaux`, `ephemere.rag`, `ephemere.agents_llm` (`choisir_souvenirs`, `requete_de`), `ephemere.monde.memoriser` | `contexte_memoire`, tests | **non** |
| `contexte_memoire.py` | `memoire_niveaux`, `rag_memoire`, `ephemere.rag` | tests seulement | **non** |
| `trace_decisions.py` | `memoire_niveaux` | tests | non |
| `graphe_social`, `reseaux`, `phenomenes`, `statistiques` (gelés) | entre eux, `interactions_sociales` | `analyse_phase4`, `transformation`, `profondeur_contenus` | non |
| `profondeur_contenus.py` (additif A1) | `graphe_social`, `phenomenes`, `statistiques` | tests | non |
| `transformation.py` (P5) | `graphe_social`, `phenomenes`, `reseaux` | `plancher_aa_p5`, tests | non |

**Constats :**

- Aucune référence à `contexte_memoire`, `memoire_niveaux`, `rag_memoire`, `transformation` ou
  `profondeur_contenus` dans `simuler.py`, `pont.py`, `narratrice.py`, `ephemere/` ou `godot/`.
- Les dépendances vont dans un seul sens : les outils lisent des fonctions du moteur, jamais
  l'inverse.
- Conséquence : si le moteur change `choisir_souvenirs`, `requete_de` ou `memoriser`, le rejeu P3
  peut diverger. Le contrôle « contexte rejoué = prompt réel » de `test_contexte_memoire` et du
  scénario v1 détecterait cette divergence.

### 3.2 Fonctionnalités annoncées mais non intégrées au moteur

| Fonctionnalité | Où elle existe | Intégrée au moteur ? |
|---|---|---|
| Constructeur de contexte (statuts épistémiques, provenance obligatoire, double contrôle) | `contexte_memoire.py` | **non**, par décision. Jamais montré à un modèle |
| L2 et L3 dynamiques | conception dans `FINALISATION_P3.md` | **non** : non implémentés |
| Indicateurs P5, secondaire A1 | outils d'analyse | non, et c'est voulu : ce sont des mesures après coup |
| Injections en v2 | — | **non** : le pont refuse (`pont.py:304-305`), `main.gd` désactive les boutons |

## 4. Vérifications et preuves

### A. Cohérence interphases

| Point | Résultat | Preuve |
|---|---|---|
| Les rapports décrivent les versions présentes | **oui** pour les 17 empreintes citées (P3 : 2, additif A1 : 5, P5 : 5, et le manifeste) | recalcul SHA-256 |
| Version ancrée par empreinte | **non** pour P2 (`pont.py`), `VERIFICATION_P4.md` et `INTEGRATION_V1.md`, qui n'en citent aucune | voir §7.4 pour les empreintes actuelles |
| Description du correctif P2 | conforme : rattrapage du début d'un run, trous comptés | `git diff HEAD -- pont.py` (18 lignes) comparé au §3 de `FINALISATION_P2.md` |
| Rapport P4 à jour de la décision A1 | **partiellement** : §7, conclusion et additif à jour ; introduction et A2/A4 en retard | voir I1, §5 |
| Implémentation, validation technique et validation expérimentale distinguées | oui dans les 7 rapports. Chacun écrit explicitement « non validé expérimentalement » ou l'équivalent | `FINALISATION_P3` l. 12, `VERIFICATION_P4` l. 9 et 176, `VALIDATION_P5` l. 11, `INTEGRATION_V1` §8 |

### B. Intégration de bout en bout

| Point | Résultat |
|---|---|
| Chaîne moteur v1 → Kafka → pont → scène → narratrice → rejeu | prouvée le 12/12 : simulé **44/44**, qwen réel **43/43**. Journaux dans `resultats/integration/`. Script inchangé depuis ces exécutions (SHA-256 au §7.4) |
| Topic = journal, rattrapage après coupure du pont, rejeu identique | prouvé (étapes 7, 8 et 14 du scénario) |
| Limites v2 | vérifiées dans le code : refus du pont avec accusé, boutons désactivés (`_injections_possibles`). Le moteur v2 n'a pas d'agent LLM et ignore les commandes |
| Relais massif, qualification | la preuve couvre : message exact de `main.gd::_injecter` → accusé → topic des commandes → une seule `injection.v1` (même `commande_id`) → article dans la perception des 3 agents LLM → rejeu. **Envoyé par un client témoin, pas par Godot** |
| Clic humain | **non démontré.** Le pont marque `scene_godot` pour tout client. `main.gd` ne trace pas les clics. Une procédure et `tests/verifier_clic_godot.py` (lecture seule) sont prêts |
| Ce que l'interface montre | un bandeau et un repère sur la courbe, **pas le texte de l'article** (`campus.py` ne le met pas au fil) |
| Narratrice | n'invente pas de faits : sources existantes, mesures vérifiées, rejeu à 0 écart. **N'exploite pas `injection.v1`** (absent de `ephemere/narration.py`) |

### C. Mémoire

| Point | Résultat |
|---|---|
| Cohérence `contexte_memoire` / `memoire_niveaux` / `rag_memoire` | le constructeur s'appuie sur `memoire_niveaux` (accès `lisible`) et `rag_memoire` (récupérateur). `rag_memoire` reprend les fonctions de sélection du moteur. Pas de logique dupliquée concurrente |
| Hors moteur | **confirmé** par la carte des imports (§3.1) |
| Rejeu fidèle | 44 runs, 7 863 prompts : contexte rejoué = prompt réel (`FINALISATION_P3`). Repris dans le scénario v1 : 0 fuite, 0 élément sans provenance |
| Données historiques | 33 éléments sans provenance, tous dans `demo_d3_direct_llm_106` (28/10) : ce sont les injections dont le texte n'était pas encore journalisé. Non corrigeables, et c'est déclaré |
| Limites expérimentales conservées | oui : `FINALISATION_P3` §1 et §limites (« aucun effet mesuré », protocole Phase 3 non lancé) |

### D. Mesures et reproductibilité

| Point | Résultat | Preuve |
|---|---|---|
| A/A final P4 | faux positifs **3,62 %** sur 43 mesures, **4,37 %** sur les 35 informatives (de 1,5 % à 6,5 %) | relecture de `calibrage_aa_final.json`. A2 confirmée |
| Additif A1 | secondaire 4,45 contre primaire 5,72 sur les mêmes runs, faux positifs 3,5 %, 18,3 % d'adoptions par observation seule (57 runs) | `additif_a1_aa.json` = additif, mot pour mot |
| Secondaire présentée comme non confirmatoire | **oui** : `statut = "secondaire, non confirmatoire (additif A1)"` dans le JSON. L'additif prévoit une p brute seulement, sans Holm, et écrit « la secondaire ne remplace jamais la primaire » | additif l. 16, 41, 86 |
| Plancher A/A P5 | divergence_sens 12/60, polarisation 2/60, déclin 0/60, fidélité 0,34, appui du sens perçu 66 %, changements 0,016 %, 442 événements de communautés hors continuation | `plancher_aa_p5.json` = `VALIDATION_P5` |
| Seuils P5 | `transformation.SEUILS` identiques au JSON et au §7 de `INDICATEURS_P5`. Les 3 révisions du §9 ne déplacent aucun seuil | comparaison directe |
| Cas non définis | P5 : `None` pour une fenêtre sans arête, une activité initiale nulle, moins de 3 points. P4 : conventions du code gelé, écrites dans l'additif (A4 : première décision jamais comptée comme adoption) | `INDICATEURS_P5` §7 et §9, additif |
| Cohérence P4 / A1 / P5 | P5 lit `graphe_social` et `phenomenes` (gelés) sans les modifier. A1 et P5 déclarent la même limite de `phenomenes._soutient` (les sources du sens perçu citées comme soutenantes), sous deux angles : profondeur et fidélité | `INDICATEURS_P5` §9.3, additif §2 |
| Données historiques recalculées | **non** | — |

### E. Intégrité

Résumé au §7.

## 5. Réserves encore ouvertes

### Incohérences documentaires (signalées, non corrigées)

- **I1.** `VERIFICATION_P4.md` est en partie en retard sur la décision A1 :
  - l'introduction (l. 11) dit encore « rien n'est corrigé, la décision te revient » ;
  - l. 138 et l. 146 proposent un additif « si tu en autorises un ».
  Le §7 et la conclusion (l. 108, 162, 178) indiquent bien l'option C et l'additif. À mettre à jour
  avant relecture externe.
- **I2.** `GEL_Q1_Q2.md` (l. 51) et `PROTOCOLE_EXPERIMENTAL.md` (l. 43), tous deux gelés, gardent
  « 3,6 % ». Le chiffre est exact sur 43 mesures, mais flatteur.
  La correction (4,37 % sur 35) figure dans `VERIFICATION_P4`, dans l'additif et dans
  `VALIDATION_PHASE4.md`. Cette dernière modification **n'est pas commitée**. C'est cohérent avec la
  règle du gel, à condition de citer l'additif à chaque usage du chiffre.
- **I3.** `INTEGRATION_V1.md` qualifie trop vite trois points :
  - la ligne « Relais massif v1 … TBE » devrait dire « TBE sans Godot (client témoin) » ;
  - l'étape 10 parle d'« affichage », mais il n'existe pas d'écran Journal et le rendu Godot n'a pas
    été exécuté ;
  - l'étape 11 couvre la **consultation** de La Criée par les agents, pas une **publication** dans
    La Criée (corpus statique, décision validée).
  Le corps du rapport (§4 à §6) est, lui, correctement nuancé.
- **I4.** P2, la vérification P4 et l'intégration ne citent aucune empreinte de fichier. Le §7.4
  donne celles du 12/12.

### Réserves techniques

- **R1.** Trois tests commités (`test_journal`, `test_campus`, `test_reference`) créent puis
  suppriment des fichiers `_test_*` dans le vrai `runs/`. Aucun fichier existant ne change, mais la
  date du dossier `runs/` bouge : 12/12 09:52, lors de la suite lancée pendant l'intégration.
  À déplacer vers un dossier temporaire quand l'interdiction sur les tests sera levée.
- **R2.** La suite `tests/test_*.py` exige l'historique Git : 4 tests lisent `ref-phase1` ou
  `a2c363d`. Elle échoue sur une copie sans `.git`, par exemple une image Docker sans historique.
- **R3.** Réserves P2 ouvertes par décision :
  - 2 et 3 : environnement Windows, non touché ;
  - 5 : le schéma JSON est plus tolérant que le contrat sur 4 points (le contrat fait autorité).
- **R4.** Anomalie A3 de P4 : aucun intervalle de confiance pour la différence entre conditions.
  L'outil descriptif proposé n'a pas été fait.
- **R5.** Le mode réel de la narratrice reste fragile : 5 narrations partielles sur 6, et
  5 interprétations rejetées par le contrôle. Ce n'est pas une erreur, puisque le contrôle les écarte,
  mais le récit visible est pauvre.
- **R6.** La latence d'une injection est d'un pas de simulation : J2 vu par la scène, J4 appliqué
  en mode réel. C'est conforme à D3, mais à expliquer pendant une démonstration.
- **R7.** Le gel n'est **pas poussé** :
  - `d692261` (gel) et les 3 commits P4 précédents n'existent que localement
    (`origin/integration/docker-essai` = `4dd7341`) ;
  - tout le travail P2 à intégration est non suivi (35 entrées dans `git status`).
  Il n'existe qu'une seule copie de tout cela.

## 6. Fonctionnalités non réalisées ou non démontrées

| Fonctionnalité | Statut |
|---|---|
| Clic humain sur « Relais massif » dans Godot | **non démontré** (procédure et vérificateur prêts) |
| Rendu Godot pendant le scénario de bout en bout | **non exécuté** (Godot absent) |
| Texte de l'article injecté visible dans la scène | **non réalisé** (bandeau et repère seulement) |
| Constat d'injection dans la narration | **non réalisé** |
| Trace des clics dans `main.gd` | **non réalisé** (une ligne `_tracer` dans `_injecter` suffirait ; modification de l'interface, à décider) |
| Injections en v2 | **non réalisé**, par décision |
| Constructeur de contexte dans le moteur | **non réalisé**, par décision |
| Mémoire L2 et L3 dynamiques | **non réalisé** (conception seulement) |
| Écrans Journal et La Criée, publication dans La Criée | **non réalisé**, par décision |
| Redémarrage du simulateur ou de Kafka en cours de run, dans le scénario v1 | **non démontré** (seul le pont a été redémarré ; panne du broker couverte en P2) |
| Effets Q1/Q2, effet de la mémoire, effet du Relais massif sur l'adoption | **non validés expérimentalement** |

## 7. Intégrité du dépôt et des données

### 7.1 Gel Q1/Q2

- **16/16** empreintes identiques au manifeste. Les 16 fichiers sont aussi identiques à HEAD (aucune
  modification locale).
- Manifeste `resultats/phase4/GEL_Q1_Q2.md` :
  `0ed4d25940bcfa10d273910b7876eedeebf4b532d65f81bbd0d5d8c0742bb530`. Il est identique à HEAD et n'a
  été touché que par le commit `d692261`.
- Un seul additif, `GEL_Q1_Q2_ADDITIF_A1.md`, autorisé le 12/12. Ses 5 empreintes correspondent aux
  fichiers présents.

### 7.2 Données protégées

| Élément | Résultat |
|---|---|
| `runs/` : 180 fichiers suivis | `git diff HEAD` vide |
| `runs/` : fichiers ignorés par Git | aucun plus récent que le 10/12. Aucun `_test_*` resté |
| `runs/` : date du dossier | 12/12 09:52 (voir R1). Aucun fichier modifié |
| `resultats/f5/` : 9 fichiers suivis, plus `historique.sqlite` ignoré | `git diff HEAD` vide. Aucun fichier plus récent que le 10/12. Dossier daté du 8/12 |
| `resultats/` suivi | 0 fichier modifié |
| Références `ref-phase1` (`91db84c`), `reference-v1` (`653c1a3`) | présentes |
| `reference_phase2.py --comparer` | **aucune régression** |
| Fichiers non suivis qui ne sont pas de cette mission | `documentation/analyse/`, `resultats/annotations/Digital_Business .xlsx`, `resultats/phase3/rag_configurations_avant_correction_C2.json` : présents, non touchés |

### 7.3 État Git (lecture seule)

- Branche `integration/docker-essai`, HEAD `d692261`.
- 4 commits en avance sur `origin/integration/docker-essai` (`4dd7341`).
- `origin/main` (`52c1d77`) est ancêtre de HEAD.
- Aucune remise de côté (stash).
- 2 fichiers suivis modifiés : `pont.py` (correctif P2) et `VALIDATION_PHASE4.md` (A2).
- 33 entrées non suivies au moment de l'audit, 34 avec ce rapport.
- Aucune opération Git modificatrice pendant l'audit.

### 7.4 Empreintes des fichiers non ancrés (12/12, 16 premiers caractères)

| Fichier | SHA-256 |
|---|---|
| `pont.py` | `a6ee2cd7876c8004` |
| `tests/integration_bout_en_bout.py` | `56fa62c5f9abe05b` |
| `tests/verifier_clic_godot.py` | `0f98bdc3b25ab831` |
| `documentation/integration/INTEGRATION_V1.md` | `4a2d07437371f14a` |

### 7.5 Suite de tests

- 40/40 fichiers réussis dans le clone, les 4 tests dépendant de Git compris (avec `GIT_DIR`).
- Contrôles recomptés :

  | Test | Contrôles réussis |
  |---|---|
  | `test_transformation` | 63 |
  | `test_contexte_memoire` | 52 |
  | `test_profondeur_contenus` | 11 |
  | `test_pont_rattrapage` | 9 |

  Ces nombres sont égaux à ceux des rapports.

## 8. Verdict

**VALIDÉ TECHNIQUEMENT, AVEC RÉSERVES.**

Les raisons :

- L'architecture est cohérente : moteur unique, dépendances à sens unique, outils P3/P4/P5 hors
  moteur, comme décidé.
- Les rapports décrivent les versions présentes.
- Les mesures publiées correspondent à leurs fichiers.
- Le gel et les données protégées sont intacts.
- La chaîne v1 est prouvée de bout en bout, avec un vrai modèle, **jusqu'au flux reçu par la scène**.

Les réserves (§5) sont surtout documentaires (I1 à I4) et d'hygiène (R1, R2, R7). Aucune ne remet
en cause une mesure ou le gel.

**Ce verdict ne couvre pas :**

- la validation expérimentale ;
- l'affichage dans Godot ;
- le clic humain.

## 9. Conditions pour passer à la refonte Godot et aux expériences finales

**Avant toute suite, sur décision de l'étudiante :**

1. Mettre à l'abri le travail : commit, puis push du gel et des phases P2 à intégration. Réserve R7.
   Aucune opération Git n'a été faite ici.
2. Corriger les incohérences I1, I3 et I4 dans les rapports. Ce sont des retouches de texte, aucune
   ne touche un fichier gelé.

**Pour la refonte Godot :**

3. Faire et consigner la preuve du clic humain : procédure de `INTEGRATION_V1.md` §4, puis
   `tests/verifier_clic_godot.py`, avec Godot seul client du pont.
4. Trancher les trois manques de l'interface et du récit :
   - trace du clic dans `main.gd` ;
   - texte de l'article dans le fil de la scène ;
   - constat d'injection dans la narratrice.
   Chacun modifie l'interface ou la narratrice : à décider avant ou pendant la refonte, pas en
   douce.
5. Rejouer le scénario de bout en bout après la refonte. Le contrat du flux (messages `etat`,
   `evenement`, `narration`, `accuse`) doit rester celui que le client témoin vérifie.

**Pour les expériences Q1/Q2 :**

6. Faire relire le gel et l'additif A1 par M. Baroud, comme prévu par `VALIDATION_PHASE4.md`.
   Citer 4,37 % (A2) partout où le taux de faux positifs est repris.
7. Décider de A3 (intervalle de confiance descriptif) **avant** les runs, faute de quoi la décision
   serait prise après avoir vu les données.
8. Lancer Q1/Q2 uniquement avec les 16 fichiers gelés inchangés : recalcul des empreintes juste
   avant.
9. Ne pas présenter la mémoire P3, les indicateurs P5 ni la secondaire A1 comme des résultats
   confirmatoires. La mémoire exige son propre protocole (`resultats/PROTOCOLE_PHASE3.md`, non lancé).

**Recommandé :**

10. Sortir les tests R1 de `runs/`, et rendre R2 explicite dans la documentation de la suite.
