# Phase 4.6 — Protocole expérimental (Q1 et Q2 GELÉS le 9/12/2026 ; Q3 et Q4 en projet)

**Statut :** Q1 et Q2 gelés le 9/12/2026 (`resultats/phase4/GEL_Q1_Q2.md`). **Aucun run d'expérience n'est lancé.** Si une relecture (M. Baroud) demande un changement, ce sera un additif daté, écrit avant tout run. Q3 et Q4 restent des projets.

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
- **A/A final, après l'ajout des mesures du gel** (même 60 runs, même graine d'analyse ; sortie `resultats/phase4/calibrage_aa_final.json`, la première sortie est gardée telle quelle) :
  - 43 mesures : `ringard_jour_mi_diffusion`, `ruban_jour_mi_diffusion`, `cercle_creatif_jour_mi_diffusion` et `sens_part_attribuee_intergroupe` s'ajoutent ;
  - comparaison principale : les mêmes 2 p brutes ≤ 0,05, **0 après Holm** ;
  - 200 partages : faux positifs **3,6 %** en moyenne (de 0 % à 6,5 %) ; au moins une p brute dans 61,5 % des partages, **0 %** après Holm ;
  - les 39 mesures communes ont exactement les mêmes valeurs par run que dans la première sortie : l'ajout n'a rien changé au reste.
