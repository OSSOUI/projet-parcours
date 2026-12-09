# Phase 4.1 — Graphe social : modèle, projection et choix de Neo4j

**Code :** `graphe_social.py` (projection), `reseaux.py` (graphes agent → agent et métriques). Bibliothèque standard seulement.
**Tests :** `tests/test_graphe_social.py` (44 vérifications).

## 1. Principe

Le graphe est une **projection** du journal, jamais une source de vérité. Il se reconstruit entièrement à chaque lecture, ne garde aucun état entre deux exécutions et n'écrit rien dans `runs/`. Deux projections du même journal ont la même empreinte SHA-256 (`Projection.empreinte()`).

```
runs/<run>.jsonl ──ephemere.journal.lire──▶ Projection (noeuds, aretes, etats, perceptions)
                                                 │
                     reseaux.graphe_agents(types, fenêtre) ──▶ Graphe agent → agent ──▶ métriques
                                                 │
                                    phenomenes.py (diffusion, polarisation…)
```

## 2. Modèle

**Nœuds.** `agent` (profil, groupe, moteur, ruban initial, affinités), `groupe`, `publication` (portée campus), `message` (portée personne), `evenement` (injection de la scène).

Les **communautés ne sont pas des nœuds**. Elles sont calculées par l'analyse, et l'on ne les lit jamais dans le journal.

**Arêtes.** Chacune garde :
- son type et sa nature ;
- le run, le `seq` et le rang de l'événement qui l'atteste, son schéma d'origine et son `t_sim` ;
- le `ref_seq` de l'objet lu ;
- ses attributs (canal, poids, porte, catégorie, conversation, tour…) ;
- deux sens, présentés juste après.

Les deux sens sont :
- `source → cible` : le sens grammatical du type, par exemple pour A_LU, lecteur → publication ;
- `de → vers` : le sens de l'influence possible entre agents, de l'auteur lu vers le lecteur, comme dans la table `interactions` de la Phase 2.

| Type | Nature | De quoi | Événement |
|---|---|---|---|
| `A_PUBLIE` | observée | agent → publication | `publication.v1/v2` (campus) |
| `A_ENVOYE` | observée | agent → destinataire | `publication.v1/v2` (personne) |
| `A_LU` | observée | lecteur → publication, message ou injection | `perception.v1/v2` |
| `A_OBSERVE` | observée | observateur → agent vu | `perception.v2.observations` |
| `A_VU_PORTER` | observée | observateur → porteur de son groupe | `perception.v1.vue.porteurs_groupe` |
| `A_REPONDU` | observée | agent → destinataire | `replique.v1` (toute réplique répond au tour précédent) |
| `APPARTIENT_A` | structure | agent → groupe | `population.v1/v2` |
| `CONNAIT` | structure | agent — agent (fort, faible) | `reseau.v1` |
| `SOURCE_DECLAREE` | attribuée au moteur | émetteur de la source → décideur | `decision.v2.sources`, id résolu dans la perception du décideur |

**Non créés, faute de données qui les justifient :**
- `INFLUENCE` est une inférence : elle a ses niveaux de preuve dans `phenomenes.py` ;
- `PARTAGE` : aucun événement de reprise n'existe ;
- `INTERAGIT_AVEC` est un agrégat : `reseaux.graphe_agents` le calcule à la demande, sur la fenêtre et les types choisis.

**États, hors du graphe :**
- `Projection.etats` : ruban et sens déclarés à chaque décision, incidents compris ;
- `Projection.perceptions` : chaque couple (agent, `t_sim`) pour lequel une perception est écrite. Sans elle, l'exposition n'est pas mesurable.

## 3. Exigences et leur vérification

