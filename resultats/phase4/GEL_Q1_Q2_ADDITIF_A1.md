# Additif A1 au gel des expériences Q1 et Q2 (12 décembre 2026)

Gel d'origine : [GEL_Q1_Q2.md](GEL_Q1_Q2.md) (9/12/2026), **non modifié**. Protocole : `documentation/phase4/PROTOCOLE_EXPERIMENTAL.md`, **non modifié** (fichier gelé). Origine : anomalie A1 de `documentation/phase4/VERIFICATION_P4.md`. Décision de l'étudiante du 12/12 : **option C**.

**Cet additif est écrit avant tout run de Q1 ou de Q2.** `runs/p4_exp/` n'existe pas. Les 16 empreintes du gel d'origine ont été recalculées le 12/12 : elles sont identiques (§6).

## 1. Ce qui change, et ce qui ne change pas

| | Avant l'additif | Après |
|---|---|---|
| Primaires de Q2 | `ringard_profondeur_attribuee`, `ringard_jour_mi_diffusion`, `ringard_adoptions` | **Inchangées.** Même définition, même code (`phenomenes.py`, gelé), même Holm sur ces trois seules mesures |
| Primaires de Q1 | Inchangées | Inchangées |
| Secondaires de Q2 | Toutes les autres mesures, rapportées sans test confirmatoire | Idem, **plus une secondaire déclarée d'avance** : `ringard_profondeur_contenus` |
| Fichiers gelés | 16 | Les mêmes 16, non modifiés. La secondaire est calculée par un **nouveau** fichier |

**La secondaire ne remplace jamais la primaire.** Elle ne sert ni à choisir une conclusion, ni à corriger la primaire après coup.

## 2. Les deux mesures

**Primaire (gelée) : propagation au sens large.** `ringard_profondeur_attribuee` est la profondeur maximale de la cascade de « ringard » attribuée par le moteur à règles. Les **parents** d'une adoption sont les émetteurs de toutes ses sources soutenantes (`phenomenes._soutient`) :
- les messages et publications dont la catégorie est « ringard » ;
- **et toutes les observations** citées par la décision (règle 3 du moteur : les porteurs repoussoirs).

**Secondaire (additif A1) : transmission de contenus.** `ringard_profondeur_contenus` se calcule de la même façon, mais les parents sont **seulement** les émetteurs de messages et de publications de catégorie « ringard ». Une observation n'ouvre pas de lien.

