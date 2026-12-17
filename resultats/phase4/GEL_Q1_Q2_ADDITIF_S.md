# Additif S au gel des expériences Q1 et Q2 (17 décembre 2026)

Gel d'origine : [GEL_Q1_Q2.md](GEL_Q1_Q2.md) (9/12/2026), **non modifié** (`0ed4d25940bcfa10d273910b7876eedeebf4b532d65f81bbd0d5d8c0742bb530`). Additif A1 : [GEL_Q1_Q2_ADDITIF_A1.md](GEL_Q1_Q2_ADDITIF_A1.md), **non modifié**. Protocole gelé : non modifié.

**Cet additif est écrit avant tout run de Q1 ou de Q2.** `runs/p4_exp/`, `q1.json` et `q2.json` n'existent pas (vérifié le 17/12). Décision de l'étudiante du 17/12/2026 : **option A, conserver le code actuel**.

## 1. Ce qui a changé

`simuler.py` a été modifié le 12/12/2026 (commit `586e59a`, chantier D2 du LOT 1). Un seul bloc a changé, dans `executer_v1` : l'événement `population.v1` du moteur v1 reçoit en plus le seuil personnel des agents à règles (`seuil`). Ce champ sert à l'affichage (inspection, Godot). Le moteur ne s'en sert pas pour décider.

**Écart de procédure :** la modification a été faite avant d'écrire cet additif, contrairement à la règle du gel. Elle a été relevée le 17/12 par l'audit global. L'additif est écrit après coup, mais avant tout run.

**Emplacement :** le gel prévoit un additif « dans une nouvelle partie de ce document ». Comme pour l'additif A1, il est écrit dans un fichier séparé, pour que l'empreinte du manifeste ne change pas.

## 2. Pourquoi Q1/Q2 n'est pas touché

Q1/Q2 n'appelle que `simuler.executer_v2` (`experiences_phase4.simuler`), qui ne passe pas par `executer_v1`. Preuve exécutée le 17/12, dans un dossier temporaire, avec des graines de test (jamais 300–329). Le détail est dans `documentation/audit/ADDITIF_GEL_Q1_Q2_SIMULER.md` §3.

| Vérification | Résultat |
|---|---|
| Arbre du gel (`git archive d692261`) contre arbre actuel : 10 graines (900–909) × 3 conditions, journaux normalisés (sans horloge murale) | **30/30 identiques** |
| A/A régénéré avec le code actuel (graines 900–959) contre `runs/p4_aa` | **60/60 identiques** |
| Contrôles négatifs : autre graine, modèle muté (`publications_lues` = 6), témoin contrôlé comme s'il était cloisonné | tous détectés |
| v1 (graine 900) : seul `population.v1` diffère, uniquement par la clé `seuil` | conforme |

## 3. Empreintes de référence après cet additif

| Fichier | SHA-256 |
|---|---|
| `simuler.py` (remplace `a4d7a709…` du gel) | `a3b83b6a25e806a01945d087945002717ea0a65ef8477b15bc46999b3f174955` |

Les 15 autres empreintes du gel et les 4 de l'additif A1 restent celles d'origine. **Aucun paramètre, aucune mesure, aucune graine, aucun test et aucun seuil ne change.**

## 4. Validation

Décision interne de l'étudiante. **Pas de relecture de M. Baroud** : elle n'est pas faite et n'est pas présumée.
