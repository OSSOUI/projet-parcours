# Phase 4 : vérification technique des outils d'analyse et du gel Q1/Q2 (12 décembre 2026)

**Conclusion.** Les outils de la Phase 4 sont **implémentés, testés, reproductibles et vérifiés techniquement** :
- les cinq mesures primaires et deux mesures secondaires ont été recalculées indépendamment sur les 60 journaux A/A (540 comparaisons, 0 écart) ;
- les statistiques de l'A/A ont été recalculées par scipy (263 vérifications, 0 écart) ;
- le gel est intact (16 empreintes sur 16) ;
- les sources ne sont jamais modifiées (819 fichiers identiques).

La Phase 4 n'est **pas validée expérimentalement** : Q1 et Q2 ne sont pas lancées.

Une anomalie de fond est trouvée sur une mesure primaire gelée (**A1** : la profondeur de « ringard » chaîne aussi à travers des agents simplement observés). Elle touche un fichier gelé et la définition d'une mesure : **rien n'est corrigé**, la décision te revient (§7).

Aucun fichier gelé, aucune donnée et aucune référence n'est modifié. Aucun run n'est créé.

## 1. Outils examinés

| Outil | Rôle | Gelé | Implémenté | Testé | Reproductible | Vérifié techniquement |
|---|---|---|---|---|---|---|
| `graphe_social.py` | Projection du journal en graphe | Oui | Oui | `test_graphe_social` (44) ; 183/183 = SQLite | Oui (déterministe) | Oui |
| `reseaux.py` | Métriques, Louvain, modularité, assortativité, suivi | Oui | Oui | `test_reseaux` (52) ; networkx : **714 vérifications, 0 écart** (relancé le 12/12) | Oui | Oui |
| `phenomenes.py` | Diffusion, attribution, polarisation, divergence nulle | Oui | Oui | `test_phenomenes` (40) | Oui | Oui, avec l'anomalie A1 |
| `analyse_phase4.py` | Mesures par run, comparaison, Holm sur primaires | Oui | Oui | `test_analyse_phase4` (22) | Oui (`test` : déterminisme) | Oui |
| `statistiques.py` | Permutation indépendante et appariée, Hedges, Cliff | Oui | Oui | `test_statistiques` (26) ; scipy (ce rapport) | Oui | Oui |
| `calibrage_aa.py` | A/A : 60 runs, 200 partages, MDE | Non | Oui | `test_calibrage_aa` (10) | Oui (graines, SHA-256) | Oui (ce rapport) |
| `experiences_phase4.py` | Plan gelé, contrôles de manipulation | Oui | Oui | `test_experiences_phase4` (12) | Oui | Oui |
| **Nouveau** `tests/croisement_indicateurs_q1q2.py` | Recalcul indépendant des indicateurs depuis les événements bruts | Non | Oui | — | Oui | — |
| **Nouveau** `tests/croisement_statistiques_aa.py` | Recalcul indépendant des statistiques de l'A/A | Non | Oui | — | Oui | — |

Les deux scripts nouveaux sont **facultatifs**, comme `croisement_networkx_phase4.py` : il leur faut networkx, numpy et scipy, installés à part et pas dans le projet. Sans ces bibliothèques, ou sans les journaux A/A (`runs/p4_aa/` est ignoré par Git), ils se déclarent SAUTÉS. Ils ne font que lire.

## 2. Correspondance entre indicateurs et implémentation

Convention commune : le run est l'unité ; une valeur `None` est une valeur **manquante**, jamais un zéro ; seules les décisions **valides** comptent (`trajectoires`) ; le sens est **nominal** (six catégories).

