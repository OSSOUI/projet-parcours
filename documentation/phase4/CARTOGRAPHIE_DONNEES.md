# Phase 4.0 — Cartographie des données sociales (9 décembre 2026)

Relevé fait sur les **183 journaux protégés** (`tests/journaux_proteges.json`). Aucun journal n'a été modifié : le test `tests/test_graphe_social.py` compare l'empreinte SHA-256 de chacun avant et après.

## 1. Trois familles de journaux, trois niveaux d'information

| Famille | Runs | Ce qui est écrit | Interactions observables |
|---|---|---|---|
| Modèle social **v2**, agents **à règles** (`exp_tailles_v2_*`, `c7_*`, `demo_v2_r3`) | 22 | `reseau.v1` (liens forts et faibles), `perception.v2` (observations, messages, publications), `decision.v2` (sens perçu, confiance, **sources**, termes du score), `publication.v2` | Toutes, et les sources des changements de croyance |
| Modèle **v1**, au moins un agent **LLM** (`exp_complet_llm_*`, `exp_meneurs_*`, `explo_*`, `demo_*`…) | 44 | `perception.v1` (messages du fil, porteurs du groupe, souvenirs, documents) des seuls agents LLM, `decision.v1`, `publication.v1`, `replique.v1` (5 runs) | Lectures et messages ; porteurs vus dans le groupe ; **rien** pour les agents à règles |
| Modèle v1 **entièrement à règles** (baselines, témoins) | 117 | `decision.v1` et `indicateurs.v1` seulement | **Aucune** : seuls les états déclarés sont connus |

Les 22 runs v2 sont tous à règles : **aucun run n'a d'agent LLM dans le modèle social v2**. Les sources déclarées (`decision.v2.sources`) ne viennent donc que du mécanisme à règles.

## 2. Élément par élément

| Élément | Source | Granularité | Temporalité | Provenance | Fiabilité | Limites |
|---|---|---|---|---|---|---|
| Agents, profils, groupes | `population.v1/v2` | agent | `t_sim = 0` | `run#seq` | Complet (183 runs) | Le groupe ne change jamais pendant un run ; les affinités entre groupes n'existent qu'en v2 |
| Réseau social déclaré | `reseau.v1.liens` (fort 1,0 ; faible 0,3) | paire | fixé au départ | `run#seq` | 5 402 liens, 22 runs | **Statique** : un seul `reseau.v1` par run, aucune relation ne naît ni ne disparaît dans le monde |
| Message privé | `publication.v1/v2`, portée `personne` | interaction orientée | `t_sim` de l'envoi | `run#seq` | 3 251 | En v1, le texte est libre, sans catégorie |
| Publication au campus | `publication.v1/v2`, portée `campus` | contenu | `t_sim` | `run#seq` | 6 295 | Aucune publication de portée « groupe » dans les journaux |
| Lecture | `perception.v1.messages` (jointure auteur, temps, texte) ; `perception.v2.messages/publications` (par id) | interaction orientée auteur → lecteur | `t_sim` de la perception | `run#seq#rang`, et `ref_seq` de la publication lue | 315 099 lectures ; 315 066 rattachées, **33 non rattachées** (injections D3 de `demo_d3_direct_llm_106` dont le texte n'était pas écrit), 0 ambiguë | Une lecture n'est pas une adhésion. En v1, seuls les agents LLM écrivent leur perception |
| Observation d'une personne | `perception.v2.observations` (via fort, faible, lieu ; porte ou non) | interaction orientée vu → observateur | `t_sim` | `run#seq#rang` | 436 459 | v2 seulement ; « lieu » est une rencontre tirée par le monde |
| Porteurs vus dans le groupe | `perception.v1.vue.porteurs_groupe` (prénoms) | interaction orientée | `t_sim` | `run#seq#rang` | 13 136 mentions, **toutes résolues** en un seul agent | Prénoms, pas des id : un prénom ambigu ne serait pas deviné (aucun cas) |
| Réplique de conversation | `replique.v1` | interaction orientée, avec catégorie | `t_sim` | `run#seq` | 26, dans 5 runs | Trop rares pour une analyse statistique |
| Sources d'un changement de croyance | `decision.v2.sources` (ids `o`, `m`, `p`) | décision → contenus | `t_sim` de la décision | id résolu vers la perception qui l'a reçu | **35 641 citées, toutes résolues et vues par le décideur** | Mécanisme à règles seulement ; la liste mêle les sources du sens perçu et du sens personnel |
| État déclaré (ruban, sens) | `decision.v1/v2` | agent × pas | `t_sim` | `run#seq` | 155 794 décisions ; 310 en incident | Une décision en incident est une valeur manquante. L'état initial du sens n'est pas écrit (la population ne porte que `porte`) |
| Injections de la scène | `injection.v1` | événement | `t_sim` | `run#seq` | 6, dans 1 run | Une seule rumeur injectée dans tout le corpus |
| Indicateurs agrégés | `indicateurs.v1` | simulation | quotidien | `run#seq` | 4 381 | Agrégat : ne dit rien des relations |
| Ombres | `ombre.v1` | décision contrefactuelle | `t_decision` | `run#seq` | 4 277, 11 runs | Le seul contraste causal déjà écrit (voir le protocole) |

## 3. Temps et provenance

- `t_sim` est en minutes simulées depuis J1 00:00 ; jour = `t_sim // 1440`. Les décisions et perceptions d'un même jour partagent un `t_sim` ; l'ordre dans le jour est celui des `seq`.
- **121 journaux sur 183 n'ont pas de `seq`** : ils sont antérieurs au contrat 1.9.0. `ephemere.journal.lire` leur donne le numéro de ligne comme `seq`, après vérification (un en-tête, aucune ligne illisible ou tronquée, temps qui ne recule pas). La projection passe par cette fonction : les identifiants sont vérifiés, jamais supposés.
- Dans les 62 journaux qui ont un `seq` : aucun doublon, aucun trou.

## 4. Observé, attribué, inféré, inconnu

| Catégorie | Ce que c'est | Exemples |
|---|---|---|
| **Observé** | Un événement atteste l'interaction elle-même | lecture, observation, message, réplique, porteurs vus |
| **Structure déclarée** | Une relation du monde, posée au départ, pas une interaction | appartenance à un groupe, lien fort ou faible |
| **Attribué par le moteur** | Le code à règles écrit lui-même ce qui a changé une croyance | `decision.v2.sources` |
| **Inféré par l'analyse** | Calculé, jamais écrit dans le journal | communautés, centralités, exposition, association, cascades |
| **Inconnu** | Aucune donnée ne le dit | ce qu'un agent à règles v1 a perçu ; la valence (accord, hostilité) d'un message ; la croyance en une rumeur ; une reprise (partage) ; une correction ou un démenti ; la vérité d'une information |

## 5. Visualisations existantes

- `godot/main.gd` et `godot/campus3d.gd` : scène 2D et 3D, alimentée par `pont.py` (WebSocket `ws://localhost:8765`), sans aucun calcul dans Godot. `ephemere/campus.py` reconstruit l'état depuis les événements, y compris le réseau v2 et les sources résolues en phrases (exigence D2).
- Mode rejeu de `pont.py` (`--rejeu runs/xxx.jsonl`) : pause, reprise, saut à un jour, l'état étant reconstruit depuis le début du fichier.
- `tableau.py` et `direct.py` (`vues.py`) : page HTML de comparaison des runs ; adoption et accord, pas de réseau.

Aucune vue ne montre aujourd'hui le réseau, les communautés ou une diffusion : voir `INTEGRATION_GODOT.md`.
