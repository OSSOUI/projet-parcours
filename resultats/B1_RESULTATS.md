# Résultats du run B1 (`explo_06_llm3b_g101`)

**Run exécuté du 19 novembre 2026 à 22:37:19 UTC au 20 novembre 2026 à 00:11:13 UTC.**

Le protocole appliqué est [PROTOCOLE_B1.md](PROTOCOLE_B1.md), gelé par [GEL_B1.md](GEL_B1.md). Rien n'y a été modifié.

**Statut : run techniquement recevable, verdict PROVISOIRE.** V2 et la borne basse dépendent de l'annotation humaine, qui n'est **pas encore faite**. Aucune annotation n'a été inventée.

## 1. Protocole effectivement exécuté

Le run a été lancé avec la commande de la partie 3 du protocole, mot pour mot :

```bash
caffeinate -dimsu .venv/bin/python -u simuler.py --agents 20 --jours 25 --mode synchrone \
  --energie non --graine 101 --config config/explo_03_tout_petit.json \
  --ombres sans_discours sans_social --kafka --nom explo_06_llm3b_g101
```

- **Pont :** `pont.py --run explo_06_llm3b_g101 --sans-injections`, lancé avant le run. Godot était connecté, et le tableau de bord `direct.py` était ouvert, pour l'observation seulement.
- **Arrêt du pont :** proprement, par SIGTERM, 15 s après qu'il a eu appliqué tout le journal.
- **Écart à signaler, sans effet sur les données :** Kafka était arrêté avant le lancement.
  - `docker compose up -d kafka` a refusé de créer un second conteneur portant le même nom.
  - Le conteneur existant `ephemere-kafka` (`apache/kafka:3.8.0`, port 9092) a été redémarré avec `docker start`. Aucun conteneur n'a été supprimé.
  - Les détails sont dans [GEL_B1.md](GEL_B1.md), partie 4.

## 2. Empreintes utilisées

| Élément | Valeur |
|---|---|
| `resultats/PROTOCOLE_B1.md` | `b1fb4ac3f9b4ba9911ea4ec44954942e2c279d43371092605f643631b56cbe5d` (identique avant et après le run) |
| `analyse_b1.py` | `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3` (identique avant et après le run) |
| Configurations, code et corpus | Conformes à la partie 5 du protocole, recalculés le 19 novembre à 22:33 UTC ([GEL_B1.md](GEL_B1.md)) |
| Modèle | `qwen2.5:3b`, empreinte `357c53fb659c`, Q4_K_M. L'empreinte du 7B (`845dbda0ea48`) est relue dans l'en-tête |
| Ollama | 0.40.16, la même version que pour le run 04 |
| Prompt | `ceb1fc47a4f9` |

## 3. Bilan technique (protocole, partie 7.1)

| Critère | Résultat |
|---|---|
| Bilan présent, `interrompu = false` | ✅ |
| 462 `decision.v1` | ✅ 462 |
| Moins de 46 incidents | ✅ **8** : 7 `incoherence_texte_etat`, 1 `categorie_hors_liste` |
| En-tête conforme | ✅ aucun écart |
| Population identique à celle du run 04, 20 agents en `llm_petit` | ✅ |
| Kafka | ✅ 2 540 événements publiés et 2 540 confirmés, 0 perdu |
| Pont | ✅ 2 540 appliqués, 0 doublon, 0 rattrapé, 0 manquant. 2 540 envois à la scène. Délai médian entre émission et traitement : 33,8 ms (p95 52,5 ms, pire cas 95,5 ms) |
| Perceptions de J02 identiques à celles du run 04 | ✅ 18 sur 18 |

- **Durée :** 93,9 min (`duree_run_s = 5 634`).
- **Appels :** 1 386, dont 924 pour les ombres, sans aucune erreur d'appel.
- **Latence moyenne :** 4,06 s (maximum 6,55 s).
- **Tokens :** 1 649 061 en entrée et 125 473 en sortie.
- **Incidents des ombres :** comptés à part (partie 8). Ils n'entrent pas dans le critère.

**Le run est recevable.**

## 4. Résultats observés

**Porteurs par relevé**, avec les mêmes 20 agents que le run 04. Source : `indicateurs.v1`.

