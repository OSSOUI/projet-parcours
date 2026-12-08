# Fiche : exploration 06, B1, 20 agents en 3B, graine 101 (`explo_06_llm3b_g101`)

**Statut : lancée le 19 novembre 2026, puis analysée. Verdict établi le 25 novembre 2026, avec une annotation par un modèle relue par l'étudiante.**
- Lancement du 19 novembre à 22:37:19 au 20 novembre à 00:11:13 (UTC).
- Fiche rédigée le 25 novembre 2026.
- Le détail complet est dans `resultats/B1_RESULTATS.md`. Cette fiche en est la synthèse.

> **Annotations en cours.** Les annotations A-INC et A-PUB ne sont pas encore faites. 40 publications et les 7 incidents `incoherence_texte_etat` de ce run en font partie. Cette fiche ne cite donc **aucun texte** de publication ni d'incident.

## 1. Configuration réelle

C'est le seul run exploratoire avec un protocole **gelé avant le lancement** : `resultats/PROTOCOLE_B1.md`, empreinte `b1fb4ac3…`, gelé par `resultats/GEL_B1.md`.

```bash
caffeinate -dimsu .venv/bin/python -u simuler.py --agents 20 --jours 25 --mode synchrone \
  --energie non --graine 101 --config config/explo_03_tout_petit.json \
  --ombres sans_discours sans_social --kafka --nom explo_06_llm3b_g101
```

| Paramètre | Valeur |
|---|---|
| Configuration | `config/explo_03_tout_petit.json`, la même que 03 |
| Moteurs | 20 agents en `llm_petit` : `qwen2.5:3b`, empreinte `357c53fb659c` |
| Population | Graine 101 : **identique au run 04** sur tous les champs sauf `moteur` |
| Ombres | `sans_discours` et `sans_social`, jamais appliquées au monde |
| Prompt, température | `ceb1fc47a4f9`, 0,9 |
| Ollama | 0.40.16, la même version que pour le run 04 |

**Question posée (H-B1) :** la saturation du 3B observée en 03 se reproduit-elle sur une autre population, celle du run 04, où le 7B n'adopte pas ?

## 2. Validité, selon la partie 7.1 du protocole

| Critère | Résultat |
|---|---|
| Non interrompu, 462 décisions | ✅, dont 454 valides |
| Moins de 46 incidents | ✅ **8** : 7 `incoherence_texte_etat`, 1 `categorie_hors_liste` |
| En-tête et population conformes | ✅ |
| Perceptions de J02 identiques au run 04 | ✅ 18 sur 18 |
| Kafka et pont | ✅ 2 540 sur 2 540, 0 perdu, 0 manquant |

Le run est **recevable**.

**Un écart, sans effet sur les données :** Kafka a été redémarré avec `docker start` (`GEL_B1.md`, partie 4).

**Coût :**
- **93,9 min** pour 1 386 appels : 462 décisions réelles et 924 ombres, à **4,06 s** en moyenne.
- 1 649 061 tokens en entrée et 125 473 en sortie.

## 3. Observations

| Relevé | J01 | J02 | J03 | J04 | J05 | J07 | J10 | J12 | J15 | J19 | J22 | J26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Porteurs | 3 | 6 | 10 | 12 | 15 | 17 | 19 | **20** | 17 | 18 | 19 | **18** |
| Sens dominant | aucun_sens | ironie 50 % | suivre_la_foule 50 % | suivre_la_foule 40 % | suivre_la_foule 50 % | tendance 45 % | suivre_la_foule 65 % | tendance 55 % | suivre_la_foule 50 % | suivre_la_foule 55 % | suivre_la_foule 60 % | **suivre_la_foule 55 %** |

**Adoptions :**
- Les **17 non-porteurs du départ adoptent tous** au moins une fois, dont 16 avant J10. Aya est la dernière, à J11.
- Il y a 22 adoptions au total, retours compris.

**Abandons et retours :**
- 7 abandons. Hiba et Mehdi alternent ; Nora (pionnière) abandonne à J15 et revient à J19.
- Yanis et Adam gardent le ruban tout le run.

**À J26 :** 18 porteurs. Hiba et Ilyas ne portent pas le ruban.

**Sens × geste**, avec le run 04 sur la même population :
- `tendance` se donne **en portant** le ruban chez le 3B (105 sur 110), et **sans le porter** chez le 7B (212 sur 212) ;
- le 3B ne répond jamais `aucun_sens` ni `ringard`.

**Discours :** 191 publications, dont 186 sur le fil et 5 messages privés. Le 7B, en 04, en écrit 98 sur 163 en privé.

**Perceptions :**
- Fil : 444 prompts sur 462.
- Documents les plus retrouvés : `criee_lacets` (376), `criee_badges` (362), `criee_bonnet` (264). C'est le même profil que 03.

