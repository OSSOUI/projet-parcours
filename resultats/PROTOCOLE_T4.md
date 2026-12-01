# Mini-protocole T4 : dose-réponse sur la ligne campus, à un seul instant de décision

Rédigé le 1er décembre 2026, **avant le premier appel**. Gelé par [GEL_T4.md](GEL_T4.md). Script : [test_t4.py](../test_t4.py).

Ce test ne touche ni au simulateur ni aux protocoles déjà gelés.
- Il reprend la reconstitution des prompts de T1 : `documentation/comprehension/outils/reconstituer_prompt.py`, appelé par `test_t1_t2.py`.
- Il reprend tels quels `ClientLLM`, `SYSTEME` et `detecter_derive`.

## 1. Question et hypothèses

**Question.** À prompt fixé, la part de `porte = true` augmente-t-elle quand seul le nombre de porteurs affiché sur le campus augmente ?

- **H-a :** en 3B, la part de `porte = true` **n'augmente pas** avec N.
- **H-b :** en 7B, la part de `porte = true` **augmente** avec N.

**Pourquoi ces deux hypothèses :**
- **H-a :** dans les runs 03 et 06, le taux d'adoption du 3B ne varie pas de façon détectable avec l'exposition ([PREPARATION_BAROUD_20261201.md](PREPARATION_BAROUD_20261201.md), § 3).
- **H-b :** dans T1, à J02, les suiveurs 7B refusent surtout parce que c'est « trop tôt » (§ 5 de la même note). On ne les a jamais vus dans un monde où la mode a pris.

## 2. Prompts et plan d'appels (480)

**Prompts :**
- Ce sont ceux de J02 des **10 suiveurs** non-porteurs : Salma, Rayan, Hiba, Omar, Lina, Ayoub, Maya, Zakaria, Aya et Ilyas.
- Ils sont **identiques dans B1 (`explo_06_llm3b_g101`) et le run 04 (`explo_04_llm7b_g101`)**, 10 sur 10, ce qui a été vérifié par égalité des textes reconstitués.
- Ils ne contiennent **aucun souvenir ni aucun message du fil**.

**Seule modification :** la ligne
`- sur le campus : 3 etudiants sur 20 le portent, trop tot pour le dire`
est remplacée par
`- sur le campus : N etudiants sur 20 le portent, en hausse`, avec **N = 3, 6, 10, 14**.
- Le script vérifie que cette ligne apparaît exactement une fois, et qu'elle est la seule différence avec le prompt d'origine.
- Tout le reste est inchangé, **y compris la ligne du groupe** et les documents.
- La recherche documentaire dépend du profil, de l'état et du jour, pas du campus.

**Pourquoi 14 au plus.** Chaque suiveur ne porte pas, et voit au moins un pair sans ruban dans son groupe. « 19 sur 20 » contredirait donc la ligne du groupe pour les 10 agents. Le N maximal compatible avec cette ligne, pour tous, vaut 14 : l'asso_sportive, avec 0 porteur sur 5 pairs, laisse au plus 20 − 6 = 14 porteurs. Les doses 3, 6, 10 et 14 ont été retenues avant le gel, à la place de 3, 8, 14 et 19.

**Plan :** 10 agents × 4 doses × 2 modèles × 6 graines = **480 appels**, soit 240 en 3B et 240 en 7B.

**Graines d'appel :**
- Elles sont calculées par `int(sha256("101:<clé>")[:8], 16)`, comme dans le simulateur, avec la clé `test_t4:<agent>:1440:<N>:<k>`, k = 1 à 6.
- Ce sont les mêmes clés pour les deux modèles, donc des tirages appariés entre modèles.
- Il n'y a pas de graine d'origine : à N = 3, la tendance affichée (« en hausse ») diffère déjà du prompt du run. Le contrôle de reproduction a été fait par T1.

**Paramètres identiques aux runs :**
- `qwen2.5:3b`, empreinte `357c53fb659c`, et `qwen2.5:7b`, empreinte `845dbda0ea48` ;
- température 0,9, `response_format = json_object`, sans schéma, `pause = 0` ;
- même prompt système.

Si une empreinte diffère au lancement, le script s'arrête.

**Ordre des appels :** tout le 3B, puis tout le 7B. Dans chaque modèle, l'ordre est : graine k, puis agent, puis dose. La dose ne se confond donc pas avec l'heure de l'appel, ce qui compte si l'état du serveur change en cours de série (benchmark du 4 novembre).

