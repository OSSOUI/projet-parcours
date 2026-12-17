# Additif A3 au gel des expériences Q1 et Q2 : intervalles de confiance descriptifs (17 décembre 2026)

Gel d'origine, additif A1 et protocole : **non modifiés**. Additif S : [GEL_Q1_Q2_ADDITIF_S.md](GEL_Q1_Q2_ADDITIF_S.md). Origine : point A3 de `documentation/phase4/VERIFICATION_P4.md`. Proposition : `documentation/audit/PROPOSITION_A3_INTERVALLES.md`. Décision de l'étudiante du 17/12/2026 : **inversion du test de permutation**.

**Cet additif est écrit avant tout run de Q1 ou de Q2.**

## 1. Décision

1. Pour chaque différence de moyennes entre conditions, on rapporte un **intervalle de confiance à 95 %**. Il couvre les primaires, les secondaires et la secondaire A1.
2. Méthode : **inversion du test de permutation gelé**. L'intervalle contient les décalages d pour lesquels le test (`statistiques.permutation_independante`, 9 999 permutations, graine 0, bilatéral) appliqué à (témoin − d, condition) donne p > 0,05.
3. Sens : moyenne du témoin − moyenne de la condition, le même sens que le champ `difference` de `q1.json` et `q2.json`.
4. **Descriptif, non ajusté, non confirmatoire.** La conclusion reste celle du gel : la p de Holm sur les primaires. L'intervalle ne sert ni à décider d'un effet, ni à corriger, ni à remplacer un test. Par construction, il exclut 0 si et seulement si la p brute est ≤ 0,05. Il ne dit donc rien de plus que la p brute sur la significativité : il donne la précision de l'estimation.
5. Aucune autre méthode (Welch, bootstrap, niveaux ajustés pour Holm) n'est rapportée. Cela évite de choisir après coup la méthode la plus favorable.

## 2. Outil, fixé avant les runs

| Fichier | SHA-256 |
|---|---|
| `intervalles_a3.py` | `70dc06ed3fbe5137ac08fd155fc6bf10e4ca8bf1d227e0427ddca0ceae0847e6` |
| `tests/test_intervalles_a3.py` | `ab0c1181144d0bae446404cab42ed86bad697ba85188e783d3931000722a6c83` |

**Ordre d'exécution, après l'analyse gelée seulement :**

    python3 intervalles_a3.py --question Q1     # après --analyser Q1 → q1_intervalles_a3.json
    python3 intervalles_a3.py --question Q2     # après --analyser Q2 → q2_intervalles_a3.json
    python3 intervalles_a3.py --additif-a1      # après profondeur_contenus.py --question Q2

L'outil lit les sorties gelées, refuse d'écraser, et contrôle chaque intervalle :
- p(0) est identique à la p de l'analyse gelée ;
- de part et d'autre de chaque borne, la p du code gelé tombe du bon côté du seuil ;
- l'ensemble {p > 0,05} est d'un seul tenant (grille de 201 points) ;
- l'exclusion de 0 est cohérente avec la p brute.

Un contrôle en échec est rapporté tel quel, et l'intervalle concerné n'est pas interprété. Si l'une des deux empreintes change avant les runs, il faut un nouvel additif.

## 3. Vérifications faites le 17/12, avant les runs

- **Test** `tests/test_intervalles_a3.py` : toutes les vérifications passent. Elles couvrent l'égalité avec le code gelé en mode tiré et en mode exact, la cohérence avec la p, la couverture sur des données synthétiques (36/40 avec 499 permutations), les cas non borné et constant, le refus d'écraser et le déterminisme.
- **Essai sur l'A/A** (graines paires contre impaires, 60 runs témoin, 9 999 permutations, dans un dossier temporaire) : 0 contrôle en échec, environ 27 s par question. Les mesures constantes sont signalées comme « dégénérées », c'est-à-dire sans intervalle informatif.
- **Couverture A/A** (200 partages 30/30, vraie différence nulle) : environ 94 % en moyenne (de 91 % à 98 % selon la mesure ; erreur de Monte-Carlo ±2 points).

## 4. Limites déclarées d'avance

- Modèle de décalage : on suppose que la condition déplace la distribution sans changer sa forme. Si la variance change entre conditions, la couverture n'est pas garantie.
- Couverture vérifiée seulement sous l'hypothèse nulle, dans le témoin, sur 60 runs réutilisés.
- Les mesures discrètes (profondeur, adoptions, jour) donnent des bornes en marches d'escalier. Avec 9 999 permutations, la borne n'est connue qu'à l'erreur de Monte-Carlo de la p près.
- Pas d'ajustement pour la multiplicité : sur de nombreuses secondaires, certains intervalles excluront 0 par hasard.
- Le jour de mi-diffusion est calculé sur les runs où il est défini, comme la p.

## 5. Validation

Décision interne de l'étudiante. **Pas de relecture de M. Baroud** : elle n'est pas faite et n'est pas présumée.
