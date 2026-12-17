# Proposition d'additif au gel Q1/Q2 : modification de `simuler.py`

**Date de rédaction :** 17 décembre 2026.
**Statut : PROPOSITION.** Ce texte devient un additif seulement quand l'étudiante l'a relu, adopté et daté. Personne ne l'a validé à l'extérieur, M. Baroud non plus.
**Versions concernées :**
- HEAD `586e59a7752ac1119f3b4ea68dd2c75b2e2fd26b`, branche `lot/a1-a3-b2-demonstration` ;
- gel `d692261` (commit du 10/12/2026 08:50 UTC, gel décidé le 9/12) ;
- manifeste `resultats/phase4/GEL_Q1_Q2.md`, SHA-256 `0ed4d25940bcfa10d273910b7876eedeebf4b532d65f81bbd0d5d8c0742bb530`. Il **n'est pas modifié**.

**Aucun run Q1/Q2 n'a été lancé.** `runs/p4_exp/`, `resultats/phase4/q1.json` et `q2.json` n'existent pas (vérifié le 17/12).

---

## 1. Constat

Le 17/12, on recalcule les 16 empreintes du manifeste : **15 sont identiques, 1 diffère.**

| Fichier | Empreinte gelée | Empreinte actuelle |
|---|---|---|
| `simuler.py` | `a4d7a709d95fff1c6870ea4616649c246ba354fb860cbec08a3882cb9d0f9e5d` | `a3b83b6a25e806a01945d087945002717ea0a65ef8477b15bc46999b3f174955` |

**Historique Git de `simuler.py` :**

| Commit | Empreinte de `simuler.py` |
|---|---|
| `98fd75a`, `d692261` (gel), `091a545`, `bf6cdb6` | `a4d7a709…` (gelée) |
| `586e59a` (12/12/2026 20:00 UTC, « fiabilisation E3 F4 D2 ») | `a3b83b6a…` |

**Cause.** C'est le chantier D2 du LOT 1. Il a été réalisé par Claude pendant une session de travail et commité par l'étudiante. L'écart n'a pas été vu au moment du commit. Il a été relevé par l'audit global du 17/12 (`documentation/audit/AUDIT_GLOBAL_AVANT_EXPERIMENTATION.md`). **C'est un écart de procédure** : le gel demandait d'écrire l'additif avant de modifier le fichier. On l'écrit après coup, mais toujours avant tout run.

## 2. Contenu exact de la modification

Le diff complet entre la version gelée et la version actuelle tient en un seul bloc, dans `executer_v1` :

```diff
+        # seuil (D2) : le seuil personnel d'un agent a regles, pour que
+        # l'inspection montre la regle reellement appliquee. Les elements de la
+        # liste sont libres en contrat 1.x : ajout sans changement de version.
         journal.ecrire("population.v1", resume=resume, agents=[
-            {k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")}
+            {**{k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")},
+             **({"seuil": a["seuil"]} if a["moteur"] == "regles" and "seuil" in a else {})}
             for a in agents])
```

**Ce que cela change :** l'événement `population.v1` du moteur v1 contient en plus le seuil personnel des agents à règles. Le moteur n'en tient pas compte pour décider. Seules l'inspection (`ephemere/campus.py`) et Godot lisent ce champ.

**Ce que cela ne change pas :**
- les décisions, le tirage aléatoire et l'ordre des événements ;
- le moteur v2, qui écrit `population.v2` (`population_v2.decrire`) et ne passe pas par `executer_v1` ;
- `executer_v2`, la seule fonction utilisée par Q1/Q2 (`experiences_phase4.simuler`).

## 3. Preuve d'équivalence pour Q1/Q2

**Méthode.** Tout a été exécuté dans un dossier temporaire isolé, hors du dépôt :
- arbre **gel** : `git archive d692261`, avec les 16 fichiers conformes au manifeste ;
- arbre **actuel** : copie de l'arbre de travail du 17/12.

**Paramètres.** Ce sont exactement ceux du plan Q1/Q2 :
- `--modele-social v2 --tout-regles --agents 50 --jours 25 --energie non` ;
- graines **900 à 909**. On n'a utilisé aucune graine expérimentale 300–329.

**Normalisation.** On retire les seuls champs d'horloge murale : `t_emission`, `t_traitement` et `duree_run_s`.

