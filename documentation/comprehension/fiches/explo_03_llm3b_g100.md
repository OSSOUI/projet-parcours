# Fiche : exploration 03, 20 agents en 3B, graine 100 (`explo_03_llm3b_g100`)

**Statut : lancée le 10 novembre 2026, puis analysée.**
- Lancement de 15:13 à 15:47 (heure de `t_emission`), deuxième run de la série 03 à 05.
- Fiche rédigée le 25 novembre 2026.
- Toutes les valeurs viennent de `runs/explo_03_llm3b_g100.jsonl` et de ses fichiers annexes (`.kafka.json`, `.pont.json`, `.verif.log`), sauf mention contraire.

> **Annotations en cours.** Les annotations A-INC et A-PUB ne sont pas encore faites (`resultats/PROTOCOLE_ANNOTATIONS.md`). Cette fiche ne cite donc **aucun texte** de décision, d'incident ou de publication. Elle ne donne que des comptes.

## 1. Configuration réelle

Commande lancée par `runs/explo_serie_03_05.sh` :

```bash
.venv/bin/python -u simuler.py --agents 20 --jours 25 --mode synchrone --energie non \
  --graine 100 --config config/explo_03_tout_petit.json --kafka --nom explo_03_llm3b_g100
```

| Paramètre | Valeur |
|---|---|
| Configuration | `config/explo_03_tout_petit.json`. Elle ne diffère de `tessaline.json` que par `profils.*.moteurs` |
| Moteurs | 20 agents en `llm_petit` : `qwen2.5:3b`, empreinte `357c53fb659c`, Q4_K_M |
| Population | Graine 100, la même que les explorations 01 et 02 : 3 pionniers (Yanis, Adam, Nora), 1 figure populaire, 3 ironiques, 3 réfractaires, 10 suiveurs |
| Prompt, température | `ceb1fc47a4f9`, 0,9 |
| Options | Synchrone, sans ombres, sans `memoire_sens`, sans conversation, définitions courtes |
| Suivi en direct | Kafka et `pont.py --run explo_03_llm3b_g100 --sans-injections` |
| Ollama | 0.40.16 (`resultats/GEL_B1.md`) |

**Pourquoi ce run ?** C'est le même campus que l'exploration 02 (7B), mais entièrement en 3B. On isole ainsi l'effet du modèle. Les perceptions de J02 sont identiques entre 02 et 03.

## 2. Validité

| Critère | Résultat |
|---|---|
| Non interrompu | ✅ `interrompu = false` |
| 462 décisions | ✅ 462, dont 448 valides |
| En-tête et modèles conformes | ✅ |
| Violations C6 | ✅ 0 sur 462 contrôles |
| Moins de 46 incidents | ✅ **14** : 13 `incoherence_texte_etat`, 1 `posture_assistant` |

**Chaîne technique :**
- Kafka : 1 669 publiés, 1 669 confirmés, **0 perdu**.
- Pont : 1 669 appliqués, 0 doublon, 0 manquant ; délai médian de 24,6 ms (p95 : 41,3 ms).

Le run est **recevable**.

**Coût :**
- **33,7 min** pour 462 appels, avec une latence moyenne de **4,38 s** (maximum 6,27 s).
- 607 116 tokens en entrée, soit environ 1 300 par appel, et 43 520 en sortie.

## 3. Observations

| Relevé | J01 | J02 | J03 | J04 | J05 | J07 | J10 | J12 | J15 | J19 | J22 | J26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Adoption | 15 % | 40 % | 70 % | 85 % | 90 % | **100 %** | 100 % | 100 % | 100 % | 100 % | 100 % | **100 %** |
| Sens dominant | aucun_sens | ironie 55 % | ironie 45 % | suivre_la_foule 45 % | ironie 50 % | suivre_la_foule 50 % | suivre_la_foule 50 % | ironie 50 % | ironie 45 % | **ironie 100 %** | ironie 85 % | **ironie 90 %** |

**Saturation rapide.**
- Les 17 agents qui ne portaient pas le ruban l'adoptent tous **avant J07** :
  - 5 à J02 ;
  - 6 à J03 ;
  - 3 à J04 ;
  - 1 à J05 (Mehdi, réfractaire) ;
  - 2 à J06.
- Les trois réfractaires adoptent.
- Il n'y a qu'**un abandon** : Théo, à J25, qui remet le ruban à J26.
- Les trois pionniers le gardent du début à la fin.

**Le sens dominant est l'ironie, et il se donne en portant le ruban.**

| Catégorie, décisions LLM valides | En portant | Sans porter |
|---|---|---|
| ironie | **242** | 12 |
| suivre_la_foule | 109 | 5 |
| tendance | 64 | 0 |
| cercle_creatif | 13 | 1 |
| ringard | 0 | 2 |
| aucun_sens | 0 | 0 |

À J26, 18 agents sur 20 sont classés `ironie` (`indicateurs.v1`), quel que soit leur profil : suiveurs, réfractaires, figure populaire et pionniers.

