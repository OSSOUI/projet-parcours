# Proposition A3 : intervalles de confiance pour les différences Q1/Q2

**Date :** 17 décembre 2026.
**Statut : PROPOSITION**, à décider par l'étudiante **avant** tout run. Aucune validation externe n'a eu lieu.
**Versions :** HEAD `586e59a`, gel `d692261`. Le code statistique de référence est `statistiques.py` (gelé, `059c67b0…`) et `analyse_phase4.py` (gelé, `6a2e0900…`).
**Rien n'est implémenté.** Aucun fichier gelé n'est modifié.

## 1. Le point A3

Texte de `documentation/phase4/VERIFICATION_P4.md` §A3 :

> « Aucun intervalle de confiance pour la différence entre conditions : limite, pas une erreur. `analyse_phase4.comparer` rend la différence des moyennes, la p, g et δ, mais aucun intervalle de confiance. Le protocole gelé n'en prévoit pas. Proposition, non faite : un outil séparé, non gelé, qui calcule après coup un intervalle bootstrap par run depuis `q1.json` et `q2.json`, présenté comme descriptif. Il ne toucherait ni au test ni aux primaires. »

**Pourquoi décider avant les runs :** si l'on choisit la méthode d'intervalle après avoir vu les résultats, on peut choisir, même sans le vouloir, celle qui « arrange » la conclusion. Le choix doit être écrit et daté avant.

## 2. Vérification : couverture des méthodes candidates sur l'A/A

**Données :** les 60 runs A/A témoin (`runs/p4_aa`, lecture seule).
**Méthode :** 200 partages au hasard en 30 contre 30. La vraie différence est nulle, donc un intervalle à 95 % devrait contenir 0 dans environ 95 % des cas.
**Calcul :** fait dans un dossier temporaire. Rien n'est écrit dans le dépôt.

| Mesure | Bootstrap percentile (B = 1000) | Welch (t) | Largeur moyenne du bootstrap |
|---|---|---|---|
| `divergence_js_exces_finale` (Q1) | 0,970 | 0,980 | 0,098 |
| `assortativite_sens_finale` (Q1) | 0,925 | 0,940 | 0,114 |
| `ringard_profondeur_attribuee` (Q2) | 0,915 | 0,935 | 2,17 |
| `ringard_jour_mi_diffusion` (Q2) | 0,935 | 0,955 | 5,09 |
| `ringard_adoptions` (Q2) | 0,920 | 0,935 | 11,5 |
| `ringard_profondeur_contenus` (secondaire A1) | 0,915 | 0,935 | 1,90 |
| **Moyenne** | **≈ 0,930** | **≈ 0,947** | |

**Inversion du test de permutation** (modèle de décalage, 100 partages, 399 permutations) : couverture de 0,98 / 0,95 / 0,94 / 0,93 / 0,91 / 0,95, en moyenne **≈ 0,943**. La largeur vaut environ 1,04 fois celle de Welch.

**Lecture :**
- Le bootstrap percentile **sous-couvre** un peu avec 30 runs par groupe (≈ 93 %). C'est un défaut connu pour les petits échantillons.
- Welch et l'inversion de la permutation sont proches de 95 %.

**Limites de cette vérification :**
- Les 200 partages réutilisent les 60 mêmes runs : ils ne sont pas indépendants.
- L'erreur de Monte-Carlo vaut environ ±1,5 à 2,2 points.
- On ne vérifie que l'hypothèse nulle (effet nul), dans le témoin. La couverture sous un vrai effet, avec des variances différentes entre conditions, n'est pas vérifiée.

## 3. Formulation proposée (à adopter par écrit avant les runs)

> **Décision A3, du __/12/2026, écrite avant tout run de Q1 ou de Q2.**
> 1. Pour chaque différence de moyennes entre conditions (primaires, puis secondaires), on rapporte **un intervalle de confiance à 95 %, descriptif, non ajusté**, obtenu **par inversion du test de permutation gelé** (modèle de décalage : ensemble des décalages d pour lesquels le test bilatéral sur (x − d, y) donne p > 0,05). Par construction, il exclut 0 exactement quand la p brute est ≤ 0,05.
> 2. **La conclusion confirmatoire reste celle du protocole gelé** : test de permutation, Holm dans chaque question. L'intervalle ne sert ni à décider d'un effet, ni à corriger, ni à remplacer un test.
> 3. Le calcul est fait **après** les runs, par un outil **séparé et non gelé** (par exemple `intervalles_a3.py`), qui ne lit que `q1.json`, `q2.json` et les valeurs par run. Son code, son nombre de permutations et sa graine sont **fixés et leur empreinte notée avant les runs**.
> 4. En complément, l'intervalle de Welch peut être donné, présenté comme une vérification.
> 5. Facultatif : des niveaux cohérents avec Holm (97,5 % pour Q1, 98,33 % pour Q2) peuvent être ajoutés. Ils sont signalés comme conservateurs et ne remplacent pas Holm.

**Alternatives honnêtes :**
- **Welch seul** : plus simple, il couvre bien ici, mais suppose une moyenne à peu près normale. Les mesures de profondeur sont discrètes et bornées.
- **Bootstrap BCa** : il corrige le défaut du percentile, mais il est plus instable avec 30 runs.
- **Aucun intervalle** : c'est le protocole gelé tel quel. A3 reste alors une limite déclarée.

## 4. Ce que l'étudiante doit décider

1. Adopter ou non un intervalle (et lequel). Notre recommandation est l'inversion de la permutation, avec Welch en complément.
2. Où écrire la décision : un additif séparé dans `resultats/phase4/`, comme A1.
3. Écrire et noter l'empreinte de l'outil **avant** `--simuler`, ou renoncer explicitement.

**Correction non implémentée :** l'outil `intervalles_a3.py` et son test (sur un jeu synthétique où la vraie différence est connue) ne sont pas écrits.
