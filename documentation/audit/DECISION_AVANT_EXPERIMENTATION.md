# Décision avant expérimentation

**Date :** 17 décembre 2026.
**Versions :**
- HEAD `586e59a7752ac1119f3b4ea68dd2c75b2e2fd26b` (branche `lot/a1-a3-b2-demonstration`, non poussée) ;
- gel Q1/Q2 `d692261` ;
- manifeste `GEL_Q1_Q2.md` `0ed4d259…`, additif A1 `a5129d0c…`, tous deux non modifiés ;
- Python 3.15.0 ;
- Ollama 0.40.22.

**Nature :** synthèse **interne**. Aucune décision ci-dessous n'a été approuvée par M. Baroud, qui n'a pas été sollicité. Les verdicts disent si les conditions techniques sont réunies. Ils ne remplacent pas les décisions de l'étudiante.

## 1. Objet et périmètre

Ce document dit si l'on peut lancer :
1. les expériences **Q1/Q2** : moteur v2, règles seules ;
2. une **série LLM** : moteur v1 (mémoire A/E ou autre).

Les deux sont jugées **séparément** : elles ne partagent ni le moteur, ni le gel, ni les risques.

**Documents d'appui (17/12) :**
- `ADDITIF_GEL_Q1_Q2_SIMULER.md` ;
- `PROPOSITION_A3_INTERVALLES.md` ;
- `RELECTURE_INTERNE_GEL_A1.md` ;
- `PROTOCOLE_EXPERIMENTAL_LLM.md` ;
- `AUDIT_GLOBAL_AVANT_EXPERIMENTATION.md`.

## 2. Règles respectées pendant ce travail

- Aucun run expérimental Q1/Q2 ou LLM. Aucun appel à Ollama.
- Aucun fichier gelé, aucun résultat historique, aucune référence modifiés. Les seuls fichiers créés sont les 5 documents de `documentation/audit/` datés du 17/12.
- Les exécutions comparatives ont toutes eu lieu dans un dossier temporaire hors du dépôt, avec des graines ≥ 900.
- Aucune opération Git. Aucun service arrêté ni redémarré.

## 3. Vérifications réalisées

| Vérification | Résultat |
|---|---|
| 16 empreintes du gel | 15 identiques ; `simuler.py` diffère |
| 4 empreintes de l'additif A1 | identiques |
| Équivalence v2 de `simuler.py`, arbre du gel contre arbre actuel | **30/30 identiques** ; 3 contrôles négatifs détectés |
| A/A régénéré avec le code actuel contre `runs/p4_aa` | **60/60 identiques** |
| Recalcul des statistiques du gel et de l'additif A1 | conforme, à l'erratum A2 près (déjà publié dans A1 §8) |
| Couverture des intervalles candidats (A3) | bootstrap percentile ≈ 93 % ; Welch ≈ 95 % ; inversion de la permutation ≈ 94 % |
| Pertes de fil v1 sur 38 runs LLM | reconstruction conforme à 98,4 % (37 runs sur 38 à 100 %) ; 15,0 % des messages perdus ; 25,3 % dans les explorations ; fort biais d'ordre |
| Données protégées (`runs/`, `resultats/f5/`, `references/`) | 685 fichiers inchangés depuis la vérification de la refonte. Seuls s'ajoutent les 7 fichiers `runs/demo_clic_humain_01.*`, produits le 17/12 avant cette mission, lors du test de clic demandé par l'étudiante |
| `runs/p4_exp`, `q1.json`, `q2.json` | absents |

## 4. Écart sur `simuler.py`

- Il a été modifié le 12/12 (`586e59a`, D2) sans additif préalable.
- **Sans effet sur Q1/Q2** : c'est démontré (§3).
- Il faut un additif daté, avant les runs : texte proposé dans `ADDITIF_GEL_Q1_Q2_SIMULER.md` §5. On peut aussi rétablir la version gelée (option B).

## 5. Intervalles de confiance (A3)

- Aucun intervalle n'est prévu par le gel.
- Proposition : un intervalle descriptif par inversion du test de permutation, sans effet sur la conclusion confirmatoire.
- Il faut le décider **par écrit avant les runs**, ou y renoncer explicitement.

## 6. Relecture et validation externe

- **Relecture interne :** faite (`RELECTURE_INTERNE_GEL_A1.md`).
- **Relecture de M. Baroud :** **en attente**. Elle n'est pas formellement exigée par le gel. Si l'on lance avant elle, toute demande ultérieure de sa part ne pourra plus devenir un additif « avant tout run ». C'est un risque à accepter explicitement.

## 7. Conditions pour Q1/Q2

