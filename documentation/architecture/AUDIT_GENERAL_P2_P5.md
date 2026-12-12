# Audit général avant la finalisation P2–P4 et le développement de P5 (12 décembre 2026)

**Portée.** Étape A de la mission « Finalisation P2, P3, P4 et développement de P5 ». C'est un audit en lecture seule : aucun fichier de code, aucune donnée et aucune configuration n'a été modifié. Le seul fichier écrit est ce rapport.

**État du dépôt au moment de l'audit :**
- branche `integration/docker-essai`, HEAD `d692261`, 4 commits d'avance sur `origin` et non poussés (`eb09a8c`, `debbcad`, `8ee593f`, `d692261`) ;
- aucun fichier suivi modifié ;
- trois éléments non suivis, qui ne sont pas de cette mission et sont à préserver : `documentation/analyse/`, `resultats/annotations/Digital_Business .xlsx`, `resultats/phase3/rag_configurations_avant_correction_C2.json` (obsolète, exclu des commits).

**Contrôles faits pendant l'audit :**

| Contrôle | Résultat |
|---|---|
| Suite `tests/test_*.py` (`.venv/bin/python`) | 36 fichiers sur 36 au code 0, en 74 s |
| Les 16 empreintes SHA-256 de `resultats/phase4/GEL_Q1_Q2.md`, recalculées | 16 identiques, 0 différente |
| Runs de Q1 et Q2 (`runs/p4_exp/`) | Absents : aucune expérience lancée |
| Imports réels des modules P2 à P4 (hors tests) | Voir §2 : aucun module de la Phase 3 n'est importé par le moteur |
| Outils disponibles sur cette machine | Docker 29.8.2 ; **pas de binaire Godot** ; **aucun outil de lint ni de typage** dans le projet (ni ruff, ni flake8, ni mypy, ni configuration) |

---

## 1. Ce qu'est l'application aujourd'hui

**Deux moteurs, et non un seul.** C'est la contrainte qui structure tout le reste.

| | Modèle social v1 (`simuler.py` + `ephemere/monde.py`) | Modèle social v2 (`executer_v2` + `ephemere/*_v2.py`) |
|---|---|---|
| Agents | Règles **et** LLM (Ollama ; Groq, OpenRouter et Colibri possibles) | **Règles seulement** |
| Mémoire en prompt | Oui : souvenirs L1, fil, documents BM25, agrégat D7 | Sans objet : aucun prompt |
| Réseau social | Aucun (fil public et groupes) | `reseau.v1`, **statique** pendant le run |
| Sources des décisions | Déclarées par le modèle (peu exploitables) | `decision.v2.sources`, écrites par le moteur |
| Kafka | Oui (`--kafka`) | Oui depuis la Phase 2.1 |
| Injections de la scène (boutons Godot) | **Oui** | **Non** (« Le v2 ne lit pas encore les commandes de la scène », `simuler.py`) |
| Narratrice | Oui | Lit `decision.v2` ; non éprouvée en direct sur v2 |
| Panneaux v2 de Godot (score, croyances, sources) | Non | Oui |
| Utilisé par Q1 et Q2 | Non | **Oui** (gelé) |

**Couches :** lancement → simulation → journal JSONL (source de vérité) → Kafka (transport) → pont WebSocket → Godot ; plus la narratrice (lit le journal, écrit `narration.jsonl`) et les analyses (lisent les fichiers). La seule voie de retour vers le monde est l'injection : Godot → pont → `ephemere.commandes` → `commandes.Ecoute` → `injection.v1`. Le détail vérifié est dans `architecture_actuelle.md` (10/11), qui reste juste sur le fond. Les compléments des Phases 2 à 4 sont au §3.

**Collision de noms à connaître.** Dans le code et les documents, « P3 » à « P7 » désignent aussi les étapes du chantier de traçabilité du 8/12 : P5, par exemple, est l'identifiant de commande des injections. Ce ne sont pas les **Phases** 3 à 5. Ce rapport écrit toujours « Phase » ou « P2 » à « P5 » au sens de la mission.

---

## 2. Inventaire

