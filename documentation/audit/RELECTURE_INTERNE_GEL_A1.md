# Relecture interne du gel Q1/Q2 et de l'additif A1

**Date :** 17 décembre 2026.
**Nature :** relecture **interne**. Elle a été faite par Claude à la demande de l'étudiante. **Ce n'est pas une validation externe.** M. Baroud n'a pas été sollicité. L'absence de sa relecture ne vaut pas approbation.
**Versions :**
- HEAD `586e59a` ;
- gel `d692261` ;
- manifeste `GEL_Q1_Q2.md` `0ed4d259…`, non modifié ;
- additif A1 `GEL_Q1_Q2_ADDITIF_A1.md` `a5129d0c…`, non modifié ;
- Python 3.15.0 ;
- Ollama sans objet (Q1/Q2 n'appelle aucun LLM).

**Méthode :**
- tout est recalculé à partir des fichiers en lecture seule ;
- les seules exécutions ont lieu dans un dossier temporaire, avec les graines 900–959 ;
- aucun run expérimental, aucune graine 300–329.

---

## 1. Vérifié (recalculé ou ré-exécuté le 17/12)

| Point | Résultat |
|---|---|
| 16 empreintes du gel | **15 identiques ; `simuler.py` diffère** (voir `ADDITIF_GEL_Q1_Q2_SIMULER.md`) |
| Équivalence v2 de `simuler.py`, gel contre actuel | 30/30 journaux identiques (10 graines × 3 conditions) ; contrôles négatifs détectés |
| 4 empreintes de l'additif A1 | identiques |
| Journaux A/A `runs/p4_aa` contre les empreintes du calibrage | 60/60 identiques |
| A/A régénéré avec le code actuel | 60/60 journaux identiques aux journaux stockés |
| Taux de faux positifs de l'A/A (200 partages) | 3,617 % sur 43 mesures ; **4,371 %** sur les 35 informatives (de 1,5 % à 6,5 %). Le « 3,6 % » du protocole est corrigé par l'erratum de l'additif A1 §8 |
| Les 8 mesures non informatives | `cercle_creatif_part_attribuees`, `cercle_creatif_part_exposees`, `cercle_creatif_part_mesurable`, `ringard_part_mesurable`, `ruban_part_attribuees`, `ruban_part_mesurable`, `ruban_profondeur_attribuee`, `lectures_modularite_z` |
| Faux positifs des primaires | divergence JS 1,5 % ; assortativité 3,5 % ; profondeur 5,5 % ; jour de mi-diffusion 6,0 % (57 runs) ; adoptions 4,5 % |
| Écart-type binomial attendu sur 200 partages | 1,54 point : les 6,0 % et 6,5 % restent dans le bruit |
| Effet minimal détectable (α = 0,05, puissance 0,8, 30 contre 30) | g = 0,835 avec Holm sur 3 primaires ; 0,796 sur 2 ; 0,723 sans correction (secondaire A1) ; 0,865 pour la mi-diffusion (n1 = 28) |
| Cohérence avec le protocole | Le JSON du calibrage stocke l'effet minimal détectable « 3 primaires » (0,835) aussi pour les mesures de Q1. Le tableau du protocole recalcule 0,80 pour Q1 : c'est cohérent |
| Additif A1 : secondaire `ringard_profondeur_contenus` | moyenne 4,45, écart-type 1,93, de 0 à 8 ; faux positifs 3,5 % ; g au 95e centile 0,51 ; pairs contre impairs p = 0,694, g = −0,119, δ = −0,127 ; effet minimal détectable g 0,723 (1,39 niveau) ; observations seules 18,3 % ; secondaire ≤ primaire 60/60 ; différentes 53/60 ; moyenne de la primaire 5,717. **Tout est conforme au texte de l'additif** |
| Contrôle de la manipulation | `controle_manipulation` : 10/10 conformes par condition ; refus attendu sur le témoin présenté comme cloisonné |
| État d'avant les runs | `runs/p4_exp/`, `q1.json` et `q2.json` absents ; graines 300–329 jamais utilisées |

## 2. Cohérent (lu, sans contradiction trouvée, mais pas démontré par un calcul)

- Plan : v2, `--tout-regles`, 50 agents, 25 jours, `--energie non`, graines 300–329, conditions témoin / cloisonné / public coupé.
- Test : permutation, 9999 permutations, graine 0, bilatéral, α = 0,05, Holm **dans chaque question**.
- Primaires de Q1 : `divergence_js_exces_finale`, `assortativite_sens_finale`. Primaires de Q2 : `ringard_profondeur_attribuee`, `ringard_jour_mi_diffusion`, `ringard_adoptions`.
- L'additif A1 ajoute une **secondaire** sans toucher les primaires, ni Holm, ni les 16 fichiers.
- `analyse_phase4` refuse d'écraser `q1.json` et `q2.json`.
- `simuler.executer_v2` refuse les agents qui ne sont pas à règles. Q1/Q2 n'appelle donc jamais de LLM.

## 3. Réserves

1. **Écart de procédure sur `simuler.py`** : modifié après le gel et sans additif préalable. Pour Q1/Q2, il est neutralisé par la preuve d'équivalence. Il reste à l'acter par un additif daté.
2. **Pas d'intervalle de confiance** (A3). Une proposition est écrite (`PROPOSITION_A3_INTERVALLES.md`). Elle doit être décidée avant les runs.
3. **Puissance limitée** : avec 30 runs par condition, seuls des effets grands (g ≥ 0,8 environ) sont détectables à 80 %. Un résultat non significatif ne prouve pas l'absence d'effet. C'est déjà déclaré, mais il faut le redire dans les conclusions.
4. **`ringard_jour_mi_diffusion` n'est pas définie dans tous les runs** (57/60 en A/A). Le test porte sur les runs où elle est définie. Le nombre de runs sans valeur peut différer entre conditions, ce qui serait lui-même un résultat à rapporter.
5. **A/A sur le témoin seulement** : on ne connaît pas le taux de faux positifs sous les conditions manipulées, où les variances peuvent changer.
6. **Aucun contrôle automatique des empreintes** dans `experiences_phase4.simuler`, qui de plus saute les fichiers déjà présents. Un fichier parasite dans `runs/p4_exp` serait repris sans contrôle. Il faut vérifier les empreintes à la main et s'assurer que `runs/p4_exp` est absent juste avant le lancement.
7. **Environnement non gelé** : la version de Python (3.15.0 aujourd'hui) n'est pas dans le gel. L'identité 60/60 avec les journaux stockés montre qu'il n'a pas d'effet à ce jour. Il faut la noter au moment du run.
8. **État Git** : `main` local (`586e59a`) n'est pas poussé ; 36 entrées ne sont pas commitées au 17/12 (git status), dont aucun fichier gelé. Le run doit partir d'un état commité et identifié.

## 4. Décisions internes à prendre (étudiante)

| Décision | Proposition | Statut |
|---|---|---|
| D-S : additif `simuler.py` | Option A : garder le fichier, adopter l'additif S | à prendre |
| D-A3 : intervalles | Inversion de la permutation, descriptive ; Welch en complément | à prendre |
| D-Git : état de lancement | Commiter et pousser l'état exact, noter le hash | à prendre |
| D-Contrôle : vérification des empreintes | 16 + 4 (+ S, + A3 si adoptés) recalculées juste avant `--simuler` | à prendre |

## 5. Validation externe en attente

- **Relecture de M. Baroud : non faite, non sollicitée.** Le gel ne l'exige pas formellement. Le protocole (ligne 3) dit seulement : « Si une relecture (M. Baroud) demande un changement, ce sera un additif daté, écrit avant tout run ». `VALIDATION_PHASE4.md` §7 la place en première « prochaine étape proposée ».
- **Conséquence :** lancer sans elle est possible selon le texte. Mais si M. Baroud demande plus tard un changement, il ne pourra plus être appliqué « avant tout run » : il deviendrait une analyse exploratoire. **C'est un risque à accepter explicitement, pas une approbation tacite.**

---

## 6. Synthèse pour M. Baroud (à transmettre quand ce sera possible)

> **Objet : gel des expériences Q1/Q2 (phase 4), état au 17/12/2026, avant tout run.**
>
> - **Q1** (un monde cloisonné diverge-t-il ?) et **Q2** (couper le canal public freine-t-il la cascade « ringard » ?) se testent sur le moteur v2 **à règles seules, sans LLM**. On compare 30 runs par condition (graines 300–329) au témoin, par test de permutation et Holm dans chaque question. Il y a 2 primaires pour Q1 et 3 pour Q2.
> - **Calibrage A/A** sur 60 runs témoin : 4,4 % de faux positifs en moyenne sur les mesures informatives. On ne détecte de façon fiable que des effets grands (g ≈ 0,8).
> - **Additif A1 (12/12)** : une **secondaire** `ringard_profondeur_contenus` (transmission de contenus seule). Les primaires restent inchangées.
> - **Écart relevé le 17/12** : `simuler.py` a été modifié après le gel (ajout d'un champ d'affichage dans le moteur v1). Nous avons montré que les journaux v2 sont **identiques** (30/30, et 60/60 avec l'A/A stocké). Nous proposons un additif daté.
> - **Proposition A3** : ajouter un intervalle de confiance **descriptif** par inversion du test de permutation, sans changer la conclusion confirmatoire.
> - **Questions pour vous :** (1) la formulation des primaires vous convient-elle ? (2) acceptez-vous l'additif `simuler.py` sur la base de la preuve d'équivalence ? (3) souhaitez-vous l'intervalle A3, et sous quelle forme ? (4) la puissance (effets grands seulement) est-elle suffisante pour le mémoire ?
> - **Aucun run Q1/Q2 n'a été lancé.**
