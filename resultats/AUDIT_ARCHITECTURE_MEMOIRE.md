# Audit de l'architecture mémoire d'ÉPHÉMÈRE (10 novembre 2026)

**Nature du document.** Audit et proposition d'architecture. Aucun code, aucune configuration expérimentale et aucun journal n'ont été modifiés. Aucune expérience n'a été lancée. Toutes les affirmations sur l'existant viennent de la lecture du code de la branche `rendu-realiste` (commit `62e661e`) et des journaux de `runs/`. Ce qui n'a pas pu être vérifié est signalé par **[non vérifiable]**.

**Conclusion courte.**
- **Seuls deux des quatre niveaux existent vraiment comme mémoire.**
  - **L1 (individuel) existe.** C'est une liste en mémoire vive, plafonnée, sans consolidation.
  - **L4 (observateur) existe.** Ce sont le journal JSONL, Kafka et les narrations, étanches aux agents et testés comme tels.
- **L3 (collectif public) existe à moitié.** Il y a un fil de publications en mémoire vive et un corpus *statique* de La Criée. Rien de ce qui se dit pendant le run ne devient un document public durable.
- **L2 (groupe) n'existe pas comme mémoire.** Il n'y a que des chartes statiques réservées à un groupe et un filtre de portée « groupe » qu'aucun producteur n'utilise.
- **Les volumes sont minuscules.** Un run de référence fait 462 décisions et 104 publications, le corpus 9 documents (25 passages), et les 230 journaux pèsent 102 Mo au total.
- **Aucun besoin démontré aujourd'hui ne justifie PostgreSQL ni pgvector.** Je propose de garder le journal JSONL comme seule source de vérité, et de construire les niveaux L1 à L3 comme des **projections** recalculables depuis les événements. Une base (SQLite) ne viendrait qu'en index dérivé, si un besoin de requêtes inter-runs se confirme.

---

## 1. État des lieux de l'existant

### 1.1 Composants et fichiers

| Composant | Fichier, fonctions | Rôle mémoire |
|---|---|---|
| Mémoire individuelle | `ephemere/monde.py` : `memoriser()`, `MAX_DECISIONS = 8`, `MAX_ECHANGES = 30` | Ajout d'un souvenir et élagage par genre (premier entré, premier sorti) |
| Écriture des souvenirs de décision | `simuler.py` : `appliquer()` | Après chaque décision : `genre: "decision"`, `fait`, `raison`, `categorie` |
| Écriture des souvenirs d'échange | `Monde.adresser()` (v1), `MondeV2.adresser()` (v2, avec `source: m…`), `ephemere/dialogue.py` : `Dialogue.mener()` (répliques) | Un message privé reçu entre dans la mémoire du destinataire |
| Sélection injectée | `ephemere/agents_llm.py` : `choisir_souvenirs()` (les 4 plus récents, plus le plus ancien échange), `souvenirs()` (mise en forme, variante `--memoire-sens`) | Ce que le modèle voit de sa mémoire |
| Fil public | `Monde.fil` (liste en mémoire vive), `publier()`, `fil_visible()` (les nouveaux messages depuis `vu_jusqu_a`, 6 au plus), `marquer_lu()` | Publications des agents et injections de la scène |
| Canaux v2 | `ephemere/monde_v2.py` : `observer()`, `boites` (messages privés), identifiants `o…`, `m…`, `p…`, `AccesInterdit` | Perception traçable par identifiant. Le modèle v2 ne tourne qu'avec des agents à règles (`bilan.v1` à 0 appel dans `executer_v2`) |
| Base documentaire (RAG) | `ephemere/rag.py` : `Base` (BM25 écrit à la main), `chercher(requete, jour, groupe, k=3, score_minimum=0.5)`, filtres `existe_au_jour` et `lisible_par` | Corpus de Tessaline : 9 documents `corpus/*.md` (hors `00_README.md`), 25 passages |
| Requête documentaire | `agents_llm.requete_de()` : l'angle du profil plus son état (`porter garder` ou `refuser abandonner`) | La requête **ne dépend pas** de la situation vécue ni des souvenirs |
| La Criée | `corpus/criee_*.md`, `journal_*.md` : 5 articles `groupes: tous`, de `jour: -400` à `jour: 9` | Seule source « collective » documentaire. **Écrite à la main avant le run, jamais pendant** |
| Chartes de groupe | `corpus/charte_atelier.md`, `charte_humour.md`, `charte_sportive.md` (`groupes: <un groupe>`, `jour: -600`) | Seul contenu réservé à un groupe |
| Contrat d'événements | `ephemere/contrat.py` (version 1.10.0) | Schémas versionnés : `perception.v1/v2`, `recuperation.v1`, `publication.v1/v2`, `replique.v1`, `decision.v1/v2`, `ombre.v1`, `narration.v1`, … |
| Journal | `ephemere/journal.py` : `Journal.ecrire()`, `lire()`, `identifiant()` → `run#seq` | Source de vérité. Rejette les schémas d'observateur |
| Kafka | `ephemere/bus.py` (topic `ephemere.evenements`, clé = nom du run, `acks="all"`), `ephemere/commandes.py` (topic `ephemere.commandes`) | Copie temps réel du journal, et voie d'injection depuis la scène |
| Narratrice | `narratrice.py`, `ephemere/narration.py` → `runs/<run>.narration.jsonl` | Observateur externe. Lit le journal, n'écrit que son propre fichier |
| Pont et Godot | `pont.py`, `godot/main.gd` | Affichent les événements et les narrations, renvoient des injections |
| Audit hors ligne | `audit_memoire.py` | Reconstruit L1 depuis le journal : 100 % des souvenirs injectés retrouvés sur 1 310 décisions (`resultats/MEMOIRE.md`) |
| Expériences | `experience.py` (`CONFIGURATIONS["llm_reference"]`), `experience_memoire.py` (gel : `resultats/memoire_gel.json`) | Les configurations dont dépend la comparabilité |

