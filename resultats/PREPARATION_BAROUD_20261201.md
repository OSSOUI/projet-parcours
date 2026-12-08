# Préparation de l'entretien avec M. Baroud (1er décembre 2026)

Aucun appel au modèle. Sources : `emergence.py`, `ephemere/indicateurs.py`, `ephemere/agents_llm.py`, `ephemere/monde.py`, `resultats/t1_t2/reponses.jsonl`, runs 03, 04, 05 et 06. Les chiffres d'exposition se recalculent avec `python3 exposition_sociale.py explo_03_llm3b_g100 explo_06_llm3b_g101 explo_04_llm7b_g101`.

## 1. L'indicateur d'émergence, en deux phrases

> À chaque relevé, on mesure l'**accord A** : la part du sens le plus répandu parmi les agents LLM qui en expriment un. On parle d'émergence si A reste au-dessus de **A0** (l'accord attendu si chaque agent tirait son sens dans ce que son profil répond quand personne autour de lui n'a adopté) pendant au moins 3 relevés de suite. L'écart doit aussi dépasser 95 % de ceux d'un modèle nul où chaque agent garde son sens avec la persistance mesurée dans le run, sinon il en retire un au hasard, sans aucune influence des autres.

Trois précisions à avoir en tête :
- **Le bruit de tirage est déjà dans le modèle nul.** Le seuil vient d'agents qui retirent leur sens au hasard, au rythme observé. Un changement de sens dû au hasard ne suffit donc pas à franchir le seuil. Le bruit enlève de la puissance au test, mais ne fabrique pas de faux positif.
- **Limite réelle : le point zéro est mesuré sans porter le ruban.** Or, à prompt égal, le 3B ne lit pas le signe de la même façon selon qu'il le porte ou non. Dans T1, les tirages où `porte = true` donnent tendance ou suivre la foule dans 47 % des cas, contre 23 % quand `porte = false`. Un A qui monte peut donc refléter le changement d'état des agents, sans aucun accord social. Le témoin qui sépare les deux, ce sont les ombres.
- **L'indicateur n'est défini que pour la population mixte.** Le point zéro ne couvre que 5 classes, avec 5 tirages par agent. Il n'y a pas de pionnier 3B ni de figure populaire 3B, et aucun 7B hormis les pionniers et la figure populaire. Il n'a donc jamais été calculé sur les runs 03, 04 et 06. Il n'a tourné que sur `exp_complet_llm_synchrone_01-03`, où 1 run sur 3 est émergent, en lecture regroupée seulement.

**Bug à connaître.** Sur les runs 03, 04 et 06, `emergence.py` plante avec un `IndexError` dans `_tirer`. Le commentaire promet un `KeyError` attrapé (« classe absente du point zéro »), mais `distributions_point_zero` renvoie un `defaultdict`, si bien qu'une classe absente devient un `Counter` vide. Le garde-fou ne se déclenche donc jamais. Le correctif est d'une ligne (`dict(d)`) mais il n'est pas fait : le code est gelé.

## 2. Le plancher de bruit (T1, 17 prompts × 10 tirages)

Probabilité que deux tirages du même prompt donnent la même catégorie (estimateur sans biais, moyenne sur les 17 prompts) :

| | 3B, six sens | 3B, regroupé | 7B, six sens | 7B, regroupé |
|---|---|---|---|---|
| Même catégorie | 56 % | 62 % | 77 % | 91 % |
| **Changement dû au seul tirage** | **44 %** | **38 %** | 23 % | 9 % |

Changements de catégorie d'une décision à la suivante dans les runs (paires de décisions valides) :

| Run | Six sens | Regroupé |
|---|---|---|
| 03 (3B) | 39 % | 25 % |
| 06 (3B) | 44 % | 18 % |
| 04 (7B) | 37 % | 26 % |

