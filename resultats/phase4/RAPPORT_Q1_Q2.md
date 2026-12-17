# Rapport des expériences Q1 et Q2 (17 décembre 2026)

## 1. Exécution

| Élément | Valeur |
|---|---|
| Commit utilisé | `5f4f494ba4c9acb2e2816c92bfad29ba5d16553b`, branche `lot/a1-a3-b2-demonstration`, poussé sur `origin` (identique au HEAD local), non fusionné dans `main` |
| État Git au lancement | Des modifications non commitées existent hors du périmètre de Q1/Q2 : Godot, `campus.py`, `narration.py`, `emergence_flux.py`, `situations_figees.py`, tests de la refonte, documents, `runs/demo_clic_humain_01.*`. **Aucune** ne figure parmi les 28 modules réellement chargés par la simulation, l'analyse, A1 et A3 (liste obtenue par exécution), et aucune ne touche `config/` |
| Contrôle avant lancement | `verifier_gel_q1q2.py` : **CONFORME** (16 empreintes du gel avec l'additif S, 6 fichiers d'additifs, 4 manifestes, plan, graines, sorties absentes, commit présent sur le dépôt distant) |
| Paramètres | v2, `--tout-regles`, 50 agents, 25 jours, `--energie non`, `config/tessaline_v2.json` ; Python 3.15.0 ; aucun LLM |
| Graines | 300 à 329, les mêmes dans les 3 conditions |
| Conditions | `temoin`, `cloisonne`, `public_coupe` |
| Simulation | `experiences_phase4.py --simuler`, du 17/12/2026 11:46:18 à 11:46:26 UTC (8,9 s), sans interruption, code 0. Journal : `simulation_q1q2.log` |
| Runs attendus / obtenus | **90 / 90** (30 par condition) ; 0 événement rejeté ; empreintes dans `p4_exp_empreintes.txt` |
| Contrôles de manipulation | `--verifier` : **90/90 conformes** |
| Analyse | `--analyser Q1` puis `--analyser Q2` : 9 999 permutations, graine 0, bilatéral, Holm sur les primaires ; journaux `analyse_q1.log` et `analyse_q2.log` |
| A1 | `profondeur_contenus.py --question Q2` donne `q2_additif_a1.json` |
| A3 | `intervalles_a3.py` donne `q1_intervalles_a3.json`, `q2_intervalles_a3.json` et `q2_additif_a1_intervalles_a3.json` |

**Écarts par rapport au protocole :** aucun écart de paramètre, de graine, de mesure ou de test. Le temps réel (environ 0,1 s par run) est inférieur à l'estimation du protocole (1 à 2 s) : ce n'est pas un écart.

## 2. Résultats observés

Les différences sont toujours calculées comme témoin − condition. IC A3 = intervalle à 95 %, descriptif, non ajusté.

### Q1 : témoin contre cloisonné (2 primaires)

| Mesure primaire | Témoin | Cloisonné | Différence [IC A3] | p | p de Holm | g | δ |
|---|---|---|---|---|---|---|---|
| `divergence_js_exces_finale` | 0,102 | 0,261 | −0,158 [−0,210 ; −0,106] | 0,0001 | **0,0002** | −1,59 | −0,77 |
| `assortativite_sens_finale` | 0,178 | 0,762 | −0,584 [−0,642 ; −0,524] | 0,0001 | **0,0002** | −5,06 | −1,00 |

La p appariée par graine (sensibilité) vaut 0,001 pour les deux mesures. Secondaires : 31 sur 41 ont une p brute ≤ 0,05. Elles sont exploratoires, sans conclusion.

### Q2 : témoin contre canal public coupé (3 primaires)

| Mesure primaire | Témoin | Coupé | Différence [IC A3] | p | p de Holm | g | δ |
|---|---|---|---|---|---|---|---|
| `ringard_profondeur_attribuee` | 5,63 | 5,00 | 0,63 [−0,14 ; 1,39] | 0,120 | 0,120 | 0,42 | 0,28 |
| `ringard_jour_mi_diffusion` (n = 30/30) | 14,03 | 8,87 | 5,17 [3,08 ; 7,21] | 0,0001 | **0,0003** | 1,29 | 0,70 |
| `ringard_adoptions` | 27,8 | 23,7 | 4,10 [0,10 ; 7,93] | 0,045 | 0,091 | 0,53 | 0,43 |

