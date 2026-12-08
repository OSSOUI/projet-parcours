# Résultats des tests T1 et T2

Le test a été exécuté le 25 novembre 2026, de 20:28:42 à 20:47:32, heure locale. Les 458 appels prévus ont tous été faits.

Le protocole appliqué est [PROTOCOLE_T1_T2.md](PROTOCOLE_T1_T2.md), gelé par [GEL_T1_T2.md](GEL_T1_T2.md). Rien n'y a été modifié : les empreintes du protocole et du script sont identiques après l'exécution.

| Fichier | SHA-256 |
|---|---|
| `resultats/t1_t2/reponses.jsonl` (458 réponses brutes) | `ca1e56caea8485325f6e96d43ab9212f4bfbb159da3b495d054e8a4f46f66e1c` |
| `resultats/t1_t2/analyse.json` | `a52bfbcfc6eadde0ea0d4755e37a98e572c520af42b11165910eb087949e9db9` |

**Conditions d'exécution :**
- Ollama 0.40.17 pour tous les appels.
- Empreintes des modèles : `357c53fb659c` (3B) et `845dbda0ea48` (7B), conformes.
- Latence moyenne : 1,47 s pour le 3B et 3,49 s pour le 7B.

## 1. Contrôle de reproduction (graine d'origine)

On relance la graine d'origine avec le prompt et le modèle d'origine. **36 réponses sur 36** sont identiques **au caractère près** à la réponse brute enregistrée dans le run, et `porte` est donc identique 36 fois sur 36.

Cela montre trois choses :
- la reconstitution des prompts est exacte ;
- le passage d'Ollama de 0.40.16 à 0.40.17 ne change pas les réponses pour ces appels ;
- la graine d'origine redonne bien la décision du run.

## 2. T1, le modèle : même prompt, autre modèle

Ce sont les prompts de J02 des 17 non-porteurs, identiques dans B1 et le run 04, avec 10 nouvelles graines par prompt et par modèle.

| Modèle | Appels | Incidents | Valides | `porte = true` | Part | IC 95 % (Clopper-Pearson) |
|---|---|---|---|---|---|---|
| 3B | 170 | 15 (14 `incoherence_texte_etat`, 1 `posture_assistant`) | 155 | 55 | **35,5 %** | 28,0 % à 43,6 % |
| 7B | 170 | 5 (`incoherence_texte_etat`) | 165 | **0** | **0 %** | 0 % à 2,2 % |

**H-T1 est appuyée** : les intervalles sont disjoints, dans le sens prédit.

**Par agent :** le 3B est au-dessus du 7B pour **16 agents sur 17**. Il y a une égalité : Ilyas, à 0 % avec les deux modèles. Il n'y a aucun cas inverse. La part du 3B va de 10 % (Maya) à 78 % (Mehdi). Le 7B ne met jamais `porte = true`, pour aucun des 17 prompts.

## 3. T2, le monde : Salma à J03, même modèle, autre prompt

20 nouvelles graines par cas.

| Modèle | Prompt | Valides (incidents) | `porte = true` | Part | IC 95 % |
|---|---|---|---|---|---|
| 3B | B1 (« 6 sur 20, en hausse », 4 messages) | 18 (2) | 4 | 22,2 % | 6,4 % à 47,6 % |
| 3B | Run 04 (« 3 sur 20, stable », 1 message) | 19 (1) | 4 | 21,1 % | 6,1 % à 45,6 % |
| 7B | B1 | 20 (0) | 0 | 0 % | 0 % à 16,8 % |
| 7B | Run 04 | 20 (0) | 0 | 0 % | 0 % à 16,8 % |

**H-T2 est non tranchée pour les deux modèles.** Les intervalles se recouvrent.

Avec ces tirages, on ne voit pas d'effet du prompt de B1 : le 3B adopte environ une fois sur cinq avec les deux prompts, et le 7B jamais.

**Les graines d'origine hors run,** c'est-à-dire appliquées à un prompt sur lequel ce modèle n'a pas tourné, donnent toutes deux `porte = false` : le 3B avec le prompt du run 04, et le 7B avec le prompt de B1.

## 4. Ce que cela permet d'écrire

| Type | Énoncé |
|---|---|
| **Mesuré (T1)** | À prompt identique, au premier jour de décision, le 3B met `porte = true` dans environ un tiers des tirages. Le 7B ne le fait jamais (0 sur 165). L'écart entre les modèles existe **avant** toute divergence du monde |
| **Mesuré (T2)** | Pour Salma à J03, passer du prompt du run 04 à celui de B1 ne change pas, de façon détectable, la part d'adoption du 3B (21 % contre 22 %). Le 7B n'adopte avec aucun des deux prompts |
| **Conséquence pour l'anatomie de Salma** | Son adoption à J03 dans B1 est un tirage **peu probable** du 3B, dans environ 22 % des tirages. Ce n'est pas une réponse que le prompt de B1 aurait rendue presque certaine. Le « monde changé » par les autres 3B ne suffit pas à expliquer, à lui seul, cette décision. Le 7B refuserait même avec ce monde-là |
| **À ne pas écrire** | Que le fil ou le chiffre affiché ne comptent pas en général : T2 porte sur une décision et sur un agent. Ou que le 3B « adopte à 35 % » sur une trajectoire : ce sont des tirages indépendants sur un prompt figé |

## 5. Limites

- **Un seul instant de décision, pas une trajectoire.** Ces parts mesurent la réponse à un prompt figé. Elles ne disent rien de la dynamique, où chaque décision change le monde des autres et la mémoire de l'agent.
- **Tirages non indépendants.** L'IC regroupé de T1 traite 170 tirages issus de 17 prompts comme indépendants. Le décompte par agent (16 sur 17, aucun cas inverse) va dans le même sens, sans test formel.
- **T2 ne porte que sur Salma, sur une décision.** Avec 20 tirages, la puissance est faible : un écart de l'ordre de 20 points ne serait pas détecté par la règle des intervalles disjoints. Les deux prompts diffèrent par plusieurs éléments à la fois.
- **Les incidents sont exclus des dénominateurs :** 9 % des tirages du 3B en T1, contre 3 % pour le 7B.
- **Ollama 0.40.17 au lieu de 0.40.16.** Le contrôle de reproduction (36 sur 36) montre que cet écart n'a pas d'effet sur les appels rejoués.
- **Aucune lecture des textes,** comme le protocole le prévoit.
