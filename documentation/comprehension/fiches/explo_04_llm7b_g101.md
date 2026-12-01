# Fiche : exploration 04, 20 agents en 7B, graine 101 (`explo_04_llm7b_g101`)

**Statut : lancée le 10 novembre 2026, puis analysée.**
- Lancement de 15:47 à 16:40 (heure de `t_emission`), troisième run de la série 03 à 05.
- Fiche rédigée le 25 novembre 2026.
- Toutes les valeurs viennent de `runs/explo_04_llm7b_g101.jsonl` et de ses fichiers annexes, sauf mention contraire.

> **Annotations en cours.** Les annotations A-INC et A-PUB ne sont pas encore faites. 40 publications de ce run sont dans l'échantillon A-PUB. Cette fiche ne cite donc **aucun texte** de décision, d'incident ou de publication.

## 1. Configuration réelle

Commande lancée par `runs/explo_serie_03_05.sh` :

```bash
.venv/bin/python -u simuler.py --agents 20 --jours 25 --mode synchrone --energie non \
  --graine 101 --tout-grand --kafka --nom explo_04_llm7b_g101
```

| Paramètre | Valeur |
|---|---|
| Configuration | `tessaline.json`, avec `--tout-grand` |
| Moteurs | 20 agents en `llm_grand` : `qwen2.5:7b`, empreinte `845dbda0ea48`, Q4_K_M. **Anomalie connue :** le résumé de la console et `population.v1.resume` affichent « 4 / 8 / 8 », mais la liste `agents` donne bien 20 sur 20 en `llm_grand` |
| Population | Graine 101 : une autre population que celle de 02 et 03, avec les mêmes profils (3 pionniers, 1 figure populaire, 3 ironiques, 3 réfractaires, 10 suiveurs), mais d'autres groupes et d'autres paramètres individuels |
| Prompt, température | `ceb1fc47a4f9`, 0,9 |
| Options | Synchrone, sans ombres, sans `memoire_sens`, sans conversation |
| Ollama | 0.40.16 |

**Pourquoi ce run ?** Il vérifie, sur une seconde population, que le 7B seul n'adopte pas, comme dans l'exploration 02. Il est ensuite devenu la **référence de B1** : même population, en 3B.

## 2. Validité

| Critère | Résultat |
|---|---|
| Non interrompu | ✅ |
| 462 décisions | ✅ 462, dont 454 valides |
| Violations C6 | ✅ 0 sur 462 |
| Moins de 46 incidents | ✅ **8**, tous `incoherence_texte_etat`, entre J03 et J26 |

**Chaîne technique :**
- Kafka : 1 588 publiés, 1 588 confirmés, **0 perdu**.
- Pont : 1 588 appliqués, 0 manquant ; délai médian de 26,1 ms (p95 : 36,5 ms).

Le run est **recevable**.

**Coût :**
- **52,6 min** pour 462 appels, avec une latence moyenne de **6,83 s** (maximum 9,55 s).
- 507 449 tokens en entrée, soit environ 1 100 par appel, et 36 543 en sortie.

## 3. Observations

| Relevé | J01 | J02 | J03 | J04 | J05 | J07 | J10 | J12 | J15 | J19 | J22 | J26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Adoption | 15 % | 15 % | 15 % | 10 % | 10 % | 10 % | 10 % | 10 % | 5 % | 5 % | **0 %** | **0 %** |
| Sens dominant | aucun_sens | suivre_la_foule 35 % | tendance 40 % | tendance 40 % | tendance 45 % | aucun_sens 25 % | tendance 45 % | tendance 45 % | tendance 40 % | tendance 60 % | tendance 65 % | **tendance 70 %** |

**La mode s'éteint :**
- **Aucune adoption en 25 jours.** Aucun des 17 non-porteurs du départ ne porte le ruban une seule fois.
- Les trois pionniers abandonnent un à un : Adam à J04, Nora à J15, Yanis à J21.
- À partir de J21, personne ne porte le ruban.

**`tendance` est le sens des non-porteurs.**

