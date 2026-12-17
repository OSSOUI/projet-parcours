# Protocole expérimental LLM : état, risques et corrections proposées

**Date :** 17 décembre 2026.
**Statut : PROPOSITIONS.** Aucune correction n'est implémentée. Le moteur v1 n'est pas modifié. Aucun appel à Ollama n'a été fait pour ce document. Aucune validation externe n'a eu lieu.
**Versions :**
- HEAD `586e59a` (branche `lot/a1-a3-b2-demonstration`) ;
- Ollama installé **0.40.22** ;
- modèles `qwen2.5:7b` `845dbda0ea48` et `qwen2.5:3b` `357c53fb659c` (Q4_K_M) ;
- empreinte de la consigne des agents `ceb1fc47a4f9`, inchangée.

**Champ :** les expériences qui utilisent le moteur v1 avec des agents LLM : mémoire (A/E), B1, T1/T2, T4/T5, et toute future série LLM. **Q1/Q2 n'est pas concerné** (moteur v2, règles seules).

---

## A. Pertes de messages dans le fil (moteur v1)

### A.1 Mécanisme (lecture du code)

1. `Monde.fil_visible(agent, t_sim, limite)` (`ephemere/monde.py:89-102`) renvoie les messages publiés depuis la dernière lecture (`vu_jusqu_a`), **tronqués aux `limite` derniers** (`vus[-limite:]`).
2. Les agents LLM l'appellent avec `limite=6` (`ephemere/agents_llm.py:465`).
3. `marquer_lu` (`simuler.py:417` et `:472`) avance ensuite `vu_jusqu_a` jusqu'à **tout** ce qui a été publié. Ce qui dépassait les 6 derniers n'est donc **jamais lu, et rien ne le trace**.
4. Les publications d'un pas sont ajoutées au fil **après** toutes les décisions du pas, **dans l'ordre fixe des agents**. Les messages des premiers auteurs sont donc les plus anciens du lot, et les premiers coupés.
5. Les injections sont ajoutées en début de pas. `relais_massif` remet `vu_jusqu_a` à 0.

**Différence avec v2 :** `publications_lues = 5` (`ephemere/monde_v2.py`, `config/tessaline_v2.json`) est une **règle déclarée du modèle**. En v1, la coupe est un effet de bord qui n'est déclaré nulle part dans les protocoles LLM.

### A.2 Mesure sur les runs existants (lecture seule)

**Méthode :**
- On reconstitue le fil de chaque perception à partir des événements du journal.
- On compare au champ enregistré `perception.v1.messages`.
- Runs étudiés : les 38 runs v1 synchrones, non cloisonnés, avec agents LLM, présents dans `runs/`.
- Le script est dans un dossier temporaire et n'écrit rien dans le dépôt.

| Grandeur | Valeur |
|---|---|
| Perceptions | 7375 |
| Reconstruction conforme à l'enregistré | 7255 (98,4 %). **37 runs sur 38 à 100 %.** Le seul écart est `demo_d3_direct_llm_106` (démonstration en direct, 117/237), que la reconstruction ne sait pas suivre ; il n'est pas expérimental |
| Perceptions avec perte | 1495 (**20,3 %**) |
| Messages candidats perdus | 5003 sur 33 383 (**15,0 %**) |
| Injections perdues | **0** |

**Par série :**

