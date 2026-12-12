# Phase 5 : transformation, évolution et déclin. Définitions des indicateurs

**Statut.** Ces définitions ont été écrites **avant** le code de `transformation.py`, qui les applique. Les tests synthétiques et le plancher A/A ont conduit à trois révisions, datées et justifiées au § 9. Les résultats des tests et la validation sont dans [VALIDATION_P5.md](VALIDATION_P5.md).

**Principe.** Le module ne fait qu'**analyser**. Il lit la projection de la Phase 4 (`graphe_social.projeter_journal`), réutilise sans les modifier `reseaux` et `phenomenes`, et n'écrit que le fichier de sortie qu'on lui demande. Il ne touche ni au moteur ni aux journaux. Il ne contient ni embeddings ni modèle.

## 0. Ce que les données permettent, et ce qu'elles ne permettent pas

| Phénomène demandé | Mesurable ? | Pourquoi |
|---|---|---|
| Évolution des catégories de sens | **Oui** | `decision.*` donne la catégorie déclarée (six catégories) |
| Transformation d'une information | **Oui, comme changement de catégorie** | Une source citée a une catégorie ; la décision qui la cite en a une autre ou la même |
| Diffusion, reprises, disparition d'une information | **Oui** | `decision.v2.sources` (attribution par le moteur) ; `SOURCE_DECLAREE` |
| Communautés d'interactions : naissance, fusion, scission, disparition, taille, cohésion | **Oui** | Graphe des interactions **par fenêtre** (qui a lu, écrit à ou vu qui) |
| Mobilité des agents | **Oui, entre communautés d'interactions seulement** | Les **groupes sont fixes** pendant un run |
| Évolution de la topologie du réseau social | **Non** | `reseau.v1` est **statique** pendant un run. Seules les **interactions** changent |
| Arrivée et départ d'agents | **Non** | La population est fixe |
| Déformation textuelle d'une information | **Non** (hors périmètre) | Les six catégories sont la seule sémantique fiable. En v2, les textes sont des gabarits ; une similarité de textes ne dirait pas un accord. Pas d'embeddings |
| Persistance dans les mémoires individuelles | **Partiellement, en v1 seulement**, et non implémenté ici | Seuls les prompts LLM v1 portent des souvenirs (`perception.v1.souvenirs`). En v2, aucun prompt |
| Causalité d'une interaction sur une adoption | **Non** | Association temporelle et attribution du moteur seulement ; la causalité demande une expérience (Q1, Q2) |

**Propre au moteur v2 :** les observations sont **tirées au hasard** dans le groupe (2 ou 3 personnes par jour, `monde_v2.py`). Une partie de la variation des structures d'interaction d'un jour à l'autre est donc du **bruit d'échantillonnage**, pas une transformation sociale. La validation mesure ce plancher sur les journaux A/A (§ VALIDATION).

## 1. Conventions communes

- **Temps.** Jour d = `t_sim // 1440` (J01 = jour 0). Une fenêtre de largeur L commence au jour j et couvre [j·1440, (j+L)·1440). Par défaut, L = 1.
- **État d'un agent à la fin du jour d** : sa dernière décision **valide** de `t_sim` < (d+1)·1440 (`phenomenes.etat_au`). Sans décision valide, il n'a pas d'état (`None`), et il est exclu, pas compté comme « aucun sens ».
- **Interactions** : arêtes observées de la projection, `A_LU`, `A_ENVOYE`, `A_REPONDU`, `A_OBSERVE`, `A_VU_PORTER`, toutes par défaut. Un paramètre `types` choisit un sous-ensemble.
  - Le graphe d'une fenêtre est non orienté pour les structures, orienté (de → vers, sens de l'influence) pour la concentration.
  - Le poids est le nombre d'interactions.
- **Déterminisme.** Toute itération est triée, Louvain est déterministe (`reseaux.louvain`), et les seuls tirages au hasard (modèle nul de divergence) ont une graine. Mêmes données et mêmes paramètres donnent la même sortie, à l'octet.
- **Valeurs manquantes.** `None` quand une quantité n'est pas définie (aucun agent, aucune arête, aucune adoption). Jamais 0 à la place.
- **Seuils.** Les seuils des **signaux** (§7) sont des paramètres déclarés (`SEUILS`), fixés ici, avant les tests. Ce sont des conventions de lecture, pas des tests statistiques.