| Indicateur | Définition documentée (protocole gelé) | Implémentation | Données sources | Tests | Recalcul indépendant (60 runs A/A) | Limites |
|---|---|---|---|---|---|---|
| **Q1** `divergence_js_exces_finale` | Excès de divergence JS entre groupes au jour final, sur le hasard des étiquettes | `phenomenes.divergence_nulle` : moyenne des JS (bits) entre paires de groupes d'au moins 2 agents, moins la moyenne de 199 permutations des agents entre groupes (graine 0) | Dernière décision valide (`etat_au`), `population.v2` | `test_phenomenes` (groupes disjoints, mélangés) | Divergence observée : **identique** (scipy, 60/60). Excès : identique à la tolérance de Monte-Carlo près (écart normalisé moyen +0,07, écart-type 1,13) | Dépend du tirage du modèle nul (graine figée) |
| **Q1** `assortativite_sens_finale` | Assortativité du sens sur `CONNAIT` | `reseaux.assortativite` : r catégoriel de Newman, sans poids, sur le graphe `CONNAIT` non orienté | `reseau.v1`, état final | `test_reseaux`, networkx | **Identique** à `networkx.attribute_assortativity_coefficient` (60/60) | Graphe modifié par la manipulation (limite déclarée au gel) |
| **Q2** `ringard_profondeur_attribuee` | « Profondeur maximale de la cascade attribuée par le moteur » | `phenomenes._profondeurs` sur `parents_declares`. Un parent est l'émetteur d'une source « soutenante » : contenu de catégorie ringard **ou toute observation** (`_soutient`). Profondeur = 1 + celle de la dernière adoption antérieure du parent (0 s'il n'en a pas) | `decision.v2.sources`, `perception.v2`, `publication.v2` | `test_phenomenes` (chaîne 4, étoile 1) | **Identique** (60/60) | **Anomalie A1** |
| **Q2** `ringard_jour_mi_diffusion` | Jour où la moitié des adoptions est atteinte | `diffusion` : premier jour (`t_sim // 1440`) où le cumul atteint au moins la moitié des adoptions ; `None` sans adoption | Décisions valides | `test_phenomenes` (chaîne : jour 3) | **Identique** (57 définis sur 60, 3 `None` aussi recalculés) | Runs sans adoption exclus de cette seule mesure, et comptés (déclaré) |
| **Q2** `ringard_adoptions` | Nombre d'adoptions | Passages d'une catégorie autre à ringard entre deux décisions valides successives d'un même agent. **La première décision d'un agent n'est jamais une adoption** (pas d'état antérieur connu pour le sens) | Décisions valides | `test_analyse_phase4`, `test_phenomenes` | **Identique** (60/60) | Convention non écrite dans le protocole (anomalie A4, mineure) |
| Contrôle Q1 `sens_part_attribuee_intergroupe` | Part des adoptions attribuées (ringard, cercle créatif) dont une source soutenante vient d'un autre groupe | `phenomenes.attribution_intergroupe` | `decision.v2.sources`, groupes | `test_phenomenes` (4 cas) | **Identique** (60/60) | Contrôle de manipulation, pas une mesure primaire (0 par construction en cloisonné) |
| Exclue `ringard_part_attribuees` | Part des adoptions avec au moins une source soutenante | `diffusion` | Idem | `test_analyse_phase4` | **Identique** (60/60) | Plafond (moyenne 0,96) : exclue des primaires au gel |
| Exclue `ruban_association_f3` | Différence de taux d'adoption du ruban, exposé contre non exposé, fenêtre de 3 jours | `phenomenes.association` (perceptions mesurables seulement, bootstrap par agent) | `perception.v2` | `test_phenomenes` ; contrôle positif réel (15/15) | Non recalculée (non primaire) | Ne mesure pas la manipulation de Q2 (exclue au gel) |

## 3. Calibrage A/A

Vérifié **sans rien régénérer**, à partir des valeurs par run enregistrées dans `resultats/phase4/calibrage_aa_final.json` (`tests/croisement_statistiques_aa.py`, 263 vérifications, 0 écart).