| Vérification | Résultat |
|---|---|
| 10 graines × 3 conditions (témoin, cloisonné, public coupé), gel contre actuel | **30/30 journaux identiques** |
| Empreinte globale normalisée | `662d128a…2178` des deux côtés |
| Témoin, graines 900–909, contre les journaux stockés `runs/p4_aa` (lecture seule) | identiques |
| Les **60** graines A/A (900–959) régénérées avec le code actuel, contre `runs/p4_aa` | **60/60 identiques** |
| `experiences_phase4.controle_manipulation` sur les sorties temporaires | 10/10 conformes dans chaque condition |
| Contrôle négatif 1 : graine 900 contre graine 901 | différence dès l'événement 0 (la comparaison détecte bien un écart) |
| Contrôle négatif 2 : arbre muté, `publications_lues` passé à 6 | différence à l'événement 2531 (une petite mutation du modèle est détectée) |
| Contrôle négatif 3 : témoin vérifié comme s'il était cloisonné | refusé : « 48 lien(s) entre groupes » |
| Incidence sur v1 (`--tout-regles`, 20 agents, 3 jours, graine 900) | 64 événements contre 64. **Seul `population.v1` diffère.** Sans la clé `seuil`, il redevient identique |

**Conclusion technique :** pour Q1/Q2, le `simuler.py` actuel produit des journaux identiques à ceux de la version gelée. La seule différence se trouve dans un chemin de code (`executer_v1`) que Q1/Q2 n'emprunte pas.

**Limite de la preuve :** l'identité est démontrée sur 10 graines par condition et sur les 60 graines A/A. Elle n'est pas démontrée sur les graines 300–329, qui ne doivent pas être lancées avant le run réel. L'argument structurel (le code modifié n'est pas appelé par `executer_v2`) couvre toutes les graines. La preuve empirique ne fait que le confirmer.

## 4. Deux options pour l'étudiante

| | Option A : garder le `simuler.py` actuel et adopter cet additif | Option B : rétablir la version gelée avant les runs |
|---|---|---|
| Effet sur Q1/Q2 | Aucun (§3) | Aucun |
| Effet sur le reste | Garde l'inspection D2 (seuil visible dans Godot et dans le campus) | Retire D2 : `campus.py` et `main.gd` n'affichent plus le seuil. Rien ne casse, le champ est facultatif |
| Procédure | Additif daté, puis nouvelle empreinte de référence pour `simuler.py` | Retour à `a4d7a709…`, aucun additif nécessaire, mais il faut un commit qui retire D2 |
| Recommandation | **Recommandée** : la preuve est complète et D2 est utile | Possible, si l'on préfère un gel strictement intact |

## 5. Texte proposé pour l'additif (à adopter, à dater et à placer par l'étudiante)

> **Additif S au gel Q1/Q2, du __/12/2026, écrit avant tout run de Q1 ou de Q2.**
> `simuler.py` a été modifié le 12/12/2026 (commit `586e59a`, chantier D2). On ajoute le seuil personnel des agents à règles dans l'événement `population.v1` du moteur v1. Cette modification ne touche pas `executer_v2`. Elle a été faite sans additif préalable : c'est un écart de procédure, relevé le 17/12.
> Preuve d'équivalence : `documentation/audit/ADDITIF_GEL_Q1_Q2_SIMULER.md` §3 (30/30 journaux v2 identiques entre l'arbre du gel et l'arbre actuel ; 60/60 journaux A/A identiques à `runs/p4_aa`).
> Nouvelle empreinte de référence pour `simuler.py` : `a3b83b6a25e806a01945d087945002717ea0a65ef8477b15bc46999b3f174955`. Les 15 autres empreintes du gel et les 4 de l'additif A1 restent celles d'origine.
> Aucun paramètre, aucune mesure, aucune graine, aucun test et aucun seuil du protocole ne change.

## 6. Où placer l'additif : question de procédure, décision de l'étudiante

- Le texte du gel (`GEL_Q1_Q2.md`, ligne 46) dit : « on écrit d'abord un additif daté **dans une nouvelle partie de ce document** ».
- Le précédent A1 a été écrit dans un **fichier séparé** (`resultats/phase4/GEL_Q1_Q2_ADDITIF_A1.md`) pour ne pas changer l'empreinte du manifeste.
- Pour la cohérence, nous proposons de suivre le précédent A1 : un fichier séparé `resultats/phase4/GEL_Q1_Q2_ADDITIF_S.md`, et le manifeste reste intact. Il faut dire dans l'additif que c'est le choix fait pour A1 et pour lui.
- **Ce document n'a rien écrit dans `resultats/phase4/`.** C'est à l'étudiante de créer l'additif, de le dater et de le commiter.

## 7. Correction de procédure proposée (non implémentée)

Pour éviter qu'un tel écart se reproduise : ajouter à `experiences_phase4.py --simuler` un contrôle qui refuse de lancer si l'une des empreintes du gel ou de ses additifs diffère. `experiences_phase4.py` est gelé, donc ce contrôle doit être **un script séparé** (par exemple `verifier_gel.py`), lancé juste avant `--simuler`. On peut aussi l'ajouter par un nouvel additif. Rien n'est implémenté.
