# Refonte du monde visuel : double représentation 2D / 3D dans Godot

*12 décembre 2026. Branche `integration/docker-essai`. Rien n'est commité. L'audit préalable (étape A) est dans [AUDIT_REFONTE_2D3D.md](AUDIT_REFONTE_2D3D.md).*

**Verdict.** Le mode 3D n'est pas une scène de démonstration :
- il affiche les agents réels, reçus du pont, avec leurs identifiants et leur état ;
- il est vérifié sur deux runs enregistrés, rejoués par le vrai pont : un run v2 de 50 agents et un run v1 de 20 agents avec narratrice ;
- on bascule entre 2D et 3D sans rien perdre, et le Journal, La Criée et la narratrice restent accessibles dans les deux modes.

**Ce qui reste à faire.**
- Une vérification en direct, sur une simulation lancée (moteur + Kafka), n'a pas été faite dans cette mission.
- Les contrôles de caméra à la souris restent à essayer à la main.

Voir H.

---

## A. Ce qui a été réalisé

| Étape | Résultat |
|---|---|
| A. Audit | Fait : [AUDIT_REFONTE_2D3D.md](AUDIT_REFONTE_2D3D.md) |
| B. Couche commune | `godot/representation.gd` : un modèle de représentation unique, lu par les deux rendus |
| C/D. Mode 3D | `godot/campus3d_stylise.gd` (campus, caméra, animations) et `godot/personnage3d.gd` (personnages) |
| E. Intégration | `godot/main.gd` : bascule 2D/3D, onglets Journal et La Criée, fiches agent et bâtiment, sélection commune |
| F. Validation | `godot/verifier_2d3d.gd` : les 12 tests de la mission, les captures, les mesures. `tests/pont_rejeu_isole.py` : rejeu sans écrire dans `runs/` |

### Décisions de l'étudiante (12/12), appliquées

1. **Places attribuées.**
   - Chaque étudiant a une place fixe, calculée, devant le bâtiment de son groupe, dans l'ordre de l'état.
   - Il marche seulement quand un message privé réel part vers un autre groupe.
   - L'animation d'attente est décorative et déclarée comme telle.
   - La fiche 3D l'écrit : « place attribuée devant son bâtiment : le moteur ne simule pas l'espace ».
2. **Journal et La Criée : deux onglets, sans toucher au pont.**
   - Le Journal liste les événements reçus par la scène, avec `run#seq`. Il se déclare incomplet après une connexion tardive ou un saut de jour.
   - La Criée regroupe les publications publiques et les injections. Les messages privés n'y figurent pas.
3. **Ressources construites en code.** Aucun pack d'assets, aucune dépendance ajoutée.
4. **Ancienne 3D conservée en secours.** `godot/campus3d.gd` est inchangé (empreinte identique) et reste accessible par Maj+V.

### Commandes

| Touche / geste | Effet |
|---|---|
| V | 2D ↔ 3D |
| Maj+V | 3D stylisée ↔ 3D d'origine (secours) |
| P | Replier ou déplier les panneaux : campus 3D en plein écran |
| N | Onglet suivant : Récit → Journal → La Criée → Réseau interne |
| L | Traits : regards du jour ↔ réseau (en 3D, le réseau montre aussi les sentiers entre groupes) |
| Échap | Désélectionner |
| ZQSD / WASD (touches physiques) | Déplacer la caméra |
| A/E (Q/E en QWERTY) | Tourner |
| Page préc. / suiv. | Incliner |
| + / − ou molette | Zoom |
| C | Recentrer : vue d'ensemble isométrique |
| F | Suivre l'agent sélectionné |
| Glisser gauche | Orbite |
| Glisser droit ou milieu | Déplacement |
| Clic | Agent, sinon bâtiment, sinon désélection |

---

## B. Ce qui fonctionne en 2D

