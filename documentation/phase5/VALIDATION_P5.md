# Phase 5 : rapport de validation (12/12/2026)

**Objet.** Valider techniquement `transformation.py`, le module de mesure de la transformation, de l'évolution et du déclin. Les indicateurs sont définis dans [INDICATEURS_P5.md](INDICATEURS_P5.md), écrit avant le code.

**Verdict.** **Validé techniquement, avec les limites du § 7.**
- Les 10 scénarios et les 8 contrôles donnent les valeurs fixées à la main.
- Les tests détectent les 6 défauts réintroduits volontairement (§ 4).
- Le module concorde avec le code gelé qu'il réutilise (§ 5).
- Les données, le gel et le moteur sont intacts (§ 8).

Ce verdict porte sur la **mesure**, pas sur un résultat scientifique : aucune expérience n'a été lancée et aucun run n'a été créé.

## 1. Livrables

| Fichier | Rôle |
|---|---|
| `transformation.py` | Module d'analyse seule, en 5 parties : sens, information, structures, stabilité et déclin, trajectoires. Il a aussi une interface en ligne de commande, `--sortie` en création exclusive |
| `tests/synthetiques_phase5.py` | 10 scénarios et 8 contrôles, valeurs attendues écrites à la main |
| `tests/test_transformation.py` | 63 vérifications |
| `tests/plancher_aa_p5.py` | Plancher des indicateurs sur les 60 journaux A/A, en lecture seule |
| `resultats/phase5/plancher_aa_p5.json` | Résultat du plancher |
| `resultats/phase5/comparaison_phase2_apres_p5.txt` | Non-régression de la Phase 2 après P5 |
| `documentation/phase5/INDICATEURS_P5.md` | Définitions, mesurable et non mesurable, seuils, révisions datées |

**Réutilisé sans modification :**
- `graphe_social` (la projection) ;
- `reseaux`, pour `Graphe`, `structure`, `louvain`, `comparer_partitions` et `bornes` ;
- `phenomenes`, pour `trajectoires`, `_js` et `divergence_nulle`.

Aucun de ces fichiers n'a été touché.

## 2. Mesurable et non mesurable

Le tableau complet est au § 0 d'INDICATEURS_P5.

**Mesurable :**
- l'évolution des six catégories de sens ;
- la transformation d'une information, lue comme un changement de catégorie ;
- la diffusion, les reprises et l'interruption d'une information ;
- les communautés d'interactions et leurs événements ;
- la cohésion et la fragmentation des interactions ;
- la stabilité et le déclin, chaque indicateur à part ;
- les trajectoires d'un agent, d'un groupe, d'une communauté, d'une relation et d'une information.

