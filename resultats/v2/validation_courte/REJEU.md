# Run court rejouable : `v2A_validation_2j_g1`

Run réel de la V2 (lot 9.4) : configuration A (V2 complète, `--lassitude-proba`),
graine 1, 2 jours, 20 agents (12 LLM `qwen2.5:7b`, 8 à règles), synchrone, 89 événements.
Fait avec la configuration d'avant le 17/12 au soir (anciennes personnalités de Nora
et Karim) : il n'est plus valide pour une campagne contre la configuration actuelle,
mais il se rejoue tel quel.

## Rejeu (sans Kafka, sans LLM)

Depuis la racine du dépôt, branche `v2` :

```bash
# copie le run dans /tmp/rejeu_v2 et y lance pont.py --rejeu : rien n'est écrit dans resultats/
python3 tests/pont_rejeu_isole.py resultats/v2/validation_courte/v2A_validation_2j_g1.jsonl /tmp/rejeu_v2
```

puis la scène : `Godot --path godot` (ou celle de `demo-v1`, compatible).

Vérifié le 17/12 : pont de `v2` + scène de `demo-v1` (`verifier_rejeu.gd`) ; 89 événements
sur 89 reçus, adoption affichée 15 % = dernier relevé du journal. Ce run n'a pas de
narration : les contrôles de narration de `verifier_rejeu.gd` ne s'appliquent pas.
