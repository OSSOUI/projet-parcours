# Architecture actuelle d'ÉPHÉMÈRE

**Ce que décrit ce document :** l'état **réellement implémenté** du dépôt au 10 novembre 2026, branche `rendu-realiste`, commit `62e661e`. Il ne décrit ni l'architecture cible ni les évolutions envisagées. Chaque lien a été vérifié dans le code (imports, appels, fichiers lus et écrits). Ce qui n'a pas pu l'être est marqué **à vérifier**.

## 1. Présentation générale

ÉPHÉMÈRE simule la naissance et la disparition d'une mode (un ruban au poignet) sur un campus fictif, Tessaline. Des agents décident chaque jour s'ils portent le ruban et ce qu'il veut dire, parmi six sens fermés.

**Moteurs de décision.** Une partie des agents décide par **règles** (des seuils), l'autre par un **modèle de langage**, servi en local par Ollama. Il y a deux tailles de modèle : `qwen2.5:7b` et `qwen2.5:3b`.

**Le journal.** Tout ce qui se passe est écrit dans un **journal JSONL**, qui est la source de vérité. Autour du simulateur, des composants **lisent** ce journal sans jamais agir sur le monde :
- Kafka et le pont, pour la scène Godot ;
- la narratrice ;
- les outils d'analyse, de rejeu et de validation.

Il n'y a qu'**une seule voie de retour** vers le monde : les **injections** demandées depuis la scène. Elles passent par le pont, puis par Kafka.

**Organisation en couches.**

| Couche | Rôle | Point d'entrée |
|---|---|---|
| Lancement | Lance un ou plusieurs runs | `simuler.py`, `experience.py`, `experience_memoire.py`, `demo_integration.py` |
| Simulation | Population, monde, horloge, boucle, décisions | `simuler.py` + `ephemere/` |
| Journalisation | Contrat, journal, rejets | `ephemere/contrat.py`, `ephemere/journal.py` |
| Transport (facultatif) | Kafka | `ephemere/bus.py`, `ephemere/commandes.py` |
| Observation | Narratrice | `narratrice.py`, `ephemere/narration.py` |
| Visualisation | Pont WebSocket, scène Godot | `pont.py`, `ephemere/campus.py`, `godot/` |
| Analyse et validation | Indicateurs, rejeu, audits, tableaux | `emergence.py`, `rejeu_integration.py`, `tableau.py`, `direct.py`, … |

## 2. Diagramme global

**Légende.**
- Bleu : composant qui exécute la simulation.
- Orange : service externe.
- Vert : stockage.
- Violet : observation et visualisation.
- Gris : analyse.
- Trait plein : flux toujours présent.
- Pointillé : flux facultatif, activé par une option.

