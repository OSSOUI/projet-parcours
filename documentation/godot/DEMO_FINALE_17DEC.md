# Démonstration Godot finale (17/12/2026, branche `demo-v1`)

Commits : `e806bed` (pont : bloc `execution`), `de0b02a` (P1), `838ad05` (P2), `c5c98cd` (P3).
Aucun contrat d'événements, aucun événement Kafka, aucun comportement d'agent modifié.

## Ce qui a changé

**P1, lisibilité et fonctions essentielles**
- Étiquettes des bâtiments : dessinées en 2D sur fond sombre, jamais coupées, sans chevauchement ; effectif porteur et sens le plus fréquent par bâtiment (« indéterminé » en cas d'égalité).
- En-tête : jour, adoption, accord exprimé, sens le plus fréquent du campus.
- Bande d'état toujours visible, plein écran compris : effectif par moteur (LLM 7B / 3B / règles), mode, horloge simulée, temps réel du run, pont, appels LLM, latence, délais, incidents par nature. Ce qui manque au flux s'affiche « N/D » (appels avant le bilan, latences en rejeu). Le pont fournit ces valeurs dans `instantane()["execution"]`, lu depuis l'en-tête du run, les décisions et le bilan.
- Inspection : moteur, état, ruban, sens, dernière décision et sa justification telle que reçue (« aucune justification fournie par le moteur » sinon) ; pour un agent à règles, la règle et le seuil du message. En plein écran aussi.
- Injections : texte et signature (rumeur), texte (relais massif, tendance rivale), rien pour le cloisonnement ; accusé, état, agents touchés, jour. Mention « au prochain pas simulé · moment et intensité non réglables ». Champs vides : même message qu'avant (`details: {}`).
- Compteur d'incidents cliquable : ouvre le Journal filtré sur les incidents.
- Marche des messages privés par les rues, lissée.

**P2, ambiance et identité**
- `godot/theme_ephemere.gd` : toutes les couleurs et la forme de chaque sens (losange, triangle, rond, anneau, carré, tiret) en un seul fichier.
- Lumière : ciel en dégradé, soleil plus bas et plus chaud, ombres marquées, moins d'ambiante ; SDFGI et brouillard coupés.
- Cœur du campus à l'ouest : fontaine, mât et drapeau, panneau d'affichage, bancs, chemins.
- Identité des lieux (chevalets, but et ballon, masques, chaises et ardoise, plaques des résidences), mobilier, arceaux, vélos, panneaux fléchés : tous dans le nœud `Decor`, masquable (X) ; micro-animations (drapeau, jet d'eau) arrêtables (Maj+X).
- Étudiants : anneau plus large avec liseré sombre, ombre de contact, repère en forme du sens, accessoires tirés de l'identifiant (aucune donnée).
- Message privé réel : trait en arc + bulle entre émetteur et destinataire, coloré par le sens transmis s'il existe, gris sinon.

**P3** : orientation de repos des étudiants (±16°, fixe, tirée de l'identifiant), contraste des textes d'état (ALERTE 5,0:1 et VERT 4,6:1 sur le fond).

## Fidélité

Tout mouvement présenté comme un comportement correspond à un événement reçu (marche, bille, onde, trait). Le décor et ses animations sont dans `Decor` et ne lisent aucune donnée. Aucune flânerie n'a été ajoutée.

## Tests (17/12)

- `godot/verifier_demo.gd` (nouveau, sur un run réel rejoué par `Campus`) : toutes les vérifications passent, dont le décor masqué sans effet sur l'état ni les indicateurs.
- `verifier_refonte.gd`, `verifier_indicateurs.gd`, `verifier_recit.gd`, `verifier_inspection.gd`, `verifier_2d3d.gd` : passent. `verifier_rejeu.gd` : un échec, déjà présent avant les changements (« des hypothèses sont reçues (0) » : le run n4_llm_suivi n'en a pas).
- Python : `tests/test_bande_etat.py` 21/21 ; suite 44 OK et les 4 échecs de référence connus (`test_contexte_memoire`, `test_interactions`, `test_memoire_niveaux`, `test_rag_memoire`).
- Non-régression du pont : instantanés identiques avant/après sur 6 runs réels.
- 50 agents (`c7_20261202_n50`) : 6,9 ms par image, en vue normale comme en plein écran.

## Limites

- Le moment et l'intensité d'une injection ne sont pas réglables (le contrat ne les porte pas).
- Appels LLM connus seulement au bilan ; latences et délais du pont « N/D » en rejeu.
- Le cœur du campus est à l'ouest, pas entre les rangées (sinon masqué par les bâtiments avec la caméra inclinée).
- Scénario de `verifier_refonte` : son « temps réel » est artificiel (événements fabriqués du banc, horodatés à l'exécution).

## Lancer

```bash
python3 pont.py                                                   # direct (Kafka)
python3 pont.py --rejeu runs/exp_reference_llm_reference_01.jsonl  # rejeu, sans LLM
Godot --path godot
```

Captures : `captures_demo_finale/` (avant : `avant_refonte.png` ; après : `apres_*.png`).
