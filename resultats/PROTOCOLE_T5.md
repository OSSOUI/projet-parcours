# Mini-protocole T5 : dose-réponse sur la ligne du groupe, à un seul instant de décision

Rédigé le 1er décembre 2026, **avant le premier appel**. Gelé par [GEL_T5.md](GEL_T5.md). Script : [test_t5.py](../test_t5.py).

Ce test ne touche ni au simulateur ni aux protocoles déjà gelés. Il reprend la reconstitution des prompts de T1 et l'analyse de T4 : `cochran_armitage` et `permutation_par_agent`, importées de `test_t4.py`.

## 1. Question et hypothèse

**Question.** À prompt fixé, la part de `porte = true` d'un suiveur augmente-t-elle quand ses pairs de groupe portent le ruban, nommés, avec un campus réglé en cohérence ?

- **H-c :** en 7B, la part de `porte = true` **augmente** avec le niveau du groupe.
- **En 3B, aucune hypothèse :** la tendance est rapportée de façon descriptive.

**Pourquoi H-c.** T4 montre que les suiveurs 7B ne bougent pas quand seul le campus monte, jusqu'à 14 sur 20 (0 sur 236). La lecture hors protocole de leurs raisons ([T4_RESULTATS.md](T4_RESULTATS.md), § 6) en montre plusieurs qui renvoient au groupe, alors que leur groupe affichait 0 porteur.

## 2. Prompts et plan d'appels (164)

**Agents :** Lina, Zakaria, Aya et Omar, quatre suiveurs.
- Leurs prompts de J02 sont **identiques dans B1 et le run 04**, 4 sur 4, sans souvenirs ni fil.
- Lina et Aya sont dans le même groupe (residence_a), mais chaque prompt est construit séparément.

**Trois niveaux.** Seules la ligne du groupe et la ligne du campus changent. Tout le reste est inchangé, y compris la ligne « Dans ton groupe il y a : … » et les documents.

| Niveau | Groupe : pairs qui portent, nommés | Campus |
|---|---|---|
| 0 | 0 sur n | « 3 etudiants sur 20 le portent, en hausse » |
| 1, la moitié | ⌈n/2⌉ : 1 sur 2 pour Lina, Aya et Omar, **3 sur 5 pour Zakaria** | « 10 … en hausse » |
| 2, tous | n sur n | « 14 … en hausse » |

**Choix fixés avant le gel, qui ne figuraient pas dans la demande :**
- **Zakaria a 5 pairs.** « La moitié » est arrondie au-dessus : 3 sur 5, soit 60 %. Pour les trois autres, c'est 1 sur 2, soit 50 %.
- **Les porteurs nommés sont les k premiers pairs**, dans l'ordre où le prompt les liste déjà (« Dans ton groupe il y a : … »). Pour Zakaria, au niveau 1, ce sont Lea, Sofia et Imane (deux ironiques et une réfractaire). Pour Omar, c'est Ines (figure populaire). Pour Lina, c'est Aya, et pour Aya, c'est Lina.
- **La ligne campus dit « en hausse » à tous les niveaux**, comme dans T4, à la place de « trop tot pour le dire ». Le niveau 0 est donc **identique au prompt de T4 à N = 3**, ce qui a été vérifié pour les 4 agents. On peut alors comparer les deux tests sur ce point.
- **Le format de la ligne du groupe** est celui du code : `{k} personne(s) sur {n} le portent : {prénoms}`.
- **Cohérence :** le script vérifie que les porteurs du groupe sont au plus égaux au chiffre du campus, et que celui-ci est au plus égal à 20 − 1 − (pairs sans ruban).

**Plan :**
- Les tirages font 4 agents × 3 niveaux × 2 modèles × 6 graines = **144 appels**.
- S'y ajoutent **20 appels de contrôle de reproduction** : les **10 suiveurs de T4**, avec leur prompt de J02 d'origine, non modifié, et la graine d'origine `decision:<agent>:1440`. Le 3B est comparé à la réponse brute de B1, le 7B à celle du run 04. Ce contrôle couvre les 4 agents de T5. C'est aussi le contrôle qui manquait dans T4, sous la même version d'Ollama.
- Le total fait **164 appels**.

