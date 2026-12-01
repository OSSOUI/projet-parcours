# Exploration 02 : 20 agents LLM (`explo_02_llm_g100`)

**Statut : préparée le 10 novembre 2026, NON LANCÉE.** En attente de l'autorisation explicite de l'étudiante.
- Rien n'a été exécuté pour préparer cette fiche : ni simulation, ni appel au modèle, ni benchmark.
- Les estimations viennent des journaux existants.

## 1. Question expérimentale

Sur la même population (graine 100), que change le fait de remplacer les **règles à seuil** par des **agents LLM** qui lisent un prompt (situation, entourage, fil du réseau, souvenirs, documents) et répondent en texte libre ?
- Sur le geste : qui porte le ruban, et quand.
- Sur le sens donné au ruban.
- Sur ce qui circule entre les agents.

C'est une exploration **pédagogique**, avec une graine et un run. Elle ne permet aucune conclusion générale.

## 2. Hypothèses à examiner

Ce sont des pistes d'observation. Elles sont formulées avant le run et ne seront pas changées après.

| # | Hypothèse | Ce qui la soutiendrait | Ce qui la contredirait |
|---|---|---|---|
| H1 | Le cycle exact de 4 jours de l'exploration 01 disparaît : un LLM ne compare pas un nombre à un seuil | Pas de relevés identiques tous les 4 jours | Des relevés qui se répètent exactement |
| H2 | Les sens deviennent plus variés qu'en 01, où ils étaient produits par des seuils | Plus de sens différents par relevé, présence de `tendance`, `ironie`, `cercle_creatif` chez des profils qui ne les donnaient pas | Les mêmes répartitions qu'en 01 |
| H3 | Les profils restent reconnaissables : le prompt contient la personnalité du profil | Les réfractaires ne portent toujours pas le ruban, les pionnières le lancent | Des réfractaires porteurs, des pionnières qui ne le portent pas |
| H4 | Le discours circule : des publications et des messages privés apparaissent, et certains sont repris dans des souvenirs | `publication.v1` présents ; échanges dans `perception.v1.souvenirs` | Aucune publication |
| H5 | Le run est techniquement fiable avec 20 agents sur le grand modèle | Incidents < 10 % des décisions, aucun arrêt | Run interrompu, incidents nombreux |

## 3. Configuration proposée