| Composant | État actuel | Preuves | Lacunes | Actions nécessaires |
|---|---|---|---|---|
| **Journal JSONL et contrat** | Source de vérité ; contrat 1.11.0 ; écriture avant publication, avec `flush` ; rejets isolés dans `.rejets.jsonl` | `test_contrat`, `test_journal` ; 259 494 événements de 183 journaux vérifiés par `reference_phase2` | Le schéma JSON est plus tolérant que le contrat sur 4 points (documentés) | Aucune correction ; rappel dans le rapport P2 |
| **Kafka (producteur, topics, republication)** | Producteur idempotent, rétention infinie, republication idempotente depuis le journal | `test_kafka_v2` (17), `test_kafka_durable` (24), `integration_kafka_phase2.py` (31, vrai broker Mac, 9/12) | Les 4 réserves P2 (§4) | Test isolé « accusé perdu, puis renvoi » au niveau de notre code ; le reste se documente |
| **Pont et état du campus** | Consomme Kafka ou rejoue un fichier, rattrape les `seq` manquants dans le journal, diffuse en WebSocket | `test_campus`, `test_rejeu`, `verifier_kafka.py`, `scene_temoin.py` | Aucun test automatique qui relie simulateur, Kafka, pont et client dans un seul scénario v2 | Scénario de bout en bout (§8) |
| **Injections (« Relais massif » et les trois autres)** | Appliquées en v1 seulement ; ignorées en v2 | Un seul run en contient : `demo_d3_direct_llm_106` (28/10), avec 6 injections. L'article du relais apparaît dans **11 perceptions** d'agents LLM (J14 et J15) | **Aucune preuve d'un clic humain** : les 4 premières injections ont le même `t_emission` à la milliseconde, donc elles viennent d'un script. **Aucune preuve en v2**, le moteur que montrent les panneaux v2 de Godot. Les agents à règles v1 n'ont pas de perception écrite : l'effet sur eux est invisible | Essai de bout en bout en v1 avec Kafka : client témoin → pont → commande → `injection.v1` → perceptions. En v2 : décision à prendre (§9) |
| **Narratrice** | Faits calculés depuis le journal, affirmations citées en `run#seq`, nombres vérifiés, 3 canaux (constats, hypothèses, incertitudes) ; étanche | `test_narratrice`, `verifier_narrations.py`, `narratrice.py --rejeu` | Refuse les runs asynchrones ; aucune narration de run v2 relue en direct | Ajouter un run v2 au scénario de bout en bout, en rejeu sans modèle (narration simulée) |
| **Godot (`main.gd`, `campus3d.gd`)** | Affiche l'état reçu ; plan 2D et vue 3D ; inspection d'un agent ; tableau des sens ; courbe ; récit ; 4 boutons d'injection ; navigation en rejeu | `verifier_rejeu.gd`, `verifier_recit.gd` (scripts Godot) | **Godot n'est pas installé sur cette machine** : aucune vérification visuelle n'est possible ici. Il n'existe **aucun écran « Journal » ni « La Criée »** dans la scène | Vérification faite à la place par le client témoin (même flux que Godot) ; la vérification visuelle reste à faire par l'étudiante |
| **« Le Journal » (au sens de la mission, §8.4)** | Le journal JSONL existe. Comme interface, il n'y a que le fil du réseau interne et le récit dans le panneau de Godot, plus `vues.py` / `direct.py` (HTTP, suivi en direct) et `tableau.py` | Code lu | Pas d'écran qui liste les événements avec filtres, détails, origine et navigation | À clarifier (§9) : créer un écran relève de la refonte visuelle, hors du périmètre |
| **« La Criée »** | **Cinq articles statiques** du corpus, source « La Criée, journal étudiant de Tessaline » (`criee_enquete_ruban`, `criee_bonnet`, `criee_atelier_rentree`, `criee_lacets`, `criee_badges`, dont trois dans les fichiers `journal_*.md`), lus par BM25 (`rag.Base`). C'est la partie publique du corpus (L3 statique) | `corpus/`, `memoire_niveaux.py` (L3), mesures RAG de la Phase 3 | **Rien de ce qui se dit pendant un run ne devient un numéro de La Criée** : il n'y a pas de L3 dynamique. Aucun écran | Dépend des décisions D1, D3, D4 et D8 (en attente de M. Baroud) |
| **Mémoire L1–L4 (`memoire_niveaux.py`)** | Projection de ce qu'un agent pouvait lire, contrôle d'accès `lisible()`, provenance `run#seq` ou `corpus:id#passage`, audit des prompts | `test_memoire_niveaux` (37) ; 44 runs, 7 863 prompts, 84 651 éléments ; 8 fuites **plantées dans le test**, toutes détectées | **N'est pas importée par le moteur** (seulement par `rag_memoire.py` et `trace_decisions.py`). L2 et L3 sont **statiques** : aucune publication de portée « groupe » n'a jamais été écrite | Décision d'intégration (§9) |
| **Récupérateur candidat C1–C4 (`rag_memoire.py`)** | Hors ligne ; rejoue 7 863 contextes réels | `test_rag_memoire` (38) | Jamais montré à un modèle ; pertinence non mesurable (F2 non annoté) | Idem |
| **Trace des décisions (`trace_decisions.py`)** | Une trace par décision LLM, depuis le journal | `test_trace_decisions` (11) | Hors moteur, par conception : c'est le bon choix | Aucune |
| **Mémoire vive du moteur v1** | `monde.memoriser` (8 décisions, 30 échanges) ; `choisir_souvenirs` (4 récents, plus le plus ancien échange) ; `fil_visible` ; documents BM25 | `test_memoire`, `test_agents` ; prompts de référence identiques à l'octet | C'est la seule mémoire réellement utilisée dans les décisions | Toute intégration doit garder les prompts de référence identiques à l'octet |
| **Statistiques (`statistiques.py`)** | Bootstrap, permutations appariée et indépendante, Hedges, Cliff | `test_statistiques` (26) | — | Aucune |
| **Phase 4 (graphe, métriques, phénomènes, A/A, gel)** | Complète pour ce qu'elle annonce | Tests (44, 52, 40, 22, 10, 12) ; networkx (714) ; A/A final sur 43 mesures ; gel intact | La mission parle de « 39 mesures » : il y en a **43** depuis le gel, et les 39 communes sont identiques run par run | Vérification et rapport, sans changer le protocole |
| **Outils temporels déjà présents (base de P5)** | `reseaux.evolution` (fenêtres, Jaccard), `suivre_communautes` (appariement par recouvrement, seuil), `phenomenes.trajectoires`, `etat_au`, `diffusion`, `propagation_depuis`, `polarisation` par jour ; `experience.py` mesure le déclin après le pic ; `indicateurs.persistance` | Tests de la Phase 4 | Pas d'événements de communauté typés (naissance, fusion, scission, mort), pas de trajectoire d'agent, de relation ou d'information en un seul outil, pas d'indicateurs de stabilité ni de déclin définis | Phase 5 (§7) |
| **Docker** | `docker-compose.yml` (Kafka sans volume, profil colibri) ; fichiers de l'essai Windows | Docker 29.8.2 présent | Volume absent (réserve P2) | **Ne pas toucher** aux fichiers de l'essai Windows |
| **Qualité** | Tests en scripts autonomes (pas de pytest) ; non-régression `reference_phase2.py --comparer` | 36 fichiers ; aucune régression le 9/12 | Ni lint ni typage | Lint avec `python3 -m py_compile` et pyflakes dans un environnement jetable, sans l'ajouter au projet (§10 de la mission) |

