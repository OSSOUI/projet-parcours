# Phase 4.6 — Protocole expérimental (PROJET, non gelé)

**Statut :** proposé le 9/12/2026. Aucun run de ce protocole n'est lancé. Il doit être validé, et ses mesures primaires fixées, **avant** tout lancement (M. Baroud, étudiante).

## Partie 1 — Les indicateurs sont-ils justes ? (faite)

| Étape | Moyen | Résultat |
|---|---|---|
| Valeurs théoriques | 10 journaux synthétiques conformes au contrat, résultats calculés à la main (`tests/synthetiques_phase4.py`, journaux figés dans `tests/donnees_phase4/`) | Tous les attendus obtenus (`test_reseaux`, `test_phenomenes`, `test_analyse_phase4`) |
| Implémentation de référence | Contrôle croisé contre networkx 3.7 (`tests/croisement_networkx_phase4.py`) | 714 vérifications, 0 écart |
| Équivalence avec la Phase 2 | Projection comparée aux tables SQLite `interactions` et `liens` | 183 journaux sur 183 identiques |
| Contrôle positif sur données réelles | Chez les agents à règles v2, l'exposition entre dans le score : l'association exposition → adoption du ruban doit être positive | Positive dans les 15 runs `exp_tailles_v2` ; intervalle à 95 % hors de 0 dans 13 sur 15 (les deux autres : n20 graine 100 et n50 graine 100) |
| Faux positifs | Adoption sans exposition (rumeur), lecture sans adoption, agent sans perception, décision en incident | Tous écartés ou classés à part |

### Calibrage A/A (fait le 9/12/2026)

**Plan.**
- 60 runs témoins **identiques**, dans la condition témoin de Q1 et Q2 : v2 à règles, 50 agents, 25 jours, `tessaline_v2`.
- Graines 900 à 959, distinctes de celles des expériences.
- Journaux dans `runs/p4_aa/`, ignorés par Git et régénérables à l'identique depuis leur graine (vérifié).
- Script : `calibrage_aa.py` ; test : `tests/test_calibrage_aa.py` ; sortie : `resultats/phase4/calibrage_aa.json`.

| Contrôle | Attendu | Obtenu |
|---|---|---|
| A/A fixé d'avance : graines paires contre impaires, 39 mesures | Environ 2 p brutes ≤ 0,05 ; aucune après Holm | 2 p brutes ≤ 0,05 (`lectures_jaccard_aretes`, `lectures_modularite`) ; **0 après Holm** |
| 200 partages au hasard (30 contre 30) : taux de faux positifs par mesure | ≈ 5 % (écart-type binomial ≈ 1,5 point sur 200 partages) | **4,35 % en moyenne** sur les 31 mesures informatives, de 1,5 % à 6,5 % |
| Partages où au moins une mesure sort, sans correction | Élevé avec plus de 30 mesures | **59 %** : la correction est indispensable |
| Partages où au moins une mesure sort après Holm | ≤ 5 % | **0 %**. Holm est prudent ici, car les mesures sont corrélées |

**Conséquences pour le choix des mesures primaires.**
- **Exclues :** 8 mesures sont constantes ou presque toujours non définies dans cette condition, donc incapables de rien détecter : les parts mesurables, les parts attribuées de `cercle_creatif` et du ruban, la profondeur attribuée du ruban, et `lectures_modularite_z` (définie dans 8 runs sur 60).
- **Effet minimal détectable** avec 30 contre 30, 3 mesures primaires sous Holm et une puissance de 0,8, soit 0,84 écart-type (0,87 pour « ringard », défini dans 57 runs). En unités naturelles :
  - excès de divergence JS : 0,082 ;
  - assortativité du sens : 0,097 ;
  - part des adoptions de « ringard » attribuées : 0,056 ;
  - profondeur attribuée de « ringard » : 1,8 ;
  - jour de mi-diffusion : non calculé par run (à ajouter si retenu) ;
  - association du ruban (fenêtre 3 jours) : 0,033.
  - Un effet plus petit ne sera pas vu : il faut le dire d'avance.