**Ombres** (contrefactuels d'un seul pas, description seulement) :
- Le geste est identique à la décision réelle dans **93 %** des cas (`sans_discours`) et **94 %** des cas (`sans_social`).
- La catégorie ne l'est que dans environ 52 à 55 % des cas.
- Aucun écart par agent n'est notable : p = 0,50 et p = 0,31.

## 4. Verdict, selon la partie 7.4 du protocole

| Critère | Seuil | Mesure | |
|---|---|---|---|
| C-a : porteurs à J26 | au moins 18 | 18 | ✅ (à la limite) |
| C-b : adoptions avant J10 | au moins 14 sur 17 | 16 | ✅ |
| V1 (instrument automatique) | au plus 10 % et 15 % | 0,52 % et 1,04 % | ✅ |
| V2 (annotation) | au plus un tiers | 5 sur 22 (22,7 %) | ✅ |
| Borne basse | au moins 14 | **13** | ❌ |

**Verdict : « saturation répliquée sur le champ seulement ».** On écrit « propriété du champ `porte` du 3B », et non « adoption comportementale démontrée ».

**Comment l'annotation a été faite :**
- Les 29 décisions décisives ont été annotées par **Claude**, le modèle, à la demande de l'étudiante. C'est un écart à l'annexe B, qui prévoyait l'étudiante.
- L'étudiante a ensuite relu et confirmé les 29 classes, sans annotation indépendante préalable.
- Voir `resultats/b1/ADDITIF_ANNOTATION_B1.md`.
- Une annotation indépendante, à l'aveugle, reste possible avec `resultats/b1/annotation_b1_a_remplir.csv`, qui est intact.

**Fragilité :** la borne basse manque le seuil **d'un seul agent**. Trois adoptions ont été classées `ambigue` par doute : celles de Théo, d'Omar et de Léa. Si l'une d'elles était reclassée par un autre annotateur, le verdict deviendrait « appuyée par le texte ».

## 5. Démontré, interprétations et hypothèses

| Type | Énoncé | Sur quoi il repose |
|---|---|---|
| **Démontré** | Le run est recevable selon des critères fixés avant le lancement | Partie 2 et `GEL_B1.md` |
| **Démontré (champ)** | La saturation du 3B se reproduit sur une seconde population, avec 18 porteurs à J26, alors que le 7B a 0 porteur sur la même population | Parties 3 et 4, et fiche 04 |
| **Démontré** | Les deux modèles divergent dès la première décision (J02), à perceptions identiques | Contrôle 18 sur 18 |
| **Non démontré** | Que le texte appuie l'adoption : la borne basse est à 13, et 38 % des réponses sont muettes | Partie 4 |
| **Interprétation** | Le même mot (`tendance`) sert de raison pour porter le ruban au 3B, et de raison pour ne pas le porter au 7B : le sens dépend du modèle et du geste | Tableau sens × geste, sur deux graines (03/02 et 06/04) |
| **Description, sans conclusion causale** | Sur un seul pas, le geste du 3B change peu quand on retire le fil ou tout le social | Ombres, partie 3 |

## 6. Limites

- **Une seule graine**, et un seul run par modèle sur cette population.
- **C-a est atteint à la limite**, et la borne basse manque le seuil d'un agent.
- **L'annotation vient d'un modèle**, relue par l'étudiante. Il n'y a pas d'accord inter-annotateurs.
- **Les ombres** ne couvrent qu'un pas. Leurs réponses brutes ne sont pas enregistrées, et aucune ombre identique ne mesure le bruit du second tirage.
- **Les problèmes connus du traitement des décisions**, communs aux runs 02 à 06 : les souvenirs issus d'une invalidation, l'étiquette technique dans les prompts, les publications non confrontées à l'état.

## 7. Conclusions

1. Sur le champ `porte`, la saturation d'un campus en 3B est **répliquée** sur une seconde graine.
2. Le contraste entre le 3B et le 7B, à population identique, est donc observé deux fois : 03/02 et 06/04.
3. Le texte des réponses ne suffit pas à affirmer une adoption comportementale : la borne basse est à 13, sous le seuil de 14, avec une annotation par un modèle relue.
4. Ce run clôt la phase exploratoire prévue. Avant de reprendre A/E, il reste à écrire le script de sensibilité P3/P4 (`PROTOCOLE_B1.md`, partie 10).

## 8. Godot

- Godot et `direct.py` étaient ouverts pendant le run, pour l'observation seulement (`B1_RESULTATS.md`).
- Le compteur `scenes_connectees` du `.pont.json` vaut pourtant 0 à la fin du run. Ce compteur ne suffit donc pas à établir ce que Godot a reçu. Godot ne fait pas partie des critères.
- Rejeu : `.venv/bin/python pont.py --rejeu runs/explo_06_llm3b_g101.jsonl`.
