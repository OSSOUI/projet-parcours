# Phase 4.2 — Métriques de réseau

**Code :** `reseaux.py`, bibliothèque standard seulement.

**Tests :**
- `tests/test_reseaux.py` : 51 vérifications contre des valeurs théoriques ;
- `tests/croisement_networkx_phase4.py` : contrôle croisé facultatif, 714 vérifications, 0 écart, sur 60 graphes aléatoires et 4 journaux réels. Il demande networkx, numpy et scipy dans un environnement jetable.

## 1. Quel graphe ?

`graphe_agents(projection, types, debut, fin, oriente)` construit un graphe agent → agent :
- dans le sens de l'influence possible (`de → vers`) ;
- sur une fenêtre `[debut, fin)` de temps simulé ;
- avec un poids égal au nombre d'interactions.

Tous les agents de la population y sont, isolés compris.

Le choix des types change la question posée :

| Graphe | Types | Ce qu'il représente | Piège constaté sur les journaux |
|---|---|---|---|
| Lectures | `A_LU`, `A_ENVOYE`, `A_REPONDU` | Qui a reçu le discours de qui | Les publications de portée campus sont lues par presque tous : sur un run entier, le graphe est presque complet. Modularité de 0,01 à 0,03 en v2, **0 à 0,008** en LLM, sans structure |
| Observations | `A_OBSERVE`, `A_VU_PORTER` | Qui a vu qui (porter ou non le ruban) | Construit par le monde à partir des groupes et des liens : sa structure en communautés est **imposée** (NMI avec les groupes ≈ 0,94 en v2 pour n = 50 et 100), pas émergente |
| Réseau déclaré | `CONNAIT` | Les relations du monde | Statique |

## 2. Métriques, hypothèses et refus

