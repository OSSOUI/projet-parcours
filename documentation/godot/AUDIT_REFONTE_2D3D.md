# Refonte visuelle 2D / 3D : audit de l'existant (étape A)

Date : 12/12/2026. Lecture du code et mesures sur la scène actuelle. Le projet n'a pas été modifié.

## 1. Environnement

| Élément | Constat |
|---|---|
| Godot | **4.7.2 stable**, `~/Applications/Godot.app`. Il existe aussi une version mono dans `~/Downloads`, inutile ici. Godot est lançable en ligne de commande, avec fenêtre, captures et `--disable-vsync` |
| Rendu | Forward+, fenêtre de 1320 × 780, `stretch canvas_items`. SSAO, SSIL et brouillard volumétrique activés dans `project.godot` |
| Machine | Apple M3 Pro, écran Retina de 3024 × 1964 |
| Projet | `godot/` : `main.tscn` (un `Node2D`), `main.gd` (1 460 lignes), `campus3d.gd` (1 067 lignes), `verifier_rejeu.gd`, `verifier_recit.gd`, polices Noto. **Aucun modèle 3D, texture ni ressource importée** : toute la 3D est faite de primitives créées en code |
| Tests Godot existants | `verifier_rejeu.gd` (application réelle branchée sur `pont.py --rejeu`, touches simulées, captures) et `verifier_recit.gd` |

## 2. Architecture actuelle

```
moteur (simuler.py) --Kafka--> pont.py --WebSocket ws://localhost:8765--> main.gd
                                  |  (rejeu : pont.py --rejeu runs/x.jsonl)
                                  +-- état complet (campus.instantane) + événement + narrations
main.gd (Node2D)
  ├─ reçoit : etat (instantané), evenement, narration, accuse
  ├─ _placer()  : mise en page 2D (un bâtiment par groupe, étudiants en grille)
  ├─ _draw()    : plan 2D, courbe, tableau B1, panneau (fiche ou récit), boutons
  └─ vue3d = campus3d.gd (SubViewportContainer, à la place du plan)
        ├─ mettre_a_jour(etat, voisins) : reconstruit le décor si les agents changent
        ├─ sa propre mise en page 3D (_places), ses chemins, ses couleurs
        └─ animer_message / eclater : appelés par main.gd sur les événements
```

**Points clés :**

- **La scène n'a aucune logique de simulation.** Elle affiche l'instantané envoyé par le pont
  (`ephemere/campus.py`), recalculé côté Python à chaque événement.
- **Le basculement 2D / 3D existe déjà** (touche V, bouton « plan 2D / vue 3D »). La 3D remplace
  seulement la zone du plan. Le panneau, la courbe, le tableau B1 et les boutons restent en 2D et
  sont communs aux deux modes.
- **L'état est déjà partagé** : `main.gd` garde un seul `etat`, et les deux rendus le lisent.
  Mesuré : après V puis V, on retrouve le même jour, les mêmes événements vus (209) et la même
  sélection (`adam`).
- **Ce qui est dupliqué** : chaque rendu calcule sa propre mise en page (`main._placer` et
  `campus3d._construire`), son groupe d'agent et ses couleurs.
- **Ce qui est couplé** : `main._animer` ne déclenche l'animation 3D que si l'agent a une position
  **2D** (`positions.has(de)`).

## 3. Données réellement disponibles

### 3.1 Par agent (`etat.agents`, construit par `campus.py`)

- **Toujours** : `id`, `nom`, `profil`, `groupe`, `moteur` (règles ou LLM), `porte`, `categorie`
  (sens du ruban), `sens`, `raison`.
- **Selon le modèle** :
  - v1 : mémoire, sources ;
  - v2 : croyances, confiance, `termes` du score, ce qu'il a vu (`vu`), sources de ses changements.
- **Aussi** : `valide` (réponse inexploitable, A4).

### 3.2 Pour le monde

- `liens` : le réseau, avec un type par lien.
- `regards` et `regards_t` : qui a vu qui ce jour-là, d'après `perception.v2`.
- `fil` : les 12 derniers messages.
- `historique` : la courbe.
- `injections`, `contre_tendances`, `sens_groupes` : le tableau B1.
- `indicateurs`, `jours`.
- `rejeu` : jour, nombre de jours, pause.