| Paramètre | Valeur | Commentaire |
|---|---|---|
| `--tout-grand` | — | **Seule option du code qui met les 20 agents en LLM.** Les 20 utilisent `llm_grand`, soit `qwen2.5:7b`. Il n'existe pas d'option « tous LLM avec 3B pour certains » |
| `--agents` | 20 | Comme en 01 |
| `--jours` | 25 | Comme en 01 |
| `--graine` | 100 | Comme en 01 : même tirage de la population (profils, groupes, personnalités, seuils), et graine des appels au modèle (`decision:<agent>:<t>`) |
| `--mode` | synchrone (par défaut) | Comme en 01 |
| `--energie` | non | Compatible avec le mode LLM (CodeCarbon n'est pas installé) |
| `--fournisseur` | ollama (par défaut) | — |
| `--nom` | `explo_02_llm_g100` | Nouveau nom, non utilisé (vérifié le 10 novembre) |
| Désactivés (valeurs par défaut) | `--ombres` (aucune), `--conversation 0`, `--memoire-sens` absent, `--sortie-structuree` absent, `--definitions courtes`, `--passages 3` | Rien de plus que le fonctionnement de base |
| `--config` | `config/tessaline.json` (par défaut) | **Non modifié** |

**Ce qui est implémenté et sera actif dans ce run** (vérifié dans le code) :
- **Prompt** de décision fixe (`agents_llm.CONSIGNE`, empreinte `ceb1fc47a4f9`), avec la personnalité tirée pour chaque profil (`config/tessaline.json`, `personnalites`).
- **Perception** v1 : porteurs de son groupe (lui exclu, dans le prompt), « N étudiants sur 20 le portent, tendance », et les nouveaux messages du fil (6 au plus).
- **Mémoire individuelle** (`choisir_souvenirs`) : les 4 souvenirs récents, plus le plus ancien échange. Active pour tout agent LLM, elle ne se désactive pas.
- **Documents** : BM25, k = 3, avec les filtres de jour et de groupe.
- **Communication :** publications sur le fil et messages privés à une personne nommée (`publication.v1`), qui vont dans la mémoire du destinataire.

**Ce qui ne sera pas actif :**
- **Conversations à plusieurs répliques** : implémentées, mais désactivées (`--conversation 0`).
- **Ombres** : implémentées, mais désactivées. Sans elles, l'effet du social et de la mémoire **n'est pas mesurable**.
- **Narratrice** : facultative. Elle se lance à part, après le run, et coûte des appels.

**Ce qui n'existe pas :**
- Aucune mémoire collective dynamique (L2, L3) : seulement les documents statiques et le fil.
- **Aucun repli sur les règles** en cas d'erreur.

## 4. Différences avec l'exploration 01

| Aspect | 01 (règles) | 02 (LLM) | Inévitable ? |
|---|---|---|---|
| Population (profils, groupes, seuils, personnalités) | Graine 100 | **Identique** (le moteur est changé après le tirage, `fabriquer_decideurs`) | — |
| Rythme | 1 décision par jour, les pionnières un jour sur deux | **Identique** : 462 décisions (`tourner_synchrone` ne dépend pas du moteur) | — |
| Ce que l'agent lit | Un nombre : l'adoption perçue | Un prompt complet | Oui, c'est la variable étudiée |
| Seuils personnels | Utilisés | **Ignorés** : ils ne figurent pas dans le prompt | Oui |
| Parole | Aucune | Publications et messages libres | Oui |
| Mémoire | Écrite, jamais lue | Lue | Oui |
| Documents | Chargés, jamais lus | Lus | Oui |
| Taille de modèle selon le profil | Sans objet | Tous en 7B, alors que la configuration de référence met le 3B pour les suiveurs, réfractaires et ironiques | Oui, avec l'option existante |
| Déterminisme | Total | **Non garanti** : le modèle est réglé à une température de 0,9 avec une graine par appel, et il est reproductible pour un état donné du serveur seulement (`resultats/BENCHMARK_PARALLELE.md`) | Oui |
| Incidents | Aucun | Possibles : l'agent garde son état de la veille | Oui |

## 5. Prérequis techniques (vérifiés le 10 novembre, sans exécution)

| Prérequis | État |
|---|---|
| Ollama | Application lancée (`ollama serve` actif) |
| Modèle `qwen2.5:7b` | Présent, empreinte `845dbda0ea48` (4,7 Go) ; `qwen2.5:3b` présent, mais inutile ici |
| Mémoire vive | 18 Go : le 7B tient (environ 5 Go) |
| Disque | 758 Go libres. Un journal LLM de 25 jours pèse environ 1 Mo (`exp_reference_*` : 0,9 Mo **avec** ombres) |
| Python | Base pour le run seul ; **`.venv/bin/python` obligatoire avec `--kafka`** (module `kafka` absent du Python système) |
| Docker / Kafka | **Docker arrêté.** Nécessaire seulement pour le direct dans Godot |
| Godot | `~/Applications/Godot.app` est installé |
| **Alimentation** | **Sur batterie (81 % au moment de la vérification) : déconseillé.** Voir la partie 7 |

### Coût estimé

Aucune mesure n'a été faite pour l'obtenir.
- **Appels** : 462 décisions, donc **environ 462 appels** au 7B, plus les nouvelles tentatives en cas d'échec. Pas d'ombre, pas de conversation.
- **Latence mesurée du 7B** dans les runs existants : 5,3 à 5,8 s par appel (`bilan.v1.par_taille`, A105, référence 02, complet 02).
- **Durée estimée : environ 40 à 60 minutes.**
  - Bas de la fourchette : 462 × 5,3 s ≈ 41 min.
  - **Incertitudes** :
    - le prompt sera plus long qu'en référence, puisque les 20 agents parlent et remplissent le fil ;
    - le fonctionnement sur batterie (bridage possible) ;
    - les mises en veille (vues le 4 novembre).
  - `--tout-grand` n'a jamais tourné dans ce dépôt : c'est sa première exécution réelle.
- **Tokens** : environ 1 000 en entrée et 90 en sortie par appel (ordre de grandeur des runs de référence).

### Comportement en cas de problème (vérifié dans `ephemere/llm.py` et `agents_llm.py`)

| Situation | Ce qui se passe |
|---|---|
| Ollama ne répond pas, ou délai dépassé (90 s) | 3 essais avec une attente croissante ; si tous échouent : `incident.v1` « appel_echoue », et l'agent garde son état |
| Réponse qui n'est pas du JSON, champ invalide, sortie de rôle, autre langue | `incident.v1`, avec sa nature (`detecter_derive`) ; l'agent garde son état ; le monde continue |
| Ctrl+C | Le run s'arrête ; ce qui est écrit reste valide ; `bilan.v1.interrompu = true` : **le run n'est alors pas recevable** pour la comparaison |
| Kafka coupé pendant le run (option direct) | Le journal reste complet ; le pont rattrape les événements manquants dans le fichier |

## 6. Commandes exactes

### Option A, recommandée : run seul, suivi en direct dans le tableau de bord, puis rejeu dans Godot

Pourquoi : moins de pièces (pas de Docker), moins de consommation.

```bash
cd ~/projet-parcours
# Terminal 1 : tableau de bord (il relit les fichiers en direct)
python3 direct.py                      # puis http://localhost:8770, choisir explo_02_llm_g100
# Terminal 2 : le run
caffeinate -dimsu python3 simuler.py --agents 20 --jours 25 --graine 100 --tout-grand --energie non --nom explo_02_llm_g100
# Après le run : rejeu dans Godot
.venv/bin/python pont.py --rejeu runs/explo_02_llm_g100.jsonl
~/Applications/Godot.app/Contents/MacOS/Godot --path ~/projet-parcours/godot
```

### Option B : direct dans Godot, par Kafka

```bash
cd ~/projet-parcours
# 0. Ouvrir Docker Desktop, puis :
docker compose up -d kafka
# Terminal 1 : le pont, filtré sur ce run, sans injections (pour ne pas bousculer le monde)
.venv/bin/python pont.py --run explo_02_llm_g100 --sans-injections
# Terminal 2 : Godot
~/Applications/Godot.app/Contents/MacOS/Godot --path ~/projet-parcours/godot
# Terminal 3 : tableau de bord
python3 direct.py
# Terminal 4 : le run, en dernier
caffeinate -dimsu .venv/bin/python simuler.py --agents 20 --jours 25 --graine 100 --tout-grand --energie non --kafka --nom explo_02_llm_g100
```

### Facultatif, avant le run complet : répétition de 2 jours

Elle vérifie que `--tout-grand` fonctionne vraiment. Environ 39 appels, soit 3 à 5 minutes. Elle n'est **pas** comparée à 01.

```bash
python3 simuler.py --agents 20 --jours 2 --graine 100 --tout-grand --energie non --nom explo_02_essai_2j
```

## 7. Risques et précautions

| Risque | Précaution |
|---|---|
| **Batterie** : environ 1 h d'inférence du 7B ; la batterie peut se vider, ou la machine brider le calcul | **Lancer sur secteur.** Sinon : faire seulement la répétition de 2 jours |
| Mise en veille (écran rabattu), comme le 4 novembre | `caffeinate -dimsu`, écran ouvert, aucune mise à jour système en cours |
| Écraser un résultat | Nom nouveau ; le journal est ouvert en écriture (`"w"`) : **ne jamais relancer avec un nom existant** |
| Perturber l'expérience mémoire A/E | Elle est à l'arrêt ; ce run ne touche à aucun de ses fichiers. Ne pas lancer les deux en même temps (même Ollama) |
| Injections depuis Godot qui modifient le monde | Option B : `--sans-injections` |
| Confondre ce run avec une mesure | Le préfixe `explo_` n'est pas versionné et n'appartient à aucune série |

## 8. Ce qu'on peut observer dans Godot

D'après le code (`godot/main.gd`, `ephemere/campus.py`). Le rendu exact reste **à confirmer à l'écran**.

| Question | Réponse |
|---|---|
| Direct pendant le run ? | **Oui, seulement avec l'option B** (Kafka + pont). Sinon, rejeu après coup |
| Suivre les décisions et les changements d'état ? | Oui : l'état reçu du pont ; d'après le code, un étudiant qui change de choix ou de sens « s'éclaire un instant » |
| Sélectionner un agent ? | Oui, au clic : sa mémoire et la justification de sa dernière décision (exigence D2) |
| Voir les messages ? | D'après le code : une publication part « en onde », et un message privé est affiché comme « lui a écrit ». La représentation exacte d'un message privé en v1 est **à vérifier** |
| Rejouer tout le run ? | Oui, `pont.py --rejeu` : espace (pause), flèches (jour précédent ou suivant), clic sur la courbe ou sur le tableau des groupes |
| Récit de la narratrice ? | Seulement si une narration a été produite (non prévu dans ce run) |

## 9. Ce qu'on peut observer dans le tableau de bord (http://localhost:8770)

D'après `direct.py` et `vues.py`.

| Question | Réponse |
|---|---|
| Évolution du taux d'adoption ? | Oui : « Phénomène », puis « Adoption et accord » (taux d'adoption et accord partagé par relevé) |
| Significations du ruban ? | Oui : « Ce que le ruban veut dire sur le campus », jour par jour |
| Décisions individuelles ? | Oui : « Agents », « État de chaque agent », et clic sur un agent pour ses décisions |
| Comparer des agents ? | Oui, agent par agent ; pas de vue « par profil » toute prête |
| Distinguer LLM et règles ? | Le moteur de chaque agent est affiché. **Il n'existe pas de « décision de secours à règles »** ; les décisions ratées apparaissent comme **incidents** (« Fiabilité ») |
| Performances ? | « Performances des agents LLM » : latence appel par appel, durée réelle de chaque jour simulé, fin estimée |
| Derniers messages ? | « Derniers messages sur le réseau » |

