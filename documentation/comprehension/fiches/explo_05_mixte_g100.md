# Fiche : exploration 05, campus mixte, graine 100 (`explo_05_mixte_g100`)

**Statut : lancée le 10 novembre 2026, puis analysée.**
- Lancement de 14:54 à 15:12 (heure de `t_emission`), premier run de la série 03 à 05.
- Fiche rédigée le 25 novembre 2026.
- Toutes les valeurs viennent de `runs/explo_05_mixte_g100.jsonl` et de ses fichiers annexes, sauf mention contraire.

> **Annotations en cours.** Les incidents de ce run font partie de l'annotation A-INC, qui n'est pas encore faite. Cette fiche ne cite **aucun texte** de décision ni d'incident.

## 1. Configuration réelle

Commande lancée par `runs/explo_serie_03_05.sh` :

```bash
.venv/bin/python -u simuler.py --agents 20 --jours 25 --mode synchrone --energie non \
  --graine 100 --kafka --nom explo_05_mixte_g100
```

| Paramètre | Valeur |
|---|---|
| Configuration | `tessaline.json`, le mélange par défaut du projet |
| Population | Graine 100, la même que 01, 02 et 03 |
| Prompt, température | `ceb1fc47a4f9`, 0,9 |
| Options | Synchrone, sans ombres, sans `memoire_sens`, sans conversation |
| Ollama | 0.40.16 |

**Moteurs :**

| Moteur | Agents |
|---|---|
| `llm_grand` (7B) | 4 : Ines (figure populaire), et Yanis, Adam, Nora (pionniers) |
| `llm_petit` (3B) | 6 : Léa, Karim, Sofia (ironiques), Théo, Imane (réfractaires), Rayan (suiveur) |
| `regles` | 10 : Mehdi (réfractaire) et les 9 autres suiveurs |

**Pourquoi ce run ?** C'est la configuration de référence, relancée avec la version actuelle du code sur le campus de 02 et 03. On peut ainsi comparer, sur une même population, les campus entièrement en 7B, entièrement en 3B et mixte.

## 2. Validité

| Critère | Résultat |
|---|---|
| Non interrompu | ✅ |
| 462 décisions | ✅ 462 (212 LLM et 250 à règles), dont 454 valides |
| Violations C6 | ✅ 0 sur 212 |
| Moins de 46 incidents | ✅ **8** : 7 `incoherence_texte_etat`, 1 `posture_assistant` |

**Chaîne technique :**
- Kafka : 1 028 publiés, 1 028 confirmés, **0 perdu**.
- Pont : 1 028 appliqués, 0 manquant ; délai médian de 20,9 ms.

Le run est **recevable**.

**Coût :**
- **18,1 min** pour 212 appels : 62 en 7B, à 7,07 s en moyenne, et 150 en 3B, à 4,32 s.
- 263 944 tokens en entrée et 18 783 en sortie.

## 3. Observations

| Relevé | J01 | J02 | J03 | J04 | J05 | J07 | J10 | J12 | J15 | J19 | J22 | J26 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Adoption | 15 % | 30 % | 45 % | 65 % | **75 %** | 75 % | 75 % | 75 % | 70 % | 75 % | 75 % | **75 %** |
| Sens dominant | aucun_sens | aucun_sens 50 % | aucun_sens 40 % | tendance 45 % | tendance 45 % | suivre_la_foule 55 % | suivre_la_foule 55 % | suivre_la_foule 50 % | suivre_la_foule 50 % | suivre_la_foule 50 % | suivre_la_foule 55 % | **suivre_la_foule 50 %** |

**Qui adopte, par moteur :**

| Moteur | Ont adopté | Détail |
|---|---|---|
| 3B (6 agents) | **6 sur 6** | Léa, Sofia et Rayan à J02, Imane à J03, Théo à J04, Karim à J07. Théo abandonne à J15 et revient à J16 |
| Règles (10 agents) | **9 sur 10** | Les 9 suiveurs entre J02 et J05. Mehdi (réfractaire) n'adopte jamais |
| 7B (4 agents) | **0 sur 4** | Les 3 pionniers abandonnent : Adam à J02, Yanis à J05, Nora à J07. Ines n'adopte jamais |