### 3.3 Événements visibles

| Événement | Ce que la scène montre aujourd'hui |
|---|---|
| `publication.v1`, `publication.v2`, `replique.v1` | Privé (destinataire) : une bille en 2D. En 3D, l'expéditeur **marche** vers le destinataire, reste le temps de l'échange, puis revient. Public : une onde |
| Changement de `porte` ou de `categorie` | Un éclat en 2D, un petit saut en 3D |
| `injection.v1` | Un bandeau et un repère sur la courbe |
| Contre-tendance | Un bandeau d'alerte |

### 3.4 Ce qui N'EXISTE PAS dans le moteur

C'est le point le plus important pour la suite.

- **Aucune position, aucune orientation, aucun déplacement d'agent.** Le modèle n'a pas d'espace :
  le « lieu » où l'on se croise est le groupe (en-tête de `main.gd` et `campus3d.gd`).
  Toute position affichée est une **mise en page déterministe**, calculée à partir du groupe et de
  l'ordre des agents.
- **Aucun bâtiment autre que les 6 groupes** (`atelier_design`, `cafeteria`, `asso_sportive`,
  `residence_a`, `club_humour`, `residence_b`). Rues, mobilier et végétation ne peuvent être que du
  décor.
- **Aucun écran Journal ni La Criée** dans Godot.
  - Le panneau montre soit le récit de la narratrice (constats, hypothèses à part avec H), soit le
    « réseau interne » (le fil, touche N).
  - La Criée (les documents du corpus) n'est jamais envoyée à la scène.
  - Décision du 12/12 (mission P2–P5) : « pas de nouveaux écrans Journal ou La Criée ».
- **Le flux ne contient pas la liste des événements passés** : à la connexion ou après un saut de
  rejeu, la scène ne reçoit qu'un instantané. Un panneau « Journal » ne pourrait donc lister que les
  événements reçus depuis.

## 4. Représentation actuelle

| | 2D (`main.gd`) | 3D (`campus3d.gd`) |
|---|---|---|
| Agent | Pastille avec initiales ; plein s'il porte, vide sinon ; couleur = sens | Capsule et tête sphérique, anneau lumineux au poignet s'il porte ; corps pâle sinon ; liseré rouge si la réponse était inexploitable |
| Bâtiment | Rectangle en relief, nom et « n/m portent » | Boîte avec toit plat, 5 fenêtres, porte, lampe de porche (ombres), étiquette 3D |
| Monde | Plan clair, ponts du réseau en arcs | Dalle d'herbe 60 × 50, parvis gris, allées, arbres sphériques sur les côtés |
| Mouvement | Aucun | Marche **uniquement** sur un message privé réel (allées fixes, pas de navigation) |
| Caméra | — | Orbite (glisser), zoom à la molette (10 à 60 m), tangage de 15° à 85°, perspective FOV 38°. **Pas de déplacement latéral, de recentrage ni de suivi** |
| Sélection | Clic sur la pastille | Clic (lancer de rayon), signal `agent_clique`, même `selection` |
| Fiche | Panneau 2D commun : identité, groupe, moteur, sens, croyances, score, ce qu'il a vu, sources | Identique |

Lecture des captures :

- Les bâtiments sont des boîtes, toutes semblables.
- Les étudiants sont des pions identiques.
- Les étiquettes 3D se chevauchent (nom du bâtiment et « n ponts »), et les prénoms deviennent
  illisibles au-delà de 20 agents.
- Les parvis gris dominent l'image.

## 5. Mesures de référence (scène actuelle)

Méthode :

- Rejeu de `runs/p4_aa/p4_aa_n50_g900.jsonl` (v2, **50 agents**) et de `runs/c1_llm_01.jsonl` (v1,
  20 agents, avec narrations), à partir de **copies** dans un dossier temporaire.
- Rejeu mis en pause au jour 3, puis 5 s de mesure par mode.
- Les scripts sont hors du projet, dans le scratchpad.

