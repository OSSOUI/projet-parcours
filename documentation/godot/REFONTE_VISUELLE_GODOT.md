# Refonte visuelle de l'interface Godot — 17/12/2026

Objectif : rendre le phénomène Éphémère lisible à l'écran et au projecteur. On ne
touche ni aux moteurs, ni aux règles scientifiques, ni aux contrats d'événements.

Tout est dans la couche de présentation, avec deux adaptations techniques
nécessaires, décrites au §6 :
- `ephemere/campus.py`, l'état que le pont envoie à la scène ;
- `ephemere/narration.py`, la table des faits de la narratrice.

Aucune opération Git n'a été faite. Rien n'est commité.

## 1. Fichiers modifiés et créés

| Fichier | Nature | Contenu |
|---|---|---|
| `godot/main.gd` | modifié | Mise en page (bandeau, scène, panneau repliable, panneau du bas), mode démonstration, textes agrandis, article injecté, trace des demandes d'injection |
| `godot/campus3d_stylise.gd` | modifié | Caméra orthographique par défaut (touche O), cadrage serré, sol et couleurs, végétation allégée, prénoms (touche I) |
| `godot/personnage3d.gd` | modifié | Étudiants × 1,7, disque au sol coloré (porte), anneau gris (a retiré), ruban et losange agrandis |
| `ephemere/campus.py` | modifié | État affiché : `abandon` par agent, texte et provenance des injections, article injecté dans le fil |
| `ephemere/narration.py` | modifié | Un fait obligatoire par `injection.v1` ; interdiction de le rapprocher d'un autre fait dans une interprétation |
| `tests/verifier_clic_godot.py` | modifié | Chaîne demande → accusé → injection → réception ; classement clic humain / simulé / programme / autre client / autre source |
| `godot/verifier_refonte.gd` | créé | Banc Godot avec fenêtre et faux pont : 27 contrôles et captures |
| `tests/donnees_refonte_godot.py` | créé | Scénario contrôlé du banc (état réel, puis 3 événements fabriqués et déclarés) |
| `tests/test_narration_injection.py` | créé | Narration des injections sur un run réel (`demo_d3_direct_llm_106`, 6 injections) |
| `tests/test_verifier_clic.py` | créé | Classement des clics : traces fabriquées, puis trace réelle du banc |
| `documentation/godot/captures/refonte_*.png` | créés | Captures du §8 |

Les diffs de `main.gd` et de `campus.py` contiennent aussi les changements B2 du
Lot 2, faits avant cette refonte et toujours non commités :
- `main.gd` : relevés, accord exprimé, ΔA ;
- `campus.py` : `emergence_flux`.

**Fichiers non modifiés :**
- fichiers gelés Q1/Q2 (`agents_llm.py`, `llm.py`, `population.py`, `rag.py`, `reconstituer_prompt.py`, `contrat.py`, `simuler.py`, `monde.py`) ;
- `pont.py` ;
- `commandes.py` ;
- `narratrice.py` ;
- `representation.gd`.

**Aucun changement de contrat ni de dépendance :**
- le message envoyé au pont reste `{"type":"injection","nature":…,"details":{}}` ;
- aucun schéma d'événement ne change ;
- `VERSION_VALIDATEUR` reste à 4 ;
- aucune bibliothèque n'est ajoutée.

## 2. Caméra et composition (3D)

**Composition.**
- La scène occupe 67,6 % de la largeur : 892 px sur 1 320 de fenêtre logique, sur 518 px de haut. Avant : 874 × 408.
- Le panneau droit (392 px) se replie avec T. La scène passe alors à 1 296 px.
- P passe en mode démonstration, le campus en plein écran.

**Caméra choisie : orthographique isométrique.**
- Plongée de 40°, orientée à 18°.
- O bascule en perspective pour comparer.
- Le parallélisme garde à tous les étudiants la même taille, au fond comme devant. C'est utile pour comparer des groupes ; en perspective, ceux du fond sont plus petits.
- C retrouve toujours la vue d'ensemble, en orthographique comme en perspective.

**Cadrage.** Le cadre le plus serré qui contient l'emprise utile, avec 2 à 3 % de marge. L'emprise utile va des façades arrière jusqu'au début de la dernière rue, qui est vide : la rue reste visible en bas, mais elle ne compte plus dans le cadrage.

**Campus resserré.**
- Colonne de 13 au lieu de 15, rang de 17 au lieu de 20.
- Les étudiants ont 1,55 d'écart et forment au plus 6 colonnes devant leur bâtiment.

**Mesures**, prises sur le même état (`exp_reference_llm_reference_01` à J10, 20 étudiants), à la même fenêtre de 1 320 × 780 :