**Non mesurable dans ce modèle :**
- la mobilité entre groupes, qui sont fixes ;
- l'évolution du réseau déclaré, qui est statique ;
- les arrivées et les départs d'agents ;
- la déformation textuelle (pas d'embeddings, par décision) ;
- la causalité.

**Non implémenté :** la persistance mémorielle. Elle ne serait possible qu'en v1.

## 3. Scénarios et contrôles

Chaque attendu a été fixé à la main avant les assertions. Tous sont obtenus.

| # | Scénario | Ce qui est vérifié |
|---|---|---|
| 1 | Communauté stable | Deux communautés à chaque fenêtre, identifiants C0 et C1 conservés, instabilité et mobilité nulles, ni déclin ni baisse |
| 2 | Fusion | 2 → 1 communauté ; une fusion à la fenêtre 3, parents C0 et C1, nouvel identifiant C2 ; pas de mobilité comptée à travers la fusion ; pas de déclin |
| 3 | Fragmentation | Composantes 1 → 2, part géante 1 → 0,5 ; scission de C0 en deux identifiants nouveaux ; signaux fragmentation et déclin |
| 4 | Disparition progressive | C0 garde son identifiant de 8 à 3 membres, puis disparaît (fenêtre 6) ; isolés 0 → 1 ; hausse d'isolement, déclin |
| 5 | Rumeur propagée | Portée 4, profondeur 4, une adoption de `tendance` par niveau, fidélité 1, information active |
| 6 | Information transformée | tendance → ironie → ringard → ringard : fidélité 1/3, 2 changements (non expliqués par le sens perçu), 3 écarts à l'origine |
| 7 | Opinion convergente | Entropie log₂ 5 → 0, part dominante 1, signal convergence, **pas** de rupture (changement graduel) ; 8 abandons ; quatre catégories disparues |
| 8 | Polarisation | Divergence entre groupes 0 → 1 bit, entropie globale 1, intra-groupe 0, excès sur le hasard ≥ 0,2 : signal polarisation, pas de convergence |
| 9 | Agent isolé | Isolé dès la fenêtre 3 dans sa trajectoire, communauté C0 conservée ; **pas** de déclin collectif (1 agent sur 6) |
| 10 | Cascade interrompue | Portée 2, dernière reprise au jour 3, interrompue (7 jours sans reprise > fenêtre de 3) |

| Contrôle | Phénomène absent | Résultat |
|---|---|---|
| N1 | Bruit : 20 % des observations manquent au hasard, structure stable | Deux communautés, aucun événement de suivi, aucun signal |
| N2 | Activité divisée par 3, structure identique | `baisse_activite` vrai, `declin_structurel` faux, `baisse_activite_seule` vrai |
| N3 | Aucune transformation | 5 transmissions fidèles, aucun changement |
| N4 | Opinions stables, aucune interaction | Changement et JS nuls ; aucun signal de sens ; baisse d'activité **non définie** |
| N5 | Journal sans décision, puis flux vide | Séries vides, signaux non définis, aucune erreur |
| N6 | *Contrôle positif* : tout le monde change le même jour | Rupture au jour 4 seulement |
| N7 | Contenu émis **avant** que son auteur soit atteint | Il ne prolonge pas la cascade (portée 2, pas 3) |
| N8 | Source du sens perçu | Classée « appui du sens perçu », pas « changement » ; sans le flux, nature « inconnue » |

## 4. Les tests savent-ils échouer ?

Les assertions ont été écrites après la première exécution des scénarios. Pour vérifier qu'elles ne font pas que recopier la sortie, six défauts ont été réintroduits, chacun dans une copie de `transformation.py`. Le module réel n'a pas été touché.

| Défaut réintroduit | Détecté par |
|---|---|
| M1 : contenu cherché par `ref_seq` au lieu de `id_source` | Plantage (aucune information retrouvée) |
| M2 : baisse d'activité calculée depuis une activité nulle | N4 |
| M3 : identifiant perdu à chaque continuation | 8 vérifications |
| M4 : cascade qui remonte le temps | N7, ajouté parce que M4 passait d'abord inaperçu |
| M5 : part géante à 0 dans une fenêtre vide | N4 |
| M6 : première décision comptée comme un changement | Plantage |

## 5. Concordance avec le code gelé

- **Graphes par fenêtre** identiques à `reseaux.graphe_agents`, sur les 18 cas.
- **Comptes d'événements de suivi** (naissance, fusion, scission, disparition, continuation) identiques à `reseaux.suivre_communautes`, sur les 18 cas.

Le suivi avec identifiants de `transformation.py` n'ajoute donc que les identifiants et les parents. Il ne change pas la règle.

## 6. Plancher sur les 60 journaux A/A (lecture seule)

Les journaux viennent de `runs/p4_aa/` : une seule condition, aucune manipulation, 50 agents, 25 jours. Leurs empreintes sont vérifiées avant et après la lecture. Le calcul prend 10 s.

### 6.1 Signaux

| Signal | Runs où il est vrai | Lecture |
|---|---|---|
| Déclin structurel, fragmentation, hausse d'isolement, perte de cohésion | 0 / 60 | Aucun faux positif |
| Baisse d'activité (et baisse seule) | 0 / 60 | L'activité **augmente** en moyenne de 33 % entre le premier et le dernier tiers |
| Rupture | 0 / 60 | JS maximal entre deux jours : 0,041 en moyenne, 0,135 au plus (seuil 0,3) |
| Convergence | 0 / 60 | |
| **Divergence des sens** | **12 / 60** | Dynamique propre au moteur : l'entropie passe de 0,77 à 1,06 bit en moyenne, à partir d'un départ très concentré. Ce n'est pas un faux positif de la mesure, mais un signal à lire **contre ce taux de base** |
| **Polarisation** | **2 / 60** | g916 (excès 0,42) et g926 (excès 0,27), p = 0,005 : de vraies séparations entre groupes, apparues **spontanément**. Taux de base de 3,3 % |

### 6.2 Structures

Ces valeurs donnent le niveau de **bruit d'échantillonnage** des observations tirées au hasard par le moteur v2 :
- environ 5,6 communautés par jour ;
- instabilité (1 − ARI) moyenne de 0,14 entre deux jours consécutifs ;
- mobilité de 0,047 ;
- persistance des relations (Jaccard) de 0,48 ;
- sur 1 440 transitions, 442 événements hors continuation : 132 fusions, 121 scissions, 98 naissances, 91 disparitions.

**Une fusion ou une scission isolée dans un run v2 ne se lit donc pas comme une transformation sociale.**

### 6.3 Information : résultat important

- La fidélité moyenne est de 0,34. Mais 66 % des transmissions sont des **appuis du sens perçu**.
- Les vrais changements ne représentent que **0,02 %** des transmissions, et 0,28 % des informations en contiennent au moins un.
- **En v2, une information n'est presque jamais transformée :** elle est reprise telle quelle, ou elle sert à percevoir l'ambiance. Le phénomène « information qui se transforme » est mesurable, mais à peu près absent du moteur à règles.
- C'est ce constat qui a conduit à la révision 3 (INDICATEURS_P5 § 9).

Autres valeurs :
- 71 % des contenus ne sont jamais repris ;
- la profondeur maximale d'une information est de 3,6 en moyenne (de 2 à 6) ;
- 59 % des informations reprises sont interrompues ;
- 73 % des transmissions franchissent un groupe, 74 % une communauté d'interactions.

## 7. Limites d'interprétation et faux positifs connus

1. **Très petits réseaux.** Dans le scénario 6 (4 agents, un message par jour), un seul lien de moins fait passer la part géante de 0,75 à 0,5, ce qui déclenche « fragmentation » et « déclin structurel ». Aucun seuil n'a été ajouté pour l'éviter. Les signaux de structure ne se lisent pas sous une dizaine d'agents actifs.
2. **Le signal n'est pas un test.** Il compare des tiers d'un même run, dont les fenêtres sont autocorrélées. L'inférence se fait **entre runs**, avec `statistiques.py`. `comparer_periodes` est marqué « descriptif ».
3. **Taux de base.** En v2, `divergence_sens` (20 %) et `polarisation` (3,3 %) se déclenchent sans manipulation. Un effet ne se lit que contre ces taux, et entre conditions.
4. **Information.**
   - Le lien « décision, puis contenu émis ensuite par le même agent » est une succession temporelle, pas la preuve d'une reprise.
   - En v1, les sources sont déclarées par le modèle, et le `sens_percu` n'existe pas.
   - L'état « interrompue » dépend de la fin du run (censure).
5. **Fenêtres vides.** La forme du réseau y est non définie (`None`), sans valoir 0 (révision 1). Une communauté qui « disparaît » faute de toute interaction pendant une fenêtre renaît sous un nouvel identifiant.
6. **Poids des interactions.** Un message compte deux fois : à l'envoi (`A_ENVOYE`) et à la lecture le lendemain (`A_LU`). Les comparaisons d'activité se font donc entre runs du même moteur.
7. **Première décision.** Elle n'est jamais un changement, comme en Phase 4 : pas de taux de changement au premier jour, pas d'abandon compté.

## 8. Intégrité

| Contrôle | Résultat |
|---|---|
| Suite complète `tests/test_*.py` | **39 / 39** (dont `test_transformation` : 63 vérifications) |
| `reference_phase2.py --comparer` | **Aucune régression** |
| Gel Q1/Q2 | **16 / 16** empreintes identiques ; manifeste inchangé (`0ed4d259…b530`) |
| `runs/`, `resultats/f5/` | Aucun fichier créé, modifié ni supprimé ; aucun fichier de `runs/` postérieur au 10/12 |
| Moteur (`ephemere/`, `simuler.py`) | Non modifié |
| Git | Aucune opération |

Sur `runs/` : quatre tests existants, commités et non modifiés, changent la date du **répertoire** `runs/`, car ils y créent puis effacent des noms temporaires. Ce sont `test_journal`, `test_campus`, `test_coherence_v2` et `test_reference`, et `test_journal` le documente. Aucun résidu ne reste.

Les lignes « fichier du moteur modifié » du rapport de comparaison (`bus.py`, `contrat.py`, `simuler.py`) renvoient aux commits de la Phase 2, déjà validés. Ces fichiers sont identiques à HEAD.

**Empreintes des livrables (SHA-256) :**

| Fichier | SHA-256 |
|---|---|
| `transformation.py` | `6f890ce2be9ad1238473cc972b0d4284d8c1c6ea7f5297ccdca8cc1e70f3fb79` |
| `tests/synthetiques_phase5.py` | `b8ea2a5bf3a3aa5c76b117531beda743b33daa8a4a9b28a838d605793684351f` |
| `tests/test_transformation.py` | `677661894e8f5bda657f71c7cf32257556ca209000058dbdcb2c0d76b96b26b1` |
| `tests/plancher_aa_p5.py` | `38046efb6d9809720c54091917d839fb7e44d42622ecfa37cf15c75bf2fde325` |
| `resultats/phase5/plancher_aa_p5.json` | `7e2a32c9b3c75968d81630c18d04f07180287fdbad11ade82e0fe200a6c5f587` |