| Relevé | J01 | J02 | J03 | J04 | J05 | J06 | J07 | J08–J10 | J11–J12 | J13–J14 | J15–J18 | J19 | J20–J22 | J23–J26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **B1 (3B)** | 3 | 6 | 10 | 12 | 15 | 15 | 17 | 19 | **20** | 18 | 17 | 18 | 19 | **18** |
| Run 04 (7B) | 3 | 3 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 1 (à partir de J15) | 1 | 1 puis 0 (à partir de J21) | 0 |

**Premières adoptions :**
- J02 : Ayoub, Omar, Théo (réfractaire) ;
- J03 : Salma, Imane (réfractaire), Ines (figure populaire), Karim ;
- J04 : Zakaria, Sofia ;
- J05 : Lina, Hiba, Maya ;
- J07 : Ilyas, Rayan ;
- J08 : Mehdi (réfractaire), Léa ;
- J11 : Aya.

Les 17 agents qui ne portaient pas le ruban au départ l'ont tous porté au moins une fois.

**Abandons et retours** (7 abandons et 5 retours) :
- Hiba abandonne à J13, revient à J19, puis abandonne de nouveau à J26 ;
- Ilyas abandonne à J14 ;
- Mehdi abandonne à J13, J19 et J23, et revient à J14, J20 et J26 ;
- Nora (pionnière) abandonne à J15 et revient à J19 ;
- Yanis et Adam, pionniers, gardent le ruban pendant tout le run.

**À J26 :** 18 porteurs. Hiba et Ilyas ne le portent pas.

**Ce qu'on peut affirmer :** ces chiffres viennent du **champ `porte`**. Ils ne constituent pas, à eux seuls, une adoption comportementale démontrée (protocole, partie 7.4).

## 5. Critères préenregistrés

| Critère | Seuil | Valeur | Statut |
|---|---|---|---|
| C-a : porteurs à J26 | au moins 18 | **18** | ✅ atteint, à la limite |
| C-b : adoptions au plus tard à J09, sur les 17 non-porteurs du départ | au moins 14 | **16** (Aya n'adopte qu'à J11) | ✅ |
| V1 : contradictoires parmi les décisions valides `porte = true` | au plus 10 % | **0,52 %** (2 sur 384) | ✅ |
| V1 : contradictoires et ambiguës réunies | au plus 15 % | **1,04 %** (4 sur 384) | ✅ |
| V2 : adoptions contradictoires ou ambiguës, **selon l'annotation humaine** | au plus un tiers | **non évalué** | ⏳ annotation à faire |
| Borne basse | au moins 14 | **non évaluée** | ⏳ annotation à faire |

**Verdict provisoire, celui du script :** « en attente d'annotation (champ atteint) ».

Selon l'annotation, le verdict final sera l'un de ces deux-là :
- **« saturation répliquée et appuyée par le texte »**, si V2 est respecté et que la borne basse atteint au moins 14 ;
- **« saturation répliquée sur le champ seulement »**, dans le cas contraire.

« Non répliquée » et « partielle » sont **exclus**, puisque C-a et C-b sont atteints.

**Pour information seulement : ce n'est pas V2.** La classification automatique des 22 adoptions donne 6 concordantes, 15 muettes, 1 ambiguë et 0 contradictoire. Celle des 7 abandons donne 3 concordants et 4 muets.

## 6. Validation textuelle (instrument automatique)

Elle porte sur les 462 décisions LLM.

| Classe | B1 (3B) | Run 04 (7B) |
|---|---|---|
| Concordante | 272 | 127 |
| Muette | 176 | 326 |
| Ambiguë | 3 | 1 |
| Contradictoire | 3 | 0 |
| Invalidée | 8 | 8 |

Les contradictions entre le texte et le champ sont beaucoup plus rares dans B1 que dans le run 03 (V1 : 0,5 % contre 1,9 %). Il reste 176 réponses muettes (38 %), qui ne confirment pas le geste.

## 7. Comparaison avec le run 04 : même population, autre modèle

| | B1 (3B) | Run 04 (7B) |
|---|---|---|
| Porteurs à J26 | 18 | 0 |
| Non-porteurs du départ qui adoptent au moins une fois | 17 sur 17 | 0 sur 17 |
| Pionniers | 2 sur 3 gardent le ruban jusqu'au bout ; Nora abandonne, puis revient | Les 3 abandonnent (J04, J15, J21) |
| Sens dominant à J26 | `suivre_la_foule` (55 %) | `tendance` (70 %) |
| Publications | 191 (186 sur le fil, 5 messages privés) | 163 (65 sur le fil, 98 messages privés) |
| Incidents | 8 | 8 |

