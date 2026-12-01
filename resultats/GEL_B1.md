# Gel du protocole B1 (`explo_06_llm3b_g101`)

**Gelé le 19 novembre 2026, vers 22:40 UTC,** sur autorisation explicite de l'étudiante (« Tu as mon autorisation de lancer B1 dès que toutes les conditions préalables sont satisfaites »).

À partir de ce gel :
- `resultats/PROTOCOLE_B1.md` et `analyse_b1.py` ne sont plus modifiés ;
- les résultats seront écrits dans `resultats/B1_RESULTATS.md`, comme le prévoit le protocole (partie 9).

## 1. Empreintes gelées

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_B1.md` | `b1fb4ac3f9b4ba9911ea4ec44954942e2c279d43371092605f643631b56cbe5d` |
| `analyse_b1.py` (racine du dépôt) | `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3` |

- **`analyse_b1.py` :** il a été extrait de l'annexe A du protocole par programme. Son empreinte est identique à celle du bloc de l'annexe et à celle annoncée par le protocole.
- **Autres instruments prévus :** le script de sensibilité A/E (protocole, partie 10) doit être écrit **avant le run E105**. Il ne sert pas à B1. Il n'existe pas encore, il n'est donc pas gelé ici.

## 2. Vérification d'`analyse_b1.py` avant le gel

Les tests ont été faits depuis la racine du dépôt, sans appel au modèle.

| Test | Résultat |
|---|---|
| Run 03 analysé comme B1, avec le run 04 comme référence | 20 porteurs, 17 adoptions avant J10 sur 17. V1 : 1,87 % de contradictoires, 3,74 % avec les ambiguës. Adoptions classées automatiquement : 4 concordantes, 9 muettes, 2 ambiguës, 3 contradictoires. Verdict « en attente d'annotation ». Écarts d'en-tête bien signalés : graine 100, pas d'ombres |
| Run 04 comparé à lui-même | Population identique, perceptions de J02 identiques (18 sur 18), verdict « non répliquée » (0 porteur) |
| Ombres, sur `exp_reference_llm_reference_01` | `sans_discours` : 194 paires, 91,2 % de gestes identiques. `sans_social` : 191 paires, 90,6 % |
| Aucune modification des journaux | Empreinte globale de `runs/*.jsonl` et `runs/*.json` identique avant et après les tests. Aucun fichier ajouté dans `runs/`. Les sorties de test sont écrites hors du dépôt |

## 3. Format de restitution des annotations (annexe B du protocole)

L'annexe B contient :
- les quatre classes humaines, avec leur règle et des exemples réels ;
- la question à se poser (« que dit le texte sur le geste de l'agent lui-même, à partir de maintenant ? ») ;
- les règles : ne juger que le texte, ne pas déduire le geste de la catégorie, annoter toutes les lignes, et un doute donne `ambigue`.

**Format.** Le fichier CSV est produit par `analyse_b1.py --modele-annotation <fichier>`. Il a une ligne par décision décisive (adoption ou abandon) et les colonnes suivantes : `agent`, `t_sim`, `jour`, `nature`, `porte`, `sens`, `raison`, `publication`, `classe_humaine`. La classe automatique n'y figure pas.

| Valeur de `classe_humaine` | Sens |
|---|---|
| `concordante` | Le texte affirme le même geste que `porte` |
| `muette` | Le texte ne dit rien du geste |
| `ambigue` | Le texte dit les deux gestes, ou il est impossible de trancher |
| `contradictoire` | Le texte affirme le geste inverse |

**La classe « invalidée » n'apparaît jamais dans ce fichier**, et ce par construction :
- une décision invalidée garde l'état de la veille ([agents_llm.py:533-543](../ephemere/agents_llm.py#L533-L543)) ;
- elle ne peut donc être ni une adoption ni un abandon.

Les invalidées sont comptées automatiquement, dans `repartition_classes["invalidee"]` et dans le nombre d'`incident.v1`. Une colonne `commentaire` peut être ajoutée librement : le script l'ignore.

**Ordre fixé :**
1. générer le modèle d'annotation ;
2. annoter toutes les lignes ;
3. seulement ensuite, lancer `analyse_b1.py --annotation`.

## 4. Vérifications préalables (19 novembre 2026, de 22:33 à 22:38 UTC)

| Contrôle | Valeur relevée | Résultat |
|---|---|---|
| `config/tessaline.json` | `f619f8d505d09c1c9431605578d09c3bd1fe18eb9d86345db5eb0bc91157df0c` | Conforme |
| `config/explo_03_tout_petit.json` | `5769b78291b80d21a5c3df2a63ac4f7127551e279bd9ed7b013192bda8e7a897` | Conforme |
| `simuler.py`, `ephemere/agents_llm.py`, `llm.py`, `monde.py`, `population.py`, `contrat.py`, `rag.py`, `pont.py` | Les 8 empreintes sont égales à celles du protocole (partie 5) | Conforme |
| Corpus (10 fichiers) | `6b648a183c3338868b7f61790e6c4deb6844bdaa8a34e386ffda3675063938a3` | Conforme |
| `git status` et `git diff HEAD` | Aucune modification suivie. Commit `62e661e`. Fichiers non suivis : documents, configuration dérivée, `analyse_b1.py` | Conforme |
| Population | Tirage `construire(explo_03_tout_petit.json, 20, 101)` comparé au tirage du run 04 (`tessaline.json`, 101), sur tous les champs sauf `moteur` : id, nom, profil, personnalité, groupe, cadence, décalage, heure de réveil, porte, catégorie, sens, mémoire, temps de port, dernière décision, position de lecture du fil, seuil. Aucune différence. `population.v1` du run 04 identique pour id, nom, profil, groupe et porte. B1 : 20 agents en `llm_petit`. Run 04 : 20 agents en `llm_grand` | Conforme |
| Modèle 3B | `qwen2.5:3b`, empreinte `357c53fb659c`, Q4_K_M, 3,1 milliards de paramètres (`/api/tags`, `/api/show`) | Conforme |
| Modèle 7B (référence) | `qwen2.5:7b`, empreinte `845dbda0ea48`, Q4_K_M, 7,6 milliards de paramètres | Conforme |
| Version d'Ollama | **0.40.16** (`ollama --version` et `/api/version`). D'après `~/.ollama/logs`, Ollama est passé de 0.40.15 à 0.40.16 le 10 novembre à 14:37 UTC, **avant** les runs 03, 04 et 05, et n'a pas changé depuis. **Le run 04 a donc tourné avec la même version** | Conforme pour B1 |
| Modèle utilisable | Vérifié par `/api/show`, **sans génération**. Un appel d'essai aurait été un appel de plus, absent du run 04. Le premier appel de B1 le confirmera | Conforme, sans appel |
| Dépendances | Python 3.15.0 dans `.venv`, kafka-python 2.3.3, websockets 17.3 | Relevé |
| Ports | 8765 (pont) et 8770 (tableau de bord) libres ; 11434 (Ollama) actif | Conforme |
| Kafka | Le conteneur `ephemere-kafka` (`apache/kafka:3.8.0`, port 9092) était arrêté. `docker compose up -d kafka` a refusé de créer un second conteneur du même nom, car l'existant appartient au projet compose `ephemere-mvp`. **Aucun conteneur n'a été supprimé.** Le conteneur existant a été redémarré avec `docker start ephemere-kafka`. Topics présents : `ephemere.commandes` et `ephemere.evenements` | Conforme après redémarrage |
| A/E | `PROTOCOLE_MEMOIRE.md`, `experience_memoire.py` et les 5 runs de référence ont des empreintes égales à `memoire_gel.json`. Aucun processus `experience_memoire` actif | Intact, non lancé |
| Ombres | `--ombres sans_discours sans_social` (`choices=MASQUES`, [simuler.py:396](../simuler.py#L396)). Elles sont enregistrées dans `ombre.v1` ([simuler.py:106-110](../simuler.py#L106-L110)) | Disponibles |
| Nom du run | Aucun fichier `runs/explo_06_llm3b_g101.*` | Libre |
| Autres utilisateurs d'Ollama | Aucun : `/api/ps` est vide, et aucun simulateur, narratrice ni A/E ne tourne | Conforme |
| Alimentation | Secteur, batterie à 100 % ; 748 Go libres | Conforme |

**Limites des ombres, rappelées telles que le protocole les fixe :**
- `sans_social` ne retire pas toute l'information sociale ;
- les réponses brutes des ombres ne sont pas enregistrées ;
- les ombres sont des contrefactuels d'un seul pas.

**Point à signaler pour plus tard, sans effet sur B1 :** [PROTOCOLE_MEMOIRE.md](PROTOCOLE_MEMOIRE.md) §2 cite « Ollama 0.40.12 », alors que la version actuelle est 0.40.16. Il faudra l'examiner avant la reprise d'A/E. Aucun fichier A/E n'est modifié.

## 5. Décision de lancement

Toutes les conditions de la partie 4 de la demande et de la partie 11 du protocole sont remplies. B1 est lancé avec les commandes de la partie 3 du protocole, mot pour mot.