| Point | Vérification | Résultat |
|---|---|---|
| Même journal | SHA-256 de chacun des 60 journaux = celui enregistré | 60/60 |
| Indépendance des groupes | Graines paires contre impaires : 30 runs distincts de chaque côté. Les partages tirent 30 contre 30 sans remise | Conforme |
| Valeurs manquantes | Chaque `n` rapporté = nombre de runs où la mesure est définie (ex. `ringard_jour_mi_diffusion` : 57) ; aucun zéro imputé | 43/43 |
| Test | Permutation de la différence des moyennes, bilatéral en valeur absolue, `(1 + k) / (1 + N)` en tirage. Adapté : aucune hypothèse de loi, unité = run | p recalculées par scipy (99 999 tirages) : écart normalisé moyen +0,14, écart-type 0,84, dans la tolérance de Monte-Carlo |
| Tailles d'effet | g de Hedges (J = 1 − 3/(4 ddl − 1)) ; δ de Cliff | Identiques à 10⁻⁹ près |
| Holm | Sur les 43 mesures de l'A/A (exploration) ; sur les seules primaires dans le protocole (`--primaires`, testé) | Recalculé : identique |
| Faux positifs (200 partages) | Mêmes partages reproduits (`random.Random(0)`), p recalculées par scipy | Écart absolu moyen 0,0065, maximum 0,020, dans le bruit de Monte-Carlo |
| Mesures inexploitables | 8 : `cercle_creatif_part_attribuees`, `_part_exposees`, `_part_mesurable`, `ringard_part_mesurable`, `ruban_part_attribuees`, `ruban_part_mesurable`, `ruban_profondeur_attribuee` (constantes), `lectures_modularite_z` (définie dans 8 runs) | Aucune n'est primaire |
| Effet minimal détectable | z = Φ⁻¹(1 − α/(2m)) + Φ⁻¹(0,8), avec m = 3 (2,394 + 0,842) ou m = 2 (2,241 + 0,842) | Recalculé : conforme |
| Mesures comparées | La mission parle de 39 mesures : il y en a **43** depuis le gel (4 ajoutées), et les 39 communes sont identiques run par run à la première sortie | Conforme |

**Convention à connaître.** Le « bilatéral » de `scipy.stats.permutation_test` double la p unilatérale. Le projet, lui, compare des écarts **en valeur absolue**. Sur une mesure discrète et asymétrique, comme `ringard_delai_median_jours` avec beaucoup d'ex æquo, les deux p diffèrent (0,88 contre 0,92). Les deux sont valides ; le recalcul utilise la convention du projet.

## 4. Les outils ne modifient pas leurs sources

`analyse_phase4.py`, avec `--sortie` et `--vue` dans un dossier temporaire, sur 4 journaux A/A, puis `experiences_phase4.py --plan` et `--verifier`.

Avant `--verifier`, j'ai relu son code : il ne fait que lire et ne crée aucun dossier. Il répond « 0 conforme sur 90, journal absent ».

Résultat : les SHA-256 des **819 fichiers** de `runs/` et `resultats/` sont identiques avant et après. Aucun dossier `runs/p4_exp/` n'existe. `--simuler` n'a pas été lancé.

## 5. Tests exécutés (12/12)

| Test | Résultat |
|---|---|
| Suite `tests/test_*.py` | **37 fichiers sur 37** |
| `croisement_networkx_phase4.py` | **714 vérifications, 0 écart** |
| `croisement_indicateurs_q1q2.py` (nouveau) | **540 comparaisons, 0 écart** |
| `croisement_statistiques_aa.py` (nouveau) | **263 vérifications, 0 écart** |
| Non-modification des sources | 819 fichiers identiques |

## 6. Les 16 empreintes du gel

