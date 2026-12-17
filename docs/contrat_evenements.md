# Contrat d'événements d'Éphémère

Source de vérité : `ephemere/contrat.py` (vérification de chaque événement avant écriture). Version du contrat : **1.11.0** pour la V1 (référence), **1.12.0** pour les runs de la V2 (ajouts seuls). Schémas JSON générés depuis le code : [`schemas/evenements-1.11.0.schema.json`](../schemas/evenements-1.11.0.schema.json) et [`schemas/evenements-1.12.0.schema.json`](../schemas/evenements-1.12.0.schema.json) (`python3 schema_json.py --version 1.12.0` les régénère).

## Topics Kafka

| Topic | Producteur | Consommateur | Clé | Contenu |
|---|---|---|---|---|
| `ephemere.evenements` | simulateur (`ephemere/bus.py`, via `Journal`) | pont (`pont.py`) | nom du run | chaque événement du journal, **après** son écriture dans `runs/<run>.jsonl` ; seuls les événements conformes au contrat partent |
| `ephemere.commandes` | pont (injections demandées par la scène) | simulateur (`ephemere/commandes.Ecoute`, lu sans bloquer entre deux pas) | run visé | une commande d'injection (ci-dessous) |

Le fichier `runs/<run>.jsonl` est la source de vérité : Kafka ne fait que diffuser ; le rejeu (`pont.py --rejeu`) relit le fichier sans Kafka ni LLM. Entre le pont et Godot : WebSocket `ws://localhost:8765` (messages `etat`, `evenement`, `narration`, `accuse` vers la scène ; `injection` et `rejeu` vers le pont).

## Enveloppe commune (tous les événements)

| Champ | Type |
|---|---|
| `schema` | texte |
| `run` | texte |
| `t_sim` | entier |
| `t_sim_lisible` | texte |
| `t_emission` | texte |
| `t_traitement` | texte ou null |
| `seq` (facultatif) | entier |

`t_sim` : minutes simulées depuis J1 00:00 ; `t_emission` / `t_traitement` : horloges réelles (production, consommation). Deux horloges distinctes (exigence C3).

## Corps par schéma (champs exigés ; champs facultatifs entre parenthèses)