### 1.2 Ce que le journal garde de la mémoire

- **La mémoire L1 n'est pas journalisée comme telle.** Seuls les souvenirs *injectés* le sont, dans `perception.v1.souvenirs` : `genre`, `t_sim`, `fait`. La raison n'y figure pas ; elle est dans `decision.v1`.
- **L1 est malgré tout entièrement reconstructible**, en rejouant `memoriser()` sur les `decision.v1` et les `publication.v1` de portée `personne` (démontré par `audit_memoire.py`).
- **Les documents retrouvés sont tracés** dans `recuperation.v1` (identifiant, numéro de passage, jour, score) et dans `perception.v1.documents`.
- **Exemple réel** (`exp_reference_llm_reference_01`, graine 100) : 462 `decision.v1`, 212 `perception.v1`, 212 `recuperation.v1`, 424 `ombre.v1`, 104 `publication.v1`, 26 `indicateurs.v1`.

---

## 2. Cartographie des quatre niveaux

### L1 : mémoire individuelle

| Rubrique | Existant vérifié |
|---|---|
| Informations | Souvenirs de décision (« j'ai décidé de porter / ne pas porter », raison, catégorie) et souvenirs d'échange (« X m'a dit : "…" »). L'état courant de l'agent (`porte`, `categorie`, `sens`, `minutes_porte`, `vu_jusqu_a`) relève de l'état, pas de la mémoire |
| Format | `list[dict]` dans `agent["memoire"]`. Champ `source` (identifiant `m…`) seulement en v2 |
| Stockage | Mémoire vive du simulateur. Persistance indirecte par le journal (reconstruction) |
| Conservation | La durée du run. Au plus 8 décisions et 30 échanges : les plus anciens sont éliminés |
| Mise à jour | À chaque décision de l'agent (environ 1 par jour, les pionnières une sur deux) et à chaque message privé reçu |
| Écriture | Le simulateur (`appliquer`) et le monde (`adresser`), au nom d'un autre agent pour les échanges |
| Lecture | Seul le décideur LLM de l'agent concerné (`_consigne`). Les agents à règles ne la lisent pas |
| Récupération | Aucune recherche : récence (4) plus le plus ancien échange épinglé. Pas de pertinence, pas d'oubli progressif |
| Limites | 91 % de souvenirs de décision, presque identiques d'un jour à l'autre. Le plus ancien échange reste épinglé jusqu'à la fin. Le sens de la veille n'est pas affiché (sauf avec `--memoire-sens`). En v1, un échange ne porte pas l'identifiant de son message source. Aucune consolidation |

### L2 : mémoire de groupe

| Rubrique | Existant vérifié |
|---|---|
| Informations | Les trois chartes associatives, statiques. Aucune information produite pendant le run |
| Format | Markdown avec en-tête `--- groupes: <groupe>` |
| Stockage | `corpus/`, chargé en mémoire vive au lancement (`Base`) |
| Conservation | Permanente, sans changement |
| Mise à jour | Jamais pendant un run |
| Écriture | Les auteurs du projet, hors simulation |
| Lecture | Les membres du groupe, via BM25 (`lisible_par`) |
| Récupération | BM25, k = 3, un passage par document |
| Limites | **Pas de mémoire de groupe dynamique.** `fil_visible()` accepte bien `portee == agent["groupe"]`, mais **aucun producteur n'écrit avec cette portée** : `simuler.py` écrit `campus` ou `personne`, et les injections écrivent `campus`. La perception « de groupe » de la v1 (`porteurs_du_groupe`) est un agrégat calculé sur l'état, pas une mémoire |

### L3 : mémoire collective publique

| Rubrique | Existant vérifié |
|---|---|
| Informations | (a) Fil des publications des agents et des injections de la scène. (b) Articles de La Criée et règlement, statiques. (c) En v1, l'agrégat « N étudiants sur M le portent, tendance » |
| Format | (a) `dict` dans `Monde.fil` ; (b) Markdown ; (c) chaîne calculée |
| Stockage | (a) Mémoire vive, trace `publication.v1` dans le journal ; (b) `corpus/` |
| Conservation | (a) Tout le run, mais chaque agent ne voit que les messages **nouveaux depuis son dernier passage**, 6 au plus : un message non lu à temps est perdu pour lui. (b) Permanente |
| Mise à jour | (a) À chaque publication ; (b) jamais, sauf l'enquête (`jour: 9`), seule disponibilité différée, à la journée près |
| Écriture | (a) Les agents et la scène (`commandes.py`) ; (b) les auteurs du projet |
| Lecture | Tous les agents, sauf en configuration cloisonnée |
| Récupération | (a) Chronologique ; (b) BM25 avec filtre temporel (`jour <= jour courant`) |
| Limites | **Rien de ce qui est dit pendant le run ne devient un document de La Criée.** Le fil n'est ni indexé ni résumé. La disponibilité se règle à la journée près. L'agrégat v1 donne aux agents une mesure globale, interdite en v2 (`AccesInterdit`) |

### L4 : mémoire de l'observateur

| Rubrique | Existant vérifié |
|---|---|
| Informations | Tous les événements conformes (`runs/<run>.jsonl`), les rejets (`.rejets.jsonl`), les narrations (`.narration.jsonl`), les traces d'intégration (`.direct`, `.godot`, `.traitement`, `.scene_temoin`), les analyses (`resultats/`) |
| Format | JSONL, schémas versionnés, identifiant stable `run#seq` |
| Stockage | Fichiers `runs/`, et le topic Kafka `ephemere.evenements` (copie) |
| Conservation | Fichiers : permanents (seuls les `exp_*` et `demo_*` sont versionnés, `.gitignore`). Kafka : aucun volume dans `docker-compose.yml`, donc le topic est perdu si le conteneur est supprimé ; rétention par défaut du broker **[non vérifiable : la configuration effective du broker n'a pas été relevée]** |
| Mise à jour | À chaque événement (avec `flush`) |
| Écriture | Journal : le simulateur seul. Narration : la narratrice seule |
| Lecture | Analyses, narratrice, pont, Godot. **Jamais les agents** |
| Récupération | Lecture séquentielle (`journal.lire`), rejeu (`rejeu_integration.py`), relecture du topic (`pont.py --depuis-debut`) |
| Limites | Pas d'index : toute requête relit les fichiers. L'en-tête `run.v2` nomme le corpus (`"corpus": "corpus"`) **sans son empreinte** : un document modifié ne se détecte pas depuis le journal |

---

## 3. Tableau des lacunes

| # | Niveau | Lacune | Gravité pour la demande | Preuve |
|---|---|---|---|---|
| G1 | L2 | Aucune mémoire de groupe produite pendant le run | Bloquante | Aucun `portee=<groupe>` écrit (recherche dans `ephemere/*.py` et `simuler.py`) |
| G2 | L3 | Aucune consolidation du fil en documents publics (La Criée ne publie pas pendant le run) | Bloquante | Corpus chargé une fois (`Base.__init__`) |
| G3 | L1 | Pas de consolidation ni d'oubli progressif, seulement des plafonds | Forte | `memoriser()` |
| G4 | L1 | Récupération par récence seulement ; requête documentaire indépendante de la situation | Forte | `choisir_souvenirs()`, `requete_de()` |
| G5 | Tous | Contrôle d'accès dispersé en plusieurs endroits (`lisible_par`, `existe_au_jour`, `fil_visible`, `voisins`, `AccesInterdit`) | Moyenne | Lecture du code |
| G6 | L2, L3 | Disponibilité à la journée près ; aucun délai de publication paramétrable | Moyenne | `existe_au_jour`, `controler_c6` (« un document vaut pour toute sa journée ») |
| G7 | L1 | En v1, un souvenir d'échange ne cite pas son événement source | Moyenne | `Monde.adresser()` (v1) n'a pas `source` ; `MondeV2.adresser()` l'a |
| G8 | L1 | `perception.v1` ne cite pas les souvenirs par `run#seq`, mais par `t_sim` et texte | Moyenne | Exemple de `perception.v1` |
| G9 | L4 | Empreinte du corpus absente de l'en-tête de run | Faible à moyenne | En-tête `run.v2` |
| G10 | L4 | Topic Kafka non persistant | Faible (le fichier fait foi) | `docker-compose.yml` |
| G11 | L3 | Les agents v1 lisent un agrégat global (taux d'adoption, tendance) | À trancher (voir partie 6) | `_consigne()`, champ `campus` |

---

## 4. Analyse des technologies de stockage

**Besoins réels mesurés.**
- Moins de 1 100 événements et de 110 publications par run de 25 jours.
- Au plus 38 souvenirs par agent, 25 passages de corpus.
- Un seul processus écrivain, aucune concurrence d'écriture.
- Exigence forte de rejeu à l'identique et de traçabilité `run#seq`.
- Aucun besoin de partage multi-utilisateur.

| Technologie | Problème résolu | Niveau candidat | Avantages | Inconvénients et risques | Coût d'intégration | Traçabilité et rejeu |
|---|---|---|---|---|---|---|
| **Journal JSONL (existant)** | Source de vérité ordonnée, rejouable | L4, et source de L1 à L3 | Déjà là, testé, lisible, versionné | Pas d'index ; requêtes inter-runs lentes (relecture) | Nul | Excellents : `run#seq`, rejeu sans modèle |
| **Kafka (existant)** | Diffusion en temps réel vers le pont et Godot | L4 (transport) | Ordre garanti par run, découplage | Ce n'est pas un stockage de mémoire. Non persistant ici. Dépendance forte pour un gain nul en mémoire | Nul | Bons, mais seulement en double du fichier |
| **Mémoire vive (existant)** | État courant, sélection pour le prompt | L1, L2, L3 actifs pendant le run | Déterministe, rapide, aucun service | Perdue en fin de run, donc il faut la reconstruire depuis le journal | Nul | Bons **si** chaque élément porte son `run#seq` source (lacunes G7 et G8) |
| **Documentaire JSON/JSONL** | Documents L2 et L3 produits pendant le run (articles, comptes rendus de groupe) | L2, L3 | Même format que le reste, aucun nouveau service | Il faut un schéma (`document.v1`) et une règle de disponibilité | Faible | Bons, si le document est un **événement du journal** et non un fichier à part |
| **SQLite** | Requêtes structurées (qui a lu quoi, inter-runs) | L4 (index dérivé) | Un fichier, bibliothèque standard Python, aucun serveur | Risque de double vérité si on y écrit en direct | Faible (index reconstruit depuis JSONL) | Bons, si la base est **jetable** et reconstruite |
| **PostgreSQL** | Concurrence, multi-utilisateur, gros volumes | Aucun aujourd'hui | Robuste, base pour pgvector | Serveur à opérer, migrations, état hors du journal ; disproportionné pour moins de 1 Mo par run | Moyen à élevé | Moyens : il faut journaliser chaque écriture pour garder le rejeu |
| **pgvector, ou vecteurs indépendants** | Recherche sémantique sur du texte libre volumineux | L1 (souvenirs), L3 (fil) si le volume dépassait ce qu'un prompt contient | Rapproche des paraphrases que BM25 rate | Ajoute un modèle d'embeddings, donc une nouvelle source de variance à épingler (version, quantification). Résultats moins explicables que BM25, choix déjà argumenté dans `rag.py` et le README. Sur 38 souvenirs, une recherche n'a guère d'objet : on peut tout trier | Moyen (modèle, index, épinglage) | Possibles seulement si l'empreinte du modèle d'embeddings et les scores sont journalisés |

**Recommandation conditionnelle.** Aucune technologie nouvelle n'est nécessaire pour les quatre niveaux tels que proposés ci-dessous.
- **SQLite** ne se justifie que si une requête d'analyse inter-runs devient trop lente sur les JSONL **[non mesuré : aucune requête d'analyse n'a été chronométrée]**.
- **Un index vectoriel** ne se justifie que si une expérience montre que BM25 rate des souvenirs ou documents pertinents. Cela demande un jeu de jugements de pertinence, comme celui de F2 (`runs/*.f2.csv`), étendu à la mémoire. Ce test n'existe pas aujourd'hui.

---

## 5. Architecture cible proposée

### 5.1 Principe

**Une seule source de vérité, le journal du monde. Les mémoires L1 à L3 sont des projections de ce journal.**
- Toute écriture en mémoire est un **événement**.
- Chaque élément d'une projection porte l'identifiant `run#seq` de l'événement qui l'a créé.
- Les index (BM25 aujourd'hui, éventuellement SQLite ou vecteurs demain) sont **dérivés**. On peut les jeter et les reconstruire.
- L4 est à part : il **contient** le journal, mais aucune projection agent ne le lit.

### 5.2 Schéma

```
                         ┌──────────────────────── MONDE (simulateur) ────────────────────────┐
                         │                                                                     │
  Agents LLM / règles ──►│  décision, publication, message privé, réplique                     │
                         │        │                                                            │
                         │        ▼  (1) écrire = émettre un événement                          │
                         │  ┌──────────────┐   seq   ┌──────────────────────────────┐          │
  Corpus initial ───────►│  │ Journal.ecrire├────────►│ runs/<run>.jsonl  (VÉRITÉ)   │──► Kafka │──► pont ──► Godot
  (avec empreinte)       │  └──────┬───────┘         └──────────────────────────────┘ (copie) │      ▲
                         │         │ (2) appliquer l'événement aux projections               │      │ injection.v1
                         │         ▼                                                          │      │ (source tracée)
                         │  ┌───────────────── PROJECTIONS (mémoire vive) ─────────────────┐ │◄─────┘
                         │  │ L1 mémoire de l'agent     : souvenirs {source: run#seq}      │ │
                         │  │ L2 mémoire du groupe      : documents de groupe {dispo_t}    │ │
                         │  │ L3 mémoire publique       : fil + documents La Criée {dispo_t}│ │
                         │  └───────────────┬──────────────────────────────────────────────┘ │
                         │                  │ (3) index dérivés : BM25 (existant), …         │
                         │                  ▼                                                │
                         │  ┌───────── ACCÈS (un seul module) ─────────┐                     │
                         │  │ lisible(lecteur, élément, t_sim)          │──► prompt de l'agent│
                         │  │  temps : dispo_t <= t_sim                 │    + perception     │
                         │  │  portée : soi / groupe / public           │    (cite run#seq)   │
                         │  │  réseau et cloisonnement                  │                     │
                         │  └───────────────────────────────────────────┘                     │
                         └─────────────────────────────────────────────────────────────────────┘

  ─────────────── frontière étanche (aucun import, aucun fichier lu par le monde) ───────────────

  L4 OBSERVATEUR : narratrice.py → runs/<run>.narration.jsonl ; analyses ; index SQLite facultatif
                   (lit le journal, n'écrit jamais dans le journal ni dans les projections)
```

### 5.3 Flux d'écriture

1. **L1.**
   - La décision d'un agent produit `decision.v1` ; un message privé produit `publication.v1` (portée `personne`) ou `replique.v1`.
   - La projection L1 ajoute le souvenir avec `source = run#seq`.
   - La source est **connue au moment de l'écriture**, puisque `Journal.ecrire()` renvoie l'événement et son `seq`.
2. **L2 (nouveau).** Deux producteurs possibles, **à trancher** (partie 6) :
   - (a) **les agents eux-mêmes**, avec une publication de portée `<groupe>`, dont le filtre existe déjà en lecture ;
   - (b) **une consolidation par règles** : en fin de journée, un compte rendu du groupe (qui porte, quels sens ont été dits, avec les identifiants sources), émis comme `document.v1 {portee: groupe, dispo_t: t + délai}`.
3. **L3 (nouveau).** La Criée publie pendant le run un `document.v1 {portee: public, dispo_t}` construit **depuis les seuls événements publics** (publications, injections), jamais depuis L4.
   - Son auteur est une **règle** ou un **agent journaliste** du monde, jamais la narratrice.
4. **L4.** Rien ne change : le journal, la narration et Kafka restent tels quels.

### 5.4 Flux de lecture

- **Un seul point d'accès**, `acces.lisible(lecteur, element, t_sim)`, remplace les filtres dispersés (lacune G5).
- Il ne fait que **regrouper** les règles existantes, sans en changer le comportement, ce que vérifie un test d'identité des prompts. Règles :
  - **temps :** `dispo_t <= t_sim` (à la minute pour les nouveaux documents ; au jour pour le corpus initial, comme aujourd'hui) ;
  - **portée :** `soi` (L1 du lecteur), `groupe` (même groupe), `public` ;
  - **réseau :** voisins et cloisonnement (v2, configuration cloisonnée).
- La `perception` journalise ce qui a été rendu lisible, **avec les `run#seq`** (lacune G8).

### 5.5 Indexation

- **BM25** sur le corpus, et sur les documents L2 et L3 produits pendant le run. L'index est reconstruit, ou incrémenté, à partir des `document.v1`.
- **Pas d'index sur L1** tant qu'il compte moins de 40 éléments : on trie par règle explicite.
- **Index d'analyse L4 facultatif** (SQLite), reconstruit depuis les JSONL, jamais écrit en direct.

### 5.6 Consolidation et oubli (règles proposées, toutes paramétrées et désactivées par défaut)

| Niveau | Consolidation | Oubli |
|---|---|---|
| L1 | Fusion des souvenirs de décision consécutifs identiques (« du J3 au J7, j'ai porté le ruban ») **par règle**, sans modèle | Plafonds actuels (8 et 30) ; option : fin de l'épinglage du plus ancien échange après N jours |
| L2 | Compte rendu quotidien par groupe (règle), sources citées | Fenêtre glissante de N jours |
| L3 | Article de La Criée tous les K jours, à partir du fil public | Le fil visible reste limité aux nouveaux messages ; les articles restent consultables par BM25 |
| L4 | Aucune (tout est gardé) | Aucun |

**Pourquoi aucune consolidation par LLM n'est proposée.** Un résumé produit par un modèle introduit du texte non vérifié dans la mémoire des agents, et il coûte des appels. La narratrice montre ce qu'il faut pour rendre un tel texte vérifiable : des constats calculés, un validateur, des sources `run#seq`. Si l'encadrant le souhaite, ce serait une variante expérimentale explicite, jamais la configuration de référence.

### 5.7 Liens entre événements, documents et embeddings

```
événement (run#seq) ──crée──► élément de projection {source: run#seq}
                      └─────► document.v1 {sources: [run#seq…], dispo_t, portee, empreinte_texte}
document ──indexé──► BM25 (dérivé)  [ou embedding {document, empreinte_modele} : dérivé, facultatif]
récupération ──journalisée──► recuperation.v1 {resultats: [{id, source, score}]}
```

Un index n'est jamais une source. Toute réponse retrouvée remonte, via le document, à ses événements sources.

---

## 6. Préservation de la validité scientifique

| Garantie demandée | État actuel | Preuve | Risque dans l'architecture cible |
|---|---|---|---|
| **L4 inaccessible aux agents** | Vérifiée | Le simulateur n'importe ni `narration` ni `narratrice`, et n'ouvre pas les fichiers de narration (`tests/test_narratrice.py`, parties 1 et 3). `Journal` refuse `narratrice.v1` et `narration.v1` (partie 2). Aucun agent ne lit le journal | Un index SQLite ou une « mémoire collective » qui indexerait `runs/` casserait cette garantie. Le test de la partie 1 l'attraperait s'il est étendu aux nouveaux modules |
| **Réserve** | L'agrégat v1 (« N sur M le portent, tendance ») est calculé sur l'état du monde, comme les indicateurs de l'observateur | `_consigne()`, champ `campus` | Ce n'est pas une lecture de L4, mais c'est une information d'observateur donnée aux agents. **Décision D6** |
| **La narratrice n'écrit pas dans les mémoires** | Vérifiée structurellement | Elle n'écrit que `<run>.narration.jsonl` ; elle refuse d'écrire dans le journal observé (test, partie 2) | **Voie indirecte :** la narration est affichée dans Godot, et un humain peut ensuite injecter un message dans le fil (`commandes.py`). C'est tracé (`injection.v1`, `source`), mais à encadrer par une règle de protocole (D7) |
| **Délais de disponibilité L2 et L3** | Pour le corpus seulement, à la journée près | `existe_au_jour`, `controler_c6` | Les nouveaux documents doivent porter `dispo_t`, et `controler_c6` doit les compter |
| **Traçabilité jusqu'aux événements sources** | Partielle | Documents : identifiant et passage. Échanges v2 : `source`. Échanges v1 : aucune source. Souvenirs dans `perception.v1` : pas de `run#seq`. Corpus sans empreinte dans l'en-tête | Corrigée dans la cible par `source: run#seq` partout. Cela demande **de nouvelles versions de schéma** (`perception.v3`, `document.v1`) : ajouts seuls, comme le veut `contrat.py` |
| **Expériences de référence et expérience mémoire non modifiées** | Vérifiée aujourd'hui | `git diff` vide sur les journaux `exp_reference_*` et `exp_memoire_*` ; empreintes de gel contrôlées par `experience_memoire.verifier_gel()` | Voir ci-dessous |

**Note sur les dates de fichiers.** `runs/exp_reference_llm_reference_01.jsonl` porte une date de modification du 10 novembre. Son contenu est identique au commit `62bf917` (git ne voit aucune différence). La date vient du changement de branche pendant la fusion. Les empreintes SHA-256 de `memoire_gel.json` portent sur le contenu : **[non vérifié ici : `--controler` n'a pas été lancé, pour ne rien exécuter de l'expérience]**.

**Ce que toute évolution doit laisser intact, sous peine de casser la comparabilité avec A100 à A105 et E :**
- le gabarit `CONSIGNE` (empreinte `ceb1fc47a4f9`, contrôlée) ;
- `choisir_souvenirs()`, `souvenirs()`, `memoriser()` et ses plafonds ;
- `requete_de()`, `rag.Base` et ses paramètres (K1, B, k, `score_minimum`) ;
- le contenu de `corpus/` ;
- `fil_visible()` (limite de 6) ;
- `experience.CONFIGURATIONS["llm_reference"]`.

**Seul le gabarit a une empreinte contrôlée au lancement.** Les autres éléments ne sont protégés que par `tests/test_memoire.py` (identité des prompts sur un scénario simulé). Toute nouveauté doit donc être **désactivée par défaut**, et ce test doit rester vert à l'octet près. C'est la méthode déjà suivie pour `--memoire-sens` et pour les ombres.

---

## 7. Plan d'intégration progressif

Chaque étape s'arrête sur un critère vérifiable. Aucune ne touche la référence tant qu'elle n'est pas activée par une option.

| Priorité | Étape | Contenu | Coût modèle | Critère d'arrêt |
|---|---|---|---|---|
| P0 | **Attendre la fin de l'expérience mémoire** | Pas de modification du moteur pendant les 14 runs restants | 0 | Analyse A/E rendue |
| P1 | Traçabilité (G7, G8, G9) | `source: run#seq` dans chaque souvenir ; `perception.v3` avec identifiants ; empreinte du corpus dans `run.v2` (champ ajouté, facultatif) | 0 | `test_memoire` : prompts identiques à l'octet ; `audit_memoire.py` redonne 100 % ; anciens journaux toujours lisibles |
| P1 | Module d'accès unique (G5) | `acces.lisible()` regroupe les filtres existants, sans en changer le comportement | 0 | Identité des prompts et des mondes sur le scénario simulé et sur `demo_fumee` rejoué |
| P2 | Schéma `document.v1` et disponibilité à la minute (G6) | Ajout au contrat ; `controler_c6` compte les nouveaux documents | 0 | Test : un document à `dispo_t` = J5 12:00 est invisible à J5 11:59 et visible à J5 12:00 |
| P2 | L3 : La Criée en cours de run (G2) | Article par règle tous les K jours, depuis les seules publications publiques ; option désactivée par défaut | 0 (règles) | Rejeu identique ; chaque article cite ses sources existantes ; test d'étanchéité L4 étendu |
| P3 | L2 : mémoire de groupe (G1) | Selon la décision D2 : portée `groupe` dans les publications, ou compte rendu par règle | 0 à faible | Un membre d'un autre groupe ne voit jamais un document L2 (test) ; cloisonnement respecté |
| P3 | L1 : consolidation et oubli (G3) | Fusion par règle des décisions répétées ; durée d'épinglage | 0 | Variante désactivée par défaut ; prompts de référence identiques |
| P4 | Expérience dédiée | Mesurer l'effet de L2 et L3 sur l'émergence, avec les ombres (règle d'usage adoptée) et un protocole gelé avant le lancement | Environ 1 h par run | Protocole validé par l'encadrant |
| P5 | Index d'analyse SQLite (facultatif) | Construit depuis les JSONL pour les requêtes inter-runs | 0 | Uniquement si une requête mesurée est trop lente |
| — | Index vectoriel | **Non planifié** | — | Uniquement si des jugements de pertinence montrent que BM25 rate des éléments pertinents |

---

## 8. Décisions à faire valider par l'encadrant

| # | Question | Options | Ce qui en dépend |
|---|---|---|---|
| D1 | Les niveaux L2 et L3 doivent-ils être **produits pendant le run**, ou suffit-il de documenter qu'ils sont aujourd'hui statiques ? | Dynamiques / statiques documentés | Tout le plan à partir de P2 |
| D2 | Qui écrit la mémoire de groupe ? | (a) les agents (publications de portée groupe) ; (b) une règle de consolidation ; (c) les deux | Nature de la variable expérimentale, coût en appels |
| D3 | Qui écrit La Criée pendant le run ? | Règle déterministe / agent journaliste LLM (dans le monde) / personne | Coût, explicabilité, risque de texte non vérifié |
| D4 | Consolidation par LLM autorisée, en variante ? | Non (proposé) / oui, avec validateur et sources | Vérifiabilité de la mémoire |
| D5 | Le journal JSONL reste-t-il la seule source de vérité, les bases n'étant que des index ? | Oui (proposé) / une base devient source | Rejeu, traçabilité, coût |
| D6 | L'agrégat de campus donné aux agents v1 est-il acceptable, alors que la v2 l'interdit ? | Garder (référence inchangée) / le retirer dans une nouvelle série | Comparabilité avec toute la base gelée |
| D7 | Règle de protocole sur les injections humaines faites après lecture de la narration | Interdites pendant les séries d'analyse / autorisées et tracées | Étanchéité indirecte L4 → L3 |
| D8 | Granularité des délais de disponibilité | Jour (actuel) / minute | Schéma `document.v1`, contrôle C6 |
| D9 | Les nouveautés mémoire forment-elles une nouvelle série, avec une nouvelle référence, plutôt qu'une extension de la série gelée ? | Nouvelle série (proposé, puisque le modèle n'est pas strictement déterministe d'une série à l'autre : `BENCHMARK_PARALLELE.md`) / extension | Validité des comparaisons |
| D10 | Faut-il un critère quantitatif pour envisager un index vectoriel ? | Par exemple : rappel BM25 < X % sur un jeu de jugements de pertinence | Recours à pgvector |

---

## 9. Informations impossibles à vérifier dans cet audit

- **La configuration effective de rétention du broker Kafka** : le broker n'a pas été interrogé.
- **Les empreintes de gel** recalculées par `experience_memoire.py --controler` : la commande n'a pas été lancée, conformément à la consigne. L'identité du contenu des runs gelés avec git est en revanche vérifiée.
- **L'effet réel sur les décisions** d'une mémoire L2 ou L3 dynamique : il ne peut être mesuré que par une expérience, non lancée.
- **La performance des requêtes d'analyse sur les JSONL** : aucune n'a été chronométrée, ce qui laisse ouverte la question de SQLite.
- **Ce que l'encadrant entend exactement par « observateur » (L4)** : ici, j'y range le journal, la narratrice et les analyses. Si L4 désigne autre chose, la cartographie L4 est à revoir.