P appariée par graine : 0,11 / 0,001 / 0,018. Secondaires : 16 sur 40 ont une p brute ≤ 0,05, sans conclusion.

### Indicateur A1 (secondaire, non confirmatoire)

`ringard_profondeur_contenus` : 4,30 (témoin) contre 2,57 (coupé). Différence 1,73, IC A3 [1,00 ; 2,47], p brute 0,0001, g = 1,19, δ = 0,58. Pas de Holm, pas de conclusion confirmatoire.

## 3. Interprétation

**Hypothèses soutenues (confirmatoire, Holm ≤ 0,05) :**
- **Q1 :** dans le modèle, supprimer les ponts entre groupes **augmente la séparation des sens**. La mesure de premier rang, l'excès de divergence JS, est significative (g = −1,59) ; l'assortativité l'est aussi.
  - Limite déclarée d'avance : l'assortativité est calculée sur le graphe que la manipulation modifie. Son effet énorme (g = −5) mêle donc le changement des sens et le retrait des arêtes.
  - C'est un effet causal **de la condition dans le modèle à règles**, pas une observation empirique.
- **Q2, temporalité :** couper le canal public **change le jour de mi-diffusion** de « ringard », qui passe de 14,0 à 8,9 jours.
  - Le sens observé est une mi-diffusion **plus précoce** sans canal public.
  - Ce n'est pas nécessairement une diffusion « plus rapide » : comme les adoptions sont moins nombreuses (non significatif), cela peut refléter une cascade qui s'arrête plus tôt. Le protocole est bilatéral et ne fixait pas de sens. Cette lecture est une interprétation, pas un résultat testé.

**Hypothèses non soutenues :**
- **Q2, profondeur attribuée :** aucune différence détectée (p de Holm 0,12). La lecture permise est : « aucun effet plus grand que le MDE (≈ 1,8 niveau) n'est détecté », et non « aucun effet ».

**Résultats non concluants :**
- **Q2, adoptions :** la p brute vaut 0,045, mais la p de Holm vaut 0,091. Ce n'est **pas significatif** au seuil confirmatoire, et l'IC A3 frôle 0 (borne basse 0,10). Tendance à moins d'adoptions sans canal public, non établie.
- **A1 :** la profondeur par transmission de contenus est nettement plus faible sans canal public. C'est cohérent avec l'idée que le canal public porte les chaînes de *contenus*, mais c'est **exploratoire**. Cela ne change pas la conclusion sur la primaire.

**Réponse globale à Q2 :** le canal public modifie la **dynamique** de diffusion de « ringard » (timing). Un effet sur la profondeur attribuée ou sur le volume n'est pas démontré.

## 4. Contrôles d'intégrité et anomalies

- 90/90 runs, 0 rejet, 90/90 contrôles de manipulation conformes. Toutes les primaires sont définies dans tous les runs, y compris la mi-diffusion (30/30 par condition).
- A3 : 0 contrôle en échec pour Q2 et A1. **Pour Q1, 1 contrôle est en échec**, sur une secondaire (`cercle_creatif_delai_median_jours`) : l'ensemble {p > 0,05} n'y est pas d'un seul tenant. Comme le prévoit l'additif A3, cet intervalle est rapporté tel quel et n'est pas interprété. Aucune primaire n'est concernée.
- Incident d'exécution, sans effet : un premier appel de `intervalles_a3.py` pour Q1 et Q2 a échoué à cause des arguments mal passés par ma boucle shell (rien n'a été calculé ni écrit, seulement un message d'usage). Ces deux journaux ont été réécrits par l'appel correct.
- Aucun résultat n'a été supprimé ni remplacé. Aucun fichier gelé n'a été modifié.

## 5. Limites

- Modèle à règles seulement : les conclusions portent sur le mécanisme simulé, pas sur des humains ni sur les agents LLM.
- 30 runs par condition : seuls des effets grands sont détectables (MDE g ≈ 0,8).
- Le témoin est commun à Q1 et Q2 : les deux questions ne sont pas indépendantes.
- Les intervalles A3 sont non ajustés, avec une couverture vérifiée seulement sous l'hypothèse nulle.
- La relecture de M. Baroud n'a pas eu lieu.
- Les sorties de ce rapport ne sont pas commitées.