**À J26 :** 15 porteurs, soit 9 à règles et 6 en 3B. Les 4 agents en 7B et Mehdi ne portent pas le ruban.

**Sens × geste**, décisions LLM valides :
- `ironie` se donne en portant le ruban (124 contre 4) ;
- `tendance` se donne surtout sans le porter (57 contre 7), comme chez le 7B en 02 et 04.

**Discours :**
- **103 publications**, dont 91 sur le fil et 12 messages privés.
- Les plus bavards sont Léa et Sofia (19 chacune), puis Karim (15). Ce sont les ironiques en 3B.

**Perceptions :**
- Fil : 195 prompts LLM sur 212.
- Mémoire : 809 souvenirs.
- Documents les plus retrouvés : `criee_lacets` (197), `criee_badges` (151), `criee_enquete_ruban` (82), `criee_bonnet` (76).

**Instrument textuel automatique** (212 décisions LLM) :
- 83 concordantes, 106 muettes, 11 ambiguës, 4 contradictoires et 8 invalidées ;
- parmi les 139 décisions valides avec `porte = true` : 2,88 % de contradictoires, et **10,8 %** avec les ambiguës.

Ce sont les parts les plus hautes des quatre runs.

## 4. Comparaison, même population (graine 100)

| | 02 : 20 × 7B | 03 : 20 × 3B | **05 : mixte** | `exp_complet_llm_synchrone_01` (ancien mixte) |
|---|---|---|---|---|
| Adoption à J26 | 5 % | 100 % | **75 %** | 75 % |
| Sens dominant à J26 | tendance | ironie | **suivre_la_foule** | suivre_la_foule |
| Pionniers à J26 | 1 sur 3 | 3 sur 3 | **0 sur 3** | — |

Le mixte actuel retrouve l'adoption finale des runs mixtes déjà existants : 75 %, contre 70 à 75 %.

## 5. Démontré, interprétations et hypothèses

| Type | Énoncé | Sur quoi il repose |
|---|---|---|
| **Démontré** | Le run est techniquement valide | Partie 2 |
| **Démontré** | Dans le campus mixte, l'adoption vient des agents à règles et des agents en 3B. Aucun agent en 7B ne porte le ruban à J26 | Partie 3 |
| **Réponse à l'hypothèse 1 de la fiche 02** | La disparition de la mode en 02 ne tient pas à la seule absence d'agents à règles. Ici, les 3B adoptent tous, même sans être suiveurs (ironiques, réfractaires) | Partie 3. Elle concorde avec les 12 runs mixtes des graines 100 à 105 : 89 agents 3B non meneurs sur 94 portent le ruban à la fin (`resultats/PROTOCOLE_B1.md`, partie 1) |
| **Interprétation** | Le mixte « fonctionne » parce que les meneurs sont en 7B, qu'ils abandonnent, et que les suiveurs sont à règles ou en 3B, qu'ils adoptent. C'est la répartition des modèles par rôle qui produit la courbe | Parties 3 et 4 |
| **Hypothèse** | La forte part d'ambiguës (10,8 %) tient au mélange : un même fil qui contient des messages 7B de refus et des messages 3B d'ironie | À vérifier ; le détail par moteur n'est pas encore calculé |

## 6. Limites

- **Une seule graine** pour ce run. La comparaison avec les anciens runs mixtes passe par un contrat d'événements différent.
- **Le rôle et le modèle sont confondus** : les meneurs sont toujours en 7B. Seul un campus entièrement en 3B sépare les deux (03, puis B1).
- **Sans ombres.**
- **Le non-déterminisme d'Ollama.**

## 7. Conclusions

1. La configuration de référence donne toujours environ 75 % d'adoption, portée par les agents à règles et les agents en 3B.
2. Les agents en 7B, meneurs compris, finissent tous sans le ruban.
3. Les résultats « mixtes » du projet doivent donc se lire comme un effet de la **répartition des modèles par rôle**, et non comme un comportement des agents LLM en général.

## 8. Godot

- Le compteur `scenes_connectees` vaut 0 à la fin du run.
- Le pont a appliqué les 1 028 événements.
- Rejeu : `.venv/bin/python pont.py --rejeu runs/explo_05_mixte_g100.jsonl`.
