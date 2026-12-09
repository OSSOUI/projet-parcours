# Phase 4.5 — Intégration avec Godot (proposition, non implémentée)

**Statut :** rien n'est modifié dans `godot/` ni dans `pont.py`. Seul l'export des données d'une vue est implémenté et testé : `analyse_phase4.vue_par_jour()` et l'option `--vue DOSSIER`.

**Pourquoi s'arrêter là.** La qualité des indicateurs est validée sur cas synthétiques. Leur **interprétation** sur les vrais runs ne l'est pas : aucun phénomène n'est établi (voir `VALIDATION_PHASE4.md`). Une vue construite aujourd'hui montrerait des communautés journalières de lectures instables (ARI moyen de 0,16 à 0,49 selon les séries ; 0,43 à 0,87 pour les observations) et une structure imposée par les groupes. Elle inviterait à lire de l'émergence là où il n'y en a pas de démontrée.

## 1. Ce qui existe

- `pont.py` reconstruit l'état depuis les événements (`ephemere/campus.py`) et le diffuse sur `ws://localhost:8765`.
- En rejeu, la scène pilote la lecture : pause, reprise, saut à un jour.
- Godot n'effectue aucun calcul (`godot/main.gd`, ligne 3) et ne renvoie rien vers la simulation, sauf les demandes d'injection D3, qui passent par le topic des commandes.

## 2. Architecture proposée

```
runs/<run>.jsonl ──analyse_phase4.py --vue DOSSIER──▶ <run>.reseau_jours.json   (calcul APRÈS le run)
                                                              │
pont.py --rejeu runs/<run>.jsonl --reseau DOSSIER/<run>.reseau_jours.json  (option à ajouter)
        │  envoie, au changement de jour, un message {"type": "reseau_jour", ...}
        ▼
Godot : calque « réseau » activable (arêtes, couleur de communauté, taille = centralité)
```

- **Séparation.** Les indicateurs sont calculés hors ligne par le code testé. Le pont ne fait que relayer un fichier, et Godot ne fait que dessiner.
- **Aucun retour vers la simulation.** Le calque est en lecture seule. Le flux des commandes n'est pas touché.
- **Rejeu seulement**, dans un premier temps. En direct, il faudrait recalculer à chaque jour pendant le run : c'est à décider après validation.

## 3. Format implémenté : `vue_reseau_jours.v1`

```json
{"format": "vue_reseau_jours.v1", "run": "...", "types": ["A_LU", "A_ENVOYE", "A_REPONDU"],
 "largeur_jours": 1,
 "jours": [{"jour": 3,
            "agents": [{"id": "ines", "groupe": "residence_a", "porte": true,
                        "categorie": "tendance", "communaute": 0}],
            "aretes": [["ines", "karim", 2.0]],
            "indicateurs": {"densite": 0.31, "composantes": 2, "modularite": 0.12}}]}
```

Testé par `tests/test_analyse_phase4.py` (section 4) sur le cas de fragmentation :
- 2 communautés et 6 arêtes au jour 3 ;
- une communauté, 15 arêtes et une densité de 1 au jour 1 ;
- le journal reste intact.

## 4. Vues envisagées, par ordre de priorité

| Vue | Données | Condition pour la construire |
|---|---|---|
| Diffusion d'une valeur (qui adopte quand, chemins déclarés) | `phenomenes.diffusion` : lignes, `parents_declares` | Utile dès maintenant pour les runs v2, où l'attribution est connue par construction |
| Réseau du jour et communautés | `vue_reseau_jours.v1` | Après le choix du graphe pertinent (observations ou lectures) et d'une stabilité suffisante |
| Chronologie des interactions et événements marquants | arêtes datées, injections | Après le calibrage A/A |
| Polarisation (séparation des sens par groupe) | `phenomenes.polarisation` et son modèle nul | Seulement avec l'excès sur le hasard, jamais la divergence brute |

## 5. À décider

1. Ajouter l'option `--reseau` à `pont.py` et le calque à `main.gd` : quelques dizaines de lignes de chaque côté, avec un test de rejeu comme `godot/verifier_rejeu.gd`.
2. Choisir le graphe montré par défaut.
3. Décider si la vue en direct est utile pour la soutenance du 18/12, ou si le rejeu suffit.