| Métrique | Définition (normalisation) | Refusée (None, avec raison) quand | Interprétation et limites |
|---|---|---|---|
| Densité | m / n(n−1) orienté, 2m / n(n−1) non orienté | n < 2 | Baisse mécaniquement quand n augmente : **ne pas comparer des tailles différentes** |
| Composantes | Faibles (BFS) ; fortes (Kosaraju) si orienté ; taille de la plus grande ; isolés | — | Dépend de la fenêtre : un jour sans interaction donne n composantes |
| Degrés | Entrant et sortant (nombre de voisins distincts) ; distribution | — | Le poids (nombre d'interactions) est ignoré, volontairement |
| Réciprocité | Part des arêtes orientées dont l'inverse existe | aucune arête | — |
| Centralisation de Freeman | Σ(max − d) / ((n−1)(n−2)) non orienté ; / (n−1)² orienté | n < 3 | 1 pour une étoile, 0 pour un graphe régulier |
| Intermédiarité | Brandes, chemins non pondérés, normalisation de networkx | — | Coûteuse : 18 s pour 1 000 agents sur le graphe des observations |
| Proximité | Wasserman-Faust, comme networkx ; orientée : distances **vers** le nœud | — | Définie sur un graphe non connexe, en pénalisant les petites composantes |
| Harmonique | Σ 1/d(u, v) / (n − 1), sortante par défaut : la portée d'un agent | — | Distance infinie = 0 |
| Spectrale | Vecteur propre dominant, itération de puissance comme networkx | graphe orienté, non connexe ou sans arête ; non convergence | Hors de ces cas, le vecteur n'est pas unique ou n'existe pas |
| Communautés | Louvain **déterministe** : nœuds dans l'ordre trié, égalité vers le plus petit identifiant | aucune arête | Au moins la modularité de networkx à 0,03 près (sur 5 graines) ; la partition peut différer |
| Modularité | Newman, pondérée, non orientée | aucune arête | **Jamais seule** : voir la ligne suivante |
| Signification de la modularité | Louvain sur le graphe binaire contre 99 graphes de mêmes degrés (doubles échanges) : z, p empirique | aucune arête ; z non défini si le hasard ne varie pas (graphe presque complet) | La modularité d'un graphe aléatoire n'est pas nulle : 0,17 en moyenne pour le cas « deux communautés ». Le z **croît avec n**, comme la densité |
| NMI, ARI | Information mutuelle normalisée (moyenne arithmétique) ; indice de Rand ajusté | aucun nœud commun | Compare les communautés aux groupes déclarés, sur les agents actifs |
| Participation | Guimerà-Amaral : 1 − Σ (k_is / k_i)² | nœud isolé | ≥ 0,5 : agent de liaison entre communautés |
| Assortativité | Newman, attribut catégoriel, sans poids, comme networkx | aucune arête utilisable, ou une seule catégorie | Accompagnée d'une permutation des étiquettes (`phenomenes.assortativite_nulle`) |

## 3. Temporalité

`evolution(projection, types, largeur_jours)` calcule, fenêtre par fenêtre :
- la structure du graphe ;
- les arêtes nouvelles et disparues, et l'indice de Jaccard des arêtes ;
- la modularité et le nombre de communautés d'au moins 2 agents ;
- la durée des relations, c'est-à-dire le nombre de fenêtres consécutives où une paire interagit.

`suivre_communautes(partitions, seuil=0,3)` relie les communautés d'une fenêtre à la suivante par recouvrement de Jaccard. Il en tire :
- les événements continuation, scission, fusion, naissance et disparition ;
- la stabilité, mesurée par l'ARI entre deux partitions successives.

Le seuil de 0,3 est un choix, à faire varier dans l'analyse de sensibilité.

## 4. Valeurs théoriques vérifiées (cas synthétiques)

| Cas | Attendu | Obtenu |
|---|---|---|
| Vide (5 agents) | 0 arête, densité 0, 5 composantes ; modularité et spectrale refusées | Identique |
| Complet (5) | Densité 1, réciprocité 1, centralisation 0, intermédiarité 0, proximité 1, spectrale 1/√5, une communauté (Q = 0) | Identique |
| Deux communautés (2 × K4 + un pont) | Les 2 communautés exactes, Q = 12/13 − 1/2, NMI = ARI = 1 contre les groupes ; ponts a1, b1 en tête d'intermédiarité ; seuls eux participent à deux communautés ; Q au-dessus du hasard (p ≤ 0,05) | Identique |
| Chaîne a→…→e | Densité 0,2 ; 1 composante faible, 5 fortes ; intermédiarité b = d = 1/4, c = 1/3 ; portée harmonique de a = (1 + 1/2 + 1/3 + 1/4)/4 | Identique |
| Étoile (1 + 6) | Centralisation 1, intermédiarité du centre 1, spectrale du centre 1/√2 ; le centre en tête de chaque centralité | Identique |
| Fragmentation (K6 puis 2 × K3) | Composantes par jour 1, 1, 2, 2 ; communautés 1, 1, 2, 2 ; une seule scission, entre les jours 2 et 3 | Identique |
| Agent central (anneau puis étoile) | Centralisation 0, 0, 1, 1 ; intermédiarité de c au jour 3 = 1 | Identique |
| Apparition et disparition | Arêtes 1, 2, 1, 1 ; nouvelles 1 au jour 2, disparues 1 au jour 3 ; durées {1 : 1, 4 : 1} | Identique |

## 5. Pièges rencontrés sur les journaux réels

1. **Effet de taille.** Entre n = 20 et n = 100 (5 runs chacun), la densité, les comptes d'adoptions et le z de modularité diffèrent tous avec un effet maximal (δ de Cliff = ±1). C'est mécanique. On ne compare entre tailles que des mesures normalisées (parts, NMI, assortativité, divergence corrigée du hasard).
2. **Agrégation sur le run entier.** Elle efface la dynamique : sur 25 jours, presque toutes les paires se lisent au moins une fois. Il faut des fenêtres.
3. **Structure imposée.** Une modularité forte n'est pas une émergence si le monde construit les liens par groupe. Il faut comparer aux groupes déclarés (NMI) et au réseau `CONNAIT`.
