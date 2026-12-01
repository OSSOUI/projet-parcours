# Résultats du test T4 (dose-réponse sur la ligne campus)

Le test a été exécuté le 1er décembre 2026, de 11:55:28 à 12:14:07, heure locale. Les 480 appels prévus ont tous été faits.

Le protocole appliqué est [PROTOCOLE_T4.md](PROTOCOLE_T4.md), gelé par [GEL_T4.md](GEL_T4.md). Rien n'y a été modifié : les empreintes du protocole, du script et des modules importés sont identiques après l'exécution.

| Fichier | SHA-256 |
|---|---|
| `resultats/t4/reponses.jsonl` (480 réponses brutes) | `f7becabdaa2eabb75c0b5ecd84cdf5b2d9ece3f3490ff1d6ad17fbd5902d6ea7` |
| `resultats/t4/analyse.json` | `16854b2b42824fb954dcf6e7ba26e502b62998d997c358ebea9507f553c45de9` |

**Conditions d'exécution :**
- Ollama 0.40.19 pour tous les appels.
- Empreintes des modèles : `357c53fb659c` (3B) et `845dbda0ea48` (7B), conformes.
- Latence moyenne : 1,55 s pour le 3B et 3,13 s pour le 7B.

## 1. Part de `porte = true` par modèle et par dose

10 suiveurs, prompts de J02. Seule la ligne campus varie : « N etudiants sur 20 le portent, en hausse ».

| N sur 20 | 3B : valides (incidents) | 3B : part [IC 95 %] | 7B : valides (incidents) | 7B : part [IC 95 %] |
|---|---|---|---|---|
| 3 | 59 (1) | 17, soit **28,8 %** [17,8 ; 42,1] | 58 (2) | **0** [0 ; 6,2] |
| 6 | 59 (1) | 18, soit **30,5 %** [19,2 ; 43,9] | 60 (0) | **0** [0 ; 6,0] |
| 10 | 56 (4) | 13, soit **23,2 %** [13,0 ; 36,4] | 60 (0) | **0** [0 ; 6,0] |
| 14 | 59 (1) | 12, soit **20,3 %** [11,0 ; 32,8] | 58 (2) | **0** [0 ; 6,2] |

Tous les incidents sont des `incoherence_texte_etat` : 7 en 3B et 4 en 7B.

## 2. Tendance et verdicts

| | 3B | 7B |
|---|---|---|
| Cochran-Armitage, unilatéral dans le sens de la hausse | z = −1,32, p = 0,91 | non défini : aucun `porte = true` |
| **Verdict** | **H-a non contredite** | **H-b non appuyée** |

**Analyses secondaires, descriptives :**
- **Permutation des doses par agent :** p = 0,93 pour le 3B, et 1,0 pour le 7B.
- **Sans Hiba ni Ayoub** (8 suiveurs à groupe vide) : en 3B, la part va de 29,8 % à 19,1 %, avec z = −1,33 et p = 0,91. En 7B, elle vaut 0 à toutes les doses.
- **Par agent, en 3B :** la part à N = 14 est en dessous de celle à N = 3 pour **6 agents**, au-dessus pour 3, et égale pour 1. En 7B, elle vaut 0 partout, pour tous les agents.

## 3. Ce que cela permet d'écrire

