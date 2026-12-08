# Résultats du test T5 (dose-réponse sur la ligne du groupe)

Le test a été exécuté le 1er décembre 2026, de 12:25:31 à 12:36:02, heure locale. Les 164 appels prévus ont tous été faits.

Le protocole appliqué est [PROTOCOLE_T5.md](PROTOCOLE_T5.md), gelé par [GEL_T5.md](GEL_T5.md). Rien n'y a été modifié : les empreintes du protocole, du script et des modules importés sont identiques après l'exécution.

| Fichier | SHA-256 |
|---|---|
| `resultats/t5/reponses.jsonl` (164 réponses brutes) | `d2147e6487fc935daaf2299dfbb9c25ab32115b44468bab7a9ef5daa7311b4fa` |
| `resultats/t5/analyse.json` | `6a8c6c0429607431d01b04df8239ea80623dea47e04a2e9175a46f6e8510028b` |

**Conditions d'exécution :**
- Ollama 0.40.19 pour tous les appels.
- Empreintes des modèles : `357c53fb659c` (3B) et `845dbda0ea48` (7B), conformes.
- Latence moyenne : 1,67 s pour le 3B et 3,55 s pour le 7B.

## 1. Contrôle de reproduction (graine d'origine, prompt d'origine)

On rejoue les 10 suiveurs avec les deux modèles. Le 3B est comparé à B1, le 7B au run 04. **20 réponses sur 20 sont identiques au caractère près** à la réponse brute enregistrée dans le run, et `porte` est donc identique 20 fois sur 20.

Le passage d'Ollama de 0.40.16 (les runs) à 0.40.19 ne change donc pas les réponses de ces appels. C'est aussi le contrôle qui manquait dans T4, fait sous la même version ([T4_RESULTATS.md](T4_RESULTATS.md), § 5).

## 2. Part de `porte = true` par modèle et par niveau

4 suiveurs (Lina, Zakaria, Aya et Omar), 6 graines par cas.

| Niveau | Groupe | Campus | 3B : `porte = true` / valides | 3B : part [IC 95 %] | 7B : `porte = true` / valides (incidents) | 7B : part [IC 95 %] |
|---|---|---|---|---|---|---|
| 0 | 0 porteur | 3 sur 20 | 9 / 24 | 37,5 % [18,8 ; 59,4] | 0 / 24 | **0** [0 ; 14,3] |
| 1 | la moitié, nommés | 10 sur 20 | 3 / 24 | 12,5 % [2,7 ; 32,4] | 0 / 23 (1) | **0** [0 ; 14,8] |
| 2 | tous, nommés | 14 sur 20 | 9 / 24 | 37,5 % [18,8 ; 59,4] | 0 / 24 | **0** [0 ; 14,3] |

Le seul incident est un `incoherence_texte_etat` du 7B, au niveau 1.

## 3. Tendance et verdict

| | 3B (descriptif) | 7B |
|---|---|---|
| Cochran-Armitage, unilatéral dans le sens de la hausse | z = 0,00, p = 0,50 | non défini : aucun `porte = true` |
| Permutation des niveaux par agent | p = 0,56 | p = 1,0 |
| **Verdict** | sans hypothèse | **H-c non appuyée** |

**Analyses secondaires, descriptives :**
- **Par agent, en 3B :** la part ne monte de façon régulière pour aucun agent. Omar va de 67 % à 33 %, puis 83 %. Lina va de 50 % à 0, puis 17 %. Zakaria va de 33 % à 17 %, puis 33 %. Aya va de 0 à 0, puis 17 %. Le creux du niveau 1, à 12,5 %, n'est pas interprétable avec 24 tirages.
- **Au niveau 0, comparaison avec T4 à N = 3** (même prompt, autres graines, mêmes 4 agents) : en 3B, 9 sur 24 dans T5 contre 9 sur 23 dans T4. En 7B, 0 sur 24 contre 0 sur 23. C'est cohérent.

## 4. Ce que cela permet d'écrire

| Type | Énoncé |
|---|---|
| **Mesuré (7B)** | À J02, des suiveurs 7B qui voient **tout leur groupe porter le ruban, avec les prénoms**, et 14 étudiants sur 20 « en hausse » sur le campus ne le mettent **jamais** : 0 sur 71 tirages valides dans T5, soit au plus 5,1 % (IC 95 % regroupé). Avec T4, cela fait 0 sur 307, pour des combinaisons de campus allant jusqu'à 14 sur 20 et de groupe allant jusqu'à tous les pairs |
| **Mesuré (3B)** | Pour ces 4 agents, le niveau du groupe ne change pas la part d'adoption de façon détectable. Elle reste autour de 12 à 38 %, sans tendance |
| **Conséquence** | Au premier instant de décision, ni le campus (T4) ni le groupe nommé avec le campus (T5) ne font adopter le 7B. Son refus ne répond pas à ce que le prompt montre des autres. La différence entre 3B et 7B observée dans T1 relève du modèle, et pas d'un seuil social que le 7B n'atteindrait pas dans le run 04 |
| **Reproductibilité** | Sous Ollama 0.40.19, la graine d'origine redonne la réponse du run au caractère près : 20 sur 20, après 36 sur 36 sous 0.40.17 |
| **À ne pas écrire** | « Le 7B est insensible au social » en général : voir les limites ci-dessous |

## 5. Limites

- **Un seul instant, J02, sans souvenirs ni fil.** Les messages des porteurs, les échanges directs et la mémoire peuvent agir dans un run. T5 ne les teste pas. Un groupe entier qui porte à J02 est d'ailleurs une situation artificielle.
- **4 agents, dont 2 du même groupe, et 6 graines par cas.** Les intervalles sont larges : au niveau 2, une part allant jusqu'à 14 % en 7B n'est pas exclue. Avec 0 sur 71, une hausse de 0 à environ 20 % au niveau 2 (puissance de 80 % selon le protocole) est peu compatible avec les données.
- **Le groupe et le campus varient ensemble.** Comme rien ne bouge, cette confusion ne pèse pas sur la conclusion.
- **Les porteurs nommés sont fixés par l'ordre du prompt.** Pour Zakaria, au niveau 1, ce sont deux ironiques et une réfractaire.
- **On n'a pas lu les textes,** comme le protocole le prévoit.