**Discours :**
- **238 publications**, dont 236 sur le fil et seulement 2 messages privés.
- Les plus bavards sont Hiba, Léa et Karim (18 chacun), puis Omar (17).

**Ce que les agents ont eu sous les yeux** (`perception.v1`) :
- Fil : 444 prompts sur 462 contiennent au moins un message.
- Mémoire : 1 666 souvenirs injectés.
- Documents les plus retrouvés : `criee_lacets` (423), `criee_badges` (404), `criee_bonnet` (260), `criee_enquete_ruban` (82).

**Instrument textuel automatique** (`analyse_b1.py`, motifs du simulateur) :
- sur les 462 décisions LLM : 242 concordantes, 190 muettes, 8 ambiguës, 8 contradictoires et 14 invalidées ;
- parmi les 428 décisions valides avec `porte = true` : **1,87 %** de contradictoires, et **3,74 %** avec les ambiguës.

Ces valeurs ont servi à fixer les seuils de B1 (`resultats/PROTOCOLE_B1.md`, partie 7.4).

## 4. Comparaison

| | 02 : 20 × 7B, graine 100 | **03 : 20 × 3B, graine 100** | 05 : mixte, graine 100 |
|---|---|---|---|
| Adoption à J26 | 5 % | **100 %** | 75 % |
| Non-porteurs du départ qui adoptent | 0 sur 17 | **17 sur 17** | 15 sur 17 |
| Pionniers à J26 | 1 sur 3 | **3 sur 3** | 0 sur 3 |
| Sens dominant à J26 | tendance (60 %) | **ironie (90 %)** | suivre_la_foule (50 %) |
| Publications (fil / privé) | 164 (62 / 102) | 238 (236 / 2) | 103 (91 / 12) |
| Document le plus retrouvé | `criee_bonnet` (350) | `criee_lacets` (423) | `criee_lacets` (197) |
| Incidents | 4 | 14 | 8 |

Sur le même campus, avec les mêmes perceptions de départ, **le 7B n'adopte pas et le 3B sature**.

## 5. Démontré, interprétations et hypothèses

| Type | Énoncé | Sur quoi il repose |
|---|---|---|
| **Démontré** | Le run est techniquement valide, sans perte d'événement | Partie 2 |
| **Démontré** | Sur la population de graine 100, changer seulement le modèle (3B au lieu de 7B) fait passer le campus de 1 porteur à 20 à J26 | Parties 3 et 4. Une seule graine par modèle |
| **Démontré (champ)** | Le champ `porte` vaut `true` pour les 20 agents à J26 | `indicateurs.v1` |
| **Non démontré** | Une adoption *comportementale* : 41 % des réponses ne disent rien du geste (190 muettes sur 462), et les contradictoires et ambiguës existent | Instrument automatique ; l'annotation humaine est faite sur B1 seulement |
| **Interprétation** | Le 3B porte le ruban « par ironie » : il associe le port au second degré, là où le 7B associe `tendance` au non-port | Tableau sens × geste, à comparer avec la fiche 02 |
| **Hypothèse** | Les documents retrouvés suivent le geste : la requête d'un porteur ramène `criee_lacets` et `criee_badges`, celle d'un non-porteur `criee_bonnet`. Ils renforcent l'état plutôt qu'ils ne le causent | Décomptes des documents en 02, 03, 04 et 05 ; code de `requete_de`. À tester par porteur et non-porteur |

## 6. Limites

- **Une seule graine.** La réplication sur la graine 101 est l'objet de B1 (fiche `explo_06_llm3b_g101.md`).
- **Le non-déterminisme d'Ollama** : 92 % de décisions identiques dans l'expérience X0.
- **Sans ombres**, aucun effet du fil ou de la mémoire n'est mesurable.
- **Saturation dès J07.** Il n'y a que 37 décisions de non-porteurs : la phase où quelque chose se décide est très courte.
- **Les indicateurs de sens agrégés** mélangent porteurs et non-porteurs. Ici, ils sont presque tous porteurs.
- **Le geste est défini par le champ `porte`**, et `sens` ou `raison` sont du texte produit par le modèle.

## 7. Conclusions

1. Un campus entièrement en 3B sature : 20 porteurs sur 20, avec un sens d'ironie quasi unanime.
2. Le contraste avec 02 (même campus, 7B, 1 porteur) fait du **modèle** le premier facteur de la trajectoire dans cette configuration. Le rôle social n'en est que le second.
3. Cette observation, sur une seule graine, a motivé B1.

## 8. Godot

- La chaîne est vérifiée par les fichiers : le pont a appliqué les 1 669 événements.
- Le compteur `scenes_connectees` du `.pont.json` vaut 0 à la fin du run. Ce compteur ne dit pas ce que Godot a affiché pendant le run (voir aussi `runs/explo_serie_03_05.godot.log`).
- Rejeu : `.venv/bin/python pont.py --rejeu runs/explo_03_llm3b_g100.jsonl`.