| Fichier | Empreinte attendue | Empreinte obtenue | Résultat |
|---|---|---|---|
| `experiences_phase4.py` | `33dc80bb22f19754…` | `33dc80bb22f19754…` | Identique |
| `analyse_phase4.py` | `6a2e09001dbf66a6…` | `6a2e09001dbf66a6…` | Identique |
| `phenomenes.py` | `25d7480dd40a0b38…` | `25d7480dd40a0b38…` | Identique |
| `reseaux.py` | `ba026d4fc734e53b…` | `ba026d4fc734e53b…` | Identique |
| `graphe_social.py` | `01b024a0770e7cf9…` | `01b024a0770e7cf9…` | Identique |
| `statistiques.py` | `059c67b0bad26d16…` | `059c67b0bad26d16…` | Identique |
| `interactions_sociales.py` | `3e98ba1c5048223e…` | `3e98ba1c5048223e…` | Identique |
| `simuler.py` | `a4d7a709d95fff1c…` | `a4d7a709d95fff1c…` | Identique |
| `ephemere/monde_v2.py` | `c741a332a9f3f73f…` | `c741a332a9f3f73f…` | Identique |
| `ephemere/regles_v2.py` | `f677b892a0789b13…` | `f677b892a0789b13…` | Identique |
| `ephemere/boucle_v2.py` | `5b0ccd2b045967c5…` | `5b0ccd2b045967c5…` | Identique |
| `ephemere/population_v2.py` | `9ba3ad19393bbece…` | `9ba3ad19393bbece…` | Identique |
| `ephemere/reseau.py` | `1470cbfdd70ec8d8…` | `1470cbfdd70ec8d8…` | Identique |
| `config/tessaline_v2.json` | `f432854047a356b3…` | `f432854047a356b3…` | Identique |
| `documentation/phase4/PROTOCOLE_EXPERIMENTAL.md` | `2e6d504eaa55deb4…` | `2e6d504eaa55deb4…` | Identique |
| `resultats/phase4/calibrage_aa_final.json` | `adbbc862eab82f6b…` | `adbbc862eab82f6b…` | Identique |

Les empreintes complètes sont dans `resultats/phase4/GEL_Q1_Q2.md` ; la comparaison a porté sur les 64 caractères. Une empreinte identique prouve que rien n'a changé, **pas** que le calcul est juste : c'est le rôle des §2 et §3.

## 7. Anomalies

### A1. La profondeur de « ringard » chaîne aussi à travers des agents observés : modérée, fichier gelé, **traitée par l'additif A1 (option C)**

**Décision du 12/12 : option C.** La primaire est conservée telle quelle. Une secondaire déclarée d'avance, `ringard_profondeur_contenus` (contenus seuls), est calculée par un nouveau fichier, `profondeur_contenus.py`. Voir `resultats/phase4/GEL_Q1_Q2_ADDITIF_A1.md`. Aucun fichier gelé n'est modifié.

**Nature.** Pour « ringard », une observation compte comme source soutenante (règle 3 : les porteurs repoussoirs). Le « parent » est alors **la personne observée**. Or elle ne transmet aucun sens : on la voit porter le ruban, et son propre sens est invisible (`monde_v2.py`). La profondeur suit pourtant sa dernière adoption de « ringard », qui n'a rien à voir avec ce qu'on a vu d'elle. La chaîne s'allonge donc à travers des liens qui ne sont pas des transmissions de « ringard ».

**Mesure** (diagnostic de `croisement_indicateurs_q1q2.py`, 60 runs A/A) :
- en moyenne, **18,3 %** des adoptions attribuées de ringard reposent sur des observations seules ;
- profondeur gelée : **5,72** en moyenne ; en ne suivant que les contenus (messages et publications) : **4,45** ;
- les deux diffèrent dans **53 runs sur 60**.

La documentation ne dit pas que la chaîne passe par des agents observés : elle parle de « cascade attribuée par le moteur ».

**Impact.**
- Pas de faux positif : l'A/A donne 5,5 % sur cette mesure, et le test compare des conditions, ce qui reste valide pour la mesure telle que définie.
- **L'interprétation** « profondeur de la transmission de ringard » est surestimée.
- La manipulation de Q2 (canal public coupé) ne touche que les contenus. La part due aux observations ne bouge pas avec elle : elle **dilue** un éventuel effet et réduit la puissance.

**Options** (toutes demandent ton autorisation) :
- (a) Garder la mesure, et ajouter au gel un additif daté qui précise la définition (« parents = émetteurs des sources soutenantes, observations comprises ») et la limite. Aucun fichier de code ne change.
- (b) Remplacer la primaire par la profondeur « contenus seuls », calculée dans un **nouveau** fichier non gelé. Il faut un additif au gel avant les runs, puis un A/A de cette mesure, faisable sur les 60 journaux existants sans nouveau run.
- (c) Garder la mesure gelée comme primaire et rapporter la variante « contenus seuls » en **secondaire déclarée**. Il faut aussi un additif, car déclarer d'avance une secondaire reste une modification du plan.

