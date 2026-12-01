# Fiche : exploration 02, 20 agents LLM (`explo_02_llm_g100`)

**Statut : lancée le 10 novembre 2026 de 11:45 à 12:38, puis analysée.** Toutes les valeurs viennent de `runs/explo_02_llm_g100.jsonl` et de ses fichiers annexes (`.kafka.json`, `.pont.json`), ou des journaux existants cités.

## 1. Configuration réelle

```bash
caffeinate -dimsu .venv/bin/python simuler.py --agents 20 --jours 25 --graine 100 --tout-grand --energie non --kafka --nom explo_02_llm_g100
```

- **Chaîne de suivi en direct :**
  - Kafka : conteneur `ephemere-kafka` existant ;
  - pont : `pont.py --run explo_02_llm_g100 --sans-injections` ;
  - Godot 4.7.2, connecté ;
  - tableau de bord : `direct.py`.
- **Sur secteur.**

## 2. Validité (critères fixés dans `protocole.md`, partie 11)

| Critère | Résultat |
|---|---|
| Non interrompu | ✅ `interrompu = false` |
| 462 décisions | ✅ 462 (458 valides) |
| Prompt `ceb1fc47a4f9`, `qwen2.5:7b` `845dbda0ea48`, `ombres = []`, graine 100 | ✅ |
| 20 agents en `llm_grand` | ✅ Liste `agents` : 20 sur 20 (le résumé de la console est faux, anomalie connue) |
| 0 violation C6 | ✅ 0 sur 462 contrôles |
| Moins de 46 incidents | ✅ **4**, tous `incoherence_texte_etat` : Sofia J4 et J5, Karim J6, Zakaria J25 |

**Chaîne technique :**
- Kafka : **1 585 envoyés, 1 585 confirmés, 0 perdu**.
- Pont : 1 585 appliqués, 0 doublon, 0 rattrapage, **1 scène connectée** ; délai émission → traitement médian de 27 ms (p95 : 42 ms).
- Le run est **recevable**.

**Coût réel :**
- **53,5 min.**
- 462 appels, latence moyenne **6,9 s**, au-dessus de l'estimation de 5,3 à 5,8 s. Les prompts sont plus longs : environ 1 100 tokens en entrée par appel.
- 509 001 tokens en entrée et 36 286 en sortie.

## 3. Ce qui s'est passé : observations

| Jour | Adoption 02 | Sens dominant 02 | Adoption 01 (règles) | Sens dominant 01 |
|---|---|---|---|---|
| J1 | 15 % | aucun_sens | 15 % | aucun_sens |
| J2 | 10 % | suivre_la_foule (55 %) | 20 % | aucun_sens |
| J3 | 10 % | **tendance (75 %)** | 25 % | aucun_sens |
| J5 | **5 %** | tendance (55 %) | 45 % | tendance (35 %) |
| J12 | 5 % | tendance (40 %) | 75 % | suivre_la_foule (50 %) |
| J26 | **5 %** | tendance (60 %) | 60 % | suivre_la_foule (60 %) |

**La mode ne prend jamais :**
- **Adam** (pionnier) abandonne dès sa première décision, à J2.
- **Nora** abandonne à J5.
- **Yanis** est le seul à porter le ruban de J3 à la fin : « je veux montrer que je suis innovant et du groupe créatif ».
- **Aucun autre agent n'adopte le ruban, une seule fois, en 25 jours.** Il n'y a aucune adoption, seulement 2 abandons.