## 2. Catégories de sens (A)

Pour chaque jour d :

| Indicateur | Définition |
|---|---|
| `repartition` | Nombre d'agents par catégorie (états à la fin de d) |
| `entropie` | H = −Σ p_c log₂ p_c sur les catégories présentes (bits ; 0 = tous pareils ; au plus log₂ 6 ≈ 2,585) |
| `part_dominante`, `dominante` | Plus grande part et sa catégorie (égalité : ordre alphabétique) |
| `js_veille` | Divergence de Jensen-Shannon (bits) entre la répartition de d et celle de d − 1 |
| `taux_changement` | Part des agents, avec un état à d − 1 et à d, dont la catégorie a changé |
| `divergence_groupes` | Moyenne des JS entre paires de groupes d'au moins 2 agents (comme la Phase 4) |
| `entropie_intra_groupe` | Moyenne, sur les groupes d'au moins 2 agents, de l'entropie de chaque groupe |

**Épisodes.** Pour chaque agent, suite maximale de décisions valides consécutives de même catégorie :
- (agent, catégorie, jour de début, jour de fin, durée en jours = fin − début + 1, catégorie suivante ou `None` si l'épisode dure jusqu'à la fin) ;
- jour de fin : la veille de la décision qui change de catégorie ; pour un épisode en cours, le dernier jour du run ;
- **abandon** d'une catégorie : épisode suivi d'une autre catégorie ;
- **persistance** d'une catégorie : durée médiane de ses épisodes **terminés** (les épisodes encore en cours sont comptés à part, car leur durée n'est qu'une borne basse) ;
- **matrice de transitions** : nombre de passages de c vers c′ ≠ c.

**Vie d'une catégorie dans la population** : premier et dernier jour où au moins un agent la tient ; **disparue** si elle a été tenue puis n'est plus tenue par personne au dernier jour.

## 3. Information (B)

Une **transmission** est une arête `SOURCE_DECLAREE` dont la source est un **contenu** (genre `message` ou `publication`) avec une catégorie : (t, émetteur, décideur, id du contenu, catégorie du contenu, catégorie de la décision).
- Les observations n'ont pas de catégorie : elles ne sont jamais des transmissions (même convention que l'additif A1).
- En v2, l'attribution est écrite par le moteur à règles. En v1, elle est déclarée par le modèle (champ `declarant`) et doit se lire avec prudence.

| Indicateur | Définition |
|---|---|
| `fidelite` | Part des transmissions où catégorie de la décision = catégorie du contenu |
| `natures` | Chaque transmission est **fidèle** (mêmes catégories), **appui du sens perçu** (les catégories diffèrent, mais celle du contenu égale le `sens_percu` de la décision) ou **changement** (elle diffère des deux). Révision 3, § 9 |
| `part_changements` | Part des transmissions de nature « changement ». `None` si le sens perçu n'est pas connu (projection seule, sans le flux) |
| `transformations` | Transmissions où elles diffèrent, comptées par couple (catégorie du contenu → catégorie de la décision) |
| `part_intergroupe` | Part des transmissions entre deux agents de groupes différents (groupes fixes) |
| `part_intercommunautes` | Part des transmissions entre deux agents de communautés d'interactions différentes, celles de la fenêtre de la transmission |

**Trajectoire d'une information** (`trajectoire_information(contenu)`) :
- **niveau 1** : les décideurs qui citent ce contenu ;
- **niveau k + 1** : les décideurs qui citent un contenu émis par un décideur de niveau k **après** sa décision de niveau k. On ne remonte jamais le temps, et chaque agent n'est atteint qu'une fois, au plus petit niveau.

Elle rend :
- la portée (agents atteints) et la profondeur (niveau maximal) ;
- les catégories adoptées à chaque niveau et le nombre de **transformations** le long du chemin (une catégorie adoptée ≠ celle du contenu cité) ; parmi elles, les `changements_hors_sens_percu` (révision 3) ;
- le premier et le dernier jour.

L'information est **interrompue** si sa dernière transmission précède la fin du run de plus de `fenetre_jours` (3 par défaut, la fenêtre de perception du moteur). Elle est **active** sinon.

