# F2 : jugement de pertinence de la récupération (protocole, 2 décembre 2026)

**À annoter par l'étudiante.** Ni Claude ni le script ne remplissent la colonne de jugement.

## Échantillon

- **Fichier :** `resultats/f2/f2_a_annoter.csv`, écrit par `python3 f2_pertinence.py --tirer`.
- **Composition :** 30 décisions LLM, 6 par run de référence (`exp_reference_llm_reference_01` à `05`, graines 100 à 104).
- **Tirage :** fait par l'outil existant `mesures_llm.echantillon_f2`, avec la graine *i* pour le *i*-ème run. Il ne regarde pas le contenu.
- **Ce qu'il contient :** 24 décisions du petit modèle, 6 du grand ; les 5 profils ; 3 recherches sans résultat.
- **Un tirage antérieur a été écarté avant toute lecture des passages.** Il utilisait la même graine 0 pour les 5 runs, ce qui tirait les mêmes positions et donnait 29 décisions sur 30 du petit modèle.

Chaque ligne donne :
- la requête de l'agent ;
- les documents retrouvés et leur score BM25 ;
- les 300 premiers caractères de chaque passage ;
- la décision et sa raison.

## Ce qu'on juge

On juge **la récupération, pas la décision.** La question à se poser : *ces passages aident-ils cet agent, avec ce profil, à décider ce jour-là s'il porte le ruban et ce qu'il veut dire ?*

| Valeur | Quand l'utiliser |
|---|---|
| `oui` | Au moins un passage parle d'adopter, garder ou abandonner une mode, ou du sens d'un signe, **sous l'angle du profil** : imitation pour le suiveur, refus par principe pour le réfractaire, détournement pour l'ironique, lancement pour le pionnier, effet d'entraînement pour la figure populaire. |
| `en partie` | Les passages parlent de modes ou de signes de Tessaline, mais pas sous l'angle du profil, ou un seul passage sur trois est utile. |
| `non` | Aucun passage n'aide à cette décision. |
| `vide` | La recherche n'a rien retrouvé. Ces lignes sont comptées à part, comme « sans résultat ». |

Règles :
- **Ne pas regarder la décision avant de juger.** Masquer les colonnes `decision` et `raison` pendant l'annotation, puis les rouvrir pour le commentaire.
- **Ne jamais revenir sur un jugement** après avoir vu le bilan.
- La colonne `commentaire` est libre : donner un mot de justification quand c'est `en partie` ou `non`.
- Si possible, faire refaire l'annotation en aveugle par une seconde personne, puis calculer l'accord entre les deux, comme pour B1.

## Bilan

```bash
python3 f2_pertinence.py
```

Le script écrit `resultats/f2/f2_bilan.json` :
- la part `oui` / `en partie` / `non` ;
- la part « au moins en partie pertinent » ;
- le même découpage par modèle, par profil et par run ;
- le nombre de recherches sans résultat.

Il ne calcule rien tant qu'aucune ligne n'est annotée.

## Ce que F2 ajoute aux statistiques existantes

`analyser.py` donne déjà le nombre de recherches, le nombre de passages par décision, la part de recherches sans résultat et les documents les plus retrouvés. Ces chiffres disent **combien** on retrouve. Ce jugement dit **si c'est utile**, ce qui est exactement ce que l'exigence demande : « montrer ce qui a été retrouvé et évaluer sa pertinence ».