- **Limite.** Les 200 partages réutilisent les mêmes 60 runs : ils vérifient la chaîne (aucune dépendance entre l'étiquette et la valeur), pas la loi des mesures dans d'autres conditions. Il n'y a pas d'A/A LLM, faute de budget : les comparaisons LLM restent sans calibrage propre.

## Partie 2 — Les phénomènes : questions et plans

Le run est l'unité. Les conditions sont tirées par construction, puisque ce sont des options du simulateur, et les graines sont communes aux conditions.

| Question | Conditions (options réelles de `simuler.py`) | Mesures primaires (au plus 3, fixées avant) | Runs |
|---|---|---|---|
| Q1. Les ponts entre groupes réduisent-ils la séparation des sens ? | v2 à règles : témoin contre `--cloisonne` | Excès de divergence JS au jour final (sur le hasard) ; assortativité du sens sur `CONNAIT` ; part des adoptions attribuées à une source d'un autre groupe | 30 contre 30, n = 50, graines 300–329 |
| Q2. Le canal public porte-t-il la diffusion du sens ? | v2 à règles : témoin contre `--canal-public-coupe` | Profondeur attribuée de la cascade de « ringard » ; jour de mi-diffusion ; adoptions par agent | 30 contre 30, n = 50 |
| Q3. Le discours (LLM) change-t-il la structure collective, au-delà du social ? | Série de référence LLM avec ombres `sans_social`, `sans_discours` (déjà au protocole principal, H6) | Les mesures du réseau, calculées en plus sur les **mêmes** runs, sans nouveau run | 5 runs existants, puis ceux du protocole principal |
| Q4. Une rumeur injectée se propage-t-elle au-delà de ses lecteurs ? | v1 LLM : injection D3 à un jour tiré par la graine, contre aucune injection | Lecteurs de niveau ≥ 2 ; reprises ; adoption de la catégorie visée dans les 3 jours | 5 contre 5 (coût LLM) |

**Statistiques.**
- Permutation exacte de la différence des moyennes entre runs indépendants (`statistiques.permutation_independante`) ; avec la même graine, test apparié en sensibilité.
- Tailles d'effet : g de Hedges et δ de Cliff.
- Correction de Holm sur les seules mesures primaires de la question.
- Mesures secondaires rapportées sans test confirmatoire.

**Pourquoi au plus 3 mesures primaires et 30 runs.** Avec 5 runs contre 5, la plus petite p exacte possible est 2/252 ≈ 0,008. Corrigée de Holm sur les 38 mesures actuelles, elle ne peut pas descendre sous 0,30. C'est exactement ce qui est arrivé sur les tailles v2 et sur les séries LLM existantes. Les runs à règles coûtent 1 à 2 s chacun : 30 runs par condition ne coûtent rien.

**Sensibilité, déclarée d'avance :**
- fenêtre d'exposition de 1, 3 ou 7 jours (déjà calculée par `analyse_phase4.py`) ;
- graphe des lectures ou des observations ;
- seuil de suivi des communautés de 0,2, 0,3 ou 0,5 (paramètre de `reseaux.suivre_communautes`, à brancher dans l’analyse) ;
- résolution de Louvain de 0,5, 1 ou 2 (`reseaux.louvain` la prend en paramètre ; elle reste à brancher dans `analyse_phase4.py`).

**Règles d'exécution :**
- noms de runs nouveaux, préfixés `p4_`, sans jamais écraser un journal ;
- configuration et commande archivées (archive P3) ;
- analyse par `analyse_phase4.py --condition … --sortie resultats/phase4/<question>.json`, qui refuse d'écraser.

## Partie 3 — Interprétation permise

| Résultat | On peut dire | On ne peut pas dire |
|---|---|---|
| Différence entre conditions, p de Holm ≤ 0,05 | « La manipulation X change la mesure M » (effet causal **de la condition**, au niveau du run) | Que tel agent a influencé tel autre |
| Association exposition → adoption | « Les adoptions suivent plus souvent une exposition » | « L'exposition cause l'adoption » |
| Attribution du moteur à règles | « Le mécanisme a utilisé ces sources » | Une découverte empirique |
| Modularité ou NMI élevée | « Les interactions suivent les groupes » | « Des communautés ont émergé », si les groupes structurent déjà le monde |

## Limites connues

- Aucun run v2 n'a d'agent LLM : on ne sait pas mesurer l'attribution des sources chez un LLM.
- Les 117 runs entièrement à règles en v1 n'ont aucune interaction : ils sont inutilisables pour la Phase 4.
- Une seule rumeur injectée dans tout le corpus.
- Le sens est nominal : la polarisation y est une **séparation** de catégories, pas un éloignement sur un axe.