| # | Condition | État |
|---|---|---|
| C1 | Les 16 fichiers gelés sont conformes, ou leurs écarts sont couverts par un additif | **NON SATISFAITE** : `simuler.py` diffère, et l'additif est proposé mais pas adopté |
| C2 | L'écart n'a pas d'effet sur les runs Q1/Q2 | **SATISFAITE** (30/30, 60/60) |
| C3 | Additif A1 intact | **SATISFAITE** |
| C4 | Calibrage A/A reproductible avec le code actuel | **SATISFAITE** (60/60) |
| C5 | Statistiques du gel recalculées et cohérentes | **SATISFAITE** (erratum A2 déjà déclaré) |
| C6 | Décision écrite sur les intervalles (A3) avant les runs | **NON SATISFAITE** : proposée, pas décidée |
| C7 | Aucun run Q1/Q2 existant, graines 300–329 jamais utilisées | **SATISFAITE** |
| C8 | Lancement depuis un état commité, identifié et poussé | **NON SATISFAITE** : 36 entrées non commitées au 17/12 (git status), `main` local non poussé |
| C9 | Contrôle des empreintes juste avant `--simuler` | **NON DÉMONTRÉE** : c'est une étape à faire au moment du lancement, et aucun contrôle automatique n'existe |
| C10 | Indépendance vis-à-vis des LLM et d'Ollama | **SATISFAITE** (`executer_v2` refuse les agents non à règles) |
| C11 | Relecture de M. Baroud | **VALIDATION EXTERNE EN ATTENTE** (non exigée par le gel) |

## 8. État pour les séries LLM

| Condition | État |
|---|---|
| Perte de fil v1 déclarée ou corrigée | **NON SATISFAITE** (non déclarée ; 15 % des messages, biais d'ordre) |
| Version d'Ollama identique au gel de la série | **NON SATISFAITE** (0.40.22 contre 0.40.12 à 0.40.19) |
| Contrôle de la version d'Ollama par le lanceur | **NON SATISFAITE** |
| `num_ctx` fixé | **NON SATISFAITE** |
| Code des agents conforme aux gels T1/T2, T4 et T5 | **NON SATISFAITE** (`agents_llm.py`, `llm.py`) ; conforme pour B1 et pour la mémoire |
| A/A LLM (taux de faux positifs connu) | **NON DÉMONTRÉE** (n'existe pas) |
| Reproductibilité sous l'environnement actuel | **NON DÉMONTRÉE** (aucun appel fait, par consigne) |
| Plan de reprise de l'expérience mémoire | **NON SATISFAITE** (D2 ou D3 à décider) |
| Relecture externe | **VALIDATION EXTERNE EN ATTENTE** |

## 9. Limites de ce travail et décisions restantes

**Limites :**
- La preuve d'équivalence porte sur des graines de test (900–959), pas sur les graines expérimentales. L'argument structurel couvre celles-ci.
- La vérification de couverture A3 réutilise les 60 mêmes runs (erreur de Monte-Carlo de ±2 points) et ne teste que l'hypothèse nulle.
- La mesure des pertes de fil est une reconstruction : elle est exacte sur 37 runs, pas sur la démonstration en direct `demo_d3_direct_llm_106`.
- Aucun comportement d'Ollama 0.40.22 n'est mesuré (aucun appel, par consigne).
- La comparaison des données protégées part de la liste établie lors de la refonte (même journée), et non d'une liste prise au tout début de cette mission.
- Relecture interne seulement.

**Décisions de l'étudiante :**
1. Additif `simuler.py` : option A (adopter) ou B (rétablir), et emplacement du fichier.
2. A3 : méthode d'intervalle, ou renoncement explicite, écrit avant les runs.
3. Commit et push de l'état exact de lancement.
4. Lancer Q1/Q2 avant ou après la relecture de M. Baroud (risque §6).
5. LLM : déclaration de la perte de fil, environnement figé, A/A LLM, D2 ou D3 pour la mémoire.

---

## Décisions

**Q1/Q2 : PRÊT SOUS CONDITIONS PRÉCISES.**
Le moteur, les données de calibrage et le plan sont sains, et l'écart sur `simuler.py` est démontré sans effet. Le lancement reste subordonné à quatre conditions, toutes à remplir **avant** `experiences_phase4.py --simuler` :
1. additif `simuler.py` adopté et daté par l'étudiante (ou version gelée rétablie) ;
2. décision A3 écrite et datée (intervalle choisi, avec l'empreinte de l'outil, ou renoncement) ;
3. état exact commité et poussé, hash noté ;
4. les 16 + 4 empreintes (plus celles des nouveaux additifs) recalculées et conformes juste avant le lancement, avec `runs/p4_exp` absent.

La relecture de M. Baroud reste **en attente**. La faire avant le lancement est recommandé, sans être exigé.

**LLM : NON PRÊT.**
La perte de fil n'est pas déclarée et l'environnement Ollama a changé sans contrôle. Il n'existe ni A/A LLM ni preuve de reproduction sous 0.40.22, et la reprise de l'expérience mémoire n'est pas décidée. Aucune série LLM confirmatoire ne doit être lancée avant les décisions et contrôles de `PROTOCOLE_EXPERIMENTAL_LLM.md`.