**Écart connu avant le premier appel :** Ollama est en **0.40.19**, contre 0.40.16 pour les runs et 0.40.17 pour T1. Les poids des modèles sont les mêmes, puisque les empreintes sont identiques.

## 3. Enregistrement

Chaque appel ajoute une ligne à `resultats/t4/reponses.jsonl`. Une ligne contient :
- l'agent, la dose, le modèle, k, la clé et la graine ;
- la version d'Ollama, l'empreinte et la température ;
- la **réponse brute** complète ;
- `porte` et `categorie` ;
- l'incident selon `detecter_derive`, avec ses détails ;
- les tokens, la latence et l'heure.

Le lancement peut reprendre là où il s'est arrêté, sans refaire un appel déjà enregistré.

## 4. Classement des réponses

- **Valide :** `detecter_derive` ne renvoie rien.
- **Incident :** toute nature renvoyée. Les incidents sont **comptés à part**, par modèle, par dose et par nature. Ils sont **exclus** du dénominateur.
- **On ne lit pas les textes** (`sens`, `raison`, `publication`) dans l'analyse.

## 5. Mesures et règle de décision, fixées d'avance

**Mesure principale :** pour chaque modèle et chaque N, la part de `porte = true` parmi les réponses valides, avec un IC 95 % exact de Clopper-Pearson.

**Test de tendance :** Cochran-Armitage sur les réponses valides de chaque modèle, avec les scores N = 3, 6, 10, 14, **unilatéral dans le sens de la hausse**, au seuil α = 0,05.

**Règles de décision :**
- **H-a :**
  - **contredite** si p < 0,05 en 3B ;
  - **non contredite** sinon. Ce n'est pas une preuve d'absence d'effet : voir la puissance ci-dessous.
- **H-b :**
  - **appuyée** si p < 0,05 en 7B ;
  - **non appuyée** sinon, y compris si le test n'est pas défini parce que le 7B ne met jamais `porte = true`.

**Analyses secondaires, descriptives, sans règle de décision :**
- un test par permutation de la même statistique (somme de N × porte), où les doses sont permutées à l'intérieur de chaque agent (10 000 permutations, graine 0). Il tient compte de la dépendance entre tirages d'un même agent ;
- le test de tendance et les parts sans Hiba ni Ayoub, c'est-à-dire sur les 8 suiveurs dont le groupe affiche 0 porteur ;
- la part par agent et par dose, et le nombre d'agents dont la part à N = 14 est au-dessus ou en dessous de celle à N = 3.

**Puissance, calculée avant le gel** (simulation, 55 réponses valides par dose, hausse linéaire de N = 3 à N = 14) :
- **3B :** on part de 30 %, la part mesurée dans T1 pour ces 10 suiveurs (29 sur 92). Une hausse jusqu'à **environ 52 %** est détectée avec une puissance de 80 %, et une hausse jusqu'à 40 % seulement dans 31 % des cas. Une hausse de 10 points passerait donc le plus souvent inaperçue.
- **7B :** on part de 0 % (0 sur 96 dans T1). Une hausse jusqu'à **environ 8 %** à N = 14 est détectée avec une puissance de 80 %.

## 6. Limites, écrites d'avance

- **Seule la ligne du campus varie.** Le groupe reste fixe : **0 porteur pour 8 suiveurs**, et **3 porteurs sur 4 pairs (Yanis, Adam, Nora) pour Hiba et Ayoub**, de l'atelier de design. Un effet du groupe n'est pas testé. L'analyse sans Hiba ni Ayoub isole les 8 suiveurs à groupe vide.
- **Le chiffre et la tendance changent ensemble par rapport au run.** Toutes les doses affichent « en hausse », alors que le prompt d'origine dit « trop tot pour le dire ». À l'intérieur de T4, en revanche, seul N varie.
- **Un seul instant de décision, à J02, pas une trajectoire.** On ne mesure ni les souvenirs, ni le fil, ni les jours écoulés.
- **Des tirages non indépendants :** 6 graines par agent et par dose, 10 agents. Le test de Cochran-Armitage les traite comme indépendants, et la permutation par agent est là pour le nuancer.
- **L'écart de version d'Ollama** est décrit dans la partie 2.
- **Ce que T4 ne dit pas :** pourquoi le modèle réagit ou non. On ne lit pas les raisons.

## 7. Ordre

1. `python3 test_t4.py verifier` (aucun appel au modèle), puis gel par empreintes dans `GEL_T4.md`.
2. `python3 test_t4.py lancer`.
3. `python3 test_t4.py analyser`, puis les résultats dans `T4_RESULTATS.md`, sans toucher au protocole.