**Limite :** relier une décision au contenu que l'agent émet ensuite est une **succession temporelle** (le même agent, plus tard), pas une preuve que le second contenu reprend le premier.

## 4. Structures d'interaction (C)

Pour chaque fenêtre :

| Indicateur | Définition |
|---|---|
| `activite` | Nombre total d'interactions (somme des poids) |
| `agents_actifs`, `part_isoles` | Agents avec au moins une interaction ; part des agents de la population sans aucune |
| `aretes`, `densite` | Paires distinctes qui interagissent ; densité non orientée sur **tous** les agents |
| `composantes`, `part_geante` | Composantes connexes des agents actifs ; taille de la plus grande / nombre d'agents de la population. `None` pour une fenêtre sans interaction (révision 1) |
| `modularite`, `communautes` | Louvain ; nombre de communautés d'au moins 2 agents |
| `cohesion_interne` | Moyenne, sur les communautés d'au moins 2 agents, de leur densité interne (paires internes qui interagissent / paires internes possibles) |
| `conductance` | Moyenne de cut(C) / min(vol(C), vol(reste)) (poids non orientés ; 0 = communauté fermée) |
| `gini_influence` | Coefficient de Gini des poids **sortants** (de → vers) sur tous les agents (0 = égal, proche de 1 = concentré) |
| `persistance_relations` | Jaccard entre les paires de la fenêtre et celles de la précédente |

**Suivi des communautés avec identifiants.**
- Deux communautés de fenêtres consécutives sont **liées** si leur Jaccard sur les membres atteint au moins `seuil_suivi` (0,3, comme `reseaux.suivre_communautes`).
- Communauté nouvelle sans lien : **naissance**, nouvel identifiant.
- Lien 1 ↔ 1 : **continuation**, l'identifiant est **conservé**.
- Plusieurs → une : **fusion**, nouvel identifiant, parents notés.
- Une → plusieurs : **scission**, nouveaux identifiants, parent noté.
- Sans successeur : **disparition**.
- Une communauté n'est **jamais** supposée garder son identité à travers une fusion ou une scission.
- Chaque identifiant a une trajectoire : (fenêtre, taille, cohésion interne).

**Mobilité** : part des agents présents dans une communauté suivie aux deux fenêtres, dont l'identifiant de communauté change entre ces fenêtres (continuations seulement : un changement dû à une fusion ou une scission n'est pas une mobilité).

**Relations** : pour chaque paire, les fenêtres où elle interagit, la première et la dernière, la durée de la plus longue présence consécutive. Une relation **perdue** est active dans le premier tiers des fenêtres et absente du dernier tiers.

## 5. Stabilité et déclin (D)

Chaque indicateur de §4 est résumé par :
- sa **pente de Theil-Sen** (médiane des pentes entre toutes les paires de fenêtres) ;
- la **différence** entre la moyenne du dernier tiers et celle du premier tiers des fenêtres.

Ils sont rapportés **séparément**. **Aucun score unique de « déclin »** n'est calculé.

**Une baisse d'activité n'est pas un déclin social.** Le signal `baisse_activite` et le signal `declin_structurel` sont distincts :
- `declin_structurel` s'appuie seulement sur des quantités qui ne baissent pas mécaniquement avec le nombre d'interactions : part géante, part d'isolés, cohésion interne, persistance des relations ;
- une baisse d'activité avec une structure intacte est rapportée comme **`baisse_activite_seule`**.

**Instabilité des communautés** : moyenne de 1 − ARI entre partitions de fenêtres consécutives, plus le nombre d'événements de suivi hors continuation.

## 6. Trajectoires (E)

Toutes sont calculées depuis la même projection, par fenêtre :
- **agent** : catégorie, port, interactions entrantes et sortantes, communauté suivie, isolé ou non ;
- **groupe** : répartition, entropie, part des interactions internes au groupe ;
- **communauté** : trajectoire de son identifiant (§4) ;
- **information** : §3 ;
- **relation** : §4 ;
- **phénomène** : la série de n'importe quel indicateur.

**Comparaison de périodes d'un même run** : moyennes de deux intervalles de fenêtres et leur différence, **descriptives**. Les fenêtres d'un même run ne sont pas indépendantes (autocorrélation) : aucun test n'est fait entre périodes d'un run. L'inférence se fait **entre runs**, avec `statistiques.py`.