| 50 agents, sans vsync | Img/s moy. | Pire image | Appels de dessin | Primitives | Mémoire vidéo |
|---|---|---|---|---|---|
| 3D haute qualité | 148,5 | 24,4 ms | 953 | 2 139 922 | 716 Mo |
| 3D légère (touche G) | 154,9 | 24,6 ms | 953 | 2 139 922 | 280 Mo |
| 2D | 153,0 | 18,9 ms | 428 | 14 266 | 283 Mo |

**Autres mesures :**

- Avec la synchronisation verticale, la scène plafonne à la fréquence de l'écran : 60 ou 107–120
  img/s selon l'écran où s'ouvre la fenêtre.
- Mémoire statique : environ 120 Mo. Chargement de la scène : 151 ms.
- **Pic au démarrage de la 3D** : 450 ms pour une image, une seule fois (compilation des shaders et
  du SDFGI). Il ne se reproduit pas quand on relance.

**Interprétation :**

- La 2D et la 3D ont la même cadence. Le coût principal n'est donc pas la 3D : `main.gd` appelle
  `queue_redraw()` à chaque image et redessine tout le plan et le panneau.
- En 3D, les 2,1 millions de primitives viennent surtout du rendu de qualité : SDFGI, 6 lumières de
  porche avec ombres en cube, ombres en 4 cascades.
- Il y a de la marge pour des personnages plus riches, à condition de partager les maillages et les
  matériaux.

## 6. Risques et contraintes repérés

1. **`pont.py --rejeu runs/x.jsonl` écrit `runs/x.pont.json`.** Observé dans le dossier temporaire
   pendant cet audit. Lancé en place, le pont écraserait un fichier historique.
   **Tout essai Godot doit passer par une copie** (lanceur qui redirige `RACINE`).
2. Les positions affichées ne viennent pas du moteur et ne le peuvent pas (§3.4). Le rapport et
   l'interface doivent le dire : ce sont des places attribuées, pas des positions simulées.
3. Les animations doivent rester liées à des événements réels. La marche n'existe aujourd'hui que
   pour les messages privés, conformément à F6 (aucun trajet sans événement). Une animation
   d'attente sur place ne représente aucune interaction : elle est acceptable si on la déclare comme
   telle.
4. Aucun pack d'assets dans le dépôt, et l'interdiction de télécharger des packs non vérifiés.
5. Échéance : la soutenance a lieu le 18/12. La 3D actuelle fonctionne et a été vérifiée. Elle doit
   rester disponible tant que la nouvelle n'est pas validée.
6. `main.gd` mélange réception des données, mise en page 2D, dessin et interface : la couche
   commune doit être extraite sans changer ce que montre la 2D.

## 7. Proposition d'architecture (à valider)

```
pont (inchangé) ──> main.gd : réception, état unique (inchangé)
                       └─> representation.gd (NOUVEAU, sans dessin)
                              agents : id, nom, groupe, profil, moteur, porte, sens, valide,
                                       place attribuée (déterministe), apparence (déterministe, hash de l'id)
                              bâtiments : groupe, nom lisible, effectif, porteurs
                              liens, regards du jour, événements visuels (file datée, depuis les événements reçus)
                       ├─> rendu 2D : main.gd _draw (même image qu'aujourd'hui)
                       └─> rendu 3D : campus3d (refondu) ou nouveau fichier, lit la même représentation
panneaux communs (2D, repliables) : fiche, récit de la narratrice, [Journal], [La Criée], courbe, B1
```

- **Fichiers modifiés** : uniquement `godot/` (scène et scripts) et la documentation. Rien côté
  Python : ni moteur, ni pont, ni Kafka, ni prompts.
- **Personnages et bâtiments** : construits en code (low-poly). Maillages et matériaux partagés,
  apparence déterministe dérivée de l'identifiant. Animations de marche et d'attente faites par
  transformations des membres, sans squelette importé.
- **Caméra** : vue en plongée par défaut, en perspective, orientée à 45° et cadrée sur le campus.
  Puis orbite, tangage, zoom, déplacement, recentrage sur le campus et suivi de l'agent sélectionné.
- **Tests** : un script Godot de vérification (même principe que `verifier_rejeu.gd`) qui rejoue une
  copie de run et vérifie :
  - mêmes identifiants et même état dans les deux modes ;
  - bascule sans perte ;
  - événements reçus identiques ;
  - narrations ;
  - mesures à 50 agents ;
  - captures comparatives.
