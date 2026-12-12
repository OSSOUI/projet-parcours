# Phase 4 — Validation (9 décembre 2026)

**Verdict.** L'infrastructure d'analyse est **implémentée et validée sur des cas synthétiques**. Elle est **testée sur les journaux réels** (183 journaux, deux comparaisons de conditions). **Aucun phénomène émergent n'est démontré** : seules ses mesures sont en place. Le protocole de Q1 et Q2 est **gelé** (9/12/2026, `resultats/phase4/GEL_Q1_Q2.md`), mais **aucun run d'expérience n'est lancé**. Rien n'est visualisé dans Godot.

## 1. Niveaux de preuve

| Composant | Implémenté | Testé, données synthétiques | Testé, données réelles | Validé scientifiquement | Visualisé dans Godot |
|---|---|---|---|---|---|
| Projection du graphe (`graphe_social.py`) | Oui | Oui : reconstruction, idempotence, doublons, conflits, trous, désordre | Oui : **183/183 identiques aux tables SQLite** ; 35 641 sources résolues | Sans objet (reconstruction exacte) | Non |
| Métriques de réseau (`reseaux.py`) | Oui | Oui : valeurs théoriques de 8 cas | Oui, plus le contrôle croisé networkx (714 vérifications, 0 écart) | Exactitude : oui. Pertinence pour la question : non | Non |
| Diffusion, association (`phenomenes.py` A, B) | Oui | Oui : chaîne, étoile, rumeur, faux positifs | Oui : 20 runs | **Contrôle positif seulement** (v2 : association positive attendue, retrouvée dans 15 runs sur 15) | Non |
| Polarisation (C) | Oui | Oui : groupes disjoints et mélangés, modèles nuls | Oui | Non | Non |
| Rumeur (D) | Oui | Oui | Oui : 1 seule injection dans le corpus | Non | Non |
| Rivalité déclarée (E) | Oui, dans la limite du contrat | Oui | Oui | Non | Non |
| Communautés et suivi (F) | Oui | Oui : fragmentation, deux communautés | Oui | Non | Non |
| Comparaison de runs (`analyse_phase4.py`, `statistiques.py`) | Oui | Oui | Oui : 15 runs v2, 10 runs LLM ; sortie identique d'une exécution à l'autre | Non : aucune différence ne survit à Holm (plan sous-dimensionné, voir §4) | Non |
| Export pour une vue (`vue_reseau_jours.v1`) | Oui | Oui | — | — | **Non** |

## 2. Tests exécutés

| Fichier | Vérifications | Résultat |
|---|---|---|
| `tests/test_graphe_social.py` | 44 | Toutes passent |
| `tests/test_reseaux.py` | 52 | Toutes passent |
| `tests/test_phenomenes.py` | 40 | Toutes passent |
| `tests/test_analyse_phase4.py` | 22 | Toutes passent |
| `tests/test_calibrage_aa.py` | 10 | Toutes passent |
| `tests/test_experiences_phase4.py` | 12 | Toutes passent ; 3 vrais runs (graine 7) dans un dossier temporaire |
| `tests/test_statistiques.py` (8 vérifications ajoutées, section 5) | 26 | Toutes passent ; identité avec les fonctions gelées inchangée |
| `tests/croisement_networkx_phase4.py` (facultatif, networkx dans un environnement jetable) | 714 | 0 écart |
| Suite complète `tests/test_*.py` (avec `.venv/bin/python`) | 36 fichiers | 36 au code 0 |
| `reference_phase2.py --comparer` | — | **Aucune régression** (`resultats/phase4/comparaison_phase2_apres_phase4.txt`, puis après le gel : `comparaison_phase2_apres_gel.txt`) |

## 3. Cas synthétiques

10 journaux conformes au contrat, vérifiés un par un par `contrat.verifier`, figés dans `tests/donnees_phase4/`. Les cas : vide, complet, deux communautés, chaîne, étoile, fragmentation, agent central, rumeur, apparition et disparition, répulsion.

**Tous les résultats attendus, calculés à la main, sont obtenus.** Le détail est dans `METRIQUES_RESEAUX.md` §4 et `PHENOMENES_EMERGENTS.md` §3.