---

## 3. Dépendances qui conditionnent la suite

1. **Le gel de Q1 et Q2 fige aussi des fichiers du moteur.** Parmi les 16 empreintes figurent `simuler.py`, `ephemere/monde_v2.py`, `regles_v2.py`, `boucle_v2.py`, `population_v2.py` et `reseau.py`. Toute modification de l'un d'eux, même sans effet sur le v2, change une empreinte : il faudrait alors un additif daté au gel, avant les runs. **Conséquence : la Phase 3, la Phase 5 et l'intégration doivent éviter ces fichiers.** Pour la mémoire, c'est possible en passant par `ephemere/agents_llm.py`, `ephemere/monde.py` et `config/tessaline.json`, qui ne sont pas gelés. C'est à vérifier précisément avant d'écrire du code.
2. **Toute intégration de la mémoire touche le moteur v1 LLM.** Elle doit être une variante **désactivée par défaut**, avec des prompts de référence identiques à l'octet (`test_memoire`, `reference_phase2`). L'activer crée une nouvelle condition expérimentale (D9 : nouvelle série), pas une amélioration de la référence.
3. **L2 et L3 dynamiques dépendent de décisions non prises** : D1 à D4 et D8 sont en attente de M. Baroud depuis novembre. Les implémenter maintenant, c'est choisir à sa place, même en variante désactivée.
4. **La Phase 5 dépend des données, pas du moteur.** Contraintes réelles :
   - les **groupes sont fixes** et le réseau `CONNAIT` est **statique** : il n'y a ni mobilité entre groupes, ni arrivée, ni départ d'agents. Seules les communautés d'**interactions**, calculées par fenêtre, peuvent naître, fusionner, se scinder ou disparaître ;
   - le **sens est nominal**, en 6 catégories : la « transformation d'une information » est mesurable comme un changement de catégorie le long d'une cascade, pas comme une déformation de texte ;
   - les textes libres n'existent que dans les **44 runs LLM v1**, et les perceptions n'y sont écrites que pour les agents LLM ;
   - en v2, les textes sont des gabarits : une analyse sémantique n'y mesurerait que le gabarit.