| | Avant (HEAD 586e59a) | Après | Plein écran (P) |
|---|---|---|---|
| Hauteur d'un étudiant, pieds → tête, en px logiques (médiane) | **6,6** | **29,5** | 44,5 |
| Part du cadre couverte par le campus (largeur / hauteur) | – | 74 % / 85 % | 75 % / 85 % |

La demande était d'agrandir le zoom de 30 à 40 %. Le gain obtenu est bien plus grand :
- environ × 4,5 sur la hauteur d'un étudiant à l'écran ;
- il vient de trois effets : la caméra orthographique, le campus resserré et les personnages × 1,7.

Méthode de la mesure « avant » :
- les trois scripts de HEAD, lus avec `git show` en lecture seule, ont été copiés dans un projet temporaire ;
- ce projet a été lancé sur le même état.

Captures : [avant](captures/refonte_avant_3d.png), [après](captures/refonte_3d_centre.png).

**Couleurs du décor.**
- Sol beige clair `#e7e2d6`, hors campus `#dcd6c8`.
- Rues grises `#b3aea4`, parvis presque blancs.
- Pelouses vert sourd, une derrière chaque bâtiment.
- Végétation : 45 % des arbres en moins, couleurs adoucies ; les massifs de fleurs prennent la couleur des pelouses.
- Les bâtiments gardent leurs couleurs de groupe. Les couleurs vives sont réservées aux sens du ruban.

## 3. Étudiants : états et couleurs

Chaque étudiant est un personnage de 1,7 fois l'ancienne taille. Tout ce qui suit est lu dans l'état reçu du pont ; rien n'est déduit dans Godot.