**Différence de fond.** Un message ou une publication **transmet un sens** : son auteur dit « ringard ». Une observation transmet **un fait** : on voit quelqu'un porter le ruban, et son sens est invisible (`ephemere/monde_v2.py`). L'observation peut légitimement faire adopter « ringard » (rejet d'un groupe repoussoir), mais la personne observée n'a rien transmis de « ringard ». Suivre la chaîne à travers elle revient à rattacher l'adoption à la dernière adoption de « ringard » de cette personne, sans rapport avec ce qu'on a vu d'elle.

- La primaire mesure donc une **propagation au sens large** : tout ce que le moteur cite.
- La secondaire mesure une **transmission de contenus**.

**Justification.** La manipulation de Q2 coupe le canal public, c'est-à-dire des **contenus**. La part des cascades qui passe par des observations n'est pas touchée par la manipulation : dans la primaire, elle dilue un éventuel effet. La secondaire permet de lire la transmission elle-même. Elle reste **secondaire**, parce qu'elle est définie après la vérification de l'A/A : la déclarer primaire maintenant serait un choix fait après avoir vu des données, même d'A/A.

## 3. Mode de calcul

Fichier : `profondeur_contenus.py` (nouveau, non gelé, empreinte au §6). Il **réutilise sans le modifier** le code gelé.

1. **Projection** : `graphe_social.projeter_journal(journal)`.
2. **Adoptions** : `phenomenes.adoptions(proj, "ringard", 3)`, comme la primaire.
3. **Parents.** Pour chaque adoption, on prend les arêtes `SOURCE_DECLAREE` de la décision qui soutiennent « ringard » (`phenomenes._soutient`), et l'on ne garde que celles de genre `message` ou `publication`. Les parents sont leurs émetteurs.
4. **Profondeur** : `phenomenes._profondeurs`, la même règle que la primaire. La profondeur d'une adoption vaut 1 + celle de la dernière adoption antérieure du parent, ou 0 si le parent n'en a pas ; on prend le maximum sur les parents. La mesure d'un run est le maximum sur ses adoptions, 0 sans adoption.
5. **Test.** C'est une mesure secondaire : on rapporte la **p brute seulement**, sans Holm et sans conclusion confirmatoire. Elle est calculée par la permutation de la différence des moyennes (`statistiques.permutation_independante`, 9 999 permutations, graine 0), avec g de Hedges et δ de Cliff, entre `temoin` et `public_coupe`.
6. **Commande, après les runs de Q2 seulement :** `python3 profondeur_contenus.py --question Q2`. Elle refuse de tourner si les contrôles de manipulation du plan gelé échouent (`experiences_phase4.verifier`), et écrit `resultats/phase4/q2_additif_a1.json` sans jamais écraser.

## 4. Conventions déclarées

Elles valent pour la primaire **et** la secondaire. Ce sont celles du code gelé : elles ne sont pas changées, seulement écrites.

- **La première décision valide d'un agent n'est jamais une adoption de sens.** Le sens n'a pas d'état initial connu (`population.v2` ne donne que le port du ruban). Un agent dont la toute première décision est « ringard » n'est donc pas compté. Cette convention vaut pour `ringard_adoptions`, `ringard_jour_mi_diffusion`, les profondeurs et toutes les parts d'adoptions (anomalie A4 de la vérification).
- **Seules les décisions valides comptent.** Une décision en incident est une valeur manquante, pas un changement d'état.
- **Une source citée mais introuvable** (ni vue par l'agent, ni publiée) n'ouvre aucun lien. Il y en a 0 dans les 60 journaux A/A.

## 5. Contrôles de validité, faits avant tout run

Ils portent sur les 60 journaux A/A existants (`runs/p4_aa/`), lus sans être modifiés (SHA-256 vérifiés avant et après). Sortie : `resultats/phase4/additif_a1_aa.json`. La définition n'a pas été ajustée aux résultats : elle a été écrite et testée sur cas synthétiques **avant** ce calcul.

| Contrôle | Résultat |
|---|---|
| Cas synthétiques (`tests/test_profondeur_contenus.py`, 11 vérifications) | Chaîne de messages : secondaire = primaire = 4. Observation seule : primaire 1, secondaire 0. Cas mixte calculé à la main : primaire 3, secondaire 2 |
| Primaire recalculée par le module = primaire enregistrée dans l'A/A | 60/60 |
| Secondaire ≤ primaire (attendu par construction) | 60/60 |
| Recalcul indépendant depuis les événements bruts (`tests/croisement_indicateurs_q1q2.py`) | **60/60 identiques** (600 comparaisons au total, 0 écart) |
| Distribution dans le témoin | Moyenne **4,45**, écart-type 1,93, de 0 à 8 (primaire sur les mêmes runs : 5,72) |
| Les deux mesures diffèrent | Dans 53 runs sur 60 |
| Part des adoptions attribuées par observations seules | 18,3 % en moyenne (de 0 à 100 %, sur 57 runs avec au moins une adoption attribuée) |
| A/A pairs contre impairs | p = 0,69 ; g = −0,12 |
| 200 partages au hasard | Faux positifs **3,5 %** ; |g| au 95e centile 0,51 |
| Effet minimal détectable, indicatif (α = 0,05 sans correction, puissance 0,8, 30 contre 30) | g = 0,72, soit **1,4** niveau de profondeur |

## 6. Empreintes (SHA-256)

**Gel d'origine.** Les 16 fichiers de `GEL_Q1_Q2.md` sont recalculés le 12/12 : **16 identiques**. Le manifeste lui-même n'est pas modifié : `resultats/phase4/GEL_Q1_Q2.md` = `0ed4d25940bcfa10d273910b7876eedeebf4b532d65f81bbd0d5d8c0742bb530`.

**Fichiers de l'additif :**

| Fichier | SHA-256 |
|---|---|
| `profondeur_contenus.py` | `7162aab2c7293d9b4315280b4329d7142194f795d0a5fa86a4d24afcc39ab7e2` |
| `tests/test_profondeur_contenus.py` | `91862b815264764c5327494c3bc957b9c5927076b4c7f801af372042f92d1da5` |
| `resultats/phase4/additif_a1_aa.json` | `d7b6cfe8ca29659818679d1b6be2130fbb5e98e8e8f501176ad9466f44b9d58b` |
| `tests/croisement_indicateurs_q1q2.py` (contrôle indépendant, facultatif) | `cecf4bf304e7f1637e82cc3e1ae032ec17b609774649441bfc1fcea691033a86` |

Avant les runs de Q2, ces empreintes doivent être identiques. Si l'une change, il faut un nouvel additif daté, écrit avant de lire le moindre résultat.

## 7. Limites connues

- **Secondaire, donc exploratoire.** Une différence observée sur elle seule ne permet pas de conclure à un effet de la manipulation : elle n'a ni contrôle de multiplicité ni statut confirmatoire.
- **Les deux profondeurs restent une attribution du moteur** (`decision.v2.sources`), pas une inférence. Elles mêlent les sources du sens perçu et du sens personnel (limite déjà déclarée au gel).
- **La secondaire ignore les adoptions par observation**, qui sont pourtant un vrai mécanisme du modèle (règle 3). Elle mesure moins de choses que la primaire, pas une version « plus vraie ».
- **Un maximum par run** est sensible à une seule longue chaîne, comme la primaire.
- **L'A/A** ne porte que sur le témoin, comme celui du gel.

## 8. Erratum, sans effet sur le plan

Le taux moyen de faux positifs de l'A/A final écrit dans le protocole et dans le gel d'origine (« 3,6 % ») moyenne aussi 8 mesures constantes ou presque jamais définies. Sur les 35 mesures informatives, il vaut **4,37 %** (de 1,5 % à 6,5 %). Aucune conclusion ni aucun paramètre ne change (anomalie A2 de la vérification).
