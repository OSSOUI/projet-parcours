# C8 : deux tailles de population et leur comportement (2 décembre 2026)

**Aucun appel au modèle.** Tous les runs ici sont 100 % à règles. Requêtes : `requetes/tailles_v1.sql` et `requetes/tailles_v2.sql` (voir F5). Sorties : `resultats/f5/tailles_v1.csv` et `tailles_v2.csv`.

```bash
python3 historique.py --construire && python3 historique.py tailles_v1 tailles_v2
```

## 1. Modèle v1 (celui de la soutenance) : 20, 40 et 60 agents × 5 graines

Runs `c8_v1_n{20,40,60}_{1..5}`, graines 100 à 104, 25 jours. Ils ont été faits le 2 décembre, en quelques secondes.

| Agents | Pic moyen (min – max) | Jour du pic moyen (min – max) | Adoption finale moyenne (min – max) |
|---|---|---|---|
| 20 | 47 % (15 – 75) | 4,0 (0 – 11) | 40 % (15 – 60) |
| 40 | 57 % (13 – 80) | 3,6 (0 – 5) | 53 % (13 – 73) |
| 60 | **71 % (68 – 72)** | 6,6 (5 – 8) | **70 % (68 – 72)** |

**Ce que ça montre :**
- **Une petite population se joue à pile ou face.** À 20 agents, la mode ne démarre pas dans 2 runs sur 5 (pic à 15 %, c'est-à-dire les seules pionnières). À 60 agents, elle démarre dans les 5 runs, et la dispersion passe de 60 points à 4.
- C'est un **effet de taille finie**, classique des modèles à seuils : avec peu d'agents, il suffit que les quelques seuils bas tombent dans des groupes isolés pour que la cascade ne prenne pas.
- **Conséquence pour E2** : les conclusions à 20 agents demandent plus de graines que celles à 60. Cela justifie les 30 graines du plan socle.

## 2. Modèle v2 (réseau et croyances) : 20, 50 et 100 agents × 5 graines

Série existante `exp_tailles_v2_n{20,50,100}` (28 octobre).

| Agents | Pic moyen (min – max) | Jour du pic moyen (min – max) | Adoption finale moyenne (min – max) |
|---|---|---|---|
| 20 | 79 % (70 – 90) | **3,4** (3 – 4) | 40 % (25 – 55) |
| 50 | 81 % (74 – 86) | **6,4** (5 – 8) | 47 % (42 – 54) |
| 100 | 80 % (75 – 83) | **9,8** (4 – 21) | 42 % (36 – 50) |

**Ce que ça montre :**
- **La hauteur du pic ne dépend pas de la taille** (environ 80 %), mais **le pic arrive plus tard** quand la population grandit : jour 3,4, puis 6,4, puis 9,8. Dans le v2, le degré fort moyen est constant, donc le réseau s'allonge avec N : la mode met plus de pas à le traverser.
- **Le déclin est présent à toutes les tailles** (adoption finale d'environ 40 à 47 %) : naissance, gloire et mort sont conservées.
- Les deux modèles ne réagissent pas pareil à la taille. **Le v1 se stabilise** (moins de dispersion) ; **le v2 ralentit** (pic plus tardif). C'est un point de comparaison intéressant à présenter.

## 3. Scénario de soutenance

**Contrainte :** seul le v1 passe par Kafka en direct, parce que `simuler.py` ignore `--kafka` en v2 (voir C7), et le v1 est plafonné à 60 agents. Un run à règles se termine en 1 à 2 s : le pont et la scène encaissent la rafale. D'après C7, à 60 agents la scène affiche l'état avec environ 0,3 s de retard, ce qui reste acceptable.

Proposition :
1. **En direct, 20 agents à règles :**
   ```bash
   python3 pont.py --run sout_n20 & python3 simuler.py --agents 20 --tout-regles --graine 101 --kafka --nom sout_n20
   ```
   La graine 101 est un run où la mode ne prend pas (pic 20 %).
2. **En direct, 60 agents, même graine :**
   ```bash
   python3 pont.py --run sout_n60 & python3 simuler.py --agents 60 --tout-regles --graine 101 --kafka --nom sout_n60
   ```
   La mode prend. On montre la barre d'adoption et la répartition par groupe.
3. **Pour dérouler la dynamique au rythme de l'oral**, rejouer chacun des deux runs avec `pont.py --rejeu runs/sout_nXX.jsonl --vitesse …` : pause, flèches pour changer de jour.
4. **Finir sur le tableau du §1** : un run isolé ne prouve rien, la série de 5 graines montre la tendance.

**À vérifier avant le jour J (pas testé ici) :**
- la lisibilité de la scène Godot avec 60 agents (plan 2D et vue 3D) ;
- les noms `sout_n20` et `sout_n60` doivent être neufs : le pont relit le topic par nom de run.

Option avec LLM : un run LLM à 20 agents rejoué (`exp_reference_llm_reference_03`, qui sert aussi au cas B4), à présenter comme un rejeu et non comme du direct.
