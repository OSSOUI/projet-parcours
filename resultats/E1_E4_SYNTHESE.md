# E1 et E4 : ce que le LLM apporte, et ce qu'il coûte (2 décembre 2026)

**Aucun appel au modèle** : synthèse des runs existants. Les chiffres viennent des requêtes F5 `llm_contre_regles`, `courbe_adoption`, `cout_par_serie` et `incidents_par_nature` (`python3 historique.py --toutes`).

## Le dispositif comparé

| | Règles seules | Population hybride LLM |
|---|---|---|
| Série | `exp_complet_baseline` | `exp_complet_llm_synchrone` |
| Graines | 100 à 104 | **les mêmes** |
| Population | 20 agents, mêmes profils et mêmes groupes | 20 agents, mêmes profils et mêmes groupes |
| Moteurs | 20 à règles | 10 à 13 LLM (7B pour les pionniers et la figure populaire, 3B pour une partie des autres), le reste à règles |
| Scénario | 25 jours, synchrone, même corpus | idem |

Ce qui est comparé, c'est donc **la même population avec ou sans LLM**, pas un monde LLM pur.

## E1 : ce que le LLM change au phénomène

### 1. La mode démarre à tous les coups, et la dispersion fond

| Graine | Pic, règles | Pic, LLM | Adoption finale, règles | Adoption finale, LLM |
|---|---|---|---|---|
| 100 | 75 % | 75 % | 60 % | 75 % |
| 101 | 20 % | 65 % | 20 % | 65 % |
| 102 | 15 % | 75 % | 15 % | 65 % |
| 103 | 60 % | 80 % | 50 % | 75 % |
| 104 | 65 % | 65 % | 55 % | 65 % |
| **Moyenne (étendue)** | **47 % (15 – 75)** | **72 % (65 – 80)** | **40 % (15 – 60)** | **69 % (65 – 75)** |

- **Adoption finale LLM supérieure dans 5 graines sur 5** (test des signes, p = 0,03).
- **À règles, la mode ne démarre pas dans 2 graines sur 5** (101 et 102). Avec le LLM, elle démarre toujours.
- **L'étendue entre runs passe de 60 points à 10.** Le LLM rend le phénomène beaucoup moins dépendant du tirage.

### 2. La dynamique est plus lente, et la mode ne meurt pas

| | Règles | LLM |
|---|---|---|
| Jour du pic (moyenne) | 4,0 | 10,6 |
| Pic → adoption finale | 47 % → 40 % | 72 % → 69 % |

- Les règles montent vite puis déclinent un peu. Le LLM monte plus lentement, puis **se maintient** (courbe jour par jour dans `resultats/f5/courbe_adoption.csv`).
- **Sur 25 jours, la population LLM reproduit la naissance et la gloire, mais presque pas la mort.** C'est cohérent avec l'inertie des porteurs observée dans T1 à T5 : un agent LLM qui porte le ruban le garde. Pour un sujet intitulé « naissance, gloire et mort d'une mode », il faut le dire comme un résultat, et non le cacher.

### 3. Le LLM produit des sens que personne n'a écrits

- **À règles, le sens est une fonction de l'adoption perçue**, écrite par nous. Le sens dominant final est « suivre la foule » ou « aucun sens ».
- **Avec le LLM, « ironie » devient dominante dans 2 runs sur 5.** Aucune règle ne l'écrit : elle naît des échanges, comme le montre B4 (un message de Sofia fait basculer quatre agents vers « ironie »).
- **L'indicateur d'émergence ne s'applique qu'aux agents LLM** : 4 runs émergents sur 5 en six sens, 5 sur 5 en lecture regroupée (README). C'est l'apport central du LLM : un *contexte commun* mesurable, et pas seulement une courbe d'adoption.
- **Réserve (B4)** : une partie de l'accord sur « ironie » est lexicale. Le mot circule plus vite que le raisonnement.

### 4. Le LLM est plus fragile, mais le système tient