## 10. Fichiers de résultats attendus

- `runs/explo_02_llm_g100.jsonl` : le journal.
- `runs/explo_02_llm_g100.direct.jsonl` : la télémétrie, appel par appel.
- `.rejets.jsonl` : seulement en cas d'événement non conforme.
- Option B : `.kafka.json`, `.traitement.jsonl` et `.pont.json`.
- Après analyse : `documentation/comprehension/exploration_02_llm/fiche.md`.

## 11. Critères de validité du run (fixés avant le lancement)

1. `bilan.v1.interrompu = false`.
2. **462** `decision.v1`, comme en 01.
3. En-tête : `empreinte_prompt = ceb1fc47a4f9`, modèle `qwen2.5:7b` d'empreinte `845dbda0ea48`, `ombres = []`, `graine = 100`.
4. `population.v1` : les 20 agents ont `moteur = llm_grand`, et les mêmes profils et groupes qu'en 01. **Le résumé `par_moteur` sera faux** (anomalie connue, fiche 01) ; il faut se fier à la liste `agents`.
5. `coherence.v1.violations = 0`.
6. Incidents < 10 % des décisions, soit moins de 46.

Si un critère échoue, le run est **décrit**, mais **non comparé** à 01.

## 12. Grille de comparaison avec l'exploration 01

