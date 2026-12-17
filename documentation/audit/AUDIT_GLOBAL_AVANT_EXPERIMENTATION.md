# Audit global d'Éphémère avant expérimentation

Date : 17/12/2026. Branche `lot/a1-a3-b2-demonstration`, HEAD `586e59a`, avec 35 entrées non commitées (Lot 2 B2 et refonte visuelle).

**Méthode.** L'audit est en lecture seule. Ce rapport est le seul fichier écrit.

Aucun run, aucune simulation et aucun appel au modèle n'ont été lancés. Les seules commandes exécutées ont été :
- des lectures de fichiers ;
- des `git log`, `git show` et `git diff` ;
- des calculs SHA-256 ;
- des comptages Python sur les journaux existants, ouverts en lecture ;
- deux requêtes en lecture à Ollama : `/api/version`, `/api/ps`, `/api/tags`, sans inférence.

**Légende des constats :**
- **CONFIRMÉ** : vérifié dans le code ou par une preuve existante, recalculée ici quand c'est possible.
- **PARTIEL** : le mécanisme est présent, mais son fonctionnement est incomplet.
- **NON DÉMONTRÉ** : aucune preuve suffisante.
- **ANOMALIE** : une incohérence ou un défaut.

Quand un constat repose sur un rapport antérieur sans recalcul, c'est indiqué.

---

## 1. Synthèse exécutive

1. **Il y a deux moteurs, et ils ne servent pas aux mêmes choses.**
   - Le **moteur v1** contient tout ce qui est « intelligent » et visible : agents LLM (qwen2.5 7B et 3B), mémoire, RAG, injections, narratrice, Godot.
   - Le **moteur v2** est **entièrement à règles**, sans LLM, sans injection et sans mémoire. C'est le seul sur lequel porte le protocole confirmatoire gelé (Q1/Q2).
   - Un résultat de Q1/Q2, quel qu'il soit, ne dira donc rien des agents LLM. *CONFIRMÉ* : `simuler.py::executer_v2` refuse tout agent non réglé (« seuls les agents a regles existent »).

2. **Le gel Q1/Q2 n'est plus intact.** Le gel exige que les 16 empreintes soient identiques avant les runs ; il n'y en a plus que 15.
   - `simuler.py` a changé le 12/12 à 20:00 dans le commit LOT 1 `586e59a`. C'est après l'additif A1, écrit le même jour, et après la validation de clôture.
   - Le changement se limite à 5 lignes du chemin v1 : `population.v1` publie le `seuil` des agents à règles. Il ne touche pas au chemin v2.
   - Mais la règle du gel impose un additif daté **avant** tout run. *ANOMALIE, bloquante pour Q1/Q2.*

3. **Le socle technique est solide.**
   - Journal comme source de vérité, contrat d'événements, Kafka idempotent, pont, rejeu sans modèle.
   - Les 46 tests Python passent (exécution du 17/12) et les vérificateurs Godot aussi.
   - La chaîne d'injection est prouvée de bout en bout avec un **vrai clic humain** (run `demo_clic_humain_01`, 17/12). C'est un clic sur « Rumeur », pas sur « Relais massif ».

4. **Un mécanisme de lecture biaise la propagation de l'information dans les deux moteurs.**
   - Un agent ne lit que les **6** (v1) ou **5** (v2) dernières publications non lues. Les plus anciennes sont marquées lues sans avoir été lues. L'ordre des publications vient de l'ordre fixe des agents.
   - Le plafond est atteint dans **26,6 %** des perceptions v1 et **21,6 %** des perceptions v2 de l'A/A.
   - En v2, c'est une règle déclarée du modèle gelé, identique entre conditions. En v1, c'est une perte silencieuse qui pèse sur toute analyse de propagation entre agents LLM. *PARTIEL ou ANOMALIE selon le moteur, §5.3.*

5. **Côté LLM, aucune hypothèse n'est validée et la reproductibilité a dérivé.**
   - Les expériences LLM ont de petits effectifs (5 graines) et pas d'A/A.
   - L'expérience mémoire, gelée le 4/11, est arrêtée après 1 run sur 15.
   - Ollama est passé de 0.40.12, 0.40.16 et 0.40.19 (versions des gels) à **0.40.22**.
   - `agents_llm.py` et `llm.py` ne correspondent plus aux empreintes des gels T1/T2, T4 et T5. Le diff porte sur la traçabilité, pas sur le prompt.

6. **Verdict.**
   - **Mûr pour lancer Q1/Q2** (90 runs à règles, quelques minutes), sous réserve de 4 actions : un additif pour `simuler.py`, la décision A3, la relecture du gel par M. Baroud, et la mise à l'abri Git.
   - **Pas mûr pour une conclusion scientifique sur les agents LLM.** Il faudrait un protocole LLM propre, un contrôle de l'environnement et une décision sur le plafond de lecture v1.

---

## 2. Architecture réelle

```
                       ┌──────────────── simuler.py ────────────────┐
config/*.json ───────► │ v1 : monde.py, regles_v1.py, agents_llm.py │──► runs/<nom>.jsonl  (source de vérité)
corpus/ (RAG) ───────► │      rag.py, llm.py → Ollama               │──► runs/<nom>.direct.jsonl (télémétrie)
                       │ v2 : monde_v2, regles_v2, boucle_v2,       │──► runs/<nom>.archive.json
                       │      population_v2, reseau (règles seules) │
                       └───────┬───────────────────────▲────────────┘
                     bus.py    │ (après écriture)      │ commandes (v1 seulement, début de pas)
                               ▼                       │
                     Kafka ephemere.evenements   ephemere.commandes
                               │                       ▲
                               ▼                       │
                       pont.py + ephemere/campus.py ───┘  (WebSocket :8765)
                               │  état + événements + accusés + narrations
                               ▼
                     godot/main.gd (2D) · campus3d_stylise.gd (3D) · representation.gd

narratrice.py + ephemere/narration.py  ← lit runs/<nom>.jsonl → <nom>.narration.jsonl → pont
Outils hors moteur (lecture des journaux) : graphe_social, reseaux, phenomenes, statistiques,
analyse_phase4, experiences_phase4 (P4) ; profondeur_contenus (A1) ; transformation (P5) ;
memoire_niveaux, rag_memoire, contexte_memoire, trace_decisions (P3) ; rejeu_complet, verifier_*.
```

**Sens des dépendances.** Les outils importent le moteur, jamais l'inverse. C'est vérifié au 12/12 par la carte des imports (`VALIDATION_TECHNIQUE_FINALE.md` §3.1) et n'a pas changé depuis : ni `emergence_flux.py` (Lot 2) ni `situations_figees.py` ne sont importés par le moteur. *CONFIRMÉ*