## 7. Signaux et leurs seuils (`SEUILS`)

Un signal est une lecture conventionnelle, **pas un test** et pas une validation. Il compare le premier tiers et le dernier tiers des jours ou des fenêtres (au moins 3 points, sinon `None`).

| Signal | Condition (tous les seuils sont des paramètres) |
|---|---|
| `convergence` | Entropie (fin − début) ≤ −0,5 bit **et** part dominante finale ≥ 0,6 |
| `divergence_sens` | Entropie (fin − début) ≥ +0,5 bit |
| `polarisation` | Excès de divergence entre groupes sur le hasard (`phenomenes.divergence_nulle`, graine fixée) au dernier jour ≥ 0,2 **et** augmentation de la divergence brute entre groupes ≥ 0,3 bit **et** entropie intra-groupe finale ≤ entropie globale finale − 0,3 bit |
| `rupture` | Au moins un jour où `js_veille` ≥ 0,3 bit (jours listés) |
| `baisse_activite` | Activité moyenne (fin) ≤ 0,7 × activité moyenne (début). Non défini si l'activité du début est nulle (révision 2) |
| `fragmentation` | Part géante (fin − début) ≤ −0,2 **ou** composantes des actifs (fin) ≥ composantes (début) + 1, en moyenne |
| `hausse_isolement` | Part d'isolés (fin − début) ≥ +0,2 |
| `perte_cohesion` | Cohésion interne (fin − début) ≤ −0,2 |
| `declin_structurel` | `fragmentation` **ou** `hausse_isolement` **ou** `perte_cohesion` |
| `baisse_activite_seule` | `baisse_activite` **et non** `declin_structurel` |

## 8. Ce qui n'est pas fait, volontairement

- **Pas d'embeddings ni de similarité de textes** (décision du 12/12) : le besoin n'est pas démontré, les textes v2 sont des gabarits, et un accord se lit sur les catégories.
- **Pas de mobilité entre groupes, ni de topologie dynamique** : elles n'existent pas dans le modèle.
- **Pas de persistance mémorielle** (souvenirs v1) : elle serait possible sur les 44 runs LLM, mais n'entre pas dans le périmètre décidé.
- **Pas de causalité.**

## 9. Révisions après les tests (12/12/2026)

Les trois révisions ci-dessous viennent de cas **synthétiques** dont la réponse était connue d'avance, et d'une vérification sur les événements bruts. Aucune ne déplace un seuil pour obtenir un résultat voulu sur des runs réels. Aucun seuil du § 7 n'a changé.

1. **Fenêtre sans interaction : forme du réseau non définie.**
   - Constat : dans le scénario « rumeur », la première fenêtre n'a aucune interaction. Passer de 0 composante (fenêtre vide) à 1 déclenchait `fragmentation`. Or c'est une émergence, pas une fragmentation.
   - Correction : `composantes` et `part_geante` valent `None` quand la fenêtre n'a aucune arête. `part_isoles` reste défini, et vaut 1.
2. **Pas de baisse sans activité initiale.**
   - Constat : dans le contrôle négatif N4 (aucune interaction du début à la fin), la comparaison 0 ≤ 0,7 × 0 rendait `baisse_activite` vrai.
   - Correction : le signal est non défini quand l'activité du premier tiers est nulle.
3. **Distinguer l'appui du sens perçu d'une transformation.**
   - Constat : sur les 60 journaux A/A, 13 164 transmissions sur 19 363 avaient une catégorie de décision différente de celle du contenu cité. Mais 13 159 d'entre elles (99,96 %) citent un contenu dont la catégorie est le **`sens_percu`** de la décision. En v2, `decision.v2.sources` cite les sources du sens perçu comme celles du sens personnel : c'est la limite déjà notée dans `phenomenes._soutient`. Compter ces cas comme des transformations aurait fabriqué un phénomène qui n'existe pas.
   - Correction : chaque transmission reçoit une `nature` (§ 3). Le sens perçu n'est pas dans la projection (`graphe_social.py`, gelé, non modifié) : `analyser_journal` et `analyser_evenements` le lisent dans le flux. Avec la projection seule, la nature est « inconnue ».
   - L'indicateur `fidelite` et le compte `transformations` restent calculés comme définis au départ, pour la traçabilité.