| Série | Perceptions avec perte | Messages perdus |
|---|---|---|
| `exp_complet_llm_synchrone_01-05` | 17,6 % | 11,3 % |
| `exp_reference_llm_reference_01-05` (dont les A gelés de l'expérience mémoire) | 13,3 % | 9,2 % |
| `exp_memoire_A_g105` | 16,8 % | 11,0 % |
| `exp_phase1_llm_synchrone_01` | 10,8 % | 5,6 % |
| `explo_02` à `explo_06` (dont B1) | **34,5 %** | **25,3 %** |
| `exp_x0_repro_a/b` | 0 % | 0 % |
| Démonstrations, essais, vérifications | 14,4 % | 10,1 % |

**Biais d'ordre :** messages perdus / publiés selon la position de l'auteur dans l'ordre des agents.

| Position | Perdus / publiés |
|---|---|
| 0–4 | **3203 / 1321** |
| 5–9 | 1038 / 710 |
| 10–14 | 518 / 552 |
| 15–19 | 244 / 363 |

Le même message peut être perdu par plusieurs lecteurs : le rapport peut donc dépasser 1. **Les premiers agents de la liste sont nettement moins lus que les derniers.**

**Correction d'un chiffre de l'audit global :** l'audit donnait 26,6 %. Ce chiffre comptait toutes les perceptions de 6 messages exactement, y compris celles où il n'y avait que 6 candidats. Le chiffre exact est celui ci-dessus. L'audit n'est pas réécrit. Cette correction le complète.

### A.3 Conséquences pour les résultats existants

- **Les résultats ne sont pas faux, mais le modèle réellement simulé contient une règle non déclarée** : « chaque agent lit au plus les 6 derniers messages du fil depuis sa dernière lecture ; les messages des premiers agents de la liste sont les plus coupés ».
- Dans l'expérience mémoire, A et E y sont soumis de la même façon. La comparaison appariée reste interne au même modèle. Il faut la déclarer comme une limite.
- Pour B1 et les explorations, la perte est forte (25 %). Toute lecture du type « le sens se propage par le fil » doit mentionner que l'exposition réelle est plus faible que le volume publié, et biaisée selon l'ordre.

### A.4 Corrections possibles (non implémentées)

| Option | Effet | Coût |
|---|---|---|
| **A0. Déclarer la règle** sans toucher au code | Les résultats passés restent valides sous cette règle | Ajouter une limite écrite dans chaque rapport LLM |
| **A1. Ne marquer comme lu que ce qui a été montré** | Plus aucune perte : un retard de lecture s'accumule à la place | Change le modèle. L'arriéré grandit si l'on publie plus qu'on ne lit |
| **A2. Échantillon tiré au hasard, avec graine**, au lieu des 6 derniers | Supprime le biais d'ordre ; la perte reste mais devient aléatoire | Change le modèle |
| **A3. Tracer les non-lus** (champ `non_lus` dans `perception.v1`) | Rend la perte mesurable sans reconstitution | Change le contrat (version mineure). Ne change pas le monde |

**Recommandation :**
- **A0 tout de suite**, pour les résultats existants.
- **A3** pour toute nouvelle série : c'est une simple observation, qui ne change pas le monde.
- **A1 ou A2 seulement comme nouveau modèle**, avec une nouvelle référence, un nouvel A/A LLM et une nouvelle série. On ne peut pas les mélanger avec l'existant.

**Test de non-régression à écrire (non écrit) :**
- un monde synthétique de 20 agents qui publient tous au même pas ;
- vérifier, selon l'option, que (a) l'ancien comportement est reproduit à l'identique quand l'option est désactivée (rejeu des journaux de référence), et que (b) les non-lus sont tracés ou tirés selon la graine.
- `verifier_rejeu` doit rester vert sur la référence `ref-phase1`.

## B. Environnement Ollama

### B.1 Constat

| Série | Version d'Ollama au gel | Aujourd'hui |
|---|---|---|
| Mémoire (gel du 4/11) | 0.40.12 | 0.40.22 |
| B1 | 0.40.16 | 0.40.22 |
| T1/T2 | 0.40.17 | 0.40.22 |
| T4/T5 | 0.40.19 | 0.40.22 |

- Les poids des modèles sont contrôlés par leur empreinte. **La version d'Ollama n'est contrôlée par aucun lanceur**, y compris `experience_memoire.py`.
- Code des agents modifié le 8/12 (P3–P7, `9c16434`) : `agents_llm.py` et `llm.py`. Ce qui change :
  - le compte C6 en mode synchrone ;
  - la sortie brute non tronquée ;
  - la sémantique de `latence_s`, qui affecte le temps simulé en mode asynchrone seulement.
  - **La consigne envoyée au modèle est inchangée** (`ceb1fc47a4f9`).
- Les empreintes de B1 sont conformes. Celles de T1/T2, T4 et T5 diffèrent sur `agents_llm.py` et `llm.py`. Les 2 fichiers du gel mémoire sont conformes.
- Options d'appel :
  - agents : température 0,9, graine = sha256(graine:clé), `response_format: json_object`, sans `max_tokens`, **`num_ctx` non fixé** ;
  - narratrice : 7B, température 0,3, `max_tokens` 600.
- La plus longue consigne observée fait 1507 jetons sur 6915 appels.

### B.2 Contrôles proposés (non implémentés)

1. **Version d'Ollama** lue (`/api/version`) et écrite dans l'en-tête `run.v1`. Le lanceur refuse de démarrer si elle diffère de celle du protocole, sauf additif.
2. **Empreintes des modèles** : contrôle déjà présent, à garder avant chaque run.
3. **`num_ctx` explicite** (par exemple 4096) dans les options. Sinon la valeur par défaut d'Ollama peut changer d'une version à l'autre et tronquer la consigne sans le dire. C'est un changement de modèle effectif : il demande une nouvelle série.
4. **Mode synchrone uniquement** pour les séries confirmatoires : en asynchrone, la latence change le temps simulé.
5. **Aucun autre client sur Ollama pendant une série** : pas de narratrice, ni de pont, ni de Godot en direct. Le contrôler par `ollama ps` avant et après chaque run.
6. **Variables d'environnement d'Ollama** (`OLLAMA_NUM_PARALLEL`, `OLLAMA_FLASH_ATTENTION`, etc.) écrites dans l'en-tête.
7. Empreintes de `agents_llm.py`, `llm.py`, `simuler.py`, `monde.py` et de la configuration, écrites dans l'en-tête de chaque run et comparées à un gel.

## C. Reproductibilité et A/A LLM

### C.1 Ce qu'on sait

- **Reproductibilité exacte : non garantie.** X0 donnait 92 % de décisions identiques à graine égale. T5 a donné une reproduction 20/20 sous 0.40.19 sur un cas ciblé.
- Il n'existe **aucun A/A LLM** comparable à celui de Q1/Q2 : on ne connaît pas le taux de faux positifs des mesures quand on compare deux lots de runs LLM sans différence de traitement.

### C.2 Plan proposé

- **Distinguer** :
  - *reproductibilité exacte* : même graine, même environnement, réponses identiques. On la mesure, on ne la suppose pas ;
  - *reproductibilité statistique* : mêmes distributions de mesures entre lots. C'est elle qui compte pour conclure.
- **A/A LLM :**
  - N runs (par exemple 20) de la même condition, avec des graines différentes, dans l'environnement figé (B.2) ;
  - partages aléatoires en deux moitiés ;
  - taux de faux positifs de chaque mesure prévue au test prévu, et effet minimal détectable ;
  - écrit et gelé **avant** la série expérimentale.
- **Contrôle de dérive :** répéter 2 graines de référence au début et à la fin de la série, puis comparer (taux de décisions identiques et mesures).
- **Ce qu'il faut conserver pour chaque run :**
  - journal complet ;
  - réponses brutes (déjà gardées depuis P3–P7) ;
  - en-tête d'environnement (B.2) ;
  - `ollama ps` avant et après ;
  - durée ;
  - incidents.

**Coût estimé :** environ 3,5 s par appel. Un run de 20 agents sur 25 jours compte environ 250 décisions et 750 à 1000 appels avec les ombres, soit 45 à 60 min. Un A/A de 20 runs prend donc environ 15 à 20 h de calcul.

## D. Expérience mémoire (A/E) interrompue

### D.1 État

- Gel du 4/11 sous Ollama 0.40.12.
- A100–A104 sont gelés (références d'octobre et de novembre). A105 est terminé et recevable.
- Arrêt « pour libérer Ollama pendant l'intégration » (`resultats/memoire_interruption.md`).
- **14 runs ne sont pas commencés** (E105, E100, A106…E104).

**Depuis l'arrêt :**
- Ollama est passé de 0.40.12 à 0.40.22 ;
- `agents_llm.py` et `llm.py` ont été modifiés (P3–P7), sans changement de la consigne ;
- les contrats sont passés à 2.x ;
- la perte de fil (A) n'est déclarée nulle part dans le protocole.
- Le lanceur ne contrôle pas la version d'Ollama.

### D.2 Options

| Option | Description | Risque |
|---|---|---|
| **D1. Reprendre telle quelle** (`experience_memoire.py --lancer`) | 14 runs sous 0.40.22 contre 6 sous 0.40.12 | Effet de lot confondu avec l'option : un A sous l'ancienne version, des E sous la nouvelle. **Déconseillé** |
| **D2. Reprise contrôlée** | Additif daté : nouvelle version d'Ollama, nouveau code, déclaration de la perte de fil. **Preuve de reproduction d'abord** : rejouer A100 et A105 sous 0.40.22 et comparer le taux de décisions identiques à X0 (≥ 92 %) et les mesures du critère. Si la preuve échoue, passer à D3 | Coût environ 2 runs. Écart au protocole à déclarer |
| **D3. Nouvelle série complète** | Gel neuf : environnement figé (B.2), A et E tous produits sous la même version, A/A LLM préalable (C.2), perte de fil déclarée ou tracée (A) | Coût maximal (environ 20 runs plus l'A/A), mais aucun mélange |

**Recommandation : D3.** Pour toute conclusion confirmatoire, on fait une nouvelle série. D2 n'est acceptable que si la preuve de reproduction réussit, en déclarant l'écart. Les runs déjà produits restent des données historiques, non modifiées.

## E. Ce qui reste à décider (étudiante)

1. Déclarer la perte de fil (A0) dans les rapports LLM existants, par un document séparé et sans réécrire les anciens rapports.
2. Choisir le traitement de la perte pour les futures séries (A1, A2 ou A3).
3. Fixer l'environnement (B.2), dont la version d'Ollama et `num_ctx`.
4. Décider de l'A/A LLM (taille, mesures).
5. Expérience mémoire : D2 ou D3.