**Dépendances logicielles.**
- Le moteur n'utilise que la bibliothèque standard.
- `kafka-python` et `websockets` ne servent qu'au pont.
- `networkx` n'est pas installé dans `.venv`. Il n'est utilisé que par un croisement de contrôle facultatif.
- Python 3.15.0, la même version qu'au gel.

---

## 3. État de chaque composant

| Composant | Rôle réel | Fichiers | Entrées → sorties | Dépend de | État | Tests | Limites |
|---|---|---|---|---|---|---|---|
| Moteur v1 | Boucle synchrone ou asynchrone, agents LLM et à règles mêlés | `simuler.py` (`executer_v1`, `tourner_synchrone`), `ephemere/monde.py` | config, graine, corpus, commandes → journal | horloge, journal, contrat, llm | **Implémenté** | `test_agents`, `test_reference`, `test_rejeu*`, `test_contrat` | Plafond de lecture (§5.3) ; injections lues au pas suivant |
| Moteur v2 | Score à règles (exposition, messages, publications), réseau statique | `monde_v2`, `regles_v2`, `boucle_v2`, `population_v2`, `reseau` (gelés) | config v2, graine → journal | journal | **Implémenté, gelé** | `test_monde_v2`, `test_regles_v2`, `test_population_v2`, `test_coherence_v2`, `test_reference_phase2` | Pas de LLM, pas de commande ; observations tirées au hasard |
| Temps | Minutes simulées, pas d'un jour (1 440 min), relevés | `ephemere/horloge.py`, `--pas-min`, `--releve-min` | — | — | **Implémenté** | `test_journal`, `test_rejeu` | En asynchrone, le temps de réflexion dépend de la latence réelle |
| Agents et états | `porte`, `categorie`, `sens`, `seuil`, `memoire`, `vu_jusqu_a` | `population.py`, `population_v2.py` | config → `population.v1/v2` | — | **Implémenté** | `test_agents`, `test_population_v2` | Population fixe (pas d'arrivée ni de départ) |
| Perception et décision LLM | Prompt (profil, situation, porteurs, fil, souvenirs, documents) → JSON à 6 champs | `ephemere/agents_llm.py` (`_consigne`, `decider`) | monde → `perception.v1`, `decision.v1` | `llm.py`, `rag.py` | **Implémenté** | `test_agents`, `test_memoire`, `test_contrat` (empreinte du prompt `ceb1fc47a4f9`) | Pas de contrainte de schéma par défaut ; dérives détectées a posteriori (`detecter_derive`) |
| Règles v1 | Seuil sur l'adoption perçue, par profil | `regles_v1.py` | adoption perçue → décision | — | **Implémenté** | `test_agents` | **N'utilisent aucun message** : le sens ne se propage pas chez eux |
| Interactions et transmissions | Fil public, messages adressés (mémoire du destinataire), conversations (`--conversation`, désactivées par défaut) | `monde.py` (`publier`, `adresser`), `dialogue.py` | décisions → `publication.v1`, `replique.v1` | — | **Implémenté** | `test_dialogue`, `test_interactions` | Plafond de lecture (§5.3) |
| Propagation du sens | v1 : implicite (le LLM lit) ; v2 : attribuée par le moteur (`decision.v2.sources`) | `regles_v2.py`, `phenomenes.py` | — | — | **v1 PARTIEL** (non tracé), **v2 implémenté** | `test_phenomenes`, `test_profondeur_contenus` | En v1, aucune attribution : le LLM ne cite pas ses sources |
| Graphes sociaux (P4) | Projection du journal en graphe typé, réseaux, communautés | `graphe_social.py`, `reseaux.py`, `interactions_sociales.py` (gelés) | journal → graphe | — | **Implémenté** (analyse) | `test_graphe_social`, `test_reseaux`, croisement networkx (714 vérifications, rapport du 9/12) | `reseau.v1` statique pendant un run |
| Transformation et déclin (P5) | Catégories, épisodes, transmissions, communautés par fenêtre | `transformation.py` | journal → JSON | P4 gelé | **Implémenté** (analyse) | `test_transformation` (63 contrôles), plancher A/A | Aucune donnée de déformation textuelle |
| Mémoire individuelle (v1) | 8 décisions et 30 échanges par agent ; dans le prompt : 4 récents et le plus ancien échange | `monde.memoriser`, `agents_llm.choisir_souvenirs` | décisions et échanges → `perception.v1.souvenirs` | — | **Implémenté** | `test_memoire` | Pas de mémoire collective dans le moteur |
| Mémoire L1–L4, constructeur de contexte (P3) | Niveaux, provenance, statuts épistémiques | `memoire_niveaux.py`, `rag_memoire.py`, `contexte_memoire.py` | journal → contexte rejoué | moteur (lecture) | **Hors moteur, jamais montré à un modèle** (par décision) | `test_contexte_memoire` (52), `test_memoire_niveaux`, `test_rag_memoire` | L2 et L3 dynamiques non implémentés |
| RAG | TF-IDF lexical sur un corpus statique, filtré par jour et par groupe, k = 3 | `ephemere/rag.py`, `corpus/` | requête du profil → `recuperation.v1` | — | **Implémenté** | `test_rag` | Requête fixe par profil et état ; pas d'embeddings ; corpus non enrichi pendant un run |
| Événements et contrat | 1.11.0 et 2.x ; refus avant effet ; rejets isolés | `ephemere/contrat.py`, `schemas/` | — | — | **Implémenté** | `test_contrat`, `test_schema_json`, `test_identifiants` | Schéma JSON plus tolérant que le contrat sur 4 points (réserve P2-5) |
| Kafka | Publication après écriture ; `acks=all`, idempotence ; topic des commandes | `ephemere/bus.py`, `kafka_durable.py` | journal → topic | kafka-python | **Implémenté** | `test_kafka_*`, `integration_*` (broker jetable, rapports du 12/12) | Facultatif pour les expériences : le journal fait foi |
| Pont | Kafka → `Campus` (état) → WebSocket ; commandes → accusé → topic ; v2 : injections refusées | `pont.py`, `ephemere/campus.py` | topic, narrations → scène | websockets | **Implémenté** | `test_pont_rattrapage`, `test_pont_rejets`, `test_campus`, `test_inspection_fidele` | Toute commande est marquée `scene_godot`, quel que soit le client |
| Ollama | qwen2.5:7b (`845dbda0ea48`) et qwen2.5:3b (`357c53fb659c`), Q4_K_M | `ephemere/llm.py`, `config/tessaline.json` | prompt → JSON | serveur local | **En service** | — | Version **0.40.22** (§8) |
| Narratrice | Faits calculés sans LLM ; le modèle choisit des faits et écrit au plus 2 lectures, validées | `narratrice.py`, `ephemere/narration.py` | journal → `narration.v1` | llm (7B, température 0,3) | **Implémenté** | `test_narratrice`, `test_narration_injection` | Mode réel fragile : 5 narrations partielles sur 6 (rapport du 12/12) |
| Journal (écran) | Liste des événements reçus | `godot/main.gd` (`_journal`, `_noter`) | flux du pont | — | **Implémenté** (17/12) | `verifier_2d3d`, `verifier_refonte` | Tampon borné (`JOURNAL_MAX`) |
| La Criée (écran) | Publications publiques et injections reçues | `main.gd` (`_criee`) | flux du pont | — | **Implémenté** | idem | Fusion des textes identiques, sauf pour les injections |
| La Criée (corpus) | Documents statiques lus par le RAG | `corpus/criee_*.md` | — | — | **Statique** | `test_rag` | Aucune publication d'agent n'y entre |
| Godot 2D/3D | Rendu de l'état reçu, aucune simulation | `main.gd`, `representation.gd`, `campus3d_stylise.gd`, `personnage3d.gd`, `campus3d.gd` | flux du pont → écran ; boutons → commandes | pont | **Implémenté** | 6 vérificateurs `.gd` | Rendu non validé par l'utilisatrice (17/12) ; injections désactivées en v2 et en rejeu |

---

## 4. Flux de bout en bout

### A. Vie d'un agent LLM (v1, mode synchrone) — *CONFIRMÉ*

| Étape | Code | Ce qui est réellement transmis au modèle | Ce qui est seulement conservé |
|---|---|---|---|
| 1. Début du pas | `tourner_synchrone` : `horloge.aller_a`, puis `traiter_injections` | — | `injection.v1` |
| 2. Récupération | `DecideurLLM._recuperer` → `rag.Base.chercher(requete_de(agent), jour, groupe, k)` | titre, source et 220 premiers caractères de chaque passage | `recuperation.v1` (requête, ids, scores) |
| 3. Perception | `_consigne` | prénom, profil, groupe, personnalité, date, situation, porteurs du groupe (noms), effectif du campus et tendance, **jusqu'à 6** messages non lus, souvenirs (4 récents et le plus ancien échange), documents | `perception.v1` : messages (auteur, t_sim, texte), souvenirs, ids des documents, vue, `violations_c6`, réponse brute mot pour mot |
| 4. Décision | `client.json` (température 0,9, graine dérivée de `(graine du run, decision:agent:t_sim)`, `response_format` en `json_object`) | — | `decision.v1`, mesure (latence, tokens, essais) |
| 5. Contrôle | `detecter_derive` (assistant, fuite de consigne, langue, incohérence porte/raison) | — | En cas d'incident, l'agent garde l'état de la veille (`valide=false`) |
| 6. Application | après **tous** les agents du pas (simultanéité) : `enregistrer`, puis `appliquer` | — | publication au fil, message adressé à la mémoire du destinataire, `memoriser` |
| 7. Lecture marquée | `monde.marquer_lu(agent, t)` juste après la décision | — | `vu_jusqu_a` avance jusqu'au **dernier** message publié, même au-delà des 6 lus (§5.3) |

Les agents ne reçoivent **aucun identifiant** des messages ni des documents. Ils voient « prénom : texte ».

### B. Propagation d'une information (v1) — *PARTIEL*

| Étape | Trace | Constat |
|---|---|---|
| Création | `decision.v1.publication`, puis `publication.v1` | Le texte est daté et attribué |
| Réception | `perception.v1.messages[]` (auteur, t_sim, texte) | Le contenu est retrouvable, mais **sans identifiant** : le lien publication → lecture se fait par (auteur, t_sim, texte) |
| Interprétation | `decision.v1.categorie`, `sens`, `raison` | **Aucune source citée.** On ne sait pas quel message a influencé la décision |
| Transmission | une nouvelle publication de l'agent | Une reprise ne se détecte que par la similarité des textes, qui n'est pas mesurée (P5 §0) |

**Conclusion.**
- En v1, la propagation est **observable** (qui a lu quoi, puis ce qu'il a décidé), mais elle n'est **pas attribuable**.
- En v2, l'attribution existe (`decision.v2.sources`). Mais c'est le **mécanisme** du moteur qui l'écrit, pas une inférence (limite déclarée au gel).

### C. Mémoire — *CONFIRMÉ pour le moteur, hors moteur pour P3*

| Étape | Constat |
|---|---|
| Observation et stockage | `memoriser` garde 8 décisions et 30 échanges par agent. Un échange privé n'entre que dans la mémoire du destinataire (`Monde.adresser`), et pas entre groupes en cloisonnement |
| Provenance | Un souvenir garde `t_sim` et un texte (« X m'a dit : … »), mais pas d'id du message d'origine |
| Récupération | `choisir_souvenirs` : règle fixe, sans pertinence |
| Présentation | dans le prompt (section « Ce dont tu te souviens ») ; avec `--memoire-sens`, le sens choisi alors est ajouté |
| Fuites | **Fil** : les messages de portée « groupe » ne sont lus que par ce groupe ; en cloisonnement, plus aucun message d'un autre groupe, sauf les injections (`_autre_groupe`). **RAG** : `lisible_par(groupe)` et `existe_au_jour(jour)`. **Contrôle C6** : tout élément postérieur à l'instant de décision est compté comme violation. Le rejeu P3 de 44 runs et 7 863 prompts ne trouve aucune fuite (rapport `FINALISATION_P3.md`, non recalculé ici) |
| Mémoire collective | **Non implémentée** dans le moteur. Ce qui s'en approche : le fil public et le corpus statique |

### D. Injection externe — *CONFIRMÉ (v1)*, avec deux réserves

| Étape | Preuve |
|---|---|
| Commande | `main.gd::_injecter` envoie `{"type":"injection","nature","details":{}}` et trace `clic_humain`, `clic_simule` ou `demande_programme` |
| Pont | Accusé avec `commande_id`, publication dans `ephemere.commandes`. Refus en v2 ou avec `--sans-injections` |
| Simulation | `traiter_injections` au **début du pas suivant** : vérification avant effet, puis `commandes.appliquer` (article au fil, auteur `_injection`), puis `injection.v1` (texte, auteur, `commande_id`, `t_sim_scene`, statut) |
| Perception | Article dans `perception.v1.messages` (auteur `_injection`) |
| Narration | Depuis le 17/12, un fait obligatoire par injection (`narration.faits`) ; rapprochement causal interdit |

**Preuve réelle du 17/12** (`runs/demo_clic_humain_01.*`), un run de démonstration :
- le clic de l'utilisatrice est tracé `clic_humain` (bouton enfoncé, fenêtre macOS) ;
- l'accusé porte le même `ref` ;
- le journal contient `injection.v1` seq 80, de nature `message`, appliquée à J04 avec le même `commande_id` ;
- la scène l'a reçue (même `ref`) ;
- l'article a été **perçu par les 10 agents LLM sur 10** ;
- le pont n'avait qu'une seule scène connectée.

`tests/verifier_clic_godot.py` échoue sur ce run, parce qu'il ne cherche que `relais_massif`. **Le clic sur « Relais massif » reste NON DÉMONTRÉ.**

**Réserves.**
- **Identité de l'article dans la perception.** L'entrée du fil ne porte ni `commande_id` ni seq : le lien entre `injection.v1` et une lecture se fait par le texte et l'auteur `_injection`. Deux injections au même texte par défaut ne se distinguent pas dans une perception. *PARTIEL*
- **Pour le modèle, l'article n'est pas marqué comme externe.** Il apparaît comme « Le journal etudiant : … », au même rang qu'un message d'étudiant. C'est voulu (le campus voit un article), mais il faut le dire.
- **Latence.** Un pas, parfois deux en mode réel : clic à J02, application à J04 dans `demo_clic_humain_01`. C'est conforme à D3 (pas d'effet au milieu d'un pas).

### E. Espaces de restitution

| Espace | Source réelle | Même information ? | Article injecté |
|---|---|---|---|
| Fil (monde, lu par les agents) | `Monde.fil` | référence | auteur `_injection`, sans id |
| Fil (état affiché, onglet Réseau) | `campus.py::_injecter`, depuis `injection.v1` | oui, reconstruit à partir du même événement | entrée **non fusionnée**, avec nature, source, `commande_id`, seq et statut (17/12) |
| Journal (écran) | `main.gd::_noter`, sur chaque événement reçu | oui | texte et provenance |
| Criée (écran) | `main.gd::_noter`, publications et injections | oui | « injection (source) », provenance |
| Criée (corpus) | `corpus/criee_*.md` | **non** : documents statiques, indépendants du run | jamais |
| Narration | `narration.faits`, depuis le journal | oui (faits calculés, sans LLM) | fait obligatoire depuis le 17/12 ; **aucune narration Ollama réelle sur une injection** |

**Constats.**
- **Une seule source pour l'affichage.** Les quatre espaces affichés (fil, Journal, Criée de l'écran, narration) dérivent tous du **même journal**. Aucun ne republie l'article. *CONFIRMÉ*, banc `verifier_refonte.gd`.
- **Deux Criée sans rapport entre elles.** « La Criée » désigne à la fois un écran (publications reçues) et un corpus statique lu par le RAG. *ANOMALIE de vocabulaire* : risque de confusion dans les rapports (déjà signalé, I3).
- **Information reçue et information vérifiée.** La narratrice distingue constat (texte du fait), interprétation et incertitude. Le validateur rejette une cause non étayée et, depuis le 17/12, une interprétation qui rapproche une injection d'un autre fait. *CONFIRMÉ* par les tests.
- **Version du validateur.** `VERSION_VALIDATEUR` est restée à 4 malgré le changement de comportement du 17/12. Les narrations existantes se rejouent à l'identique, mais une future narration sur un run avec injection ne se distinguera pas par sa version. *ANOMALIE mineure*, introduite par la refonte.

### F. Visualisation Godot — *CONFIRMÉ* (automatique), rendu *NON DÉMONTRÉ* auprès de l'utilisatrice

- **Aucune simulation dans Godot.** `representation.gd` traduit l'état reçu, et les effets visuels ne naissent que d'événements (contrôle 9 de `verifier_2d3d`).
- **Bascule 2D/3D sans réinitialisation.** 18/18 contrôles en v1 et en v2 à 50 agents (17/12).
- **Couleurs** prises dans `COULEURS`. Halo, anneau de retrait et losange conformes à l'état (banc `verifier_refonte`, 27/27).
- **`abandon`** est un champ d'affichage dérivé des `decision.v1` par `campus.py`. Il n'entre dans aucune mesure.
- **Écart possible entre deux valeurs d'adoption** : la mini-courbe ne trace que les relevés, et le bandeau donne l'état courant entre deux relevés. Déclaré.

---

## 5. Mémoire et provenance

1. **Mémoire du moteur.** Aucune fuite entre agents ni entre groupes n'est trouvée dans le code : échanges privés au destinataire, portée de groupe respectée, cloisonnement appliqué au fil comme aux messages adressés. *CONFIRMÉ*
2. **Provenance des souvenirs.** Elle est datée et attribuée en texte (« X m'a dit »), mais sans identifiant. Le rejeu P3 la reconstruit, avec 33 éléments sans provenance, tous dans `demo_d3_direct_llm_106` : les injections d'avant leur journalisation. *CONFIRMÉ* (rapport P3)

### 5.3 Le plafond de lecture du fil — ANOMALIE (v1), limite déclarée (v2)

**Le mécanisme.**
- `Monde.fil_visible` rend `vus[-limite:]`, les **derniers** messages non lus : `limite=6` en v1 (`agents_llm.py:465`), `publications_lues=5` en v2 (`monde_v2.py:129`, `tessaline_v2.json`).
- Puis `marquer_lu` avance le curseur jusqu'au dernier message publié (`simuler.py:417`, `monde_v2.py:130`).
- Les messages au-delà du plafond ne sont **jamais lus**, sans aucune trace.

| | Perceptions | Au plafond |
|---|---|---|
| v1, tous les journaux de `runs/` | 7 914 | **2 107 (26,6 %)** |
| v2, A/A `runs/p4_aa/` (60 runs) | 75 000 | **16 235 (21,6 %)** ; 19,2 % des jours ont plus de 5 publications publiques |

**Le biais.** Dans un pas, les publications sont ajoutées dans l'**ordre fixe des agents** (`monde.agents.values()`). Quand le plafond mord, ce sont toujours les premiers auteurs de l'ordre qui sont perdus.
- Dans `exp_reference_llm_reference_01`, le nombre de lectures par publication monte de 7,0 à 8,9 avec la position de l'auteur.
- Dans l'A/A v2, le premier décile d'agents est lu 32 fois par publication, contre 42 à 46 pour les autres.
- En v2, ce chiffre est confondu avec le profil (l'ordre de la population suit les profils). C'est donc une indication, pas une mesure d'effet.

**Conséquences.**
- **v2 (Q1/Q2).** La règle est déclarée dans la configuration gelée (« les publications_lues dernières publications non lues »). Elle est identique dans toutes les conditions et toutes les graines, donc elle ne biaise pas le **contraste**. Mais elle façonne le canal public que Q2 manipule, et elle doit figurer dans l'interprétation. **Ne pas la changer** : ce serait un nouveau modèle, et l'A/A deviendrait caduc.
- **v1.** Rien ne documente ce choix comme règle du modèle. Toute analyse de propagation entre agents LLM (Q3, Q4, effet du social, T-series) hérite d'une perte silencieuse dépendant de l'ordre. **À décider avant un protocole LLM** :
  - tracer les messages non lus ;
  - ou ordonner les messages au hasard avec une graine ;
  - ou déclarer la règle.

---

## 6. Injection et espaces de restitution

Voir §4.D et §4.E. Résumé des statuts :

| Point | Statut |
|---|---|
| Chaîne commande → pont → topic → journal → perception (v1) | **CONFIRMÉ** (client témoin le 12/12, clic humain le 17/12) |
| Texte, auteur, `commande_id` et statut conservés dans `injection.v1` | **CONFIRMÉ** |
| Article retrouvé dans le fil, le Journal, la Criée et la narration, sans duplication | **CONFIRMÉ** (banc contrôlé), sauf la narration Ollama réelle : **NON DÉMONTRÉ** |
| Identité de l'article dans la perception d'un agent | **PARTIEL** (texte seulement) |
| Injections en v2 | **Non réalisé**, par décision (le pont refuse) |
| Clic humain sur « Relais massif » | **NON DÉMONTRÉ** (clic humain démontré sur « Rumeur ») |
| Distinction d'un client humain et d'un autre client | **PARTIEL** : la trace de la scène distingue les origines, mais le pont marque `scene_godot` pour tous |

---

## 7. Visualisation Godot

Détail dans `documentation/godot/REFONTE_VISUELLE_GODOT.md`. Points d'audit :

- Le rendu est mesuré automatiquement (taille des étudiants ×4,5, remplissage, conformité de l'état), mais **pas validé à l'œil par l'utilisatrice**, ni au projecteur. *NON DÉMONTRÉ*
- Avec 50 agents, les grands groupes débordent sur le bâtiment de devant. *Limite déclarée.*
- Les boutons d'injection sont désactivés en v2 et en rejeu : l'interface ne peut pas bousculer une expérience Q1/Q2. C'est cohérent.
- Le contrat du flux (`etat`, `evenement`, `narration`, `accuse`) n'a pas changé. Le message envoyé par un clic est identique à l'ancien. *CONFIRMÉ*

---

## 8. Modèles et infrastructure

| Point | Constat | Statut |
|---|---|---|
| Modèles installés | qwen2.5:3b `357c53fb659c`, qwen2.5:7b `845dbda0ea48`, Q4_K_M, les mêmes empreintes que dans les gels | CONFIRMÉ (`/api/tags`) |
| Version d'Ollama | **0.40.22** ; les gels ont été faits sous 0.40.12 (mémoire), 0.40.16 (B1), 0.40.17 (T1/T2) et 0.40.19 (T4, T5, reproduction 20/20) | **ANOMALIE de reproductibilité** : la reproduction n'est pas revérifiée sous 0.40.22 |
| Modèle des agents | Selon `population.py` : `llm_grand` (7B) ou `llm_petit` (3B) par agent | CONFIRMÉ |
| Modèle de la narratrice | `llm_grand` (7B), température 0,3, `max_tokens` 600, 2 essais | CONFIRMÉ (`narratrice.py`) |
| Génération des agents | Température 0,9, graine par appel = SHA-256(graine du run : clé), `response_format: json_object`, pas de `max_tokens`, `num_ctx` non fixé (valeur par défaut d'Ollama) | CONFIRMÉ (`llm.py`) |
| Taille des prompts | 6 915 appels mesurés : **1 507 tokens au maximum** ; aucun au-delà de 2 000 | CONFIRMÉ : pas de troncature du contexte constatée, mais une marge de 25 % seulement si la valeur par défaut était de 2 048 |
| Erreurs et reprises | 3 essais ; un 429 attend ce que demande le serveur (au plus `attente_max`) ; une erreur réseau double l'attente (jusqu'à 60 s) ; un HTTP ≠ 429 abandonne ; délai de 90 s par appel ; un échec donne une décision invalide (état de la veille gardé) | CONFIRMÉ |
| Réel et simulé | Rejeu P7 : réponses enregistrées rendues mot pour mot, URL vers un port fermé (aucun appel possible) | CONFIRMÉ (`demo_integration.INJOIGNABLE`, rejeu complet) |
| GPU | `/api/ps` vide au moment de l'audit (aucun modèle chargé). Apple M3 Pro (Metal) d'après les journaux Godot. L'usage effectif du GPU par Ollama **n'est pas tracé** dans les journaux | NON DÉMONTRÉ |
| Volume d'appels | `demo_clic_humain_01` (6 jours) : 15 appels au 7B et 36 au 3B, 257 s de LLM. Une référence de 25 jours : environ 786 appels (A105) | CONFIRMÉ |
| Changements de code des agents depuis T1–T5 | `agents_llm.py` et `llm.py` modifiés le 8/12 (P3–P7) : compte C6 en synchrone, réponse brute non tronquée, `latence_s` qui inclut désormais pauses et reprises. **Prompt inchangé** (`EMPREINTE_PROMPT` toujours `ceb1fc47a4f9`, vérifiée par `test_contrat`) | CONFIRMÉ. **Effet possible en asynchrone** : le temps de réflexion simulé dépend de `latence_s` |

**Sources de variation entre deux runs LLM :**
- la version d'Ollama et de llama.cpp ;
- le matériel et la charge : une narratrice en parallèle partage le serveur ;
- le mode asynchrone, où la latence réelle devient du temps simulé ;
- les quotas et reprises, qui changent les incidents ;
- la température de 0,9 : la graine stabilise un appel identique, mais toute divergence d'état se propage ;
- `num_ctx` non fixé.

En mode synchrone avec le même Ollama, la reproduction a été mesurée à 20/20 (T5, sous 0.40.19).

**Kafka** n'est pas nécessaire à une expérience : le journal est écrit avant la publication, et la publication ne change rien au run. *CONFIRMÉ* (`executer_v2`, `bus.py`)

---

## 9. Audit scientifique des hypothèses

### 9.1 Q1 et Q2 (gelés le 9/12, additif A1 le 12/12) — formulations exactes

Source : `PROTOCOLE_EXPERIMENTAL.md`, Partie 2, et `GEL_Q1_Q2.md`.

| | Q1 | Q2 |
|---|---|---|
| Question (texte gelé) | « Les ponts entre groupes réduisent-ils la séparation des sens ? » | « Le canal public porte-t-il la diffusion du sens « ringard » ? » |
| Conditions | `temoin` contre `cloisonne` (`--cloisonne`) | `temoin` contre `public_coupe` (`--canal-public-coupe`) |
| Primaires (Holm sur la question) | `divergence_js_exces_finale`, `assortativite_sens_finale` | `ringard_profondeur_attribuee`, `ringard_jour_mi_diffusion`, `ringard_adoptions` |
| Secondaire déclarée | toutes les autres mesures, p brute | idem, plus `ringard_profondeur_contenus` (additif A1, p brute, jamais confirmatoire) |
| Contrôle de manipulation | `run.v2.cloisonne` vrai ; aucun lien `reseau.v1` entre groupes ; `sens_part_attribuee_intergroupe` = 0 | `run.v2.canal_public` faux ; 0 publication perçue |
| Mécanisme du moteur | v2 : sans pont, les sens ne passent plus entre groupes (observations et messages restent intra-groupe) | v2 : les publications portent un sens (catégorie) ; les observations portent un fait |
| Données | 30 runs par condition, v2 à règles, 50 agents, 25 jours, graines 300–329, `tessaline_v2`, sans énergie | idem |
| Test | Permutation de la différence des moyennes, 9 999 permutations, graine 0, bilatéral, α = 0,05, Holm ; en plus g de Hedges et δ de Cliff ; p appariée en sensibilité | idem |
| A/A (60 runs, graines 900–959) | faux positifs 1,5 % et 3,5 % ; MDE g = 0,80 | 5,5 %, 6,0 % et 4,5 % ; MDE g de 0,84 à 0,86 ; mi-diffusion non définie dans 3 runs sur 60 |
| Taux global de faux positifs | 3,6 % sur 43 mesures, **4,37 % sur les 35 informatives** (erratum A2) | idem |
| Interprétation permise | « La manipulation X change la mesure M » au niveau du run ; un résultat nul se lit « aucun effet plus grand que le MDE » | idem |

### 9.2 Ce qui peut invalider ou rendre non interprétable

| Risque | Q1 | Q2 | Statut |
|---|---|---|---|
| Gel rompu (`simuler.py`) | oui | oui | **ANOMALIE bloquante** (§11, C1) |
| Contrôle de manipulation en échec | arrêt (`experiences_phase4.verifier`) | arrêt | prévu |
| Effet mécanique de la manipulation | L'assortativité sur `CONNAIT` est calculée sur le graphe que la manipulation change (limite déclarée) ; l'excès de JS est de premier rang | — | déclaré |
| Effet plus petit que le MDE | invisible | invisible | déclaré |
| Plafond de lecture des publications (§5.3) | — | Le canal public « témoin » est un canal borné à 5 et ordonné ; l'effet mesuré est celui de la suppression de **ce** canal-là | à écrire dans l'interprétation (non déclaré au gel sous cet angle) |
| Profondeur = attribution du moteur | — | elle mêle les sources du sens perçu et du sens personnel ; 18,3 % des adoptions viennent d'observations seules | déclaré (additif) |
| Témoin commun à Q1 et Q2 | dépendance | dépendance | déclaré (Holm à l'intérieur de chaque question) |
| Pas d'intervalle de confiance (A3) | lecture de l'ampleur incomplète | idem | **décision ouverte** |
| Généralisation aux LLM | **impossible** | **impossible** | à écrire partout |
| Les groupes structurent déjà le monde | une modularité ou une NMI élevée ne prouve pas une émergence | — | déclaré (Partie 3) |

### 9.3 Autres hypothèses du projet (hors gel Q1/Q2)

| Hypothèse | Statut | Remarque |
|---|---|---|
| Mémoire : « Rappeler explicitement à un agent LLM la signification qu'il donnait au ruban […] rend-il son sens individuel plus persistant ? » (`PROTOCOLE_MEMOIRE.md`, gelé le 4/11) | **Arrêtée** après A105 : 1 run sur 15 | Gel des 2 fichiers intact. Mais l'environnement a changé (Ollama 0.40.12 → 0.40.22), et le lanceur vérifie les empreintes des modèles, **pas la version d'Ollama** |
| H6 (effet du social par les ombres) | Mesurée graine par graine dans les séries de référence (5 graines) | Sans A/A LLM, aucune conclusion au-delà de l'indicateur gelé |
| T1/T2, T4, T5 (effets du modèle et du monde) | Faits (T1/T2 le 25/11, T4 et T5 en novembre et décembre) | Leurs gels citent des versions de `agents_llm.py` et `llm.py` qui ont changé depuis (traçabilité seulement) |
| Q3 (discours contre social), Q4 (rumeur injectée) | **Projets non gelés**, exploratoires | Q4 n'a qu'une rumeur dans le corpus. Q4 est touchée par le plafond v1 (§5.3) |
| Indicateurs P5 | Définis **avant** le code, seuils fixés (`transformation.SEUILS` = JSON), 3 révisions datées | Analyse seulement, non confirmatoire. Plancher A/A : divergence de sens dans 12 runs sur 60 |
| Secondaire A1 | Écrite avant les runs, non confirmatoire | « ne remplace jamais la primaire » |

**Cohérence entre implémentation, indicateurs et protocole :**
- les 5 empreintes de l'additif A1 et les 5 de P5 correspondent aux fichiers présents ;
- les deux empreintes de P3 aussi ;
- seul `simuler.py` diverge.

*CONFIRMÉ* par recalcul (17/12).

---

## 10. Runs et données existants

Inventaire en lecture des journaux principaux de `runs/` (hors fichiers annexes) : 252 journaux, dont 60 dans `runs/p4_aa/`.

| Catégorie | Exemples | Effectif | Exploitable pour une comparaison scientifique ? |
|---|---|---|---|
| **A/A calibrage P4** (v2, règles) | `runs/p4_aa/p4_aa_n50_g900..959` | 60 | **Oui**, pour calibrer Q1/Q2 (déjà fait) |
| **Expériences Q1/Q2** | `runs/p4_exp/` | **0** | Pas encore lancées |
| Séries à règles v1 | `exp_socle_*`, `exp_complet_baseline_*`, `*_temoin_cloisonne_*`, `exp_meneurs_baseline_*`, `c8_*`, `c7k_*` | environ 140 | Inutilisables pour P4 (« aucune interaction », protocole) ; utiles pour la sobriété et la charge |
| Séries v2 à règles | `exp_tailles_v2_*`, `c7_*` | 21 | Contrôle positif P4 (exposition → adoption) |
| **Runs LLM de référence** (v1) | `exp_reference_llm_reference_01..05` | 5 | Oui, en descriptif (gelés comme référence de l'expérience mémoire) ; n = 5, pas d'A/A |
| Runs LLM expérimentaux | `exp_complet_llm_*` (6), `exp_meneurs_llm_*` (6), `exp_memoire_A_g105` (1), `explo_*` (5), `frontiere_*` (2) | 20 | Exploratoires ; petites séries ; configurations différentes |
| Validation technique | `c1_*`, `n4–n6_*`, `verif_godot_hyp`, `exp_x0_repro_a/b` (reproduction), `essai*` | une vingtaine | Non (techniques) |
| **Démonstrations** | `demo_*`, `demo3d_*`, `demo_d3_direct_llm_106` (6 injections), `demo_clic_humain_01` (1 injection, clic humain, 17/12) | une dizaine | **Non.** Une seule graine, pannes provoquées, injections ponctuelles |
| Tests synthétiques | `tests/donnees_phase4/`, `tests/synthetiques_phase4.py`, `synthetiques_phase5.py`, `tests/donnees_refonte_godot.py` | — | Non : ils vérifient le code |

**Ne pas confondre :**
- un test technique réussi (contrat, rejeu, chaîne, Godot) avec une hypothèse validée ;
- un run de démonstration avec un run d'expérience.

Aucune hypothèse du projet n'est aujourd'hui **validée expérimentalement**.

---

## 11. Anomalies et risques, par criticité

### Critiques (bloquantes pour le prochain run confirmatoire)

| # | Constat | Preuve | Effet |
|---|---|---|---|
| **C1** | Empreinte de `simuler.py` ≠ gel Q1/Q2 | `a3b83b6a…` aujourd'hui contre `a4d7a709…` au gel ; changement introduit par `586e59a` (12/12 20:00) : 5 lignes dans `executer_v1` (`seuil` dans `population.v1`) | Le chemin v2 n'est pas touché à la lecture du diff, mais la règle du gel impose un **additif daté avant les runs**, et de préférence une preuve de non-régression v2 (A/A régénéré à l'identique pour une graine, dans un dossier temporaire) |
| **C2** | Travail non mis à l'abri | `main` local = `586e59a`, absent d'`origin/main` (`bf6cdb6`) ; 35 entrées non commitées (Lot 2 B2, refonte, rapports) | Une seule copie. Risque de perte et traçabilité incomplète des versions utilisées par un run |

### Élevées

| # | Constat | Effet |
|---|---|---|
| E1 | Les expériences confirmatoires (v2) et les agents LLM (v1) sont disjoints | Aucun résultat Q1/Q2 ne parlera des LLM. À écrire dans toute présentation |
| E2 | Plafond de lecture et ordre fixe en v1 (§5.3) : perte silencieuse dans 26,6 % des perceptions | Biais sur toute analyse de propagation entre LLM (Q3, Q4, effet du social) |
| E3 | Version d'Ollama 0.40.22, différente de celles de tous les gels LLM ; aucune vérification de version par le lanceur de l'expérience mémoire | Reproductibilité LLM non garantie tant qu'elle n'est pas revérifiée |
| E4 | A3 (intervalle de confiance) non décidé | Si on le décide après les runs, c'est une décision prise après avoir vu les données |
| E5 | Pas d'A/A LLM ; séries LLM de n = 5 | Une p exacte ne peut pas descendre sous 0,008 sans correction (protocole) ; aucune conclusion confirmatoire possible côté LLM |

### Moyennes

| # | Constat |
|---|---|
| M1 | En v1, propagation non attribuable : le LLM ne cite pas ses sources, et les messages n'ont pas d'identifiant dans la perception |
| M2 | Identité de l'article injecté dans la perception : texte seulement |
| M3 | Le pont marque `scene_godot` pour tout client : l'origine n'est établie que par la trace de la scène |
| M4 | La narratrice réelle est fragile (5 partielles sur 6, rapport du 12/12) ; aucune narration réelle d'une injection |
| M5 | `num_ctx` non fixé (marge de 25 % au plus grand prompt observé) |
| M6 | En asynchrone, `latence_s` inclut désormais pauses et reprises (P4) : le temps simulé d'un run asynchrone n'est plus comparable aux runs d'avant le 8/12 |
| M7 | Gels T1/T2, T4 et T5 : empreintes de `agents_llm.py` et `llm.py` caduques (changements de traçabilité, prompt identique) |
| M8 | La refonte a changé le validateur de narration sans incrémenter `VERSION_VALIDATEUR` |

### Faibles et documentaires

- **F1.** I1 à I4 de la validation du 12/12, toujours ouvertes : `VERIFICATION_P4` en retard, 3,6 % contre 4,37 %, qualifications de `INTEGRATION_V1`, empreintes non ancrées.
- **F2.** R1 : trois tests écrivent puis suppriment des `_test_*` dans le vrai `runs/`. Aucun reste constaté le 17/12, mais la date du dossier change.
- **F3.** R2 : la suite exige l'historique Git.
- **F4.** « La Criée » désigne à la fois un écran et un corpus.
- **F5.** `tests/verifier_clic_godot.py` ne sait vérifier que `relais_massif`.
- **F6.** Rendu Godot non validé par l'utilisatrice ; chevauchements à 50 agents.

---

## 12. Préparation du prochain protocole

### 12.1 Recommandation : lancer Q1/Q2 tel que gelé, après 4 préalables

Q1/Q2 est la seule expérience **confirmatoire** prête : plan exécutable, A/A, MDE, contrôles de manipulation, sorties qui refusent d'écraser. Elle coûte quelques minutes et aucun appel LLM.

**Préalables, dans cet ordre, sans rien changer aux définitions :**
1. **Additif daté « A2-simuler »** à `GEL_Q1_Q2.md`, écrit avant tout run. Il doit contenir :
   - le diff de `586e59a` sur `simuler.py` ;
   - la nouvelle empreinte ;
   - la justification (chemin v1 seulement) ;
   - une preuve de non-régression v2 : un A/A régénéré pour une graine dans un dossier temporaire, identique octet pour octet, hors horodatages, au journal `runs/p4_aa` correspondant, ou bien `reference_phase2.py --comparer`.
   - Autre voie : restaurer `simuler.py` du gel pour les runs. Ce serait plus simple, mais cela retire D2.
2. **Décider A3 :**
   - soit aucun intervalle ;
   - soit un intervalle bootstrap descriptif par run, calculé après coup, présenté comme non confirmatoire, sans changer test ni primaires (`statistiques.bootstrap_grappes` existe déjà).
   - L'écrire dans l'additif **avant** les runs.
3. **Relecture du gel et de l'additif A1 par M. Baroud.** Citer 4,37 % (A2).
4. **Commit et push** de l'état exact qui produira les runs. Puis recalcul des 16 + 5 empreintes juste avant `--simuler`.

**Protocole (rappel du gel, sans modification) :**

| Rubrique | Valeur |
|---|---|
| Objectif | Q1 : effet des ponts entre groupes sur la séparation des sens. Q2 : effet du canal public sur la diffusion de « ringard » |
| Conditions | `temoin`, `cloisonne`, `public_coupe` |
| Population et durée | v2, 50 agents à règles, 25 jours, `tessaline_v2.json`, sans énergie |
| Modèles | aucun (règles) |
| Graines | 300 à 329, communes aux conditions (90 runs) |
| Événements externes | aucun (les injections n'existent pas en v2) |
| Données | `runs/p4_exp/p4_exp_<condition>_n50_g<graine>.jsonl` |
| Indicateurs | primaires du §9.1 ; secondaires : toutes les autres mesures, et `ringard_profondeur_contenus` (A1) |
| Test | permutation, 9 999 permutations, graine 0, bilatéral, α = 0,05, Holm par question ; g, δ, p appariée en sensibilité |
| Ordre | `--simuler`, `--verifier` (90 conformes, sinon arrêt), `--analyser Q1`, `--analyser Q2`, puis `profondeur_contenus.py --question Q2` |
| Reproductibilité | empreintes recalculées avant ; version de Python notée ; un run tiré au hasard régénéré à l'identique après |
| Réussite (de l'expérience, pas de l'hypothèse) | 90 runs conformes, contrôles de manipulation passés, sorties écrites sans écrasement, aucun écart au plan sans additif préalable |
| Inexploitable si | une empreinte diverge sans additif ; un contrôle de manipulation échoue ; un run est écrasé ou relancé de façon sélective ; une décision d'analyse est prise après lecture des résultats |
| Interprétation | Partie 3 du protocole. Un résultat nul se lit « aucun effet > MDE ». Pour Q2, ajouter que le canal coupé est un canal borné à 5 publications, ordonné (§5.3). Aucune extension aux LLM |

### 12.2 Pour un protocole LLM (exploratoire), décisions nécessaires avant tout run

Il ne doit pas être lancé dans la foulée. Avant tout run, il faut :
1. **Plafond de lecture v1** (§5.3) : déclarer la règle, ou la changer (ordre au hasard avec graine, ou trace des non-lus). Un changement est un nouveau modèle : nouvelle référence, nouvel A/A.
2. **Environnement figé** : version d'Ollama notée et vérifiée par le lanceur, empreintes des modèles, `num_ctx` explicite, mode synchrone, narratrice **pas** en parallèle.
3. **Reproduction de contrôle** sous la version d'Ollama courante, comme T5 (20/20) : refaire `exp_x0_repro` ou T5 en lecture comparée.
4. **Expérience mémoire** (gelée, 14 runs restants) :
   - soit reprendre avec un additif d'environnement (0.40.12 → version courante, preuve de reproduction) ;
   - soit la déclarer close à 1/15.
   - La reprise mêlerait des runs A100–A104 d'octobre et des runs E de décembre.
5. **Q4 (rumeur)** : à geler d'abord (conditions, jour d'injection tiré par graine, mesures, n). Elle dépend du point 1.
6. **A/A LLM** : sans lui, aucune p LLM n'est interprétable comme confirmatoire. Il faut décider du budget (environ 800 appels par run de 25 jours).

### 12.3 Décisions méthodologiques encore ouvertes

| Décision | Qui | Quand |
|---|---|---|
| Additif `simuler.py` (C1) | l'étudiante, relu par M. Baroud | avant Q1/Q2 |
| A3 (intervalle descriptif ou non) | l'étudiante et M. Baroud | avant Q1/Q2 |
| Plafond de lecture v1 | l'étudiante | avant tout protocole LLM |
| Reprise ou clôture de l'expérience mémoire | l'étudiante | avant tout run LLM |
| Statut des gels T1–T5 (empreintes caduques) | l'étudiante | pour le rapport final |

---

## 13. Verdict sur la maturité

| Domaine | Maturité |
|---|---|
| Socle événementiel, contrat, journal, rejeu | **Mûr.** Prouvé, testé, rejouable sans modèle |
| Kafka et pont | **Mûr** pour la démonstration ; inutile aux expériences |
| Moteur v2 et outils P4, A1, P5 | **Mûr pour Q1/Q2**, une fois C1 réglé par additif |
| Moteur v1 avec LLM | **Fonctionnel, pas prêt pour une conclusion.** Propagation non attribuable, plafond de lecture, environnement non figé, pas d'A/A |
| Mémoire et RAG | **Fonctionnels dans le moteur** (mémoire simple, RAG lexical). La mémoire P3 est **hors moteur**, et son effet n'est pas mesuré |
| Narratrice | **Fiable dans ce qu'elle affirme** (faits sans LLM, validateur), **pauvre en mode réel** |
| Godot | **Fonctionnel et conforme aux données** (tests automatiques). Rendu non validé par l'utilisatrice |
| Science | **Aucune hypothèse validée.** Une seule expérience confirmatoire est prête (Q1/Q2), et elle porte sur un modèle à règles |

### Ce qui fonctionne réellement

- La simulation v1 (LLM et règles) et v2 (règles), reproductible à graine égale en v2, et en v1 synchrone à environnement égal (20/20 sous 0.40.19).
- Le journal comme source de vérité, le contrat d'événements et ses refus, le rejeu complet sans modèle.
- La chaîne d'injection v1, du clic humain jusqu'à la perception des agents, sur une rumeur, le 17/12.
- Kafka idempotent, le pont, le rattrapage après coupure.
- Les outils d'analyse P4, A1 et P5, vérifiés sur synthétiques, croisés (networkx, recalcul indépendant) et calibrés en A/A.
- La narratrice factuelle (faits calculés, validateur, rejeu à 0 écart) et la narration des injections dans la table de faits.
- Godot 2D/3D, sans simulation dupliquée, conforme à l'état (46 tests Python et 6 vérificateurs Godot au vert le 17/12).

### Ce qui doit être vérifié pendant le prochain run (Q1/Q2)

- Les 16 empreintes du gel (avec l'additif C1) et les 5 de l'additif A1, recalculées juste avant `--simuler`.
- `--verifier` : 90 runs conformes, contrôles de manipulation (aucun lien entre groupes, 0 publication perçue).
- Le nombre de runs exclus de `ringard_jour_mi_diffusion`, par condition.
- La régénération à l'identique d'au moins un run, tiré au hasard, après coup.
- Les versions (Python, commit) écrites dans les sorties.

### Ce qui doit être corrigé ou décidé avant de lancer ce run

1. **C1** : additif daté pour `simuler.py`, avec la preuve de non-régression v2, ou retour à la version gelée.
2. **A3** : décision écrite.
3. **C2** : commit et push de l'état exact utilisé.
4. Relecture du gel et de l'additif A1 par M. Baroud ; citer 4,37 %.
5. Pour la présentation des résultats : écrire d'avance que Q1/Q2 portent sur un modèle à règles, et décrire le canal public de Q2 comme borné et ordonné (§5.3).

Hors Q1/Q2, avant tout run LLM : E2 (plafond v1), E3 (Ollama), E5 (A/A), et la décision sur l'expérience mémoire.
