# Phase 4.3 — Phénomènes collectifs : définitions opérationnelles

**Code :** `phenomenes.py`. **Tests :** `tests/test_phenomenes.py` (36 vérifications sur des cas synthétiques dont le résultat est connu).

## 1. Ce que veut dire « émergent » ici

Un motif collectif n'est déclaré émergent qu'à trois conditions, toutes requises :

1. **Non imposé.** Il n'est pas posé par la structure du monde : groupes, liens `CONNAIT`, règles du moteur. On le vérifie en le comparant aux groupes déclarés et au réseau déclaré.
2. **Au-dessus du hasard.** Il dépasse un modèle nul explicite : graphes de mêmes degrés, étiquettes permutées, ou agents permutés entre groupes.
3. **Reproductible.** Il se retrouve d'une graine à l'autre, et l'unité statistique est le run.

**Une visualisation ne suffit jamais.** Aucun phénomène n'est déclaré émergent dans cette phase : seules ses mesures sont en place (voir `VALIDATION_PHASE4.md`).

## 2. Niveaux de preuve, jamais fondus

| Niveau | Définition | Source |
|---|---|---|
| Exposition | L'agent a **reçu** un contenu portant la valeur dans les 3 jours précédant sa décision (fenêtre de perception du moteur v2) | Arêtes `A_LU`, `A_REPONDU`, `A_OBSERVE`, `A_VU_PORTER` |
| Exposition mesurable | Une perception de l'agent est écrite au pas de sa décision. Sinon l'exposition est **inconnue** (None), et non « absente » | `Projection.perceptions` |
| Adoption | La décision **valide** prend la valeur alors que la décision valide précédente ne l'avait pas. Une décision en incident est une valeur manquante | `decision.v1/v2` |
| Attribution | Le moteur à règles cite lui-même un contenu portant la valeur | `SOURCE_DECLAREE` |
| Association | P(adoption \| exposée) − P(adoption \| non exposée), sur les décisions où l'exposition est mesurable ; bootstrap **par agent** | `association()` |
| Causalité | Seulement par contraste expérimental | `PROTOCOLE_EXPERIMENTAL.md` |

**Le sens porté par un contenu :**
- **en v2**, c'est la catégorie écrite ;
- **en v1**, la publication n'a pas de catégorie, alors on prend celle que l'auteur a **déclarée** à sa décision du même pas. Cette jointure est marquée `categorie_auteur`, et le texte lui-même n'est jamais interprété.

## 3. Les phénomènes

### A. Diffusion — `diffusion(projection, valeur)`
- **Données** : expositions, adoptions, sources déclarées.
- **Mesures** :
  - agents exposés et adoptions, réparties en exposées, attribuées, sans exposition et non mesurables ;
  - profondeur de cascade, de deux façons : par **attribution** (chemins déclarés par le moteur) et par **exposition** (borne haute, peu informative quand presque tout le monde est exposé) ;
  - délai médian entre la première exposition et l'adoption ;
  - adoptions par jour et jour de mi-diffusion.
- **Validé sur** la chaîne (profondeur 4, chemins a→b→c→d→e) et l'étoile (profondeur 1, 6 chemins depuis le centre).
- **Limite** : la profondeur par exposition compte des chemins possibles, pas des transmissions.

### B. Influence sociale — `association(projection, valeur)`
- **Mesure** : la différence de probabilité d'adoption entre décisions exposées et non exposées, avec un intervalle à 95 % par bootstrap des agents. La sortie dit elle-même : « association temporelle… pas un effet causal ».
- **Facteurs de confusion connus** :
  - l'homophilie (on voit surtout son groupe) ;
  - l'exposition commune au campus ;
  - le profil de l'agent ;
  - le temps (début ou déclin de la mode).
- **Contrôle positif sur données réelles.** Chez les agents à règles v2, le terme E du score **est** l'exposition. L'association doit donc être positive, et elle l’est dans les 15 runs (moyenne par taille de +0,10 à +0,12 ; intervalle à 95 % hors de 0 dans 13 runs).

### C. Polarisation — `polarisation(projection)`, `divergence_nulle(...)`
Le sens est **nominal**, six catégories sans axe : il n'y a donc ni score gauche-droite, ni score composite inventé. Variables vérifiées disponibles : le sens déclaré, le groupe, les interactions.

Mesures, par jour :
- **Divergence de Jensen-Shannon** moyenne entre les répartitions des sens des groupes, en bits, de 0 à 1. Elle est **toujours comparée au hasard**, en permutant les agents entre groupes : elle est biaisée vers le haut pour de petits groupes.
- **Assortativité du sens**, sur `CONNAIT` s'il existe, sinon sur les interactions du jour, avec une permutation des étiquettes.
- **Indice E-I de Krackhardt**, pour les groupes et pour le sens.

Validé sur deux groupes aux sens disjoints : divergence 1, assortativité 11/13, E-I −11/13.

### D. Rumeurs — `propagation_depuis(projection, contenu, valeur, fenetre_jours)`
Mesures :
- lecteurs par niveau ;
- **reprises**, c'est-à-dire un contenu ultérieur d'un agent exposé portant la même catégorie ;
- profondeur et délais ;
- adoptions après exposition, avec leur délai et une fenêtre facultative.

Validé sur la rumeur synthétique :
- 3 exposés, sur 2 niveaux, et 1 reprise ;
- b lit sans adopter ;
- d adopte sans exposition et reste hors de la cascade ;
- une adoption tardive est écartée par la fenêtre.

**Non mesurables :**
- la croyance, puisqu'une lecture n'est pas une adhésion ;
- les corrections et démentis, faute de champ ;
- la vérité d'une information.

Pour une injection, l'analyste choisit la catégorie visée. C'est une interprétation, passée en paramètre.

### E. Coopération et rivalité — `repulsions_declarees(projection)`
Le contrat ne donne **aucune valence** aux interactions : rien ne dit qu'un message est un accord ou une hostilité. Seule la rivalité est observable, et dans un cas précis : un abandon du ruban pour « ringard » dont le moteur cite comme source un porteur d'un groupe d'**affinité négative** pour le décideur. Ce cas sépare trois choses :
- le comportement observé : l'abandon ;
- le mécanisme : la source citée ;
- l'interprétation : la rivalité.

La coopération n'est pas observable.

### F. Communautés — `communautes(projection, types)`
Mesures :
- communautés par fenêtre et leur suivi (naissance, scission, fusion, disparition, stabilité) ;
- comparaison aux groupes déclarés (NMI, ARI) ;
- agents de liaison (participation ≥ 0,5).

Validé sur la fragmentation (une scission) et sur les deux communautés (NMI = ARI = 1).

## 4. Garde-fous vérifiés par les tests

- Une décision en incident ne crée pas d'adoption.
- Un agent sans perception écrite n'est pas compté « non exposé ».
- Un réseau vide ne produit aucune adoption ni exposition.
- Aucune sortie n'emploie « cause par », « influence prouvée », « démontré » ni « a provoqué ».