**Graines d'appel :**
- `int(sha256("101:<clé>")[:8], 16)`, avec la clé `test_t5:<agent>:1440:<niveau>:<k>`, k = 1 à 6.
- Ce sont les mêmes clés pour les deux modèles.

**Paramètres :** identiques à T1 et T4.
- `qwen2.5:3b`, empreinte `357c53fb659c`, et `qwen2.5:7b`, empreinte `845dbda0ea48` ;
- température 0,9, `json_object`, `pause = 0`.

Si une empreinte diffère, le script s'arrête.

**Ordre des appels :** tirages 3B, puis tirages 7B. Dans chaque modèle, l'ordre est : graine k, puis agent, puis niveau. Les 20 appels de reproduction viennent ensuite.

**Écart connu :** Ollama est en 0.40.19, contre 0.40.16 pour les runs.

## 3. Enregistrement

Chaque appel ajoute une ligne à `resultats/t5/reponses.jsonl`, avec les mêmes champs que T4, plus `niveau` et `origine`. Les **réponses brutes** sont complètes. Le lancement peut reprendre là où il s'est arrêté.

## 4. Classement des réponses

- **Valide :** `detecter_derive` ne renvoie rien.
- **Incident :** toute nature renvoyée. Les incidents sont **comptés à part**, par modèle, par niveau et par nature, et **exclus** du dénominateur.
- **On ne lit pas les textes** dans l'analyse.

## 5. Mesures et règle de décision, fixées d'avance

Les mesures portent sur les tirages seulement. Le contrôle de reproduction est rapporté à part.

- **Mesure principale :** pour chaque modèle et chaque niveau, la part de `porte = true` parmi les valides, avec un IC 95 % exact de Clopper-Pearson.
- **Test de tendance :** Cochran-Armitage, avec les scores 0, 1 et 2 pour les niveaux, **unilatéral dans le sens de la hausse**, au seuil α = 0,05.
- **Règle de décision pour H-c :** **appuyée** si p < 0,05 en 7B. **Non appuyée** sinon, y compris si le test n'est pas défini parce que le 7B ne met jamais `porte = true`.
- **3B :** même mesure et même test, de façon descriptive, sans verdict.
- **Analyses secondaires, descriptives :**
  - une permutation des niveaux à l'intérieur de chaque agent (10 000 permutations, graine 0) ;
  - la part par agent et par niveau ;
  - au niveau 0, la comparaison avec les tirages de T4 à N = 3 pour ces 4 agents, qui ont le même prompt mais d'autres graines.
- **Contrôle de reproduction :** on compte les réponses identiques au caractère près à `perception.v1.reponse_brute` du run, et celles dont `porte` est identique, sur 20.

**Puissance, calculée avant le gel** (simulation, 23 réponses valides par niveau, hausse linéaire à partir de 0 %, la part du 7B dans T4) :
- une hausse jusqu'à **environ 20 %** au niveau 2 est détectée avec une puissance de 80 % ;
- une hausse jusqu'à 10 % ne l'est que dans 47 % des cas.

## 6. Limites, écrites d'avance

- **Le groupe et le campus varient ensemble**, comme demandé, pour garder la cohérence. T5 seul ne dit donc pas lequel agit. T4 sert de repère : pour ces suiveurs, le campus seul, de 3 à 14 « en hausse », n'a rien changé en 7B. Mais T4 a été fait avec un groupe à 0, et un effet d'**interaction** entre groupe et campus ne serait pas distingué.
- **4 agents seulement**, dont 2 du même groupe, avec 6 graines par cas. Les tirages ne sont pas indépendants, et la permutation par agent est là pour le nuancer.
- **L'identité des porteurs nommés** est fixée par l'ordre du prompt. Une autre composition, par exemple d'autres suiveurs plutôt que des ironiques pour Zakaria, pourrait donner autre chose.
- **Un seul instant, J02, sans souvenirs ni fil.** C'est artificiel : un groupe entier qui porte à J02 n'arrive pas dans un run.
- **La version d'Ollama diffère** de celle des runs. Le contrôle de reproduction dira si cela change les réponses.

## 7. Ordre

1. `python3 test_t5.py verifier` (aucun appel au modèle), puis gel par empreintes dans `GEL_T5.md`.
2. `python3 test_t5.py lancer`, environ 8 minutes.
3. `python3 test_t5.py analyser`, puis les résultats dans `T5_RESULTATS.md`, sans toucher au protocole.