| Exigence | Mise en œuvre | Vérifiée par |
|---|---|---|
| Reconstruction complète | `projeter_journal` lit tout le journal par `journal.lire` (seq vérifié) | Les 10 journaux synthétiques et les 183 journaux réels |
| Idempotence | Clé d'arête `(type, seq, rang, source, cible)` ; un événement déjà projeté l'est une seule fois | Deux projections, ou chaque événement ajouté deux fois : même empreinte |
| Doublons | Identiques : ignorés et comptés. Divergents (même `seq`, contenu différent) : refusés, listés dans `conflits` | 5 doublons, 1 conflit plantés |
| Événements manquants | `seq_manquants` liste les trous ; leurs effets restent visibles | Perception retirée : sa source devient « résolue non vue ». Publication retirée : sa lecture n'est plus rattachée. Les deux retirées : source non résolue, jamais devinée |
| Désordre (flux Kafka republié) | `projeter(evenements)` remet dans l'ordre des `seq` ; un flux sans `seq` est refusé | Flux mélangé : même empreinte |
| Identifiants cohérents | Agents de la population ; un agent cité mais absent est marqué `inconnu` et compté | 0 cible inconnue sur 183 journaux |
| Directes et indirectes | Nature `observee`, `structure`, `attribuee_moteur` ; les agrégats sont calculés hors du graphe | Test « aucune arête INFLUENCE, PARTAGE, INTERAGIT_AVEC » |
| Journaux intacts | Lecture seule | SHA-256 des 183 journaux avant et après |
| Comparaison avec SQLite | Arêtes d'interaction comparées à la table `interactions`, `CONNAIT` à la table `liens` (`historique.indexer`, base en mémoire) | **183 journaux sur 183 identiques** |

## 4. Faut-il Neo4j ? Non, pas à ce stade

| Critère | Mesure | Conclusion |
|---|---|---|
| Volume | Le plus gros run (1 000 agents) : environ 300 000 arêtes, projeté en **2 s**, ~950 Mo de mémoire. Les 183 journaux sont projetés et comparés à SQLite en 12 s | Tient en mémoire |
| Requêtes | Les analyses sont des parcours par run et par fenêtre (degrés, chemins les plus courts, Louvain), pas des requêtes interactives à plusieurs sauts sur tout le corpus | Python suffit |
| Algorithmes | Neo4j GDS demande un service, un plugin et une licence pour certains algorithmes. Les métriques en bibliothèque standard sont contrôlées contre networkx (714 vérifications) | Aucun gain démontré |
| Coût | Un service de plus, une base à reconstruire et à tenir synchronisée. Neo4j deviendrait une seconde vérité possible | Risque sans bénéfice mesuré |

**Décision proposée :** pas de Neo4j, pas de networkx dans le projet. Elle reste à confirmer par l'étudiante.

Si un besoin interactif apparaît (exploration visuelle avec Bloom, requêtes Cypher pour la soutenance), `python3 graphe_social.py --sortie DOSSIER runs/<run>.jsonl` écrit `noeuds.jsonl` et `aretes.jsonl`. Ces fichiers se chargent tels quels avec `apoc.load.json` ou `LOAD CSV`. Neo4j resterait alors une projection jetable, reconstruite depuis ces fichiers, jamais écrite par la simulation.

**Ce qui ferait changer d'avis :**
- des analyses inter-runs à plusieurs sauts sur des millions d'arêtes ;
- une exploration libre en direct pendant la soutenance.

## 5. Limites

- Le réseau déclaré (`CONNAIT`) est statique. L'« évolution des relations » se mesure donc sur les **interactions** par fenêtre de temps, pas sur des liens du monde.
- En v1, les agents à règles n'écrivent aucune perception. Leurs interactions reçues sont inconnues, et non pas absentes.
- `A_VU_PORTER` résout des prénoms. Aucun n'est ambigu dans le corpus, et un prénom ambigu serait compté, jamais deviné.
- `SOURCE_DECLAREE` n'existe que pour les agents à règles v2. C'est leur mécanisme, connu par construction : ce n'est pas une découverte empirique.
