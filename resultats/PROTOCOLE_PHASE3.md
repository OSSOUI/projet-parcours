# Protocole Phase 3 : la mémoire améliore-t-elle les décisions des agents ? (projet, 9 décembre 2026)

**Statut : PROJET. NON GELÉ, NON LANCÉ.** Il attend :

- la validation de l'étudiante et de M. Baroud ;
- les décisions de `documentation/integration/PHASE3_MEMOIRE.md` §8 ;
- le branchement des variantes dans le moteur, désactivées par défaut.

Comme pour B1, T1–T5 et le protocole mémoire, il sera **gelé par empreinte SHA-256 avant le premier appel**. Le lanceur refusera de partir si le protocole ou son code a changé depuis le gel.

## 1. Question

Les différentes composantes de la mémoire changent-elles la décision des agents LLM ? Si oui, en quoi, et peut-on dire que ce changement est une **amélioration** ? Les composantes sont : la mémoire individuelle, la mémoire collective, et une récupération qui dépend de la situation.

**Principe.** Une décision différente n'est pas une amélioration. On ne parle d'amélioration que pour des critères **définis d'avance** et **indépendants du résultat attendu** :

- moins d'erreurs de récupération ;
- moins de contradictions ;
- plus de pertinence jugée en aveugle.

Les effets sur l'adoption ou sur le sens sont rapportés comme des **effets**, sans signe de valeur.

## 2. Conditions

Chacune ne change qu'**un facteur** par rapport à la référence, sauf la condition complète :

| Condition | Mémoire montrée au modèle | Dépend de |
|---|---|---|
| **M0 sans mémoire** | Ombre `sans_souvenirs`, existante : même agent, même instant, même graine, sans aucun souvenir | Rien (déjà implémenté) |
| **M1 référence** | L1 actuelle, plus les documents par requête de profil (C0_actuel) | Rien |
| **M2 requête situationnelle** | Comme M1, avec une requête qui intègre la situation (C1) | Branchement de la variante |
| **M3 souvenirs par pertinence** | Comme M1, avec les souvenirs choisis par pertinence, en même nombre (C2) | Branchement |
| **M4 mémoire publique** | Comme M1, plus 2 messages déjà lus rappelés (C3) | Branchement |
| **M5 mémoire collective** | Comme M1, plus des comptes rendus de groupe L2 dynamiques | **D1–D2** : non implémenté |
| **M6 complète** | C4, plus M5 si disponible | Branchement |

M0 n'est pas un run séparé. C'est une **ombre dans chaque run**, posée au même instant que la décision réelle avec la même graine. La comparaison réel / ombre se fait donc dans les mêmes conditions, ce que deux runs séparés ne permettent pas.

## 3. Plan

- **Configuration commune :**
  - 20 agents, 25 jours, mode synchrone ;
  - `config/tessaline.json`, définitions courtes ;
  - Qwen2.5 3B et 7B, **empreintes des poids vérifiées avant chaque run** ;
  - version d'Ollama notée et identique pour toute la série ;
  - ombres `sans_souvenirs` dans **toutes** les conditions.
- **Graines :** 10 (200 à 209). Elles sont nouvelles : on ne compare jamais à la série gelée de novembre (D9).
- **Ordre :** entrelacé par graine (M1, M2, M3 et M4 pour la graine 200, puis pour la graine 201…). Une dérive du serveur ne doit pas se confondre avec une condition.
- **Contrôle de reproduction :** un run M1 refait à l'identique au début et à la fin de la série. Il donne le plancher de bruit du serveur.
- **Coût :** environ 50 min par run, plus les ombres. 4 conditions × 10 graines, plus 2 contrôles, font environ **35 h de calcul**. M2 seule contre M1 coûte environ 18 h.
- **Interdits pendant la série :** injections de la scène (D11), toute modification du code ou du corpus.

## 4. Mesures, fixées d'avance

| # | Mesure | Calcul | Statut |
|---|---|---|---|
| R1 | Erreurs de récupération | Éléments injectés illisibles ou sans provenance (`memoire_niveaux`) ; recherches vides | **Critère** : 0 élément illisible exigé dans toute condition ; recherches vides rapportées |
| R2 | Cohérence temporelle | Violations C6, éléments futurs (`lisible`) | **Critère** : 0 |
| R3 | Contradictions | Part des souvenirs montrés marqués « remplacé » ; part des documents « anciens » | Comparée à M1 |
| R4 | Pertinence | Jugement en aveugle de paires (M1, Mx) au même instant, `rag_memoire --echantillon` | **Critère principal d'amélioration** ; 40 paires par condition ; seconde annotatrice si possible |
| R5 | Fidélité des souvenirs | Le texte montré égale celui de l'événement source | Par construction ; vérifiée à 100 % |
| C1 | Continuité | Persistance du sens et du geste d'une décision LLM valide à la suivante (`audit_memoire`) | Effet rapporté |
| C2 | Usage de la mémoire | Écart réel − ombre `sans_souvenirs` sur la persistance du sens, par agent | Effet rapporté, permutation par agent |
| C3 | Effet sur la dynamique | Adoption finale, accord ΔA contre le modèle nul (`emergence.py`) | Effet rapporté, sans critère de succès |

## 5. Statistiques (`statistiques.py`)

- **Entre conditions, l'unité est la graine.** On calcule la différence appariée Mx − M1 par graine, on rapporte la moyenne et l'intervalle bootstrap sur les graines (`bootstrap_grappes`), et on fait un test du signe (`test_du_signe`). Avec 10 graines, le critère est fixé à 9 sur 10 (p = 11/1024), comme pour le protocole mémoire.
- **Dans un run** (réel contre ombre), on fait une permutation **par agent** (`permutation_appariee`), jamais par décision.
- **R4 :** proportion de paires où Mx est jugé plus utile, avec un intervalle bootstrap par agent. Les égalités sont rapportées.
- **Tests multiples :** 4 comparaisons à M1. Le seuil est corrigé (Holm) pour R4, seul critère d'amélioration ; les autres mesures sont descriptives.
- **Rapportés dans tous les cas :** les effets par graine, les résultats négatifs ou nuls, les incidents et les runs écartés, avec leur raison.

## 6. Limites connues d'avance

- Qwen n'est pas strictement déterministe d'un état du serveur à l'autre : 96,3 % de décisions identiques après un redémarrage (`BENCHMARK_PARALLELE.md`). Le contrôle de reproduction mesure ce plancher.
- L'agrégat du campus (D7) reste dans tous les prompts v1. L'effet de la mémoire se mesure en plus de lui.
- M5 n'existe pas tant que L2 dynamique n'est pas implémenté.
- La pertinence (R4) repose sur un jugement humain, avec des règles écrites (F2) mais un seul juge si aucune seconde annotatrice n'est disponible.
- 10 graines donnent des intervalles larges. Un effet faible ne sera pas détecté, et on le dira.
