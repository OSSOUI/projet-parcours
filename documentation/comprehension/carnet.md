# Carnet d'expérimentation

Une entrée par expérience. Chaque entrée dit son **statut** : proposée, autorisée, lancée, analysée. Une expérience n'est marquée « lancée » qu'après une exécution réelle.

---

## Exploration 01 : un campus entièrement à règles (statut : analysée)

**Date de la proposition :** 10 novembre 2026.

### Ce qu'on cherche à observer

Comment le monde d'ÉPHÉMÈRE fonctionne **sans aucun modèle de langage** : qui adopte le ruban, dans quel ordre, et quand. Comment les indicateurs (adoption, accord sur le sens) évoluent. Comment un fait vu dans le tableau de bord ou dans Godot se retrouve dans le journal.

C'est la **baseline** du projet (exigence E1), la configuration `baseline` de `experience.py`. Elle a déjà tourné 30 fois dans la série `exp_socle_baseline_*`.

### Configuration

| Paramètre | Valeur | Signification |
|---|---|---|
| `--tout-regles` | — | Tous les agents décident par règles (`regles_v1.py`). Aucun appel au modèle |
| `--agents` | 20 | Taille du campus, comme dans toutes les séries |
| `--jours` | 25 | Durée simulée |
| `--graine` | 100 | Le hasard du tirage de la population. C'est la graine de `exp_socle_baseline_01`, donc on peut comparer |
| `--mode` | synchrone (par défaut) | Tous les agents décident chaque jour, sur l'état de la veille |
| `--energie` | non | Pas de mesure d'énergie (CodeCarbon n'est pas installé) |
| `--nom` | `explo_01_regles_g100` | Nom nouveau : il n'écrase rien |
| `--config` | `config/tessaline.json` (par défaut) | Lu seulement, jamais modifié |

### Commande

```bash
cd ~/projet-parcours
python3 simuler.py --agents 20 --jours 25 --graine 100 --tout-regles --energie non --nom explo_01_regles_g100
```

### Fichiers produits

- `runs/explo_01_regles_g100.jsonl` : le journal.
- `runs/explo_01_regles_g100.direct.jsonl` : la télémétrie (vide d'appels).
- `.rejets.jsonl` seulement si un événement est non conforme.

Ces fichiers ne sont pas versionnés : `.gitignore` ne garde que `exp_*` et `demo_*`.

### Résultats attendus

Ce sont des attentes, **pas des certitudes**.
- **Adoption.** Les pionnières portent le ruban dès le départ. Les suiveurs n'adoptent que lorsque l'adoption perçue dépasse leur seuil. Les pionnières abandonnent quand le ruban devient banal (au-delà de 50 %).
- **Fin de run.** `experience.py` annonce pour cette configuration une « émergence partielle, sans déclin ». Sans l'option de lassitude des suiveurs, un suiveur qui a adopté ne repart jamais, d'où un plateau possible.
- **Reproductibilité.** Les règles sont déterministes. Le monde devrait donc être identique à celui de `exp_socle_baseline_01`. On le vérifiera : le contrat d'événements a changé depuis le 21 octobre, donc les en-têtes et les `seq` différeront.

### Statut

Lancée le 10 novembre 2026 à 11:08, puis analysée : voir `fiches/explo_01_regles_g100.md` et `fiches/anatomie_decision_yanis_J13.md`.

---

## Exploration 02 : 20 agents LLM, `explo_02_llm_g100` (statut : analysée)

**Date :** 10 novembre 2026.
- Protocole : `exploration_02_llm/protocole.md`.
- Grille d'observation : `exploration_02_llm/observations.md`.
- Autorisée par l'étudiante (option B, en direct avec Docker et Kafka). Lancée le 10 novembre 2026, de 11:45 à 12:38, sur secteur. Run valide.
- Analyse : `exploration_02_llm/fiche.md`.

---

## Explorations 03 à 05 (statut : analysées, fiches rédigées)

- **Lancées le 10 novembre 2026,** de 14:54 à 16:40, en série : `explo_05_mixte_g100`, `explo_03_llm3b_g100`, `explo_04_llm7b_g101`. Les trois runs sont valides.
- **Analysées pendant les audits du 15 au 19 novembre.** Fiches rédigées le 25 novembre :
  - `fiches/explo_03_llm3b_g100.md` : 20 agents en 3B, graine 100. Saturation : 100 % à J26, ironie 90 % ;
  - `fiches/explo_04_llm7b_g101.md` : 20 agents en 7B, graine 101. Aucune adoption, 0 % à J26 ;
  - `fiches/explo_05_mixte_g100.md` : campus mixte, graine 100. 75 % à J26, porté par les agents à règles et en 3B.

---

## Exploration 06 : B1, 20 agents en 3B, graine 101, `explo_06_llm3b_g101` (statut : analysée, verdict établi le 25 novembre)

- **Protocole :** `resultats/PROTOCOLE_B1.md`, gelé par `resultats/GEL_B1.md`. C'est le dernier run exploratoire prévu.
- **Lancée le 19 novembre 2026,** de 22:37 à 00:11 UTC, avec les ombres `sans_discours` et `sans_social`. Run techniquement recevable.
- **Résultats :** `resultats/B1_RESULTATS.md`. Fiche : `fiches/explo_06_llm3b_g101.md`.
  - Sur le champ `porte` : 18 porteurs sur 20 à J26 et 16 adoptions sur 17 avant J10. Le run 04, sur la même population en 7B, a 0 porteur.
  - V1 et V2 sont respectés. La borne basse est à 13, sous le seuil de 14.
  - **Verdict : « saturation répliquée sur le champ seulement ».** L'annotation a été faite par Claude, puis relue et confirmée par l'étudiante (`resultats/b1/ADDITIF_ANNOTATION_B1.md`).