**Recommandation : (a) au minimum, (c) si tu veux pouvoir lire la transmission elle-même.** L'option (b) change une primaire après l'A/A, ce qui demande la justification la plus forte.

### A2. Taux moyen de faux positifs de l'A/A final présenté sur 43 mesures : mineure, en partie dans un fichier gelé

Le « 3,6 % en moyenne (de 0 % à 6,5 %) » de `PROTOCOLE_EXPERIMENTAL.md` (gelé) et de `GEL_Q1_Q2.md` moyenne aussi les 7 mesures constantes (0 %) et `lectures_modularite_z`. Sur les **35 mesures informatives**, la moyenne est de **4,37 %** (de 1,5 % à 6,5 %), cohérente avec le premier A/A (4,35 %). Le chiffre écrit est un peu flatteur. Aucune conclusion ne change : 0 % après Holm.

- Corrigé dans `VALIDATION_PHASE4.md` (non gelé).
- **Non corrigé** dans le protocole (gelé) ni dans le manifeste du gel. À reprendre dans l'additif, si tu en autorises un.

### A3. Aucun intervalle de confiance pour la différence entre conditions : limite, pas une erreur

`analyse_phase4.comparer` rend la différence des moyennes, la p, g et δ, mais aucun intervalle de confiance. Le protocole gelé n'en prévoit pas. **Proposition, non faite :** un outil séparé, non gelé, qui calcule après coup un intervalle bootstrap par run depuis `q1.json` et `q2.json`, présenté comme descriptif. Il ne toucherait ni au test ni aux primaires.

### A4. La première décision d'un agent n'est jamais une adoption de sens : convention, mineure

Le sens n'a pas d'état initial connu. Un agent dont la toute première décision est « ringard » n'est donc pas compté comme adoptant. C'est cohérent, appliqué de la même façon dans toutes les conditions et recalculé à l'identique, mais ce n'est pas écrit dans le protocole. À mentionner dans l'additif s'il y en a un.

## 8. Corrections effectuées

| Fichier | Changement | Gelé |
|---|---|---|
| `documentation/phase4/VALIDATION_PHASE4.md` | Taux de faux positifs de l'A/A final rapporté sur les mesures informatives (A2) | Non |
| `tests/croisement_indicateurs_q1q2.py` | Nouveau, facultatif, lecture seule | Non |
| `tests/croisement_statistiques_aa.py` | Nouveau, facultatif, lecture seule | Non |
| `documentation/phase4/VERIFICATION_P4.md` | Ce rapport | Non |

Aucun code d'analyse n'est modifié : aucune anomalie ne demandait de changer un fichier non gelé.

## 9. Limites restantes

- **Pas de validation expérimentale :** Q1 et Q2 ne sont pas lancées.
- **A1** traitée par l'additif ; **A3** : proposition non faite ; **A2** et **A4** : écrites dans l'additif.
- **Limites déclarées au gel, inchangées :** assortativité calculée sur le graphe manipulé ; mi-diffusion non définie sans adoption ; profondeur qui mêle sens perçu et sens personnel.
- **L'A/A** porte sur la seule condition témoin : il calibre la chaîne, pas la loi des mesures en cloisonné ou canal coupé (déclaré au gel).
- **L'effet minimal détectable** repose sur une approximation normale du test de permutation.
- **Les recalculs indépendants** dépendent de networkx, numpy et scipy, hors du projet, et des journaux A/A, ignorés par Git mais régénérables à l'identique.

## 10. État de préparation de la Phase 4

| Niveau | État |
|---|---|
| Implémenté | Oui |
| Testé | Oui (tests unitaires et synthétiques, 37 fichiers) |
| Reproductible | Oui (déterminisme testé, graines figées, SHA-256 des journaux) |
| Vérifié techniquement | **Oui** : recalcul indépendant des primaires et des statistiques, gel intact, sources intactes |
| Validé expérimentalement | **Non** : Q1 et Q2 non lancées |

**Prête à lancer.** A1 est traitée par l'additif A1 (option C, 12/12). A2 et A4 y sont écrites. A3 reste une proposition.