```mermaid
flowchart TB
    classDef sim fill:#dbeafe,stroke:#1d4ed8,color:#0b1b3f
    classDef ext fill:#ffedd5,stroke:#c2410c,color:#431407
    classDef store fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef obs fill:#f3e8ff,stroke:#7e22ce,color:#2e1065
    classDef ana fill:#f1f5f9,stroke:#475569,color:#0f172a
    classDef opt stroke-dasharray:5 4

    subgraph LANCER["Lancement"]
        EXP["experience.py<br/>experience_memoire.py<br/>(séries de runs)"]:::sim
        DEMO["demo_integration.py<br/>(démonstration de bout en bout)"]:::sim
    end

    subgraph ENTREES["Données d'entrée"]
        CONF[("config/tessaline.json<br/>profils, moteurs, perception, modèles")]:::store
        CORPUS[("corpus/*.md<br/>9 documents, en-têtes jour + groupes")]:::store
    end

    subgraph SIM["Simulation — simuler.py (modèle social v1)"]
        POP["population.py<br/>agents : profil, groupe, moteur, état"]:::sim
        MONDE["monde.py · Monde<br/>fil public · mémoires · indicateurs"]:::sim
        BOUCLE["Boucle<br/>tourner_synchrone / tourner_asynchrone<br/>horloge.py"]:::sim
        REGLES["regles_v1.py · Regles<br/>seuils, sans modèle"]:::sim
        LLMDEC["agents_llm.py · DecideurLLM<br/>prompt, mémoire, dérives, ombres"]:::sim
        RAG["rag.py · Base<br/>BM25, filtres jour + groupe"]:::sim
        DIAL["dialogue.py<br/>conversations privées"]:::sim
        CLIENT["llm.py · ClientLLM<br/>HTTP compatible OpenAI"]:::sim
    end

    OLLAMA["Ollama (local)<br/>qwen2.5:7b · qwen2.5:3b<br/>ou Groq / OpenRouter / Colibri"]:::ext

    subgraph JOURNAL["Journalisation"]
        CONTRAT["contrat.py<br/>schémas versionnés"]:::sim
        JRN["journal.py · Journal<br/>enveloppe + seq"]:::sim
        JSONL[("runs/&lt;run&gt;.jsonl<br/>SOURCE DE VÉRITÉ")]:::store
        REJ[("runs/&lt;run&gt;.rejets.jsonl")]:::store
        TELE[("runs/&lt;run&gt;.direct.jsonl<br/>télémétrie des appels")]:::store
    end

    subgraph KAFKA["Kafka (facultatif, --kafka)"]
        BUS["bus.py · Bus<br/>producteur"]:::sim
        TEVT[("topic ephemere.evenements<br/>clé = run")]:::ext
        TCMD[("topic ephemere.commandes")]:::ext
        ECOUTE["commandes.py · Ecoute<br/>lecture non bloquante"]:::sim
    end

    subgraph OBS["Observation et visualisation"]
        NARR["narratrice.py<br/>+ narration.py"]:::obs
        NFILE[("runs/&lt;run&gt;.narration.jsonl")]:::store
        PONT["pont.py + campus.py<br/>état reconstruit, ws://localhost:8765"]:::obs
        GODOT["Godot · main.gd + campus3d.gd<br/>scène, inspection, récit, injections"]:::obs
        TEMOIN["scene_temoin.py<br/>client témoin"]:::obs
    end

    subgraph ANA["Analyse et validation (sans modèle)"]
        EMER["emergence.py · indicateurs.py<br/>émergence, ombres"]:::ana
        REJEU["rejeu_integration.py<br/>monde, ombres, narrations, scène"]:::ana
        AUD["audit_memoire.py · verifier_*.py<br/>evaluation_*.py · mesures_llm.py"]:::ana
        TAB["analyser.py · tableau.py<br/>direct.py · vues.py (HTTP)"]:::ana
    end

    EXP -->|"sous-processus"| BOUCLE
    DEMO -->|"lance"| BOUCLE
    DEMO -.->|"lance"| PONT
    DEMO -.->|"lance"| NARR
    CONF --> POP
    CORPUS --> RAG
    POP --> MONDE
    BOUCLE --> REGLES
    BOUCLE --> LLMDEC
    LLMDEC --> RAG
    LLMDEC <-->|"lit fil + mémoire"| MONDE
    LLMDEC --> CLIENT
    DIAL -.-> LLMDEC
    CLIENT -->|"HTTP /v1/chat/completions"| OLLAMA
    BOUCLE -->|"applique décision,<br/>publie, mémorise"| MONDE
    BOUCLE -->|"ecrire(schema, …)"| JRN
    JRN --> CONTRAT
    JRN --> JSONL
    JRN --> REJ
    BOUCLE --> TELE
    JRN -.->|"après écriture disque"| BUS
    BUS -.-> TEVT
    TEVT -.->|"consommateur"| PONT
    JSONL -.->|"rattrapage des seq manquants,<br/>ou --rejeu"| PONT
    JSONL -->|"lecture (--suivre ou après coup)"| NARR
    NARR --> NFILE
    NFILE -->|"lu dans le fichier"| PONT
    PONT -->|"WebSocket"| GODOT
    PONT -.->|"WebSocket"| TEMOIN
    GODOT -.->|"demande d'injection"| PONT
    PONT -.-> TCMD
    TCMD -.-> ECOUTE
    ECOUTE -.->|"entre deux pas"| BOUCLE
    JSONL --> EMER
    JSONL --> REJEU
    JSONL --> AUD
    JSONL --> TAB
    TELE --> TAB
    NFILE --> REJEU
```