**Le plan 2D est identique à l'avant-refonte, au pixel près.**
- Méthode : même état (saut au jour 3, pause), capture avant et après, comparaison de la zone du plan (0,0 → 910×780).
- Résultat : **0 pixel différent** sur le run v2 de 50 agents comme sur le run v1 de 20 agents.
- Seul le panneau de droite change, à partir de la rangée d'onglets.

Captures : [avant](captures/avant_2d_v2_n50.png) / [après](captures/apres_2d_v2_n50.png).

**Les tests Godot existants passent toujours.**
- `verifier_rejeu.gd` : 10/10, sur une copie de `verif_godot_hyp` (1 032 événements, adoption 0,75).
- `verifier_recit.gd` : 8/8.

**Nouveautés en 2D :**
- onglets Journal et La Criée ;
- fiche de bâtiment (clic sur la zone d'un groupe) ;
- la sélection est partagée avec la 3D.

---

## C. Ce qui fonctionne en 3D

**Le campus.**
- Il est construit à partir du plan des groupes de l'état (même grille que le plan 2D).
- Six bâtiments distincts :
  - atelier : toits en sheds ;
  - cafétéria : auvent et terrasse ;
  - asso sportive : toit en berceau et panier ;
  - résidence A : pignon ;
  - résidence B : toit plat et panneaux ;
  - club humour : fronton et marquise.
- Chaque bâtiment a son parvis et un nom lisible à toute distance, avec « n/m portent » tiré de l'état.
- Autour : rues et allées, arbres, buissons, lampadaires et bancs. Ce décor est placé avec une graine fixe et ne porte aucune information.

**Les personnages.**
- Un personnage par agent réel ; aucun personnage fictif.
- Apparence déterministe, tirée de l'identifiant : teint, cheveux, coiffure, taille.
- La chemise prend la couleur du groupe.
- Ce qui vient de l'état :
  - le **ruban au bras** porte la couleur du sens et s'allume si l'agent porte ;
  - un **losange** apparaît au-dessus de la tête des porteurs ;
  - un **anneau rouge** signale une décision invalide.

**La caméra hybride.**
- Par défaut, une vue d'ensemble isométrique (48°, orientée à 32°), cadrée automatiquement sur tout le campus.
- Exploration libre : orbite, inclinaison, zoom, déplacement, recentrage, suivi d'un agent.

**Les animations : uniquement sur des événements réels.**
- `publication` ou `replique` privée vers un autre groupe : l'agent marche par les rues jusqu'au destinataire, puis revient.
- Message privé dans le même groupe : échange de gestes prolongé.
- Agent déjà occupé : une bille part de l'émetteur vers le destinataire.
- Publication publique : une onde.
- Injection : un éclat.
- Hors de ces cas, l'animation d'attente est décorative.
- **En pause, aucune animation** : c'est vérifié.

Captures (run v2, 50 agents, jour 3) :
- [vue d'ensemble](captures/v2_n50_3d_stylise_vue_ensemble.png)
- [vue réseau](captures/v2_n50_3d_stylise_reseau.png)
- [agent suivi](captures/v2_n50_3d_stylise_agent_suivi.png)
- [fiche bâtiment](captures/v2_n50_3d_stylise_batiment.png)
- [plein écran](captures/v2_n50_3d_stylise_plein_ecran.png)
- [3D d'origine (secours)](captures/v2_n50_3d_origine_secours.png)

Run v1 : [vue d'ensemble](captures/v1_c1_3d_stylise_vue_ensemble.png), [agent suivi avec fiche](captures/v1_c1_3d_stylise_agent_suivi.png).

---

## D. Comment les deux modes partagent les mêmes données

```
moteur ──▶ journal du run / Kafka ──▶ pont.py (inchangé) ──WebSocket──▶ main.gd
                                                                         │
                                                       état reçu (etat), événements
                                                                         │
                                                                         ▼
                                                  representation.gd (construire)
                                  agents par id et par groupe, plan des groupes (cases),
                                  rang dans le groupe, voisins, ponts entre groupes,
                                  changements d'état, événements visuels
                                     │                     │                     │
                                     ▼                     ▼                     ▼
                              plan 2D (main.gd)   campus3d_stylise.gd   campus3d.gd (secours)
```

- **Une seule source.**
  - `main.gd` reçoit l'état du pont et construit une fois le modèle de représentation.
  - Les trois rendus le lisent ; aucun ne calcule d'état.
  - Godot ne contient aucune logique de simulation.
- **Mêmes identifiants, même ordre.**
  - Les places 2D et 3D sont dérivées des mêmes `cases` et du même `rang`.
  - Le test 4 vérifie le groupe et l'ordre, agent par agent.
- **Une seule sélection.**
  - `selection` (agent) et `selection_batiment` vivent dans `main.gd` et sont transmises aux vues.
  - Une fiche ouverte en 3D reste ouverte en 2D.
- **La bascule ne reconstruit rien.**
  - Basculer ne fait que montrer ou cacher des vues.
  - Le test 5 vérifie que l'état reste le même objet, et que les personnages 3D restent les mêmes instances, après 4 V et 2 Maj+V.
- **Les événements visuels sont lus dans un seul code.**
  - `representation.evenement_visuel(evt)` traduit `publication.v1/v2`, `replique.v1` et `injection.v1`.
  - Les autres schémas ne produisent aucune animation.

---

## E. Ce qui a été préservé

**Le moteur et la chaîne.** Rien n'est modifié en amont de Godot :
- moteur, prompts, règles, graines, mémoire ;
- `pont.py`, Kafka ;
- `runs/`, `resultats/f5/`, les références de non-régression, l'environnement Docker Windows.

`git status` le confirme : seul `godot/main.gd` est modifié parmi les fichiers suivis.

**Les rejeus n'écrivent jamais dans `runs/`.**
- Constaté pendant l'audit : `pont.py --rejeu runs/x.jsonl` écrit `runs/x.pont.json` à côté du run.
- Tous les rejeus de cette mission passent donc par `tests/pont_rejeu_isole.py`. Ce lanceur copie le run dans un dossier temporaire et y redirige `RACINE`, sans modifier `pont.py`.

**Le Journal.**
- Il liste les événements que la scène a reçus, dans l'ordre, avec `run#seq` et la nature de chaque ligne : observé, publié, calculé, injection.
- Après une connexion tardive ou un saut de jour, il commence par « depuis J.. (instantané) ; le journal complet : runs/… ».
- Il garde les 600 dernières lignes.
- Les perceptions peuvent être masquées : le filtre est affiché.

**La Criée.**
- Elle contient les publications publiques (portée ≠ personne) et les injections.
- Les publications identiques sont fusionnées (« repris ×3 »).
- Après un saut, elle repart du fil public de l'instantané.
- Elle indique que les documents du corpus ne sont pas transmis à la scène.

**La narratrice.**
- Son affichage est inchangé : constats d'abord, hypothèses masquées (H).
- L'en-tête dit désormais : « un résumé, pas la source : le Journal fait foi ».

**Les statistiques sont celles du pont, affichées telles quelles.**
- Le test 10 vérifie que l'adoption affichée est égale à la part des porteurs dans l'état, et au nombre de losanges dessinés en 3D, en 2D comme en 3D.

---

## F. Performances mesurées

**Conditions de mesure.**
- MacBook M3 Pro, Godot 4.7.2 Forward+, sans vsync (`--disable-vsync --max-fps 0`).
- Fenêtre 1320×780, rejeu en pause au jour 3, 4 s par mesure.
- Run v2 `p4_aa_n50_g900`, **50 agents**.

Les mesures varient d'environ ±15 % d'un passage à l'autre. Elles viennent de [verifier_2d3d_v2_n50.log](verification/verifier_2d3d_v2_n50.log).

| Mode | Img/s | Pire image | Appels de dessin | Primitives |
|---|---|---|---|---|
| **Avant refonte** (étape A) : 3D d'origine, haute qualité | 148 | 24,4 ms | 953 | 2,14 M |
| Avant refonte : 2D | 153 | – | 428 | – |
| **3D stylisée, haute qualité** (SDFGI, SSAO, SSIL, ombres) | 244–316 | 13–18 ms | 614 | 0,32 M |
| 3D stylisée, qualité légère (G) | 363–490 | 3–22 ms | 614 | 0,32 M |
| 3D stylisée, plein écran (1284×664) | 203–223 | 6–16 ms | 530 | 0,32 M |
| 3D d'origine (secours), même run | 175–192 | 6–13 ms | 816 | 1,84 M |

**Comparaison 2D avant/après à conditions identiques.** Même run, jour 3, pause, même panneau, trois mesures :
- avant : 242 img/s ;
- après : 237 img/s, soit −2 % ;
- **428 appels de dessin et 14 266 primitives dans les deux cas**.

La ligne « 2D » du vérificateur (123 img/s, 1 009 appels) a été prise avec un autre contenu de panneau, après la lecture. Elle ne se compare pas à la référence.

**Construction.**
- Le campus 3D se construit en 7,8 ms (50 agents) ou 5,0 ms (20 agents).
- La bascule ne reconstruit rien.

**Mémoire.**
- Statique, à conditions identiques (mesure A/B en 2D) : 133 Mo, contre 122 Mo avant, soit +11 Mo. Les deux vues 3D existent en permanence. En fin de vérification, après la lecture et avec le Journal rempli : 167 Mo.
- Vidéo, selon le moniteur Godot : 1,26 Go en haute qualité, 0,83 Go en qualité légère. Avant la refonte : 0,72 Go avec la seule 3D d'origine.
- La 3D d'origine, gardée en secours, explique une partie de cet écart (voir H).

**Conclusion.** Avec 50 agents, la 3D stylisée est plus fluide que l'ancienne 3D. Elle reste au-dessus de 200 img/s en haute qualité, et la pire image mesurée est inférieure à 25 ms (au moins 40 img/s ponctuellement). Avec vsync, l'affichage est plafonné à la fréquence de l'écran.

---

## G. Tests exécutés et résultats

Le vérificateur `godot/verifier_2d3d.gd` fait tourner l'application réelle (`main.tscn`), branchée sur `pont.py --rejeu` lancé par `tests/pont_rejeu_isole.py` :

```
python3 tests/pont_rejeu_isole.py runs/<run>.jsonl <tmp> 0.01 &
Godot --disable-vsync --max-fps 0 --path godot -s res://verifier_2d3d.gd -- <images> <tmp>/runs/<run>.jsonl 3 4
```

Résultats :
- run v2, 50 agents : **18/18 vérifications** ;
- run v1, 20 agents, 5 narrations : **19/19 vérifications**.

Journaux : [v2](verification/verifier_2d3d_v2_n50.log), [v1](verification/verifier_2d3d_v1_c1.log).

| # | Test de la mission | Comment c'est vérifié | v2 n50 | v1 c1 |
|---|---|---|---|---|
| 1 | La simulation fonctionne en 2D comme avant | Plan 2D au pixel près, `verifier_rejeu.gd` 10/10, `verifier_recit.gd` 8/8, mesure A/B | ok (0 px) | ok (0 px) |
| 2 | La simulation fonctionne en 3D | Connexion au pont ; un personnage par agent de l'état | ok 50/50 | ok 20/20 |
| 3 | Même identifiant dans les deux modes | Ensembles d'identifiants égaux : état = plan 2D = 3D stylisée = 3D d'origine | ok | ok |
| 4 | Position = même état du monde | En 2D, chaque agent est dans la zone de son groupe. En 3D, il est devant le bâtiment de son groupe. L'ordre dans le groupe est le même en 2D et en 3D | ok | ok |
| 5 | La bascule ne réinitialise rien | 4 V et 2 Maj+V : jour, agents, indicateurs, sélection, Journal, Criée, récit et onglet inchangés ; même objet d'état ; mêmes instances de personnages | ok | ok |
| 6 | Le Journal reçoit les mêmes événements | Lecture avec bascule 2D→3D en cours de route. Les schémas reçus sont comparés, ligne à ligne, à la tranche du run. Chaque ligne porte son `seq`. Même test : la sélection 3D ouvre la fiche du même agent, la fiche bâtiment est tirée de l'état | ok : 720 reçus, 600 retenus | ok : 92/92 |
| 7 | La Criée conserve les publications | Toutes les publications publiques de la tranche y sont | ok (9) | ok (7) |
| 8 | La narratrice continue | Les narrations progressent pendant la lecture, et aucune n'est postérieure à l'instant affiché | sans objet (aucune narration enregistrée) | ok (3 → 5) |
| 9 | Interactions = événements réels | Le nombre d'événements visuels de la tranche est égal à la somme des animations, cachées comprises. En pause : aucune animation | ok (16 = 16) | ok (16 = 16) |
| 10 | Les statistiques ne changent pas avec le rendu | Adoption affichée = porteurs/agents de l'état = losanges dessinés en 3D, identique en 2D | ok (40/50) | ok (17/20) |
| 11 | Le rejeu reste cohérent | J3 → J2 → J3 : même état des agents, mêmes places 3D | ok | ok |
| 12 | Performances avec la population prévue | Mesures avec 50 agents (section F) | fait | fait |

**Tests corrigés en cours de route.** Les tests ont été corrigés, pas assouplis.
- **Test 6.** Le Journal plafonne à 600 lignes, alors que la lecture en apportait 720. Le test compare maintenant les 600 lignes retenues à la fin de la tranche, et vérifie le plafond.
- **Test 10.**
  - Ce que le test supposait : l'adoption affichée serait égale au dernier relevé `indicateurs.v1` du run.
  - Ce qui se passe : le pont recalcule l'adoption en direct à chaque événement (`campus.indicateurs()`, exigence B2). Sur le run v2 au moment du test, il affiche 0,80 et le dernier relevé périodique vaut 0,82.
  - Le test compare donc à l'état réellement affiché, et cite le relevé du run à titre d'information. Cet écart de chiffre vient du pont et existait avant la refonte.
- **Ordre d'appel.** Le vérificateur activait le suivi de l'agent avant que la sélection ait atteint la vue 3D (une image plus tard). Il attend désormais cette image, comme un utilisateur qui clique puis appuie sur F.

**Défauts visuels trouvés sur les captures et corrigés.**
- Cadrage initial trop lointain.
- Bord du monde visible.
- Traits blanchis par les couleurs sRGB.
- Noms des bâtiments illisibles en vue d'ensemble : ils sont maintenant à taille fixe à l'écran.
- Regards trop opaques sans sélection.
- Sentiers du réseau tracés sous les bâtiments : ils ne s'affichent plus qu'en vue réseau.
- En-têtes du Journal et de La Criée qui débordaient du panneau.

---

## H. Limitations restantes

1. **Vérifié en rejeu, pas en direct.**
   - Tous les tests rejouent des runs réels enregistrés, avec le vrai pont, qui envoie les mêmes messages qu'en direct.
   - Une simulation lancée en direct (moteur + Kafka + Godot) n'a pas été observée dans cette mission.
2. **Contrôles manuels non automatisés.**
   - Les gestes de souris (orbite, déplacement, molette, clic sur un personnage) et les touches de caméra sont écrits, mais n'ont pas été exercés par le vérificateur.
   - Le vérificateur appelle directement la sélection, le suivi et le recadrage.
   - Une séance d'essai à la main par l'étudiante reste à faire.
3. **Positions attribuées.**
   - Le moteur ne simule pas l'espace : les places 3D sont calculées, et l'animation d'attente est décorative.
   - C'est déclaré dans la fiche, mais à rappeler à l'oral.
4. **Journal partiel.**
   - Il ne contient que les événements reçus depuis la connexion ou le dernier saut, au plus 600 lignes.
   - Le journal complet reste le fichier du run.
5. **Ce que la scène ne reçoit pas.**
   - Les documents du corpus ne sont pas transmis.
   - La narratrice ignore `injection.v1`.
   - L'article injecté n'entre pas dans le fil du campus (`campus.py`). La Criée le montre seulement par l'événement d'injection.
6. **Mémoire.**
   - Garder la 3D d'origine en secours coûte de la mémoire (viewport et maillages alloués ; +11 Mo statique et +26 Mo vidéo en 2D, à conditions identiques).
   - Une fois la 3D stylisée validée, la supprimer, ou la créer seulement à la demande, ramènerait la mémoire vidéo vers celle d'avant.
7. **Compilation des shaders.**
   - Le premier affichage 3D d'une session peut marquer un temps d'arrêt : 450 ms mesurés à l'étape A sur l'ancienne 3D.
   - Il n'a pas été remesuré sur la nouvelle.
8. **Touche N.**
   - Avant, N basculait entre Récit et Réseau interne. Elle fait maintenant défiler quatre onglets.
   - `verifier_recit.gd` passe toujours (il vérifie qu'on quitte le Récit), mais l'intitulé de son test, « N passe au réseau interne », est devenu inexact. Il n'a pas été modifié.
9. **Machines non testées.** Le comportement n'a été vérifié que sur ce Mac. Rien n'est vérifié sur la machine Windows/Docker ni avec d'autres pilotes graphiques.
10. **Avertissement préexistant.** `main.tscn` produit l'avertissement « invalid UID ». `main.tscn` n'a pas été modifié (empreinte identique).

---

## I. Statut Git détaillé

**Aucune opération Git n'a été faite** : pas de commit, push, merge, reset, rebase ni changement de branche.

- Branche : `integration/docker-essai`.
- HEAD : `091a545`, identique à `origin/integration/docker-essai`.

**Fichier suivi modifié**

| Fichier | Changement |
|---|---|
| `godot/main.gd` | +511 / −99 lignes : couche commune, bascule, onglets Journal/Criée, fiche bâtiment, sélection partagée |

**Nouveaux fichiers de cette mission (non suivis)**

| Fichier | Rôle |
|---|---|
| `godot/representation.gd` | Modèle de représentation commun (207 lignes) |
| `godot/campus3d_stylise.gd` | Rendu 3D stylisé, caméra, animations (1 313 lignes) |
| `godot/personnage3d.gd` | Personnage construit en code (245 lignes) |
| `godot/verifier_2d3d.gd` | Vérificateur des 12 tests, captures, mesures (≈ 390 lignes) |
| `tests/pont_rejeu_isole.py` | Rejeu sur copie, sans écrire dans `runs/` |
| `documentation/godot/AUDIT_REFONTE_2D3D.md` | Audit (étape A) |
| `documentation/godot/REFONTE_2D3D.md` | Ce rapport |
| `documentation/godot/captures/` | 14 captures (4,7 Mo) |
| `documentation/godot/verification/` | Journaux des quatre vérifications |

**Fichiers inchangés, empreintes SHA-256 contrôlées**

| Fichier | Empreinte |
|---|---|
| `godot/campus3d.gd` | `b4d4471d6414c28d…` |
| `godot/main.tscn` | `604d53b06e8c3b62…` |
| `godot/project.godot` | `23a6d0b788398c93…` |

`runs/` et `resultats/f5/` : aucune modification (`git status` vide sur ces chemins).

**Fichiers non suivis antérieurs, qui ne sont pas de cette mission et sont laissés tels quels :**
- `documentation/analyse/`
- `resultats/annotations/Digital_Business .xlsx`
- `resultats/phase3/rag_configurations_avant_correction_C2.json`

**Commit proposé, à faire seulement sur décision de l'étudiante.** Ajouter les fichiers nommément, jamais `git add .` :

```
git add godot/main.gd godot/representation.gd godot/campus3d_stylise.gd godot/personnage3d.gd \
        godot/verifier_2d3d.gd tests/pont_rejeu_isole.py documentation/godot/
git commit -m "feat(godot): double représentation 2D/3D, Journal et La Criée"
```
