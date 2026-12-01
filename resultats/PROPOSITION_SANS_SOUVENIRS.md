# Proposition P-SS : l'ombre `sans_souvenirs` dans la condition de référence

**Statut : proposition, rédigée le 25 novembre 2026. NON GELÉE, NON LANCÉE.** Elle attend la validation de M. Baroud.

## 1. Le problème

Le prompt d'un agent LLM contient ses souvenirs :
- ses quatre dernières décisions, **chacune accompagnée de sa propre raison** ;
- son plus ancien échange privé.

On ne sait pas si le modèle s'en sert. [MEMOIRE.md](MEMOIRE.md) le note : « ces mesures disent ce qui est disponible et ce qui est injecté. Elles ne disent pas si le modèle s'en sert. »

**Ce qui existe déjà :**
- l'ombre `sans_souvenirs` est implémentée ([agents_llm.py:458-459](../ephemere/agents_llm.py#L458-L459)) : **aucun code n'est à modifier** ;
- elle n'est demandée qu'en condition E du protocole mémoire, pour l'analyse S4. Or E ajoute le rappel du sens (`--memoire-sens`). [PROTOCOLE_MEMOIRE.md](PROTOCOLE_MEMOIRE.md) précise : « A n'a pas cette ombre […]. On ne mesure donc pas ici l'usage de la mémoire sans le rappel du sens. »

**Un indice qualitatif :** l'anatomie de Salma en 7B ([anatomie_decision_salma_7B_J03.md](../documentation/comprehension/fiches/anatomie_decision_salma_7B_J03.md)) montre une boucle. Le refus de la veille revient chaque jour dans le prompt, avec sa raison. On ne sait pas si cette boucle pèse sur la décision.

## 2. Question et hypothèse

**Question :** dans la condition de référence, sans rappel du sens, retirer les souvenirs change-t-il la décision d'un pas ?

**Hypothèses descriptives :**
- **H-SS1 :** l'ombre `sans_souvenirs` garde moins souvent le sens précédent de l'agent que la décision réelle. La mémoire contribue alors à la persistance du sens.
- **H-SS2 :** l'effet sur le geste est faible, comme pour les masques sociaux dans B1, où le geste était identique dans plus de 93 % des cas.

## 3. Conception

**Run proposé :** la condition A, rejouée à la graine 105 sous un nouveau nom, avec l'ombre `sans_souvenirs` en plus.
- Commande : `--agents 20 --jours 25 --fournisseur ollama --pause 0 --graine 105 --mode synchrone --ombres sans_discours sans_social sans_souvenirs`.
- Les décisions réelles ont les mêmes graines que `exp_memoire_A_g105`. Elles devraient donc reproduire ce run, et on le vérifie décision par décision.
- L'ombre s'attache ainsi à la trajectoire de A105, ce qui permet de **comparer directement** cette mesure à S4 en E105.
- **Le run A105 gelé n'est ni remplacé ni modifié.** Le nouveau run porte un autre nom, par exemple `exp_sans_souvenirs_A_g105`, et ne fait pas partie de la série A/E.
- **Si P-OI est validée :** on ajoute `identique_autre_graine` dans ce même run. Le bruit de base est alors mesuré sur la même trajectoire.

**Option à valider :** une seconde graine (106 ou 107), une fois A106 ou A107 produits, pour ne pas reposer sur une seule trajectoire.

## 4. Mesures, fixées d'avance

Elles portent sur les paires où l'ombre et la décision réelle sont valides.
1. **Persistance du sens :** la part des décisions qui gardent la catégorie de la décision valide précédente, pour la décision réelle et pour l'ombre `sans_souvenirs`. On calcule l'écart avec un IC 95 % par bootstrap sur les agents. C'est la mesure de S4, appliquée à A.
2. **Accord avec la décision réelle,** sur le geste et sur la catégorie. Si P-OI est validée, on le compare à `identique_autre_graine`.
3. **Ventilation par moteur,** 3B et 7B, puisque la configuration de référence est mixte.
4. **Exposition P3/P4 :** les paires dont un souvenir vient d'une invalidation sont rapportées à part, avec la définition de [sensibilite_p3p4.py](../sensibilite_p3p4.py).
5. **Contrôle :** les décisions réelles du nouveau run sont comparées à celles de A105.

**Lecture :**
- si l'IC de l'écart de persistance est entièrement au-dessus de 0, la mémoire contribue à la persistance du sens sur un pas ;
- sinon, on ne détecte pas d'effet.

Dans les deux cas, le critère principal d'A/E n'est pas touché.

## 5. Coût

- A105 faisait 786 appels : 262 décisions LLM et 2 ombres par décision, en 46 min.
- Avec une ombre de plus : 262 × 4 = **1 048 appels, soit environ 1 h**.
- Avec `identique_autre_graine` en plus : 1 310 appels, soit environ 1 h 15.

## 6. Limites

- Ce n'est qu'un contrefactuel d'un pas. Retirer les souvenirs à chaque pas pendant tout un run serait une autre expérience, avec une nouvelle condition.
- `sans_souvenirs` retire tout : les décisions et l'échange. On ne sépare pas la part des raisons de la part des échanges.
- Une seule graine, sauf si l'option est retenue.

## 7. À valider par M. Baroud

1. Le run hors série à la graine 105, et son nom.
2. L'ajout d'`identique_autre_graine`, sous réserve que P-OI soit validée.
3. La seconde graine optionnelle.
4. L'ordre : avant, pendant (entre deux runs) ou après la série A/E. Le run ne tourne jamais en même temps qu'elle.