Le **modèle social v2** (`simuler.py --modele-social v2`) est une branche à part, et il n'est pas représenté ci-dessus. Il passe par `executer_v2` et `boucle_v2.py`, et utilise `monde_v2.py`, `regles_v2.py`, `population_v2.py`, `reseau.py` et `graines.py`. Il ne tourne **qu'avec des agents à règles**, **qu'en synchrone**, **sans Kafka** (le journal est ouvert sans bus) et sans corpus (voir la partie 4).

## 3. Les composants

### 3.1 Lancement

| Composant | Rôle | Entrées → sorties |
|---|---|---|
| `simuler.py` · `main()` | Point d'entrée d'un run : construit la population, la base, les décideurs, le monde, puis lance la boucle dans un `Journal` | Options CLI, `config/`, `corpus/` → `runs/<run>.jsonl`, `.rejets.jsonl`, `.direct.jsonl`, `.kafka.json` (avec Kafka) |
| `experience.py` | Configurations nommées (`CONFIGURATIONS`, dont `llm_reference`) et plans de séries ; lance `simuler.py` en **sous-processus** | Plan → runs `exp_*` |
| `experience_memoire.py` | Expérience A/E gelée : vérifie le gel (`verifier_gel`), lance dans un ordre fixé, contrôle chaque run, analyse | `resultats/memoire_gel.json` → runs `exp_memoire_*` |
| `demo_integration.py` | Lance dans l'ordre le pont, les scènes, la narratrice (`--suivre`) et `simuler.py --kafka`. Peut provoquer des pannes, puis audite toute la chaîne | → `runs/<nom>.integration.json` |

### 3.2 Simulation (`simuler.py`, modèle social v1)