**Le sens dominant est `tendance`** (« c'est ce qui est dans le coup en ce moment »), de J3 à la fin, à 35–80 %. Or il est donné par des agents qui **ne portent pas** le ruban, et alors que leur prompt dit « 1 étudiant sur 20 le porte ».

**Les sens individuels sont instables d'un jour à l'autre.** Par exemple, Ilyas passe de T à F, puis de nouveau à T. Il n'y a **aucun cycle régulier**, alors qu'en 01 les relevés se répétaient exactement tous les 4 jours.

**Les profils** :
- les ironiques donnent surtout `ironie` ;
- les réfractaires ne portent jamais le ruban ;
- les suiveurs ne suivent rien : il n'y a personne à suivre.

**Le discours circule :**
- **164 publications** : 62 sur le fil, 102 messages privés.
- Les plus bavards : Léa, Sofia et Karim (17 chacun), puis Théo, Ines et Omar (14 chacun).
- Exemples :
  - « C'est pas parce que c'est tendance que ça devient intelligent. » (Léa, J2) ;
  - « Les modes, c'est comme le vent… » (Ines, puis Léa, J18). **La même formule passe d'un agent à l'autre.**

**Ce que les agents ont eu sous les yeux** (`perception.v1`) :
- **Fil :** 406 prompts sur 462 contiennent au moins un message du fil.
- **Mémoire :** 1 879 souvenirs injectés, dont **460 échanges (24 %)**, contre 9 % dans les runs de référence (`resultats/MEMOIRE.md`). 255 prompts contiennent au moins un échange.
- **Documents :**
  - le plus retrouvé, de loin, est **`criee_bonnet`, « Le bonnet en toute saison, chronique d'un échec »**, injecté **350 fois** ;
  - puis `criee_enquete_ruban`, 135 fois, à partir de J9 ;
  - puis `criee_badges`, 85 fois.

## 4. Comparaison avec l'exploration 01, et avec les runs mixtes existants

| | 01 : 20 règles | 02 : 20 LLM 7B | Runs mixtes existants, même graine 100 |
|---|---|---|---|
| Adoption à la fin | 60 % | **5 %** | `exp_complet_llm_synchrone_01` : 75 % ; `exp_reference_llm_reference_01` : 70 % |
| Sens dominant | suivre_la_foule | **tendance** | suivre_la_foule |
| Dynamique | Cycle exact de 4 jours | Plateau à 1 porteur, sens instables | Montée rapide, puis plateau |
| Parole | Aucune | 164 publications | Oui (104 dans la référence 01) |

Dans les runs mixtes, **10 des 20 agents sont à règles**. Les suiveurs à règles adoptent mécaniquement quand l'adoption perçue dépasse leur seuil. C'est le seul cas des trois où **les 20** décident par le modèle, et c'est celui où la mode s'éteint.

## 5. Interprétations, hypothèses et ce qui est démontré

| Type | Énoncé | Sur quoi il repose |
|---|---|---|
| **Démontré** | Le run est techniquement valide, et la chaîne en direct (journal → Kafka → pont → Godot) a tout transmis sans perte | Partie 2 |
| **Démontré** | Le même tirage de population, avec des agents LLM au lieu de règles, donne une trajectoire complètement différente | Parties 3 et 4 (même graine, même population) |
| **Interprétation** | **Un agent LLM ne compare pas le chiffre de son prompt à un seuil.** Adam, à J2, voit « 3 étudiants sur 20 le portent » et répond « c'est devenu trop tendance ». Sa réponse ne suit pas le nombre affiché | `perception.v1` et réponse brute d'Adam à J2 |
| **Hypothèse 1** | **La disparition de la mode tient à l'absence d'agents à règles.** Dans les runs mixtes, ce sont les suiveurs à règles qui font monter l'adoption ; les suiveurs LLM, eux, n'adoptent pas | À tester : comparer l'adoption **des seuls agents LLM** dans les runs mixtes existants, sans nouveau run |
| **Hypothèse 2** | **Le `tendance` dominant reflète un a priori du modèle 7B plutôt qu'un sens construit ensemble.** Au point zéro mesuré le 28 octobre (J2, sans information sociale), le 7B répondait surtout `tendance` et `aucun_sens`, le 3B surtout `ironie` | `resultats/sens_a_priori_g100_complet_t5.json`. **Attention :** au point zéro, seuls les pionniers et la figure populaire étaient en 7B (19 réponses). Ce n'est donc pas une preuve |
| **Hypothèse 3** | **La récupération documentaire renforce le refus.** Pour un agent qui ne porte pas le ruban, la requête ajoute « refuser abandonner » (`requete_de`), ce qui ramène des articles sur des modes ratées (`criee_bonnet`, 350 fois). Le non-porteur lit donc surtout des récits d'échec | Code de `requete_de` et décompte des documents. À tester : la part de `criee_bonnet` chez les porteurs et les non-porteurs, et le contenu du passage |
| **Hypothèse 4** | Le discours se propage (« c'est comme le vent »), mais il porte sur les modes en général, pas sur l'adoption du ruban | Lecture des publications. À quantifier |
| **Non mesurable ici** | Que la mémoire, le fil ou les documents **changent** une décision | Il faudrait les ombres (`sans_souvenirs`, `sans_discours`), désactivées dans ce run |

## 6. Limites

- **Une seule graine.** Le modèle n'est pas strictement déterministe, donc un second run pourrait différer.
- **Tous les agents sont en 7B**, alors que la configuration du projet met le 3B pour les suiveurs, les réfractaires et les ironiques. Ce n'est donc ni la configuration de référence, ni le même modèle pour chaque profil.
- **Sans ombres**, aucun effet causal du social ni de la mémoire n'est mesurable.
- **Un `sens` ou une `raison`, c'est du texte produit par le modèle**, pas une preuve de ce qui a causé la décision.

## 7. Godot et tableau de bord

- **Chaîne vérifiée par les fichiers :** Godot a reçu les 1 585 événements en direct (`.pont.json`).
- **Ce que l'étudiante a vu à l'écran : à compléter** dans `observations.md`. Comment s'affichent un message privé, une publication, et le seul porteur ? La fiche ne décrit pas le rendu, qui n'a pas été vu par l'assistant.
- **Rejeu possible :** `.venv/bin/python pont.py --rejeu runs/explo_02_llm_g100.jsonl`, après avoir arrêté le pont en direct, qui occupe le port 8765.

## 8. Questions ouvertes, et vérifications possibles sans nouveau run

1. Dans les runs mixtes de graine 100, combien des agents **LLM** adoptent-ils le ruban ? (Hypothèse 1)
2. Le passage de `criee_bonnet` injecté est-il surtout lu par les non-porteurs ? Que dit-il exactement ? (Hypothèse 3)
3. Pourquoi Yanis, seul, reste-t-il porteur ? Que contiennent ses souvenirs et les messages qu'il reçoit ?
4. Les 4 incidents « incohérence texte / état » : que disait la raison, et que disait le geste ?