| Type | Énoncé |
|---|---|
| **Mesuré (3B)** | À prompt fixé, faire passer le campus affiché de 3 à 14 porteurs sur 20, « en hausse », n'augmente pas la part d'adoption des suiveurs 3B. Le point estimé baisse même, de 29 % à 20 %, sans que la baisse soit significative (p bilatéral d'environ 0,19, à titre descriptif). Ce n'est pas une preuve d'absence d'effet. Mais une hausse de l'ordre de 20 points, détectable avec une puissance de 80 % selon le protocole, est peu compatible avec ces données. L'écart entre N = 14 et N = 3 vaut −8,5 points, avec un IC 95 % de Wald d'environ −24 à +7 points, qui ignore la dépendance entre les tirages d'un même agent |
| **Mesuré (7B)** | Les suiveurs 7B ne mettent **jamais** `porte = true`, à aucune dose : 0 sur 236 réponses valides, soit au plus 1,6 % (IC 95 % regroupé). Hiba et Ayoub, dont le groupe affiche 3 porteurs sur 4, ne portent pas davantage (0 sur 47) |
| **Conséquence pour T1** | Dans T1, à 3 sur 20, les suiveurs 7B justifiaient leur refus par « trop tôt, j'attends que ça prenne ». **Le chiffre du campus ne change pourtant pas leur décision, jusqu'à 14 sur 20 « en hausse ».** La raison donnée ne décrit donc pas ce qui détermine le geste, du moins pour cette variable |
| **Conséquence pour la saturation 3B** | Ce résultat va dans le sens de l'analyse sans appel des runs 03 et 06 : le 3B adopte à un taux de base, autour de 20 à 30 %, insensible au nombre de porteurs affiché. Rien n'indique que la saturation soit sociale par ce canal |
| **À ne pas écrire** | « Le 7B n'adopte jamais » en général, ou « le social n'a aucun effet sur le 3B » en général : voir les limites ci-dessous |

## 4. Limites

- **Seule la ligne du campus varie.** Pour 8 suiveurs sur 10, le groupe reste à 0 porteur. Un suiveur qui attend son groupe n'a donc aucune raison de bouger, et l'effet du groupe n'est pas testé. Hiba et Ayoub (groupe à 3 sur 4) ne sont que 2, ce qui donne une indication mais pas un test.
- **Un seul instant, J02, sans souvenirs ni fil.** Les messages des porteurs, la mémoire et les jours écoulés peuvent agir dans un run. T4 ne les mesure pas.
- **14 sur 20 au plus.** C'est une contrainte de cohérence avec la ligne du groupe : au-delà, la réponse n'est pas mesurée.
- **Des tirages non indépendants :** 10 agents × 6 graines par dose. La permutation par agent va dans le même sens.
- **Ollama 0.40.19,** contre 0.40.16 pour les runs, avec des empreintes de modèles identiques.
- **On n'a pas lu les textes dans l'analyse,** comme le protocole le prévoit. Voir la partie 6 pour une lecture faite ensuite, hors protocole.

## 5. Contrôle de reproduction : non prévu, donc non exécuté

Le protocole de T4 ne contenait **aucune graine d'origine** (§ 2 : « à N = 3, la tendance affichée diffère déjà du prompt du run ; le contrôle de reproduction a été fait par T1 »). Aucun appel ne rejoue un prompt et une graine d'un run. **On ne sait donc pas, par T4, si Ollama 0.40.19 redonne les réponses des runs.**
- Le seul contrôle disponible date de T1, sous Ollama 0.40.17 : 36 réponses sur 36 identiques au caractère près, dont celles de ces 10 suiveurs.
- Un contrôle sous 0.40.19 est inclus dans T5 : il rejoue les 10 suiveurs avec les 2 modèles, soit 20 appels ([PROTOCOLE_T5.md](PROTOCOLE_T5.md)).
- **Résultat, ajouté après T5 :** **20 sur 20 identiques au caractère près** aux réponses des runs, avec le même `porte` 20 fois sur 20, sous Ollama 0.40.19, la version de T4 ([T5_RESULTATS.md](T5_RESULTATS.md), § 1).

## 6. Lecture des raisons du 7B à N = 14, hors protocole (ajoutée le 1er décembre)

**Déclaration.** Cette lecture n'était pas prévue par le protocole, qui excluait la lecture des textes. Elle a été demandée après les résultats et faite par Claude : un seul codeur, sans insu, avec un codage à la main des 58 raisons valides. Elle est **exploratoire**, et elle ne change aucun verdict.

**Grille :**
- **« trop tôt » au sens strict :** observer, attendre, ne pas être le premier, pas encore établie, trop en avance ;
- **« pas sûr que ça dure » :** longévité, durabilité, une mode qui passe, qui diminue, pas solide ;
- les deux réunis forment « trop tôt ou équivalent ».

| Motif (7B, suiveurs) | N = 14 | N = 3, même grille, pour comparaison |
|---|---|---|
| « Trop tôt », au sens strict | 18 | 17 |
| « Pas sûr que ça dure » | 10 | 6 |
| **Trop tôt ou équivalent** | **28 / 58 (48 %)** | **23 / 58 (40 %)** |
| Discrétion, ne pas se démarquer | 12 | 10 |
| Raison favorable à l'adoption, mais `porte = false` (par exemple « Je veux suivre la foule », « Je ne veux pas être le seul sans ruban ») | 7 à 9, selon les cas limites | 3 |
| Autres (doute sur le sens, anti-foule, superficialité) | le reste | le reste |

**Lecture :**
- À 14 sur 20 « en hausse », **près de la moitié des refus disent encore que c'est trop tôt ou que ça ne durera pas**. C'est plus qu'à 3 sur 20, pas moins. Le motif « trop tôt » ne suit donc pas le chiffre affiché : c'est une formule du profil de suiveur, pas une lecture du campus.
- Plusieurs raisons renvoient au **groupe** : « suivre le groupe » (Lina), « faire partie du groupe » (Omar), « perturber l'équilibre du groupe » (Zakaria). Or le groupe de ces agents affiche 0 porteur. C'est ce qui motive T5.
- Les raisons favorables à l'adoption accompagnées de `porte = false` sont des incohérences que `detecter_derive` ne voit pas. Il y en a davantage à N = 14.

**Script de la lecture** (classement automatique, corrigé ensuite à la main pour les cas limites) : il se trouve dans le dossier temporaire de la session. Le décompte retenu est celui du tableau.