| Composant | Fichier, fonction | Rôle vérifié |
|---|---|---|
| Population | `population.construire()` | Tire les agents selon `config/tessaline.json` : profil, groupe, **moteur**, horaires. Le moteur se tire par profil (voir le tableau qui suit) |
| Choix des moteurs | `simuler.fabriquer_decideurs()` | Un moteur par agent : un objet `Regles` commun, ou un `DecideurLLM` par taille de modèle. Options `--tout-regles`, `--tout-grand`, `--meneurs-llm` |
| Horloge | `horloge.Horloge`, `Echeancier` | Minutes simulées depuis J1 00:00. L'échéancier sert au mode asynchrone |
| Monde | `monde.Monde` | État des agents, **fil public** (`fil`), mémoires (`memoriser`, plafonds 8 et 30), perception agrégée (`adoption_percue`, `porteurs_du_groupe`, `tendance`), indicateurs (`indicateurs()`) |
| Boucle synchrone | `tourner_synchrone()` | À chaque pas (1 jour par défaut), tous les agents décident sur l'état précédent ; les pionnières alternent un pas sur deux. Ensuite seulement, enregistrement et application. Puis conversations, puis relevé |
| Boucle asynchrone | `tourner_asynchrone()` | Chaque agent à sa cadence (échéancier). La latence du modèle devient du temps simulé (`--minutes-par-seconde`) |
| Règles | `regles_v1.Regles.decider()` | Seuils sur l'adoption perçue (pionnier, figure populaire, suiveur, réfractaire, ironique). Ne publie jamais, ne lit pas la mémoire, aucune trace de perception |
| Décideur LLM | `agents_llm.DecideurLLM.decider()` | Récupération documentaire, construction du prompt (`_consigne`), appel du modèle, détection des dérives (`detecter_derive`), contrôle C6 (`controler_c6`) |
| Ombres | `DecideurLLM.ombre()`, appelée par `simuler._decider()` | Avec `--ombres`, la même décision est reposée, avec la même graine et un masque (`sans_discours`, `sans_social`, `sans_souvenirs`). Elle est journalisée (`ombre.v1`), **jamais appliquée** |
| Base documentaire | `rag.Base.chercher()` | BM25 écrit à la main. Filtre temporel (`existe_au_jour`) et filtre de groupe (`lisible_par`) appliqués **avant** le classement ; k = 3, un passage par document |
| Conversations | `dialogue.Dialogue` (option `--conversation N`) | Un message privé entre deux agents LLM ouvre un échange de répliques (`replique.v1`). Chaque réplique entre dans la mémoire du destinataire |
| Client LLM | `llm.ClientLLM.json()` | HTTP en `urllib`, sans dépendance. Fournisseurs `ollama`, `groq`, `openrouter`, `colibri`. Graine par appel (`graine_appel`), 3 essais, mesure de latence et de jetons |
| Injections | `commandes.Ecoute`, `commandes.appliquer()` (avec Kafka seulement) | Lues sans blocage entre deux pas. Elles ajoutent des messages au fil, remettent des curseurs de lecture à zéro, ou changent la perception (cloisonnement). Journalisées en `injection.v1` |
| Énergie, télémétrie | `simuler.Energie` (CodeCarbon s'il est installé), `simuler.Telemetrie` | `energie.v1` dans le journal ; `runs/<run>.direct.jsonl` appel par appel |

**Répartition des moteurs** (`config/tessaline.json`) :

| Profil | Part | Moteur |
|---|---|---|
| Pionnier | 10 % (au moins 2) | `llm_grand` |
| Figure populaire | 5 % | `llm_grand` |
| Ironique | 15 % | `llm_petit` |
| Réfractaire | 15 % | `llm_petit` à 70 %, règles à 30 % |
| Suiveur | 55 % | `llm_petit` à 40 %, règles à 60 % |

### 3.3 Journalisation

| Composant | Rôle vérifié |
|---|---|
| `contrat.py` (version 1.10.0) | Schémas versionnés (`CORPS`), enveloppe commune (`schema`, `run`, `seq`, `t_sim`, `t_sim_lisible`, `t_emission`, `t_traitement`), liste fermée des six sens, `verifier()` |
| `journal.Journal.ecrire()` | Enveloppe l'événement, le vérifie, **l'écrit sur disque avec `flush`**, puis le publie dans Kafka si un bus est branché. Un événement non conforme part dans `.rejets.jsonl`, sans consommer de `seq`. Les schémas d'observateur (`narratrice.v1`, `narration.v1`) sont refusés |
| `journal.lire()`, `identifiant()` | Relecture avec `seq` déduit et vérifié pour les journaux antérieurs au contrat 1.9.0 ; identifiant `run#seq` |

**Événements émis par un run v1.**
- En-tête : `run.v2`, puis `population.v1`.
- À chaque décision : `decision.v1`, et pour une décision LLM, `recuperation.v1` et `perception.v1`.
- Selon les cas : `incident.v1`, `ombre.v1`, `publication.v1`, `replique.v1`, `injection.v1`.
- À chaque relevé : `indicateurs.v1`.
- En fin de run : `energie.v1`, `coherence.v1` et `bilan.v1`.

### 3.4 Kafka (facultatif)

- **Producteur.** `bus.Bus`, activé par `simuler.py --kafka`.
  - Il publie **un message Kafka par événement conforme**, après son écriture sur disque.
  - Topic `ephemere.evenements`, clé = nom du run (donc une seule partition par run, dans l'ordre), `acks="all"`.
  - Un rappel compte, pour chaque message, s'il a été envoyé, confirmé ou perdu. Le bilan est écrit dans `runs/<run>.kafka.json`.
  - Si Kafka est injoignable, le run s'arrête **avant** le premier appel au modèle.
- **Broker.** `apache/kafka:3.8.0`, en un seul nœud KRaft (`docker-compose.yml`). Il n'a **pas de volume** : le topic disparaît avec le conteneur.
- **Consommateurs vérifiés :**
  - `pont.py`, avec `lire_kafka` dans un fil d'exécution séparé ;
  - `verifier_kafka.py`, qui confronte le topic au fichier (exigence C1).
- **Topic des commandes** `ephemere.commandes` :
  - le pont y écrit les injections demandées par la scène ;
  - le simulateur le lit (`commandes.Ecoute`, en partant de la fin du topic).

### 3.5 Narratrice

- **Ce qu'elle lit.** `narratrice.py` lit le journal du monde, soit pendant le run (`--suivre`, qui relit le fichier toutes les 0,5 s), soit après coup.
- **Comment elle procède.** Elle découpe le run en fenêtres (`narration.fenetres`). Pour chaque fenêtre, elle calcule des **faits** depuis le journal (`narration.faits`), puis demande une synthèse au modèle. La synthèse est validée (`narration.valider`) : les nombres sont vérifiés contre les faits, et chaque affirmation cite ses sources `run#seq`.
- **Ce qu'elle écrit.** Le seul fichier `runs/<run>.narration.jsonl` (`narratrice.v1`, puis `narration.v1`). Les affirmations sont réparties en trois canaux :
  - **constats** (observation, mesure) ;
  - **hypothèses** (interprétation) ;
  - **incertitudes**.
- **Étanchéité, vérifiée par `tests/test_narratrice.py`.**
  - Le simulateur n'importe ni `narration` ni `narratrice`.
  - Le journal refuse les événements d'observateur.
  - Une narration présente n'entre dans aucun prompt.
- **Rejeu.** `narratrice.py --rejeu` revalide les narrations sans aucun appel au modèle.

### 3.6 Visualisation

- **Pont (`pont.py`).**
  - **Ce qu'il lit :**
    - les événements, soit depuis Kafka, soit depuis un fichier (`--rejeu`, sans Kafka ni modèle) ;
    - les narrations, **dans leur fichier**, jamais dans Kafka.
  - **Ce qu'il fait :**
    - il **reconstruit l'état** du campus avec `campus.Campus.appliquer()`, sans rien garder en propre ;
    - il **rattrape** dans le journal les `seq` manquants dans Kafka ;
    - il diffuse en WebSocket sur `ws://localhost:8765` ;
    - il écrit `runs/<run>.traitement.jsonl` (délai entre émission et traitement, exigence C7) et `runs/<run>.pont.json`.
- **Godot (`godot/main.gd`, `campus3d.gd`).** Client WebSocket (`WebSocketPeer`), avec un tampon de réception de 16 Mo.
  - **Il n'a aucune logique de simulation :** il affiche l'état reçu (plan 2D, vue 3D), l'inspection d'un agent et le récit. Le récit montre les constats ; les hypothèses sont masquées par défaut, et la touche H les affiche à part.
  - **Il envoie :**
    - des demandes d'injection (boutons) ;
    - en rejeu, des commandes de lecture : espace pour la pause, flèches pour changer de jour.
- **Scène témoin (`scene_temoin.py`).** Un client WebSocket qui reçoit exactement ce que reçoit Godot, et le trace. Elle sert à mesurer la chaîne quand Godot ne tourne pas.

### 3.7 Analyse et validation (aucun appel au modèle)

| Outil | Rôle |
|---|---|
| `emergence.py`, `ephemere/indicateurs.py` | Indicateur d'émergence à persistance (modèle nul de Markov), écart réel − ombre avec permutation |
| `rejeu_integration.py` | Resimule le run dans la boucle actuelle, en redonnant à chaque décision sa réponse brute enregistrée. Les ombres reçoivent des réponses inversées pour prouver qu'elles ne touchent pas au monde. Les narrations sont revalidées ; l'état de la scène est comparé au dernier relevé. **Les conversations privées ne sont pas rejouées** |
| `verifier_comparabilite.py` | Les runs de référence gelés sont-ils refaits à l'identique par le code actuel ? |
| `verifier_kafka.py` | Le topic est-il identique au fichier ? |
| `verifier_narrations.py` | Second évaluateur, implémenté séparément, des constats de la narratrice |
| `audit_memoire.py` | Reconstruit la mémoire de chaque agent LLM depuis le journal |
| `evaluation_humaine.py`, `evaluation_hybride.py`, `sens_a_priori.py`, `regroupement.py`, `mesures_llm.py` | Évaluations et mesures particulières, hors simulation (`sens_a_priori.py` interroge le modèle : point zéro) |
| `analyser.py`, `tableau.py`, `direct.py`, `vues.py` | Chiffres d'un run, tableau de bord HTML, suivi en direct par un serveur HTTP local (`--port 8770`). Ils relisent les fichiers, sans parler à Kafka ni au modèle |
| `tests/` | 17 fichiers de tests hors ligne, avec un modèle simulé quand il en faut un |

## 4. Mémoire et connaissances : ce qui existe réellement

```mermaid
flowchart LR
    classDef store fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef sim fill:#dbeafe,stroke:#1d4ed8,color:#0b1b3f
    classDef obs fill:#f3e8ff,stroke:#7e22ce,color:#2e1065

    DEC["decision.v1<br/>de l'agent"]:::sim -->|"appliquer() → memoriser()"| MEM[("agent['memoire']<br/>≤ 8 décisions, ≤ 30 échanges<br/>mémoire vive")]:::store
    PRIV["message privé ou réplique<br/>reçus"]:::sim -->|"Monde.adresser()"| MEM
    PUB["publication de portée campus"]:::sim -->|"Monde.publier()"| FIL[("Monde.fil<br/>mémoire vive")]:::store
    INJ["injection de la scène"]:::sim -.->|"commandes.appliquer()"| FIL
    CORP[("corpus/*.md<br/>chartes de groupe, La Criée, règlement<br/>statiques")]:::store -->|"chargé au lancement"| BM25["rag.Base · BM25"]:::sim

    MEM -->|"choisir_souvenirs : 4 récents + plus ancien échange"| PROMPT["Prompt de l'agent LLM"]:::sim
    FIL -->|"fil_visible : nouveaux messages, 6 au plus"| PROMPT
    BM25 -->|"chercher : jour ≤ jour courant, groupe autorisé, k = 3"| PROMPT
    AGG["agrégats du monde<br/>N sur M le portent, tendance,<br/>porteurs du groupe"]:::sim --> PROMPT

    JSONL[("runs/&lt;run&gt;.jsonl")]:::store -.->|"jamais lu par les agents"| X["Observateur :<br/>narratrice, analyses"]:::obs
```

- **Mémoire individuelle.** Elle existe : c'est une liste en mémoire vive par agent. **Seul son agent la lit**, et seulement s'il est LLM : les agents à règles la remplissent sans jamais la lire.
- **Mémoire de groupe.** Elle n'existe que sous forme de **documents statiques** réservés à un groupe : les trois chartes. Le filtre de portée « groupe » du fil existe en lecture, mais **aucun code n'écrit avec cette portée**.
- **Mémoire publique.** C'est le fil public, en mémoire vive, plus le corpus statique de La Criée. **Rien de ce qui se dit pendant le run ne devient un document.**
- **Observateur.** Le journal, les narrations et les analyses. Aucun agent n'y accède.
- **Les niveaux L1 à L4 de la proposition d'architecture ne sont pas implémentés comme tels.** Seuls les mécanismes ci-dessus existent (voir `resultats/AUDIT_ARCHITECTURE_MEMOIRE.md`).

## 5. Flux de données

1. **Production.** La boucle fait décider chaque agent. Chaque décision est écrite dans le journal (`Journal.ecrire`), puis appliquée au monde : changement d'état, mémorisation, publication ou message privé.
2. **Persistance.** Chaque événement conforme est **d'abord** écrit dans `runs/<run>.jsonl` avec `flush`, **ensuite** seulement publié dans Kafka. Le fichier fait foi ; le pont s'en sert pour combler un trou de `seq`.
3. **Diffusion.** Kafka → pont → WebSocket → Godot et la scène témoin. Godot ne parle jamais directement à Kafka.
4. **Narration.** Journal → narratrice → `narration.jsonl` → pont, qui lit le fichier → Godot. Rien ne repart vers la simulation.
5. **Retour vers le monde.** Bouton de Godot → pont → topic `ephemere.commandes` → `commandes.Ecoute` → `injection.v1`, et changement du monde **entre deux pas**. C'est désactivé en rejeu et avec `--sans-injections`, et le modèle v2 l'ignore.
6. **Analyse.** Toutes les analyses relisent les fichiers de `runs/`, après coup ou en direct.

## 6. Vérification des flux et des responsabilités

| Question | Réponse | Preuve dans le code |
|---|---|---|
| Le JSONL est-il la source de vérité ? | **Oui.** Écrit avant toute publication. Le pont y rattrape les événements manquants ; le rejeu et les analyses le lisent | `Journal.ecrire()` (écriture, `flush`, puis `bus.publier`) ; `Pont.rattraper()` |
| Kafka est-il un stockage ? | **Non : un transport.** Aucun composant ne relit Kafka pour reconstruire un run ; le broker n'a pas de volume | `bus.py`, `docker-compose.yml` |
| Godot reçoit-il directement les événements ? | **Non, par le pont** (WebSocket `ws://localhost:8765`) | `godot/main.gd` (`URL`, `WebSocketPeer`), `pont.py` |
| La narratrice intervient-elle dans les décisions ? | **Non.** Elle lit le journal et n'écrit que son fichier. Seule voie indirecte : un humain qui lit le récit dans Godot peut injecter un message (tracé en `injection.v1`) | `tests/test_narratrice.py` (parties 1 à 3), `Journal.ecrire()` |
| Les ombres influencent-elles le monde ? | **Non.** Elles sont journalisées, jamais appliquées. Prouvé par le rejeu avec des réponses d'ombre inversées | `simuler._decider()`, `DecideurLLM.ombre()`, `rejeu_integration.py` |
| Les souvenirs injectés sont-ils ceux de l'agent concerné ? | **Oui.** `choisir_souvenirs(agent)` ne lit que `agent["memoire"]`. Un échange est écrit dans la mémoire du **destinataire** seul. 100 % des souvenirs injectés ont été retrouvés par reconstruction | `agents_llm._consigne()`, `Monde.adresser()`, `resultats/MEMOIRE.md`, `resultats/TRACABILITE.md` |
| Qu'est-ce qui marche sans Ollama ? | Les runs à règles (`--tout-regles`), le modèle v2, `pont.py --rejeu` et Godot en rejeu, `rejeu_integration.py`, `narratrice.py --rejeu`, toutes les analyses, les tests. Les agents LLM peuvent aussi passer par Groq, OpenRouter ou Colibri (**à vérifier** : aucun run récent ne le montre) | `fabriquer_decideurs()`, `llm.py`, `pont.py` |
| Qu'est-ce qui est synchrone, qu'est-ce qui est asynchrone ? | Voir le tableau qui suit | — |

| Partie | Fonctionnement |
|---|---|
| Boucle de simulation | Deux modes. **Synchrone** : tous décident sur l'état précédent, puis on applique. C'est le mode des séries de référence. **Asynchrone** : par échéancier, la latence devient du temps simulé. **Aucun journal asynchrone n'existe dans `runs/`** : ce mode n'est vérifié que par les tests (à vérifier en conditions réelles) |
| Appels au modèle | Bloquants, un à la fois (`urllib`) ; ombres et répliques à la suite. Aucune parallélisation (`resultats/BENCHMARK_PARALLELE.md`) |
| Publication Kafka | Asynchrone, avec rappels. Le journal est écrit avant, de façon synchrone |
| Injections | Lecture non bloquante entre deux pas |
| Pont | `asyncio` pour le WebSocket, fils d'exécution séparés pour Kafka et pour les narrations |
| Narratrice | Processus séparé ; en suivi, relecture du fichier toutes les 0,5 s. Elle refuse un run asynchrone |
| Godot | Interrogation du WebSocket à chaque image (`_process`) |