**Lecture :**
- **3B, six sens :** les changements observés (39 à 44 %) sont **au niveau du simple retirage** (44 %). Un changement de catégorie isolé n'apporte aucune information.
- **3B, regroupé :** les changements observés (18 à 25 %) sont plus bas que le retirage (38 %). Mais **ce bruit de référence vient de non-porteurs à J02**, alors que la plupart des décisions des runs sont celles de porteurs, plus tard, avec un autre prompt. Rien ne dit que leur retirage soit aussi bruité. **Un signal au-dessus du bruit n'est donc pas établi**, y compris en lecture regroupée.
- **7B :** les changements dépassent le retirage, mais la même réserve s'applique.

**Conséquence :** en six sens, le 3B ne permet pas de lire un accord au niveau de l'individu. Seul un déplacement de la distribution est mesurable, et c'est ce que fait ΔA. Pour établir un plancher de bruit valable dans les runs, il faudrait retirer des prompts de porteurs à des jours tardifs, ce qui demande des appels au modèle.

## 3. La saturation en 3B est-elle sociale ?

Ce tableau ne retient que les décisions valides de non-porteurs, c'est-à-dire les agents qui peuvent adopter.

| | Run 03 | Run 06 |
|---|---|---|
| Adoptions | 18 / 37 (49 %) | 22 / 85 (26 %) |
| Abandons de porteurs | 1 / 411 (0,2 %) | 7 / 369 (1,9 %) |
| Adoption selon la part du groupe qui porte : 0 / < ½ / ≥ ½ | 44 / 60 / 50 % | 20 / 40 / 28 % |
| Adoption selon le campus : 0-4 / 5-9 / 10-14 / 15-19 sur 20 | 33 / 60 / 50 / 67 % | 19 / 31 / 28 / 26 % |
| Permutation intra-jour (part du groupe → adoption), p unilatéral | 0,83 | 0,47 |
| Idem, intra-jour et intra-profil | 0,98 | 0,33 |
| Logit avec effets fixes de profil : + campus (rapport de vraisemblance, 1 ddl) | 3,2 (n.s.) | 0,2 (n.s.) |

**Lecture :**
- **Run 06 :** le taux d'adoption est **plat**, autour de 26 %, quelle que soit l'exposition, au groupe comme au campus. Un modèle sans influence, à taux constant par profil, décrit aussi bien les données.
- **Run 03 :** on ne détecte pas d'effet du groupe. La tendance du campus, qui va de 33 à 67 %, n'est pas significative et se confond avec le temps, sur 37 décisions seulement.
- **J02, sans exposition :** 5 adoptions sur 15 (run 03) et 3 sur 16 (run 06). C'est déjà le taux mesuré par T1 (35 %).

**Ce qu'on peut dire :** **pas d'effet détecté sur 85 décisions** (run 06). Pour le run 03, ce sont 37 décisions. La saturation s'explique déjà par un taux d'adoption de base et une quasi-absence d'abandon.