5. **La vérification de Godot ne peut pas se faire ici** : pas de binaire. Le client témoin reçoit exactement les mêmes messages que Godot ; c'est la meilleure preuve disponible sur cette machine, et elle ne remplace pas un essai visuel.
6. **Kafka réel** : Docker est disponible, donc les essais de bout en bout avec un broker dédié et jetable sont possibles, comme le 9/12. `integration_kafka_phase2.py` coupe le conteneur qu'on lui nomme : jamais `ephemere-kafka` ni celui de l'essai Windows.

---

## 4. Réserves de la Phase 2

| Réserve | Toujours pertinente ? | Risque réel | Correction nécessaire ? | Proposition |
|---|---|---|---|---|
| 1. Idempotence non provoquée isolément | Oui | Faible : la configuration est vérifiée, et aucun doublon n'a été observé sous coupure. Le cas « accusé perdu, puis renvoi » est géré par le broker, pas par notre code | Non dans le code | Test isolé de **notre** côté : producteur simulé qui perd l'accusé, puis vérification qu'un renvoi ne crée pas de seconde ligne dans le journal ni de seconde entrée dans `kafka.json`. Le comportement du broker reste documenté, pas testé |
| 2. Essais sur Mac, pas sur Windows | Oui | Moyen pour la démonstration : résolution IPv6 de `localhost` | Non (interdit de toucher l'environnement Windows) | Documenter la procédure et la commande de repli `--kafka 127.0.0.1:9092` |
| 3. Broker Windows sans volume | Oui | Un broker recréé est vide. Pas de perte de données : le journal fait foi et `republier` reconstitue le topic | Non (fichiers Docker de l'essai interdits) | Documenter ; garder la décision pour l'étudiante |
| 4. Ordre des offsets après republication | Oui, par construction | `verifier_kafka` appliqué à un topic republié signalerait un faux désordre | Garde-fou possible | `verifier_kafka` refuse ou signale un topic republié (marqueur de republication) ; à étudier, sans changer les verdicts des runs existants |

---

## 5. La Phase 3 à la lumière de la mission

- **Les « 8 fuites plantées » ne sont pas des défauts présents** : ce sont 8 fuites **volontairement construites** par le test pour prouver que l'audit sait en trouver. Il les trouve toutes. Le contrôle doit rester tel quel.
- **Les « 33 éléments sans provenance »** sont les injections D3 du 28/10, antérieures à l'enregistrement de leur texte. Ce sont des données historiques : elles ne se corrigent pas (`runs/` est protégé). Elles resteront comptées à part. Depuis l'étape P5 du chantier, les injections portent leur texte : un run nouveau n'en produit plus.
- **Sur les 11 tests demandés au §5.4 de la mission**, les accès autorisé et interdit, les fuites entre agents et entre groupes, la provenance manquante et le rejeu sont déjà couverts par `test_memoire_niveaux`, `test_rag_memoire` et `test_trace_decisions`. Il manque :
  - le souvenir contradictoire, aujourd'hui seulement marqué « remplacé », sans test dédié ;
  - le souvenir obsolète (marque « ancien ») ;
  - la récupération sans résultat et avec plusieurs résultats, pour lesquelles il faut vérifier la couverture ;
  - l'indisponibilité du composant mémoire, qui n'a pas de sens tant que la mémoire n'est pas dans le moteur.
- **La distinction demandée** (observé, rapporté, individuel, collectif, public, inconnu) existe en partie. La « nature » des éléments distingue déjà le vécu, l'appris d'un autre, le public et l'observateur. « Collectif » et « non vérifié » manquent, faute de L2 dynamique.

---

## 6. Phase 4 : ce qui reste à vérifier

Le travail est pour l'essentiel fait et figé. Il reste à vérifier, sans rien changer au protocole :
- les définitions de chaque indicateur primaire contre le code (`METRIQUES_RESEAUX.md`, `PHENOMENES_EMERGENTS.md`) ;
- que la chaîne ne modifie aucune source, en recalculant les SHA-256 avant et après une analyse ;
- les mesures constantes ou rarement définies (8 dans l'A/A) ;
- un rapport de vérification.

**Point déjà relevé, sans conséquence sur le gel :** `assortativite_sens_finale` (Q1) est calculée sur le graphe que la manipulation modifie. C'est déclaré dans le protocole.

---

## 7. Phase 5 : ce qui est réellement mesurable

Dans ce projet, la Phase 5 est définie (`architecture_cible.md` §E) comme « transformation et déclin **de la mode** ». Il s'agit de distinguer l'oubli, le déclin et la transformation, sans jamais présenter l'effet d'une règle comme une émergence, et de suivre les trajectoires du sens. La mission l'élargit au déclin **social**. Voici ce que les données permettent :

| Demande de la mission | Mesurable ? | Sur quelles données | Remarque |
|---|---|---|---|
| Naissance, fusion, scission et disparition de communautés | Oui | Communautés d'interactions par fenêtre (v1 LLM, v2) | Pas les groupes, qui sont fixes |
| Taille et cohésion des communautés | Oui | Idem | Cohésion : densité interne, conductance |
| Groupes minoritaires | Oui, en partie | Sens minoritaire par groupe, petites communautés | |
| Mobilité des agents | Oui, **entre communautés d'interactions** | Idem | Jamais entre groupes : impossible dans le modèle |
| Opinions : convergence, divergence, polarisation, changements brusques, persistance, abandon | Oui | `decision.*` (sens nominal) | Accord = même catégorie, jamais une similarité de texte |
| Origine, transmission, reprises et disparition d'une information | Oui | v2 : `decision.v2.sources` ; v1 : perceptions des LLM | Attribution du moteur en v2 ; association temporelle en v1 |
| Transformation et déformation d'une information | Oui en v2 et en v1, comme **changement de catégorie** le long de la cascade | Catégorie du contenu transmis et catégorie adoptée | La déformation de texte demanderait une analyse sémantique (non justifiée, §7.6) |
| Persistance dans les mémoires | Oui, en v1 : présence dans les souvenirs des prompts suivants | `perception.v1.souvenirs` | En v2, aucun prompt |
| Stabilité et déclin : cohésion, perte de relations, isolement, concentration de l'influence, baisse des interactions, instabilité | Oui | Graphes d'interactions par fenêtre | Une baisse d'activité n'est pas un déclin social : il faut des indicateurs séparés, jamais un score unique |
| Trajectoires d'un agent, d'un groupe, d'une communauté, d'une information, d'une relation, d'un phénomène | Oui | Projection de la Phase 4 | Un outil de lecture déterministe |
| Embeddings et NLP | **Non justifié aujourd'hui** | 44 runs LLM ; sens nominal ; textes v2 en gabarits | Coût, variance, modèle supplémentaire ; aucun besoin démontré |

**Principe proposé :** la Phase 5 est **un module d'analyse** (lecture de la projection de la Phase 4, aucune modification du moteur), avec 10 jeux synthétiques contrôlés et des définitions écrites avant le code. C'est sans risque pour le gel.

---

## 8. Plan d'exécution priorisé

| Ordre | Étape | Contenu | Fichiers touchés | Risque pour le gel ou les données |
|---|---|---|---|---|
| 1 | B — P2 | Test isolé d'idempotence de notre côté ; garde-fou de `verifier_kafka` sur topic republié (à confirmer) ; `documentation/integration/FINALISATION_P2.md` (classement existant) | Nouveau test ; `verifier_kafka.py` éventuellement ; un document | Nul (fichiers non gelés) |
| 2 | D — P4 | Vérification des définitions, des empreintes et de la non-modification des sources ; rapport `documentation/phase4/VERIFICATION_P4.md` | Un document, éventuellement un test | Nul ; aucun run |
| 3 | E — P5 | `transformation.py` (événements de communauté, stabilité et déclin, trajectoires, cascades et transformations de catégorie) ; `tests/synthetiques_phase5.py` (10 scénarios, plus des contrôles négatifs) ; `tests/test_transformation.py` ; `documentation/phase5/` | Nouveaux fichiers seulement | Nul |
| 4 | C — P3 | Selon la décision 1 (§9) : tests manquants (contradiction, obsolescence, aucun résultat, plusieurs résultats) ; éventuellement le constructeur de contexte et la variante désactivée dans `agents_llm.py` ; documentation et diagrammes | Selon la décision | Nul si on évite les 16 fichiers ; sinon additif au gel |
| 5 | F — Intégration | Scénario de bout en bout **v1 à règles** avec un broker jetable dédié : simulateur `--kafka`, pont, client témoin, commande « Relais massif » envoyée comme Godot, `injection.v1`, narratrice en rejeu (modèle simulé), rejeu et cohérence ; scénarios de panne (Kafka coupé, pont interrompu, réponse LLM invalide simulée, événement invalide) | Nouveau script `tests/integration_bout_en_bout.py` (pas un `test_*`, car il démarre un conteneur) | Runs écrits dans un dossier temporaire, jamais dans `runs/` |
| 6 | G — Validation | Suite complète, `reference_phase2 --comparer` (rapport dans un nouveau fichier), empreintes du gel, lint jetable, bilan et matrice des fonctionnalités | Documents | Nul |

J'ai placé P4 et P5 **avant** P3 : ils ne dépendent d'aucune décision en attente, alors que P3 dépend de la décision 1.

---

## 9. Décisions à prendre avant de modifier le code

1. **Mémoire dans le moteur (Phase 3).**
   - (a) Garder la mémoire hors du moteur, ajouter les tests manquants et un constructeur de contexte utilisé seulement en rejeu.
   - (b) Variante désactivée par défaut dans `agents_llm.py`, activée par `config/tessaline.json`, sans toucher `simuler.py` (à vérifier), avec des prompts de référence identiques à l'octet.
   - (c) Idem, mais avec une option dans `simuler.py`, ce qui impose un additif au gel.

   **Recommandation : (a) maintenant, (b) seulement si une série mémoire est prévue.** Une variante qu'aucune série n'utilise ajoute du risque sans résultat, et la soutenance est le 18/12.
2. **L2 et L3 dynamiques** (numéros de La Criée, comptes rendus de groupe).
   - Attendre D1 à D4 ;
   - ou les implémenter selon les propositions en attente (secrétaire de groupe déterministe, Criée tous les 3 jours), en variante désactivée.

   **Recommandation : attendre**, car ce sont des choix scientifiques de l'encadrant.
3. **Écrans « Journal » et « La Criée ».** Ils n'existent pas. Les créer relève de la refonte visuelle (hors du périmètre). **Recommandation :** ne rien créer dans Godot. Vérifier ce qui existe (fil, récit, inspection) et, si utile, exposer dans le message du pont les données dont ces écrans auront besoin, avec un test.
4. **Injections en v2.** Les rendre lisibles par le v2 modifierait `simuler.py` et `boucle_v2.py`, deux fichiers gelés. **Recommandation : non.** Prouver « Relais massif » de bout en bout en v1, et documenter que le v2 l'ignore.
5. **Périmètre de la Phase 5.** Module d'analyse seul, centré sur la transformation et le déclin de la mode et des structures d'interaction, sans embeddings. **Recommandation : oui.**

---

## 10. Ce que cet audit n'a pas pu vérifier

- L'affichage réel dans Godot (pas de binaire sur la machine).
- La machine Windows RTX 5090 (interdite).
- Un vrai modèle LLM. Ollama n'a pas été appelé pendant l'audit, et ne le sera que si une étape l'exige et si tu l'autorises.