**La première divergence a lieu à J02.**
- Les perceptions sont identiques dans les deux runs (18 sur 18).
- Le 3B fait adopter Ayoub, Omar et Théo. Le 7B ne fait adopter personne.

**Significations selon le geste** (décisions valides ; P = porte, – = ne porte pas) :

| Sens | B1 P | B1 – | Run 04 P | Run 04 – |
|---|---|---|---|---|
| cercle_creatif | 16 | 4 | 16 | 6 |
| tendance | **105** | 5 | 0 | **212** |
| suivre_la_foule | **192** | 44 | 0 | 98 |
| ringard | 0 | 0 | 0 | 6 |
| ironie | 71 | 17 | 0 | 26 |
| aucun_sens | 0 | 0 | 0 | 90 |

Sur la même population, `tendance` est donné **en portant le ruban** par le 3B (105 sur 110) et **sans le porter** par le 7B (212 sur 212). Le 3B ne répond jamais `aucun_sens` ni `ringard`.

Cela confirme, sur une seconde population, ce qu'on avait observé à la graine 100 : le sens dépend du modèle et du geste. C'est une observation. Cela ne montre pas que ce sens soit construit ensemble par les agents.

## 8. Les ombres : description seulement

Les calculs portent sur les paires où la décision réelle et l'ombre sont toutes deux valides.

| | `sans_discours` | `sans_social` |
|---|---|---|
| Paires | 445 | 438 |
| Ombres invalides | 11 (10 `incoherence_texte_etat`, 1 `categorie_hors_liste`) | 17 (14 `incoherence_texte_etat`, 2 `categorie_hors_liste`, 1 `posture_assistant`) |
| Même geste que la décision réelle | 93,0 % | 94,1 % |
| Même catégorie | 54,6 % | 51,6 % |
| Non-porteurs : adoption réelle / adoption de l'ombre | 24,1 % / **30,4 %** (sur 79) | 25,7 % / **16,2 %** (sur 74) |
| Porteurs : abandon réel / abandon de l'ombre | 1,9 % / 5,2 % (sur 366) | 1,9 % / 1,6 % (sur 364) |
| Écart moyen par agent sur le geste, réel moins ombre (p par permutation, bilatérale) | +0,014 (p = 0,50) | +0,012 (p = 0,31) |

**Lecture descriptive :**
- Le geste est **très peu sensible** au retrait du fil, ou de tout le social, sur un seul pas : plus de 93 % de gestes identiques. Aucun écart par agent n'est notable.
- Les adoptions des non-porteurs bougent dans des sens opposés selon le masque :
  - en plus quand on retire le fil (30 % contre 24 %) ;
  - en moins quand on retire aussi l'adoption vue (16 % contre 26 %).
- Les effectifs sont faibles : moins de 80 décisions de non-porteurs.
- **La catégorie, elle, change dans environ une décision sur deux.** Une partie de cet écart peut venir d'un second tirage. Aucune ombre identique ne permet de mesurer ce bruit de base.

**Limites (protocole, partie 8) :**
- une ombre est un contrefactuel d'un seul pas ;
- les réponses brutes des ombres ne sont pas enregistrées ;
- `sans_social` laisse la phrase de situation et la liste des membres du groupe ;
- c'est un seul run : **aucune conclusion causale** sur la trajectoire.

## 9. Limites méthodologiques

- **Une seule graine**, et un seul run par modèle sur cette population.
- **C-a est atteint à la limite** (18 sur 18 requis).
- **Ollama n'est pas déterministe**, même avec la graine.
- **Le geste est défini par le champ `porte`.** 38 % des réponses ne disent rien du geste.
- **Les problèmes connus du traitement des décisions sont présents, comme dans les runs 02 à 05 :**
  - les souvenirs issus d'une invalidation ;
  - l'étiquette technique dans les prompts ;
  - les publications qui ne sont pas confrontées à l'état.
- **Les indicateurs de sens agrégés** mélangent porteurs et non-porteurs.

## 10. Annotations humaines encore nécessaires