| Mesure | Disponible sans rien ajouter ? | Où |
|---|---|---|
| Porteurs par jour | Oui | `indicateurs.v1.porteurs`, `taux_adoption` ; tableau de bord |
| Adoptions et abandons | Oui, par un calcul hors ligne (changement de `porte` d'une décision à la suivante) | `decision.v1` ; à calculer, pas affiché tel quel |
| Sens attribués | Oui | `indicateurs.v1.repartition_sens`, `decision.v1.categorie` ; texte libre `decision.v1.sens` |
| Comportement par profil | Oui, par un calcul hors ligne (profil dans `population.v1`) | Pas de vue toute prête |
| Décisions LLM réussies | Oui | `decision.v1.valide = true` |
| Décisions de secours à règles | **Sans objet** : le mécanisme n'existe pas | — |
| Erreurs et réponses invalides | Oui | `incident.v1.nature`, `bilan.v1` (`incidents`, `par_taille.erreurs`) ; « Fiabilité » |
| Souvenirs présentés au modèle | Oui | `perception.v1.souvenirs` |
| **Usage effectif de la mémoire** | **Non** : savoir si un souvenir *change* la décision demande l'ombre `sans_souvenirs`, soit environ 462 appels de plus | Instrumentation existante, mais désactivée |
| Documents retrouvés | Oui | `recuperation.v1`, `perception.v1.documents` |
| Publications et messages | Oui | `publication.v1` (portée `campus` ou `personne`) |
| Effet des échanges sur une décision | **Non, pas directement** : aucune décision v1 ne cite ses sources (`resultats/TRACABILITE.md`, T5) | — |