**Faux positifs écartés :**
- adoption sans exposition (hors cascade) ;
- lecture sans adoption ;
- adoption tardive (hors fenêtre) ;
- décision en incident (pas d'adoption) ;
- agent sans perception (exposition inconnue, et non absente).

## 4. Journaux réels

Sorties reproductibles :
- `resultats/phase4/tailles_v2.json` : v2 à règles, n = 20, 50 et 100, 5 graines chacune ;
- `resultats/phase4/llm_synchrone_meneurs.json` : v1 LLM, 5 graines par condition.

Elles se régénèrent par la commande en tête de `analyse_phase4.py`, et la sortie est identique d'une exécution à l'autre, durée exceptée.

**Ce que les mesures montrent, sans rien en conclure de causal :**

1. **Structure imposée, non émergente.** Le graphe des observations a des communautés nettes. En v2, n = 100 : Q = 0,49, z ≈ 85 contre des graphes de mêmes degrés, et elles **coïncident avec les groupes déclarés** (NMI = 0,94). Le monde construit ces contacts par groupe.
2. **Pas de structure dans les lectures.** Modularité de 0,01 à 0,03 en v2 et de 0 à 0,04 en LLM, z proche de 0 ou non défini : les publications du campus sont lues par presque tous.
3. **Contrôle positif retrouvé.** En v2, l'association « exposition à des porteurs, puis adoption du ruban » est positive dans les 15 runs (de +0,065 à +0,141), avec un intervalle hors de 0 dans 13. C'est attendu, puisque le score des règles contient l'exposition : la chaîne de mesure retrouve un mécanisme connu.
4. **LLM synchrone : association négative dans 4 runs sur 5** (de −0,28 à +0,14), aucun intervalle hors de 0.
   - **Non interprétable en l'état** : elle est confondue avec le temps (montée puis déclin de la mode) et avec l'homophilie.
   - Seul le contraste des ombres `sans_social` (protocole principal) peut trancher.
5. **Polarisation corrigée du hasard.**
   - La divergence brute entre groupes baisse avec n (0,38, puis 0,18, puis 0,09). Une part vient du biais des petits groupes.
   - Après permutation, l'excès reste au-dessus du hasard (p ≤ 0,05) dans 4 runs n20 sur 5, 3 n50 sur 5 et 3 n100 sur 5.
   - En LLM synchrone, la divergence brute de 0,39 est surtout du hasard : excès de 0,07 en médiane, p ≤ 0,05 dans 1 run sur 5.
6. **Rumeur réelle** (`demo_d3_direct_llm_106`, injection « il paraît que le ruban ne veut plus rien dire », J14) :
   - 11 lecteurs, tous rattachés à l'injection, profondeur 1, aucune reprise ;
   - une seule adoption de `aucun_sens`, 10 jours plus tard, écartée par une fenêtre de 3 jours.
   - **Aucune propagation observable** au-delà de la lecture directe.
7. **Sources déclarées (v2).**
   - 92 à 97 % des adoptions de « ringard » sont attribuées par le moteur, en cascades de profondeur 5 à 8 selon n ;
   - 55 abandons pour « ringard » dans un run n = 50 (graine 100) ; 17 sources citées pour ces abandons sont des porteurs d'un groupe d'affinité négative pour le décideur.
   - C'est le mécanisme à règles, décrit, pas découvert.
8. **Comparaisons de conditions.** Aucune différence ne survit à la correction de Holm : ni entre tailles (38 mesures), ni entre `llm_synchrone` et `llm_meneurs`. C'est structurel : avec 5 runs contre 5, la plus petite p possible est 0,008, et 0,30 après Holm. Les écarts bruts maximaux entre tailles sont mécaniques (comptes, densité, z).

## 5. Limites scientifiques

- **Données :**
  - aucun run v2 avec des LLM, donc l'attribution des sources n'existe que pour les règles ;
  - les 117 runs entièrement à règles en v1 n'ont aucune interaction ;
  - en v1, ce qu'un agent à règles a perçu est inconnu ;
  - une seule rumeur injectée ;
  - aucune valence des messages, aucune reprise, aucune croyance ni vérité.
- **Mesure :**
  - le réseau déclaré est statique ;
  - le sens est nominal, donc la polarisation est une séparation de catégories ;
  - `decision.v2.sources` mêle les sources du sens perçu et du sens personnel ;
  - la profondeur par exposition est une borne haute.
- **Statistique :** le run est l'unité, et 5 runs par condition ne suffisent pas à une conclusion avec plusieurs mesures.
- **Causalité :** aucune. Seules les manipulations de conditions (Partie 2 du protocole) ou les ombres le permettront.

## 6. Non terminé

- Résolution de Louvain et seuil de suivi : présents dans le code, pas encore variés par l'analyse.
- Calque Godot et option `--reseau` du pont (proposition dans `INTEGRATION_GODOT.md`).
- Runs `p4_exp_*` de Q1 et Q2 à lancer (protocole gelé, §9).

## 7. Prochaines étapes proposées

1. Faire relire le gel de Q1 et Q2 (M. Baroud) ; tout changement passe par un additif daté, avant les runs.
2. Lancer Q1 et Q2 : `experiences_phase4.py --simuler`, `--verifier`, `--analyser Q1`, `--analyser Q2` (90 runs, quelques minutes).
3. Calculer les mesures du réseau sur la série de référence LLM avec ombres (Q3, sans nouveau run).
4. Seulement ensuite, la vue de diffusion dans Godot.

## 8. Calibrage A/A (9/12/2026)

60 runs témoins identiques (v2 à règles, n = 50, graines 900 à 959), comparés à eux-mêmes :
- **A/A fixé d'avance**, graines paires contre impaires : 2 p brutes ≤ 0,05 sur 39 mesures, **0 après Holm** ;
- **200 partages au hasard** : taux de faux positifs de 4,35 % en moyenne sur les 31 mesures informatives (de 1,5 % à 6,5 %) ;
- au moins une mesure sort dans 59 % des partages sans correction, **0 %** après Holm.

**La chaîne ne fabrique pas de différences.** La correction de Holm est nécessaire et suffisante. 8 mesures sont inutilisables comme mesures primaires. Le détail et l'effet minimal détectable par mesure sont dans `PROTOCOLE_EXPERIMENTAL.md`, Partie 1.

Tests : `tests/test_calibrage_aa.py`, 10 vérifications : régénération depuis la graine, aucun écrasement, sortie cohérente, déterminisme, `runs/` intact.

## 9. Finalisation des mesures et gel de Q1 et Q2 (9/12/2026)

**Mesure intergroupe (Q1).** `phenomenes.attribution_intergroupe` donne la part des adoptions attribuées par le moteur (« ringard », « cercle_creatif ») dont au moins une source soutenante vient d'un autre groupe. Elle est ventilée par valeur et par genre de source. Dans `analyse_phase4.py`, c'est `sens_part_attribuee_intergroupe`.
- Cas synthétiques : répulsion 1 sur 2 (observation) ; chaîne à un groupe 0 sur 4 ; chaîne avec un agent déplacé 2 sur 4 (messages) ; aucune adoption → None, pas 0.
- Elle vaut 0 **par construction** en cloisonné (pilote : 5 sur 5). C'est donc un contrôle de manipulation, pas une mesure primaire.

**Mesures de Q2.**

| Vérification | Profondeur attribuée de « ringard » | Jour de mi-diffusion (nouveau par run) | Adoptions |
|---|---|---|---|
| Juste sur cas synthétiques | Oui (chaîne, étoile) | Oui (chaîne : jour 3) | Oui |
| Définie dans l'A/A | 60 sur 60 | 57 sur 60 | 60 sur 60 |
| Faux positifs A/A | 5,5 % | 6,0 % | 4,5 % |
| Définie dans le pilote, 3 conditions | 15 sur 15 | 15 sur 15 | 15 sur 15 |

L'association du ruban et la part attribuée de « ringard » sont écartées : la première mesure autre chose que la manipulation, la seconde est au plafond. Les raisons sont dans `PROTOCOLE_EXPERIMENTAL.md`, Partie 2.

**Outils du gel :**
- `analyse_phase4.py --primaires` (Holm sur les seules primaires) et `--permutations` ;
- `experiences_phase4.py` : le plan en constantes, la simulation, les contrôles de manipulation lus dans chaque journal, et une analyse qui refuse de tourner si un contrôle échoue ;
- correction de `reseaux.signification_modularite` avec 0 tirage : erreur de division, maintenant z et p non définis.

**A/A final** sur 43 mesures : 0 après Holm ; faux positifs 4,37 % en moyenne sur les 35 mesures informatives (de 1,5 % à 6,5 %). Le chiffre de 3,6 % écrit ailleurs moyenne aussi les 8 mesures constantes ou rarement définies (voir `VERIFICATION_P4.md`, anomalie A2) ; les 39 mesures communes sont identiques, run par run, à la première sortie.