- **Fichier à remplir :** `resultats/b1/annotation_b1_a_remplir.csv`, produit par `analyse_b1.py --modele-annotation`. Il contient **29 décisions décisives**, 22 adoptions et 7 abandons, sans la classe automatique.
- **Consignes :** l'annexe B de [PROTOCOLE_B1.md](PROTOCOLE_B1.md). Les valeurs possibles pour `classe_humaine` sont `concordante`, `muette`, `ambigue` et `contradictoire`. La classe « invalidée » ne peut pas apparaître, par construction ([GEL_B1.md](GEL_B1.md), partie 3).
- **Ensuite, sans rien modifier :**

```bash
python3 analyse_b1.py runs/explo_06_llm3b_g101.jsonl --reference runs/explo_04_llm7b_g101.jsonl \
  --annotation resultats/b1/annotation_b1_a_remplir.csv --json resultats/b1/analyse_b1_final.json
```

- **Le verdict final** sera ajouté sous ce rapport, sans réécrire ce qui précède.

**Fichiers produits :**
- dans `runs/` : `explo_06_llm3b_g101.jsonl`, `.direct.jsonl`, `.kafka.json`, `.pont.json`, `.traitement.jsonl`, `.simulateur.log`, `.pont.log`, `.godot.log`, `.direct_py.log` ;
- dans `resultats/b1/` : `analyse_b1_sans_annotation.json` et `annotation_b1_a_remplir.csv`.

---

## Verdict final, avec l'annotation de Claude (25 novembre 2026)

> **Écart au protocole.** Les 29 décisions décisives ont été annotées par **Claude**, le modèle Opus 5.5, à la demande de l'étudiante, et **non** par l'étudiante, comme le prévoit l'annexe B. Voir [ADDITIF_ANNOTATION_B1.md](b1/ADDITIF_ANNOTATION_B1.md). Tout ce qui suit repose sur une annotation par un modèle.

Commande :

```bash
python3 analyse_b1.py runs/explo_06_llm3b_g101.jsonl --reference runs/explo_04_llm7b_g101.jsonl \
  --annotation resultats/b1/annotation_b1_claude.csv --json resultats/b1/analyse_b1_annotation_claude.json
```

| Critère | Seuil | Mesure | |
|---|---|---|---|
| C-a : porteurs à J26 | au moins 18 | 18 | ✅ |
| C-b : adoptions avant J10 | au moins 14 sur 17 | 16 | ✅ |
| V1 | au plus 10 % et 15 % | 0,52 % et 1,04 % | ✅ |
| V2 : adoptions contradictoires ou ambiguës | au plus un tiers | **5 sur 22 (22,7 %)** : 2 contradictoires, 3 ambiguës | ✅ |
| Borne basse | au moins 14 | **13** | ❌ |

**Verdict : « saturation répliquée sur le champ seulement »**, avec l'annotation par Claude. On écrit donc « propriété du champ `porte` du 3B », et non « adoption comportementale démontrée ».

**Classes annotées :**
- adoptions : 16 concordantes, 1 muette, 3 ambiguës, 2 contradictoires ;
- abandons : 4 concordants et 3 ambigus, rapportés sans seuil.

La borne basse retire 5 agents dont l'unique adoption est contestée :
- Ines (J03) et Sofia (J04), contradictoires : « ne pas suivre la tendance », « ne pas suivre la vague » ;
- Théo (J02), Omar (J02) et Léa (J08), ambiguës : un port suggéré mais pas affirmé, ou un « signe » qui n'est pas clairement le ruban.

**Fragilité.** La borne basse manque le seuil **d'un seul agent**. Les trois ambiguës de Théo, d'Omar et de Léa sont des cas de doute, classés `ambigue` comme le veut la règle. Un autre annotateur qui jugerait l'un d'eux concordant atteindrait 14, et le verdict deviendrait « appuyée par le texte ». Ce verdict n'est donc pas robuste au choix de l'annotateur. Une annotation humaine indépendante est recommandée avant de le citer comme définitif. Les seuils et les classes ne sont pas ajustés.

**Relecture par l'étudiante (25 novembre 2026).** Le 25 novembre 2026, l'étudiante a relu les 29 classes de Claude et les a toutes confirmées, sans annotation indépendante préalable. Le verdict repose donc sur une annotation par un modèle, relue par l'étudiante. Une annotation indépendante (par exemple par Yannick, à l'aveugle) reste possible avec `annotation_b1_a_remplir.csv`, qui est intact.