- **Limite.** Les 200 partages réutilisent les mêmes 60 runs : ils vérifient la chaîne (aucune dépendance entre l'étiquette et la valeur), pas la loi des mesures dans d'autres conditions. Il n'y a pas d'A/A LLM, faute de budget : les comparaisons LLM restent sans calibrage propre.

## Partie 2 — Les phénomènes : questions et plans

Le run est l'unité. Les conditions sont des options du simulateur : elles sont donc imposées par construction. Les graines sont communes aux conditions.

### Q1 et Q2 : plan GELÉ le 9/12/2026, avant tout run

Le gel, avec les empreintes, est dans `resultats/phase4/GEL_Q1_Q2.md`. Le plan est exécutable tel quel : `experiences_phase4.py`. Ses constantes sont le plan ; on ne les modifie pas sans additif daté au GEL.

**Paramètres communs :**
- v2, tous les agents à règles, 50 agents, 25 jours, `tessaline_v2.json` (défaut), sans énergie ;
- graines 300 à 329 (30 par condition), disjointes de l'A/A (900–959) et du pilote (800–804) ;
- runs dans `runs/p4_exp/`, noms `p4_exp_<condition>_n50_g<graine>`, jamais d'écrasement ;
- trois conditions : `temoin`, `cloisonne` (`--cloisonne`), `public_coupe` (`--canal-public-coupe`) ;
- le **témoin est commun** à Q1 et Q2 : les deux questions ne sont pas indépendantes, et Holm s'applique à l'intérieur de chacune, pas entre elles.

| Question | Conditions | Mesures primaires (Holm sur elles seules) | Contrôle de manipulation (doit passer avant l'analyse) |
|---|---|---|---|
| Q1. Les ponts entre groupes réduisent-ils la séparation des sens ? | `temoin` contre `cloisonne` | 1. `divergence_js_exces_finale` : excès de divergence JS entre groupes au jour final, sur le hasard des étiquettes de groupe ; 2. `assortativite_sens_finale` : assortativité du sens sur `CONNAIT` | `run.v2.cloisonne` vrai ; aucun lien `reseau.v1` entre groupes. Attendu aussi, par construction : `sens_part_attribuee_intergroupe` = 0 |
| Q2. Le canal public porte-t-il la diffusion du sens « ringard » ? | `temoin` contre `public_coupe` | 1. `ringard_profondeur_attribuee` : profondeur maximale de la cascade attribuée par le moteur ; 2. `ringard_jour_mi_diffusion` : jour où la moitié des adoptions est atteinte ; 3. `ringard_adoptions` : nombre d'adoptions | `run.v2.canal_public` faux ; 0 publication perçue dans les `perception.v2` |

**Analyse :** `python3 experiences_phase4.py --analyser Q1` (puis `Q2`). Elle appelle `analyse_phase4.py` avec :
- les primaires de la question (`--primaires`) ;
- 9 999 permutations au hasard (`--permutations`, puisque C(60, 30) interdit l'énumération) ;
- 99 tirages du modèle nul de modularité, graine d'analyse 0 ;
- α = 0,05, bilatéral, Holm sur les primaires de la question.

La sortie, `resultats/phase4/q1.json` ou `q2.json`, refuse d'écraser. Elle porte g de Hedges, δ de Cliff, la différence des moyennes et, en sensibilité, la p appariée par graine.

**Pourquoi ces mesures, et pas celles du projet :**
- **Q1, part intergroupe des adoptions attribuées : retirée des primaires.** Mise en œuvre et testée (`phenomenes.attribution_intergroupe`), elle vaut 0 **par construction** en cloisonné : rien ne vient d'un autre groupe, par aucun canal (`ephemere/monde_v2.py`). Le pilote donne 0 dans 5 runs sur 5. Comme mesure primaire, elle « montrerait » un effet certain d'avance. Elle devient un contrôle de manipulation et une mesure descriptive du témoin (moyenne A/A 0,50).
- **Q1, deux primaires seulement.** Aucune troisième mesure ne porte sur la séparation des sens sans dépendre mécaniquement du réseau manipulé. Avec deux primaires, le seuil de Holm le plus strict est 0,025 au lieu de 0,0167.
- **Q2 : l'association du ruban (fenêtre 3 jours) n'est pas retenue.** Le canal public porte du **sens**, pas le ruban : l'exposition au ruban passe par les observations, que la coupure ne touche pas. La mesure ne répondrait pas à la question.
- **Q2 : la part attribuée de « ringard » n'est pas retenue.** Elle est au plafond (moyenne A/A 0,96).

**Limites déclarées d'avance :**
- **Q1, assortativité sur `CONNAIT` :** le graphe sur lequel elle est calculée est celui que la manipulation change (pas de ponts en cloisonné). Une différence mêle donc le changement des sens et le retrait des arêtes entre groupes. L'excès de divergence, lui, ne dépend d'aucun graphe : c'est la mesure de premier rang.
- **Q2, jour de mi-diffusion :** non défini dans les runs sans aucune adoption de « ringard » (3 sur 60 en A/A). Ces runs sortent de cette mesure seulement, et le nombre de runs exclus par condition est rapporté. Aucune imputation.
- **Q2, profondeur et adoptions** sont définies dans tous les runs (0 sans adoption).
- **Profondeur attribuée :** c'est le mécanisme du moteur à règles qui l'écrit (`decision.v2.sources`), ce n'est pas une inférence. Elle mêle les sources du sens perçu et du sens personnel.

**Effet minimal détectable** (30 contre 30, puissance 0,8, Holm sur les primaires de la question, écart-type de l'A/A final) :

| Question | Mesure | Moyenne A/A | MDE (unités) | MDE (g) | Faux positifs A/A |
|---|---|---|---|---|---|
| Q1 (2 primaires) | `divergence_js_exces_finale` | 0,129 | 0,078 | 0,80 | 1,5 % |
| Q1 | `assortativite_sens_finale` | 0,208 | 0,092 | 0,80 | 3,5 % |
| Q2 (3 primaires) | `ringard_profondeur_attribuee` | 5,7 | 1,8 | 0,84 | 5,5 % |
| Q2 | `ringard_jour_mi_diffusion` | 12,4 | 4,3 | 0,86 (57 runs) | 6,0 % |
| Q2 | `ringard_adoptions` | 27,0 | 9,7 | 0,84 | 4,5 % |

Un effet plus petit ne sera pas vu. Un résultat non significatif se lira « aucun effet plus grand que le MDE n'est détecté », jamais « aucun effet ».

**Pilote de définition (graines 800–804, hors du dépôt).** 5 runs par condition, dans un dossier temporaire, pour vérifier seulement que les mesures sont **définies** et que les manipulations ont lieu. Aucune valeur de mesure n'a été comparée entre conditions.
- Toutes les primaires sont définies dans les 15 runs.
- En cloisonné, la part intergroupe vaut 0 dans les 5 runs.
- Canal coupé : 0 publication perçue (3 323 dans le témoin de même graine).
- Les 58 à 100 événements `publication.v2` restants sont des messages privés (`portee: personne`).

**Sensibilité, déclarée d'avance et non confirmatoire :**
- fenêtre d'exposition de 1, 3 ou 7 jours (déjà calculée) ;
- p appariée par graine (même population, même graine) ;
- toutes les autres mesures de `analyse_phase4.py`, rapportées comme **secondaires** (p brute, sans Holm, sans conclusion).

**Hors du gel :** la résolution de Louvain (0,5, 1, 2) et le seuil de suivi des communautés (0,2, 0,3, 0,5). Ces paramètres existent dans `reseaux.py` mais ne sont pas branchés dans l'analyse. Aucune primaire n'en dépend.

### Q3 et Q4 : projets, non gelés

| Question | Conditions | Mesures envisagées | Runs |
|---|---|---|---|
| Q3. Le discours (LLM) change-t-il la structure collective, au-delà du social ? | Série de référence LLM avec ombres `sans_social`, `sans_discours` (déjà au protocole principal, H6) | Les mesures du réseau, calculées en plus sur les **mêmes** runs, sans nouveau run | 5 runs existants, puis ceux du protocole principal |
| Q4. Une rumeur injectée se propage-t-elle au-delà de ses lecteurs ? | v1 LLM : injection D3 à un jour tiré par la graine, contre aucune injection | Lecteurs de niveau ≥ 2 ; reprises ; adoption de la catégorie visée dans les 3 jours | 5 contre 5 (coût LLM) |

Q3 et Q4 n'ont pas d'A/A (pas de budget LLM) et restent exploratoires.

**Pourquoi au plus 3 mesures primaires et 30 runs.** Avec 5 runs contre 5, la plus petite p exacte possible est 2/252 ≈ 0,008. Corrigée de Holm sur les 38 mesures d'alors, elle ne peut pas descendre sous 0,30. C'est exactement ce qui est arrivé sur les tailles v2 et sur les séries LLM existantes. Les runs à règles coûtent 1 à 2 s chacun : 30 runs par condition ne coûtent rien.

**Règles d'exécution :**
- `experiences_phase4.py --simuler`, puis `--verifier` (tous les runs conformes, sinon arrêt), puis `--analyser Q1` et `--analyser Q2` ;
- les runs ne sont jamais écrasés ; aucun journal existant de `runs/` n'est lu ni modifié ;
- un écart au plan, quel qu'il soit, est un additif daté dans le GEL, écrit **avant** de lire les résultats concernés.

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