- **`run.v1`** : `mode` (texte), `nb_agents` (entier), `graine` (entier), `jours` (entier), `config` (texte), `version_contrat` (texte)
- **`run.v2`** : `mode` (texte), `nb_agents` (entier), `graine` (entier), `jours` (entier), `config` (texte), `version_contrat` (texte), `modele_social` (texte) ; facultatifs : `corpus`, `graine_llm`, `sortie_structuree`, `definitions`, `conversation`, `ombres`, `memoire_sens`, `temperature`, `empreinte_prompt`, `modeles`, `cloisonne`, `canal_public`, `reglages`, `decision`, `parametres`, `archive`, `version_ephemere`
- **`population.v1`** : `agents` (liste), `resume` (objet)
- **`population.v2`** : `agents` (liste), `resume` (objet), `graines` (objet)
- **`reseau.v1`** : `liens` (liste), `resume` (objet), `cloisonne` (booléen)
- **`decision.v1`** : `agent` (texte), `porte` (booléen), `categorie` (texte), `sens` (texte), `raison` (texte), `moteur` (texte), `valide` (booléen) ; facultatifs : `t_decision`, `t_effet`, `latence_s`, `reflexion_min`, `reponse_brute`, `sens_libre`, `categorie_omise`
- **`publication.v1`** : `agent` (texte), `texte` (texte), `portee` (texte), `destinataire` (texte ou null) ; facultatifs : `t_decision`
- **`decision.v2`** : `agent` (texte), `porte` (booléen), `categorie` (texte), `sens` (texte), `sens_percu` (texte), `confiance` (nombre), `sources` (liste), `raison` (texte), `moteur` (texte), `valide` (booléen) ; facultatifs : `termes`
- **`publication.v2`** : `agent` (texte), `id` (texte), `texte` (texte), `portee` (texte), `destinataire` (texte ou null), `categorie` (texte ou null)
- **`indicateurs.v1`** : `taux_adoption` (nombre), `repartition_sens` (objet), `sens_dominant` (texte), `part_sens_dominant` (nombre), `porteurs` (liste)
- **`injection.v1`** : `nature` (texte), `details` (objet), `source` (texte) ; facultatifs : `commande_id`, `t_reception_reel`, `statut`, `t_demande_reel`, `t_sim_scene`
- **`replique.v1`** : `conversation` (texte), `tour` (entier), `agent` (texte), `destinataire` (texte), `texte` (texte), `categorie` (texte ou null), `moteur` (texte), `valide` (booléen) ; facultatifs : `latence_s`, `reponse_brute`
- **`ombre.v1`** : `agent` (texte), `masque` (texte), `t_decision` (entier), `porte` (booléen ou null), `categorie` (texte ou null), `valide` (booléen), `incident` (texte ou null), `reel_porte` (booléen), `reel_categorie` (texte), `reel_valide` (booléen) ; facultatifs : `latence_s`, `reponse_brute`
- **`narratrice.v1`** : `source` (texte), `empreinte_source` (texte ou null), `mode` (texte), `periode` (entier), `taille` (texte), `modele` (texte), `temperature` (nombre), `empreinte_prompt` (texte), `version_contrat` (texte)
- **`narration.v1`** : `narration` (texte), `fenetre` (objet), `texte` (texte), `affirmations` (liste), `affirmations_brutes` (liste ou null), `sources` (liste), `indicateurs` (liste), `empreinte_faits` (texte), `modele` (objet), `empreinte_prompt` (texte), `statut` (texte), `incident` (texte ou null), `reponse_brute` (texte ou null), `mesure` (objet)
- **`recuperation.v1`** : `agent` (texte), `requete` (texte), `resultats` (liste), `nb_resultats` (entier), `corpus` (objet) ; facultatifs : `t_decision`
- **`incident.v1`** : `agent` (texte ou null), `nature` (texte), `details` (objet) ; facultatifs : `t_decision`
- **`perception.v1`** : `agent` (texte), `moteur` (texte), `messages` (liste), `souvenirs` (liste), `documents` (liste), `vue` (objet), `reponse_brute` (texte ou null), `violations_c6` (liste) ; facultatifs : `categorie_corrigee`, `t_decision`, `sens_libre_tronque`
- **`perception.v2`** : `agent` (texte), `moteur` (texte), `observations` (liste), `messages` (liste), `publications` (liste), `souvenirs` (liste), `documents` (liste)
- **`coherence.v1`** : `controles` (entier), `violations` (entier), `details` (liste)
- **`energie.v1`** : `outil` (texte ou null), `kwh` (nombre ou null), `co2_kg` (nombre ou null), `portee` (texte), `note` (texte)
- **`bilan.v1`** : `appels` (entier), `tokens_entree` (entier), `tokens_sortie` (entier), `duree_run_s` (nombre), `interrompu` (booléen), `incidents` (entier), `par_taille` (objet) ; facultatifs : `appels_ombres`

## Commande d'injection (`ephemere.commandes`)

| Champ | Type |
|---|---|
| `commande_id` | texte |
| `run` | texte ou null |
| `nature` | texte |
| `details` | objet |
| `source` | texte |
| `t_demande_reel` | texte ou null |
| `t_sim_scene` | entier ou null |
| `t_reception_reel` | texte |

Natures : `message`, `relais_massif`, `tendance_rivale`, `cloisonnement`. `details` : `texte` (rumeur, relais massif, tendance rivale), `auteur` (rumeur). Le simulateur vérifie la commande, l'applique au pas suivant et journalise un `injection.v1` (nature, détails effectifs, source `scene` ou `programmee`, `commande_id`, statut) ; le pont renvoie un accusé à la scène. Une injection peut aussi être programmée avant le run : `simuler.py --injection tendance_rivale@12` (V2, reproductible).

## Exemple (decision.v1, run V2 réel `v2A_25j_g1`)

```json
{"schema": "decision.v1", "run": "v2A_25j_g1", "seq": 3, "t_sim": 1440, "t_sim_lisible": "J02 00:00", "agent": "ines", "moteur": "llm_grand", "porte": false, "categorie": "cercle_creatif", "sens_libre": "C'est un geste de créativité mais aussi de rebelle.", "raison": "je ne veux pas suivre la tendance du moment", "valide": true, "latence_s": 8.655}
```

(champs `t_emission`, `t_decision`, `t_effet`, `reponse_brute`... omis ici.)
