# F5 : interroger l'historique des runs par des requêtes reproductibles (2 décembre 2026)

## Principe

- **`historique.py`** construit une base SQLite (`resultats/f5/historique.sqlite`) à partir des journaux `runs/*.jsonl`. Il n'utilise que la bibliothèque standard, comme le moteur.
- **`requetes/*.sql`** contient une requête par résultat du rapport. Ces fichiers sont versionnés avec le code.
- Chaque requête écrit son résultat dans `resultats/f5/<nom>.csv`.

```bash
python3 historique.py --construire           # environ 4 s, 182 runs
python3 historique.py --liste                # requêtes disponibles
python3 historique.py socle_contre_temoin    # une requête
python3 historique.py --toutes               # toutes, avec leurs CSV
```

## Pourquoi c'est reproductible

1. **Les journaux font foi.** La base est un index jetable : elle est reconstruite entièrement à chaque `--construire`, jamais modifiée à la main, et on peut la supprimer sans rien perdre.
2. **Chaque run garde l'empreinte SHA-256 de son journal** (table `runs`, colonne `sha256`). Un chiffre du rapport se rattache donc à des fichiers précis.
3. **Une requête = un fichier versionné.** Le texte exact qui a produit un tableau est dans le dépôt.
4. **Pas de nouvelle dépendance** : `sqlite3` est dans Python.

**Contrôle.** Les requêtes retrouvent les chiffres publiés dans le README, calculés par d'autres scripts. Par exemple `socle_contre_temoin` donne une médiane du pic de 65 % (de 15 à 75) pour le socle, et de 20 % (de 15 à 40) pour le témoin.

## Tables

| Table | Une ligne par | Colonnes principales |
|---|---|---|
| `runs` | run | `serie` (nom sans le numéro de répétition), `graine`, `mode`, `nb_agents`, `config`, `modele_social`, `cloisonne`, `ombres`, `agents_llm`, `agents_regles`, `appels`, tokens, `duree_run_s`, `incidents`, `kwh`, `co2_kg`, `c6_controles`, `c6_violations`, `sha256` |
| `agents` | agent × run | `profil`, `groupe`, `moteur` configuré |
| `indicateurs` | relevé | `jour`, `taux_adoption`, `part_sens_dominant`, `sens_dominant`, `repartition` (JSON) |
| `decisions` | décision | `agent`, `moteur`, `porte`, `categorie`, `valide`, `raison` |
| `incidents` | incident | `agent`, `nature` |
| `ombres` | ombre | `masque`, décision de l'ombre et décision réelle |

**Piège évité.** L'événement `population.*` donne la répartition **configurée** des moteurs, que `--tout-regles` remplace. Les colonnes `agents_llm` et `agents_regles` de `runs` sont donc recalculées à partir des décisions réellement prises.

Seuls les journaux principaux sont indexés. Les fichiers annexes (`.direct`, `.traitement`, `.rejets`, `.narration`, `.scene_temoin`) et 5 fichiers sans en-tête `run.*` sont écartés, et la liste en est affichée.

## Requêtes disponibles

| Requête | Exigence | Question |
|---|---|---|
| `socle_contre_temoin` | B3, E2 | Adoption au pic, socle contre témoin cloisonné, 30 graines |
| `llm_contre_regles` | E1 | Mêmes graines : règles seules contre population hybride LLM |
| `courbe_adoption` | E1, E2 | Courbe d'adoption jour par jour, moyenne et dispersion |
| `cout_par_serie` | E4 | Appels, tokens, durée, énergie par série |
| `incidents_par_nature` | A4 | Incidents par nature, pour 100 décisions LLM |
| `coherence_c6` | C6 | Contrôles et violations de cohérence temporelle |
| `ombres_ecart` | A2, B4 | Part des décisions dont l'ombre diffère |
| `tailles_v1`, `tailles_v2` | C8 | Comportement selon la taille de population |

## Exemple dans l'esprit de l'exigence

> « Comparer l'état du lac au bout de dix saisons sur les cinq runs "communication autorisée" et les cinq runs "communication interdite". »

Chez nous, c'est la même question, transposée : l'adoption au pic sur les 30 runs socle contre les 30 runs témoin cloisonné.

```
serie                       runs  mediane_pic  min_pic  max_pic  moyenne_pic
exp_socle_baseline          30    0.65         0.15     0.75     0.573
exp_socle_temoin_cloisonne  30    0.2          0.15     0.4      0.235
```

## Ajouter une requête

Écrire `requetes/<nom>.sql`. La première ligne est un commentaire `-- exigence : question`, qu'affiche `--liste`. Puis lancer `python3 historique.py <nom>`.