| | Pour 100 décisions LLM (`exp_complet_llm_synchrone`, 1 310 décisions) |
|---|---|
| Incohérence entre le texte et l'état (« je ne porte pas » avec `porte = true`) | 3,1 |
| Catégorie hors liste | 0,9 |
| Posture d'assistant, champ invalide, appel échoué | 0,1 chacun |
| **Total** | **4,3** |

- Aucun run interrompu : un agent en incident garde son état de la veille (A4).
- **Le choix du modèle peut renverser le phénomène.** Dans la série « meneurs », seuls 4 agents LLM, tous sur le 7B, mènent la population, et la mode meurt dans 4 runs sur 5 (adoption finale de 0 à 20 %). T1 l'explique : sur les mêmes prompts, le 7B refuse le ruban 165 fois sur 165, le 3B l'accepte dans 35 % des cas. **Le résultat dépend autant du modèle que du profil** (voir A3).

### Réponse à la question de l'exigence : mieux, plus vite, ou plus fragile ?

- **Mieux ?** Il n'y a pas de vérité terrain sur ce qu'une mode « devrait » faire. Le LLM rend le phénomène plus **reproductible** (dispersion ÷ 6) et plus **riche** (des sens non écrits, un accord mesurable), mais il **perd le déclin**.
- **Plus vite ?** Non. Le pic arrive 2,5 fois plus tard en temps simulé, et un run prend 16 minutes au lieu de 0,01 seconde.
- **Plus fragile ?** Oui, à deux niveaux : 4,3 % de décisions inexploitables (absorbées par le système), et surtout une forte **sensibilité au modèle choisi**, plus forte que l'effet de la taille de population.

## E4 : le coût, mis en regard de cet apport

| Par run (moyenne) | Règles seules | Hybride LLM | Hybride LLM + 2 ombres (référence) |
|---|---|---|---|
| Appels au modèle | 0 | 262 | 786 |
| Tokens d'entrée / de sortie | 0 | 329 k / 23 k | 915 k / 69 k |
| Durée (min – max) | 0,01 s | 16,3 min (13,5 – 17,7) | 45,9 min (37,8 – 50,0) |
| Énergie (CodeCarbon, Ollama local sur Mac) | non mesurée, négligeable | **4,1 Wh, 2,6 g de CO₂** | non mesurée |
| Incidents | 0 | 11,2 | 13,2 |

Lecture :
- **Ce que 262 appels et 4 Wh achètent, par run :**
  - une mode qui démarre à chaque graine (5 sur 5 au lieu de 3 sur 5) ;
  - une dispersion divisée par 6 ;
  - des sens qui émergent des échanges et qu'on peut mesurer ;
  - une justification lisible pour chaque décision (D2).
- **Ce que ça coûte :** environ 100 000 fois plus de temps de calcul, un phénomène qui ne décline plus, et un résultat qui dépend du modèle choisi.
- **Les ombres triplent le coût** (786 appels au lieu de 262). C'est un coût de **mesure**, pas de simulation. On ne le paie que sur les runs qui servent à prouver l'effet du social (B4, emergence.py), et on peut le retirer d'un run de démonstration.
- **Le levier de sobriété existe déjà dans la population hybride.** La moitié des agents sont à règles (60 % des suiveurs), ce qui évite environ 200 appels par run. La comparaison avec une configuration tout 7B (E5) reste à faire. Attention : vu la série « meneurs » et T1, un campus tout 7B risque de ne jamais adopter le ruban, et « à apport comparable » ne serait alors pas tenu.

## Limites

- **5 graines par configuration** : c'est le minimum de E2. Le test des signes (p = 0,03) est le meilleur possible avec 5 paires.
- **L'énergie n'a été mesurée que sur la série `exp_complet_llm_synchrone`.** Les runs de référence et les explorations n'ont pas de mesure CodeCarbon.
- **La série LLM est hybride.** Ses 7 à 10 agents à règles sont les mêmes que dans la baseline, ce qui rend l'apport attribuable aux agents LLM, mais pas à un monde « tout LLM ».
- **Le point zéro du sens n'a été fait que pour la graine 100** (README) : les verdicts d'émergence des graines 101 à 104 empruntent ses répartitions.