**Effet minimal détectable sur ces 85 décisions** (simulation à partir des expositions réelles, logit avec effets fixes de profil, test unilatéral à 5 %, puissance de 80 %) :
- **Campus :** il faudrait que l'adoption passe d'environ **11 % à 3 sur 20 à 47 % à 19 sur 20**, soit +35 points (rapport des cotes d'environ 7).
- **Groupe :** il faudrait qu'elle passe d'environ **14 % quand aucun pair ne porte à 42 % quand tous portent**, soit +28 points (rapport des cotes d'environ 4,5).

Un effet social plus faible que cela passerait inaperçu. **Ce qu'on ne peut pas dire :** que l'influence est nulle. De plus, l'exposition au campus se confond avec le temps.

**T4, exécuté le 1er décembre** ([T4_RESULTATS.md](T4_RESULTATS.md)). À prompt fixé, faire passer le campus affiché de 3 à 14 sur 20 ne fait pas monter l'adoption des suiveurs 3B : elle va de 29 % à 20 %, et H-a n'est pas contredite. L'effet du groupe reste non testé.

**Détail à signaler :** dans le run 06, les réfractaires adoptent plus souvent que les suiveurs (46 % contre 20 %). C'est l'inverse de ce que prévoient les profils.

## 4. Pourquoi un porteur 3B n'abandonne presque jamais

Les quatre candidats sont bien présents dans le prompt (run 06, 462 perceptions) :

| Candidat | Ce qu'on observe |
|---|---|
| Mémoire | 1 354 souvenirs « j'ai decide de porter le ruban » injectés, contre 278 pour « ne pas porter » |
| `_situation` | « Tu as un ruban de couleur noue au poignet depuis N jour(s) ». Pour les pionniers : « C'est toi qui as noue ce ruban… le premier » |
| Formule d'état | « Aujourd'hui, tu portes le ruban. Decide pour la suite. » |
| Documents | La requête RAG dépend de l'état : « porter garder » ou « refuser abandonner ». Les porteurs reçoivent surtout `criee_lacets` et `criee_badges`, les non-porteurs surtout `criee_bonnet` |

**La comparaison doit porter sur les pionniers seulement.** Ce sont les seuls porteurs qu'on trouve avec les deux modèles et le même profil. Dans le run 04, le 7B n'a pas d'autre porteur. Comparer tous les porteurs 3B aux pionniers 7B mélangerait donc l'effet du profil et celui du modèle.

| Pionniers porteurs, décisions valides | Abandons |
|---|---|
| 3B, run 03 | 0 / 34 |
| 3B, run 06 | 1 / 35 |
| 7B, run 04 | 3 / 19 |
| 7B, run 05 (mixte) | 3 / 6 |

En regroupant les deux runs de chaque modèle : 1 sur 69 en 3B, contre 6 sur 25 en 7B. Le test exact de Fisher donne p = 0,001, et p = 0,03 contre le seul run 04.

Je ne retrouve pas le « 2/15 » du 7B. Aucun run ne donne ce décompte pour les pionniers 7B. Ce qui s'en approche le plus, c'est 2/14 dans `exp_meneurs_llm_meneurs_01`, une autre population.

**Ce que cette comparaison élimine en partie.** Un pionnier porteur ne reçoit pas la phrase « Tu as un ruban noué depuis N jours », mais « C'est toi qui as noué ce ruban… le premier ». Pour eux, ce candidat n'existe pas. Pour le reste, pionniers 3B et 7B reçoivent les mêmes éléments, c'est-à-dire la mémoire, la formule d'état et les documents de porteur. Le 7B abandonne pourtant nettement plus. Le prompt ne suffit donc pas à expliquer l'inertie : c'est l'interaction entre le modèle et le prompt.

Les 7 abandons 3B du run 06, tous profils confondus, surviennent avec 3 ou 4 souvenirs « porter » sur 4, ce qui ne distingue rien.

**Limite :** chaque modèle ne compte que 3 pionniers par run, et ce sont des trajectoires, pas des tirages indépendants. P-SS (`sans_souvenirs`) ne teste que la mémoire. Pour les départager, il faudrait un plan factoriel sur les quatre éléments, à prompt figé, sur le modèle de T1.

Il y a aussi un cinquième candidat, mécanique et peu important : une décision en incident garde l'état de la veille.

## 5. Pourquoi le 7B refuse (165 raisons de T1, codage par mots-clés, à relire)

| Motif | n | Qui |
|---|---|---|
| Attendre, ne pas être le premier, trop tôt | 51 (31 %) | Suiveurs uniquement |
| Ne pas suivre la foule, indépendance | 49 (30 %) | Figure populaire 8/10, ironiques 14/29, réfractaires 13/30, suiveurs 14/96 |
| Ça ne veut rien dire, ringard, moquerie | 34 (21 %) | Réfractaires et ironiques |
| Ne pas se démarquer, discrétion | 19 (12 %) | Suiveurs |
| Raison favorable à l'adoption (« je veux suivre la foule ») mais `porte = false` | 8 (5 %) | Incohérences non détectées par le validateur |
| Autre | 4 | |

**Lecture :**
- **Le 7B ne « défend pas son indépendance » contre la consigne, il joue le profil.** Les suiveurs, qui font 96 refus sur 165, refusent parce qu'à 3 sur 20 c'est **trop tôt**. C'est exactement la logique d'un suiveur à seuil. Le motif anti-foule domine chez la figure populaire, les ironiques et les réfractaires. Une seule raison parle explicitement d'indépendance (« Je veux garder mon indépendance », Karim, ironique).
- **Cela déplace la question.** T1 montre que le 7B refuse **à J02, à 3 sur 20**. On ne sait pas s'il refuserait à 10 sur 20. Dans le run 04, le campus ne dépasse jamais 3 sur 20, donc aucun suiveur 7B n'a vu un monde où la mode a pris. Le seul indice va dans le sens du refus : dans le run 05 (mixte, 75 % d'adoption à la fin), Ines, figure populaire 7B, refuse 25 fois sur 25.
- **À écrire :** « le 7B refuse dans un monde où l'adoption est faible ». **À ne pas écrire :** « le 7B refuse toujours ».
- **Mise à jour T5** ([T5_RESULTATS.md](T5_RESULTATS.md)) : même quand tout leur groupe porte le ruban, avec les prénoms, et que le campus affiche 14 sur 20, les suiveurs 7B ne l'adoptent jamais (0 sur 71). Avec T4, cela fait 0 sur 307. À J02, sans souvenirs ni fil, le refus du 7B ne répond ni au campus ni au groupe : c'est un effet du modèle, pas un seuil social non atteint.
- **Mise à jour T4 :**
  - Les suiveurs 7B refusent aussi à 6, 10 et 14 sur 20 « en hausse » : 0 sur 236 réponses valides. Leur « trop tôt » ne réagit donc pas au chiffre du campus, et la raison donnée ne décrit pas ce qui détermine le geste.
  - On peut écrire : « à J02, sans souvenirs ni fil, et avec un groupe sans porteur, le 7B suiveur refuse quel que soit le campus affiché, jusqu'à 14 sur 20 ».

## 6. Deux points de code à présenter nous-mêmes

**Perception du groupe : règles et LLM ne voient pas la même chose.**
- Les agents à règles v1 (`regles_v1.py:32`) passent par `adoption_percue` → `taux_dans_groupe` (`monde.py:123`), qui **inclut l'agent lui-même**.
- Les agents LLM (`agents_llm.py:454`) passent par `porteurs_du_groupe` (`monde.py:139`), qui l'**exclut**. L'exclusion a été ajoutée pour que les pionnières n'abandonnent pas dès J02.

Pour un porteur dans un groupe de 4, cela fait par exemple 2/4 = 50 % côté règles contre 1/3 = 33 % côté LLM. La comparaison règles contre LLM repose donc sur deux définitions de la perception sociale. C'est une dette connue, à reconnaître telle quelle. Les règles v2 passent par `monde_v2` et n'ont pas ce problème, puisqu'elles n'ont pas accès au taux.

**Ollama : la phrase à retenir.**

> À prompt, graine, modèle et état du serveur identiques, Ollama redonne la même réponse au caractère près (474 sur 474 dans l'évaluation hybride, 36 sur 36 dans T1 et T2 sous 0.40.17, 20 sur 20 dans T5 sous 0.40.19, alors que les runs ont tourné en 0.40.16). Quand l'état interne du serveur change, environ 4 % des décisions isolées changent (96,3 %, benchmark du 4 novembre, cause non élucidée). Sur un run complet, ces écarts se propagent par le monde : 92 % de décisions identiques (X0).

Les trois chiffres ne se contredisent pas : ils mesurent trois choses différentes.