| État (donnée de l'état) | Marque 3D | Marque 2D |
|---|---|---|
| porte (`porte = true`) | disque au sol et losange, couleur du sens ; ruban vif | pastille pleine, couleur du sens |
| ne porte pas | ni disque ni losange ; ruban terne | cercle clair |
| a retiré le ruban (`abandon` ≠ null et `porte = false`) | anneau gris foncé au sol | anneau en tirets |
| réponse inexploitable (`valide = false`) | cercle rouge | cercle rouge |

**Couleurs** (correspondance réelle de `COULEURS`, inchangée) :

| Sens | Couleur |
|---|---|
| cercle créatif | violet `#7b5cd6` |
| tendance | turquoise `#2a9d8f` |
| suit la foule | orange `#e9a23b` |
| ringard | rouge brique |
| ironie | bleu |
| aucun sens | gris |

Les non-porteurs restent neutres.

**`abandon`** est un nouveau champ de l'état d'affichage, calculé par `campus.py` à partir des `decision.v1` reçues :
- il prend le moment où un porteur reçoit `porte = false` ;
- il est effacé s'il remet le ruban.

Il n'entre dans aucun calcul scientifique. Sur `exp_reference_01`, il donne Adam J02, Nora J07, Yanis J07 et Rayan J19.

Un changement d'état n'est visible qu'à l'arrivée de l'événement :
- l'éclat existant ;
- plus un élargissement bref du disque ou de l'anneau.

**Prénoms.**
- Ils sont affichés au survol et à la sélection.
- La touche I les affiche tous. Ce n'est pas le réglage par défaut : à 20 étudiants, ils se chevauchaient (voir la première capture de travail).
- Les étiquettes gardent une taille lisible en orthographique, grâce à une correction d'échelle de 3,27.

## 4. Interface

**Bandeau supérieur.**
- « Éphémère » et le campus.
- Le jour, « Jour X / Y ».
- L'effectif : LLM, règles, modèle, cloisonnement.
- Le statut de la simulation (en cours, en pause de rejeu, terminée sur `bilan.v1`) et l'état du pont, avec le nombre de messages reçus et de messages rejetés.
- L'adoption, l'accord exprimé et ΔA.
- Les boutons de vue (V), de panneau (T) et de plein écran (P).

**Panneau droit**, repliable avec T :
- l'état des tendances : barre de répartition, sens le plus fréquent, périmètre, run ;
- la légende complète : couleurs et marques ;
- les onglets Récit, Journal, Criée, Réseau et Groupes ;
- la fiche d'un étudiant ou d'un bâtiment au clic, qui indique notamment « a retiré le ruban qu'il portait (Jx) ».

Panneau replié : une légende et une fiche compactes restent sur la scène.

**Panneau du bas.**
- La courbe d'adoption sur l'axe du run entier, avec le temps écoulé grisé.
- Un curseur et une étiquette pour le jour affiché.
- L'accord exprimé en pointillés.
- Les repères des injections et du pic.
- Le bandeau de contre-tendance, sur sa propre ligne : il n'est plus tronqué.
- En rejeu : ◀ ▶❚❚ ▶, et un clic sur la courbe va à ce jour.
- Les boutons d'injection, regroupés en 2 × 2.
- Rien n'est tracé sans relevé reçu.

**Mode démonstration (P).**
- Le campus occupe toute la fenêtre.
- Il reste : une bande haute (jour, adoption, accord, statut), une légende, une mini-courbe des relevés et le bandeau d'événements.

**Texte.**
- Courant : 13 à 14 px.
- Titres et chiffres clés : 15 à 26 px.
- Les derniers textes en 11–12 px (axes, méta-lignes, provenance, fiche) sont passés à 12–13 px.
- Il reste 12 px pour deux valeurs numériques de la fiche agent (score, confiance).

## 5. Injections : trace du clic, texte, narration

### A. Trace du clic

`main.gd` trace chaque demande au moment où elle part, si `EPHEMERE_TRACE` est défini. La ligne contient :
- `ref` (`scene-<ms>-<n>`) ;
- l'origine ;
- le run ;
- le jour affiché ;
- l'heure ;
- un type.

Les trois types :

| Type | Condition |
|---|---|
| `clic_humain` | clic sur le bouton, bouton gauche vu enfoncé par le moteur d'entrées de Godot, dans une vraie fenêtre |
| `clic_simule` | événement de clic remis à la scène par un programme |
| `demande_programme` | appel direct, sans clic |

La chaîne de traçage :
- l'accusé du pont est rattaché à sa demande, dans l'ordre FIFO : le pont traite séquentiellement les messages d'un même client ;
- la trace écrit `ref` et `commande_id` ;
- l'`injection.v1` reçue porte le même `commande_id`, et la trace y ajoute la même `ref`.

`tests/verifier_clic_godot.py` classe chaque `relais_massif` du journal selon la trace. Les classes possibles :
- `clic_humain` ;
- `clic_simule` ;
- `demande_programme` ;
- `autre_client` : `commande_id` inconnu de la trace ;
- `autre_source` : source autre que `scene_godot` ;
- `trace_sans_demande` : trace antérieure à la refonte.

Le verdict :
- il exige un `clic_humain` cohérent (origine souris, bouton enfoncé, affichage non headless) et la chaîne complète jusqu'à la perception par les agents LLM ;
- une trace incohérente est déclassée en `clic_simule` ;
- les deux traces historiques de `runs/` ne contiennent aucun `relais_massif` : le verdict reste un échec, comme avant.

**Limite.**
- Un clic fabriqué au niveau du système, par un outil d'automatisation, passe par le moteur d'entrées comme un vrai clic.
- La trace n'est pas signée.
- Elle établit l'origine dans la scène, pas l'identité de la personne.
- Une validation manuelle reste nécessaire : observateur ou vidéo.

### B. Texte de l'article injecté

`campus.py` ajoute l'injection au fil, à sa place chronologique, sans la fusionner avec un message identique. Elle y apparaît avec :
- l'auteur du monde (« Le journal etudiant » pour `relais_massif`) ;
- le texte exact de `details.texte` ;
- la nature, la source, le `commande_id`, le seq et le statut.

Rien n'est republié : c'est la même `injection.v1`. L'article apparaît dans :
- le Réseau (encadré « ARTICLE INJECTÉ ») ;
- la Criée (provenance) ;
- le Journal (texte et provenance) ;
- le bandeau, pendant 6 s ;
- la courbe (repère).

### C. Narration des injections

**Point de rupture :** `narration.faits()` ignorait `injection.v1`. La narratrice ne pouvait donc rien en dire.

**Correction :**
- un fait par injection : moment, nature, source, texte, statut, et « Le journal ne dit rien de son effet » ;
- ce fait est obligatoire : s'il manque à une narration, il est ajouté aux constats (observation) ;
- une interprétation qui rapproche une injection d'un autre fait est rejetée : coïncidence n'est pas cause ;
- une incertitude qui cite l'injection reste permise ;
- les 11 narrations enregistrées dans `runs/` se rejouent à l'identique, et aucune ne porte sur un run avec injection.

Le Récit marque en rouge les constats d'injection.

## 6. Adaptations hors présentation (nécessaires)

| Fichier | Pourquoi | Effet sur les données scientifiques |
|---|---|---|
| `campus.py` | La scène n'avait ni le texte des injections, ni l'abandon : les reconstruire dans Godot aurait dupliqué la simulation | Aucun. L'instantané gagne seulement des champs (vérifié sur 3 runs : ajouts seulement) |
| `narration.py` | Point de rupture C | Tables de faits sans injection : identiques. Narrations enregistrées : identiques au rejeu |

## 7. Tests

### Tests automatisés exécutés

| Test | Résultat |
|---|---|
| `godot/verifier_refonte.gd` (fenêtre, faux pont, scénario contrôlé) | 27/27 |
| `tests/test_verifier_clic.py` (traces fabriquées, puis trace réelle du banc) | 16/16 |
| `tests/test_narration_injection.py` | tout passe |
| Rejeu des 11 narrations de `runs/` | identique à la référence |
| Suite Python `tests/test_*.py` (46 fichiers) | 46/46 |
| `verifier_recit`, `verifier_inspection`, `verifier_indicateurs` (headless) | toutes les vérifications passent |
| `verifier_2d3d.gd` (fenêtre, vrai pont en rejeu) | 18/18 en v1 et en v2 à 50 agents |
| `verifier_rejeu.gd` (fenêtre, vrai pont en rejeu, `n4_llm_suivi`) | 9/10 ; l'échec « hypothèses reçues » existait déjà (run sans hypothèse) |
| Empreintes SHA-256 de `runs/`, `resultats/f5/`, `references/` | 685/685 identiques avant/après |

### 7.1 Banc de la refonte (`verifier_refonte.gd`)

**Scénario contrôlé, explicitement identifié comme tel.**
- On part de l'état réel d'`exp_reference_llm_reference_01` à la fin de J10. Il est lu par la vraie classe `Campus`.
- Trois événements fabriqués sont ajoutés, marqués `scenario_controle_refonte` :
  - un `relais_massif` qui porte le `commande_id` renvoyé par le faux pont ;
  - le retrait du ruban d'Imane ;
  - une rumeur d'un autre client.
- La narration est construite par `narration.faits`.
- Le faux pont parle le protocole du vrai.
- **Ces captures ne sont pas un run.**

**Les 27 contrôles :**
- **Connexion :** faux pont à l'écoute ; connexion ; 20 personnages construits.
- **Mise en page et caméra :** scène à 67,6 % de la largeur ; vue 3D au centre ; caméra orthographique.
- **Lisibilité mesurée :** étudiants d'au moins 20 px ; campus remplissant au moins 85 % du cadre.
- **Personnages conformes à l'état** (disque, anneau, couleur, disque au-dessus du parvis) : avant et après les événements.
- **Clic sur le bouton :**
  - le message part ;
  - il est identique à l'ancien contrat ;
  - il est noté `clic_simule` ;
  - l'accusé est relié au `commande_id` ;
  - l'`injection.v1` est reçue ;
  - la trace demande → accusé → injection porte la même `ref`.
- **Article injecté :** bandeau avec texte et provenance ; fil ; Criée ; Journal.
- **Autres origines :** demande du programme ; autre client (« demandée hors de cette scène ») ; retrait du ruban (disque → anneau).
- **Narration de l'injection** reçue.
- **Vues :**
  - T élargit la scène ;
  - P passe en plein écran ;
  - T, P et 2D/3D ne changent ni l'état, ni le Journal, ni la Criée.

**Captures du banc :**
- [3D, centre](captures/refonte_3d_centre.png) ;
- [bandeau d'injection](captures/refonte_injection_bandeau.png) ;
- [article dans le fil](captures/refonte_fil_article_injecte.png) ;
- [narration](captures/refonte_recit_injection.png) ;
- [panneau replié](captures/refonte_panneau_replie.png) ;
- [démonstration (P)](captures/refonte_demonstration.png) ;
- [2D](captures/refonte_2d.png) ;
- [perspective (O)](captures/refonte_3d_perspective.png) ;
- [avant la refonte](captures/refonte_avant_3d.png).

### 7.2 Ce que les tests ne montrent pas

- **Le rendu exact.** Un contrôle « visible » vérifie un drapeau, pas des pixels.
  - Exemple réel de ce piège : le disque des porteurs passait le contrôle, mais il était caché sous le parvis (5 cm). C'est la capture qui l'a montré.
  - Correction : disque relevé, et un contrôle de hauteur ajouté au banc.
  - Les captures ont été examinées à l'œil par Claude. Ce n'est pas une validation par l'utilisatrice.
- **Le projecteur.** La lisibilité au projecteur n'a pas été vérifiée.
- **Un vrai clic humain.** Le banc ne produit que des `clic_simule`.

### 7.3 Non-régression

- **Suite Python :** les 46 fichiers `tests/test_*.py` passent. Ils sont lancés un par un, sans argument.
- **`verifier_2d3d.gd`**, en rejeu par `tests/pont_rejeu_isole.py` (copie du run, rien n'est écrit dans `runs/`) : 18/18 sur `exp_reference_llm_reference_01` et sur `p4_aa/p4_aa_n50_g900`, 50 agents, v2.
  - Mesures en v1 : 3D haute qualité 245 img/s, légère 376, plein écran 174, 2D 309.
  - Journaux : [v1](verification/verifier_2d3d_refonte_v1.log), [v2, 50 agents](verification/verifier_2d3d_refonte_v2_n50.log).
  - Capture à 50 agents : [ici](captures/refonte_v2_n50_3d.png).
- **`verifier_rejeu.gd`** sur `n4_llm_suivi` : 9/10. Le seul échec, « hypothèses reçues », est préexistant et identique sur HEAD : ce run n'a pas d'hypothèse.
- **Vérificateurs headless** `verifier_recit`, `verifier_inspection` et `verifier_indicateurs` : toutes les vérifications passent.
- **Empreintes :** les 685 fichiers de `runs/`, `resultats/f5/` et `references/` ont le même SHA-256 avant et après.
- **Fichiers gelés :** aucun n'apparaît dans `git diff` (lu en lecture seule).
- **Journal du banc :** [verifier_refonte.log](verification/verifier_refonte.log).

## 8. Critères d'acceptation

| Critère | Implémenté | Testé automatiquement | Testé manuellement | Non démontré |
|---|---|---|---|---|
| 1. Campus 3D plus grand, moins de vide | oui | oui (taille et remplissage mesurés) | captures relues par Claude | lecture au projecteur |
| 2. Caméra isométrique, vue d'ensemble retrouvable (C) | oui | orthographique vérifiée ; C non testée | – | – |
| 3. Sol neutre, décor contrasté, moins de végétation | oui | non | captures relues par Claude | jugement de l'utilisatrice |
| 4. Étudiants identifiables, états et couleurs conformes | oui | oui (conformité de l'état) | captures relues par Claude | prénoms au survol non testés |
| 5. Scène sur 65–70 % de la largeur, panneau repliable | oui | oui | – | – |
| 6. Bandeau et évolution temporelle sans fausse statistique | oui | partiellement (indicateurs B2, courbe sur relevés) | captures | navigation par clic dans la courbe en rejeu |
| 7. Texte lisible (≥ 13 px courant) | oui, sauf deux valeurs en 12 px | non | captures | projecteur |
| 8. Trace du clic humain | oui | chaîne et classement (clic simulé) | **non réalisé** | un vrai clic humain sur un run réel |
| 9. Texte injecté visible avec provenance | oui | oui | captures | – |
| 10. Narration des injections | oui | oui (faits, validation, réception) | – | une narration réelle par Ollama sur un run avec injection (interdit pendant ce lot) |
| Mode démonstration (P) | oui | oui (géométrie) | capture | projecteur |

## 9. Problèmes et réserves

- **Le rendu 3D n'a pas été validé par l'utilisatrice.**
- **Aucun clic humain réel n'a été tracé.** Pour le faire :
  - lancer un run v1 en direct avec `EPHEMERE_TRACE` ;
  - cliquer « Relais massif » ;
  - passer `tests/verifier_clic_godot.py` sur le journal et la trace.
- **Aucune narration Ollama réelle sur une injection** (pas de LLM dans ce lot). La chaîne est testée jusqu'à la table de faits et à l'affichage.
- **Les prénoms ne sont pas tous affichés par défaut** (touche I), pour éviter les chevauchements. Avec 50 agents, les étudiants forment plusieurs rangs devant leur bâtiment.
- **En mode P**, le bandeau d'événement peut masquer l'étiquette du bâtiment du fond pendant 6 s. Une marge haute de 8 % coûtait 11 points de remplissage.
- **Adoption, deux valeurs en mode P** : la mini-courbe ne trace que les relevés, et le bandeau donne l'état courant. Elles peuvent différer entre deux relevés : 65 % contre 60 % dans le scénario contrôlé, après le retrait.
- **Deux valeurs numériques de la fiche agent** restent en 12 px.
- **À 50 agents, les grands groupes se chevauchent** : un groupe de 16 forme trois rangs qui atteignent le toit du bâtiment de devant ([capture](captures/refonte_v2_n50_3d.png)). Avec 20 agents, il n'y a pas de chevauchement.
- **Porteurs « aucun sens »** : en v2, leur disque est gris. C'est la donnée réelle, mais il se distingue moins bien.