| Catégorie, décisions valides | En portant | Sans porter |
|---|---|---|
| tendance | 0 | **212** |
| suivre_la_foule | 0 | 98 |
| aucun_sens | 0 | 90 |
| ironie | 0 | 26 |
| cercle_creatif | 16 | 6 |
| ringard | 0 | 6 |

**Discours :**
- **163 publications**, dont 65 sur le fil et **98 messages privés**. Le 7B écrit surtout en privé, comme en 02.
- Les plus bavards sont Sofia (18), puis Léa, Théo, Mehdi et Imane (17 chacun).
- Une même tournure revient souvent dans les messages. Elle est signalée comme limite dans l'additif de `resultats/PROTOCOLE_ANNOTATIONS.md`.

**Perceptions :**
- Fil : 423 prompts sur 462.
- Mémoire : 1 836 souvenirs.
- Documents les plus retrouvés : `criee_bonnet` (350), `criee_enquete_ruban` (135), `criee_badges` (85), `criee_lacets` (62). C'est le même profil qu'en 02.

**Instrument textuel automatique :**
- 127 concordantes, **326 muettes** (71 %), 1 ambiguë, 0 contradictoire et 8 invalidées.
- V1 porte sur les 16 décisions valides avec `porte = true` : 0 contradictoire.

## 4. Comparaison

| | 02 : 7B, graine 100 | **04 : 7B, graine 101** | 06 (B1) : 3B, graine 101 |
|---|---|---|---|
| Adoption à J26 | 5 % (1 porteur) | **0 %** | 90 % (18 porteurs) |
| Non-porteurs du départ qui adoptent | 0 sur 17 | **0 sur 17** | 17 sur 17 |
| Pionniers à J26 | 1 sur 3 | **0 sur 3** | 3 sur 3 |
| Sens dominant à J26 | tendance (60 %) | **tendance (70 %)** | suivre_la_foule (55 %) |
| Publications (fil / privé) | 164 (62 / 102) | 163 (65 / 98) | 191 (186 / 5) |
| Durée | 53,5 min | 52,6 min | 93,9 min (avec 924 appels d'ombres) |

## 5. Démontré, interprétations et hypothèses

| Type | Énoncé | Sur quoi il repose |
|---|---|---|
| **Démontré** | Le run est techniquement valide | Partie 2 |
| **Démontré (deux graines)** | Un campus entièrement en 7B n'adopte pas le ruban : 0 adoption en 02 comme en 04, sur deux populations différentes | Parties 3 et 4 et fiche 02 |
| **Démontré** | Le 7B donne `tendance` sans porter le ruban (212 sur 212) | Tableau sens × geste |
| **Interprétation** | Pour le 7B, « c'est tendance » est une raison de **ne pas** suivre. C'est un a priori du modèle plutôt qu'un sens construit ensemble | Même schéma sur deux populations. Le point zéro du 28 octobre allait dans ce sens, mais il reposait sur peu de réponses du 7B (fiche 02, hypothèse 2) |
| **Hypothèse** | La forte part de messages privés tient au style du 7B, pas à la situation sociale | 02 et 04 ont des parts similaires, contre très peu de messages privés en 3B (03, 06). À vérifier dans le code du prompt |

## 6. Limites

- **Une seule graine pour cette population en 7B.**
- **Le non-déterminisme d'Ollama.**
- **71 % de réponses muettes.** Ici, le geste repose presque entièrement sur le champ `porte`. Ce n'est pas grave pour un non-port stable, mais à noter.
- **Sans ombres**, pas d'effet du social mesurable.
- **Anomalie d'affichage** du résumé des moteurs (partie 1), sans effet sur les décisions.

## 7. Conclusions

1. Le refus du 7B se reproduit sur une seconde population : 0 porteur à J26, et aucune adoption.
2. Ce run fournit à B1 sa référence : même population, autre modèle.
3. Avec 02, il établit que le résultat « pas de mode » d'un campus en 7B ne tient pas à une seule graine.

## 8. Godot

- Le compteur `scenes_connectees` vaut **1** à la fin du run.
- Le pont a appliqué les 1 588 événements.
- Rejeu : `.venv/bin/python pont.py --rejeu runs/explo_04_llm7b_g101.jsonl`.
