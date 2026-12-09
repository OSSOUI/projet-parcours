# Phase 3 : mémoire, récupération et traçabilité des agents (9 décembre 2026)

**Statut.** Premiers composants implémentés et testés, **hors du moteur**. Le simulateur n'est pas modifié par la Phase 3. Aucune dépendance n'est ajoutée.

Le branchement dans le moteur et les expériences attendent les décisions du §8. Les règles d'origine restent celles de `resultats/ARCHITECTURE_MEMOIRE.md` (spécification du 10/11) et de `resultats/DECISIONS_MEMOIRE_ENCADRANT.md` (D1 à D12, en attente de M. Baroud). Ce document ne les répète pas ; il dit ce qui est fait, mesuré et proposé.

## 1. Ce qui est fait, et à quel niveau de preuve

| Composant | Implémenté | Testé (données construites, mocks) | Testé sur journaux réels | Testé avec un vrai modèle | Infra réelle | Validé expérimentalement |
|---|---|---|---|---|---|---|
| `memoire_niveaux.py` : L1–L4, `lisible()`, provenance, audit des prompts | Oui | Oui (8 fuites plantées) | Oui, 44 runs, 7 863 prompts | Oui (voir `resultats/phase3/validation_phase3.md`) | Sans objet | Non |
| `rag_memoire.py` : mesure du RAG actuel | Oui | — | Oui | Oui | Sans objet | Sans objet (mesure) |
| `rag_memoire.py` : récupérateur candidat C1–C4 | Oui, **hors ligne** | Oui | Oui (rejeu de 7 863 contextes) | **Non** : jamais montré à un modèle | Sans objet | **Non** |
| `trace_decisions.py` : trace de chaque décision LLM | Oui | Oui | Oui, 7 863 traces | Oui | Fonctionne sans aucun service | Sans objet |
| `statistiques.py` : module statistique partagé | Oui | Oui (identité avec les deux méthodes existantes) | — | — | — | — |
| LangGraph | **Non** : examiné, non intégré (§5) | — | — | — | — | — |
| Langfuse | **Non** : examiné, non intégré ; la trace est prête (§6) | — | — | — | — | — |

Les tests sont `tests/test_memoire_niveaux.py`, `test_rag_memoire.py`, `test_trace_decisions.py` et `test_statistiques.py`, sans modèle. Le test avec le vrai modèle est `tests/integration_llm_phase3.py`.

## 2. Audit ciblé de l'existant

| Fonction | Présente | Réellement utilisée | État |
|---|---|---|---|
| L1 : souvenirs de décision et d'échange (`monde.memoriser`, `choisir_souvenirs`) | Oui | Oui, dans chaque prompt LLM | Complète. Sélection par récence : les 4 plus récents, plus le plus ancien échange |
| L1 : observation du groupe (`vue.porteurs_groupe`) | Oui | Oui | Exacte dans 7 863 prompts sur 7 863 |
| L2 : chartes de groupe (corpus) | Oui | Oui, dans 55,7 % des prompts des membres | **Statique** |
| L2 : messages de portée « groupe » | Prévus par `fil_visible` | **Jamais** : 0 publication de portée groupe dans les journaux | Nominal |
| L3 : fil public, corpus de La Criée, injections | Oui | Oui | Fil et corpus statiques ; aucun document produit pendant un run |
| L4 : journal, indicateurs, ombres, narrations | Oui | Oui | Étanche, **sauf l'agrégat du campus** (exception D7, dans 7 723 prompts) |
| RAG documentaire (BM25 écrit à la main, `ephemere/rag.py`) | Oui | Oui, une recherche par décision | **Requête figée** : 21 requêtes distinctes pour 7 863 recherches |
| Variante `--memoire-sens`, ombre `sans_souvenirs` | Oui | Seulement dans le run A105 (expérience A/E arrêtée le 4/11, 14 runs non faits) | Partielle |
| Jugements de pertinence F2 | Échantillon tiré | **Non annoté** (30 lignes vides) | Bloque toute mesure de pertinence |
| Traçabilité P3–P7 (latence, `t_decision`, archive, graine) | Oui | **Jamais exercée par un run LLM de `runs/`** : tous les runs LLM sont antérieurs au 8/12 | Vérifiée avec un vrai modèle par `integration_llm_phase3.py` |
| Traitements asynchrones | Oui (mode `asynchrone`) | 0 run LLM asynchrone sur 44 | Non exercé avec un modèle |
| Module statistique partagé | Non (fonctions dispersées) | — | Créé : `statistiques.py` |

## 3. Les quatre niveaux tels qu'implémentés

`memoire_niveaux.lisible(lecteur, élément, t_sim, contexte)` est le point unique de contrôle d'accès. Il **reprend les règles du moteur sans les changer** :

| Règle | Contenu |
|---|---|
| L4 | Jamais lisible par un agent |
| Temps | Un souvenir doit être formé **avant** le pas (`t < t_sim`). Un message du fil doit être publié au plus tard à `t_sim`, ce qui est la règle de `fil_visible` ; un message du pas même est compté par C6. Un document doit être paru au plus tard le jour de la décision |
| L1 | Le propriétaire seul. Un message privé appartient à son destinataire, pas à son auteur |
| L2 | Les membres du groupe seulement |
| L3 | Tout le monde. En cloisonnement, un message d'un autre groupe ne passe pas, sauf une injection de la scène |

Chaque élément porte son niveau, sa nature et sa **provenance** : `run#seq` de l'événement source, ou `corpus:<id>#<passage>`. Il porte aussi son propriétaire ou son groupe, son auteur et sa date.

L'audit distingue ainsi :

- ce que l'agent a **vécu** : ses décisions, et ce qu'il voit de son groupe ;
- ce qu'il a **appris d'un autre** : messages privés et répliques reçus ;
- ce qui est **public** ;
- ce que **seul l'observateur** connaît.

**Mesuré sur les 44 runs LLM (7 863 prompts, 84 651 éléments injectés) :**

- 0 accès refusé ;
- provenance retrouvée pour tous les éléments, sauf 33 : des injections de la scène antérieures à P5, sans texte enregistré ;
- 0 ambiguïté ;
- 7 723 prompts contiennent l'agrégat du campus, une mesure L4 donnée aux agents v1 (exception D7). Elle est comptée à part, jamais cachée.

**Comme `lisible()` reprend les règles du moteur, l'absence de fuite ne vaut que si l'audit sait en trouver une.** Le test en plante huit dans des prompts construits, et il les trouve toutes :

- un souvenir d'autrui ;
- un souvenir du pas même ;
- un échange adressé à un autre agent ;
- un document futur ;
- la charte d'un autre groupe ;
- un message inexistant ;
- une observation fausse ;
- un message d'un autre groupe en cloisonnement.

**Ce qui n'est pas fait.** L2 et L3 dynamiques (comptes rendus de groupe, numéros de La Criée, `document.v1`) ne sont pas implémentés : ils dépendent de D1 à D4. Rien n'est branché au moteur.

## 4. RAG

### 4.1 Le RAG actuel, mesuré

Mesure sur 44 runs, 7 863 recherches :

| Mesure | Valeur |
|---|---|
| Requêtes distinctes | **21** (la requête ne dépend que du profil et de l'état ; elle a changé une fois de version) |
| Listes de résultats distinctes | 22 |
| Recherches vides | 4,6 % |
| Prompts avec au moins un document | 95,4 % |
| Âge des documents montrés | Médiane 230 jours ; **42,7 % de plus d'un an** |
| Documents les plus vus | Criée « lacets » (5 700), « badges » (4 613), « bonnet » (3 911) ; `criee_atelier_rentree` 18 fois ; `reglement_residences` jamais |
| Chartes vues par leurs membres | 55,7 % des prompts |
| Trace `recuperation.v1` = documents du prompt | 100 % |
| **Pertinence** | **Non mesurable** : les jugements F2 ne sont pas annotés |

### 4.2 Le récupérateur candidat (hors ligne, non branché)

**Principe.** Une recherche dans la mémoire **lisible** de l'agent à l'instant de la décision (L1 à L3), sous `lisible()`. Chaque résultat porte sa provenance, son niveau, sa rubrique, son score et son rang. Deux marques le complètent :

- **« remplacé »** : décision contredite par une décision plus récente ;
- **« ancien »** : document de plus d'un an.

Une trace compte aussi les candidats filtrés, par raison. **La dernière décision de l'agent est toujours gardée**, pour la continuité.

**Un facteur à la fois.** C'est indispensable pour l'évaluation (§7) :

| Configuration | Requête | Souvenirs | Mémoire publique déjà lue |
|---|---|---|---|
| C0_journal | Requête enregistrée | Récence (actuelle) | Non |
| C0_actuel | Profil et état (code actuel) | Récence | Non |
| C1_requete | Profil, état **et situation** (messages nouveaux, échanges récents) | Récence | Non |
| C2_souvenirs | Profil et état | **Pertinence**, même nombre de souvenirs | Non |
| C3_public | Profil et état | Récence | **2 messages déjà lus** |
| C4_complet | Situation | Pertinence | 2 |

**Rejeu hors ligne des 7 863 contextes réels :**

| | Souvenirs identiques au prompt réel | Documents identiques | Requêtes distinctes | Documents par prompt | Décisions « remplacées » rappelées | Documents « anciens » | Éléments illisibles |
|---|---|---|---|---|---|---|---|
| C0_journal | **100 %** | **99,81 %** | 21 | 2,44 | 1 534 | 8 195 | 0 |
| C0_actuel | 100 % | 99,77 % | 10 | 2,43 | 1 534 | 8 201 | 0 |
| C1_requete | 100 % | 10,2 % | 5 984 | 2,86 | 1 534 | 4 849 | 0 |
| C2_souvenirs | 43,9 % | 99,77 % | 10 | 2,43 | **2 366** | 8 201 | 0 |
| C3_public | 100 % | 99,77 % | 10 | 2,43, plus 1,34 message | 1 534 | 8 201 | 0 |
| C4_complet | 36,9 % | 10,2 % | 5 984 | 2,86, plus 1,68 message | 2 210 | 4 849 | 0 |

**Lecture :**

- **Le rejeu est fidèle.** C0_journal redonne le prompt réel. Les 0,19 % d'écart viennent tous du run `essai` (contrat 1.1.0), dont le corpus a changé depuis et n'est pas tracé.
- **Une requête situationnelle (C1) diversifie fortement la récupération.** Elle montre plus de documents et moins de documents anciens.
- **Choisir les souvenirs par pertinence (C2) rappelle plus souvent des décisions que l'agent a ensuite contredites** : 2 366 contre 1 534. C'est un risque de contradiction mesurable. La marque « remplacé » et la règle de continuité le rendent visible, sans le supprimer.
- **Aucune de ces différences n'est une amélioration établie.** Sans jugements de pertinence et sans runs avec le modèle, on sait ce qui change, pas si c'est mieux.

### 4.3 Moteur vectoriel : pas maintenant

| Critère | Constat |
|---|---|
| Volume | 25 passages de corpus et 566 éléments de mémoire par run en médiane (au plus 1 222). Le rejeu complet de 7 863 contextes de décision (projection, contrôle d'accès, BM25) prend environ 16 s, soit environ 2 ms par décision |
| Besoin | Le défaut mesuré est une requête figée, pas un rappel lexical insuffisant ; une recherche vectorielle avec la même requête figée garderait ce défaut |
| Critère D10 (envisager un index vectoriel si le rappel de BM25 est inférieur à 70 % sur jugements) | **Non évaluable** : F2 n'est pas annoté |
| Coût | Un modèle d'embeddings ajoute une source de variance et une dépendance ; pgvector ajouterait PostgreSQL, reporté après la soutenance |

**Recommandation : BM25 et `lisible()`, sans index vectoriel.** La question se rouvrira si l'annotation F2, ou l'échantillon A/B ci-dessous, montre un manque de rappel.

**Échantillon de jugement en aveugle.** `python3 rag_memoire.py --echantillon resultats/phase3/a_juger.csv` écrit 40 paires C0_actuel / C4_complet. L'ordre A/B est tiré au sort et la clé est écrite à part. Ni le script ni Claude ne jugent. Le fichier n'est pas encore écrit : son tirage est à faire au moment de l'annotation.

## 5. LangGraph : examiné, non intégré

**Le parcours de décision actuel, exprimé en graphe** (`DecideurLLM.decider` et `simuler.py`) :

```
percevoir ──> recuperer_documents ──> composer_prompt ──> appeler_modele ──> valider_reponse
 (fil, L1,      (rag.Base, L2/L3)      (gabarit                (client.json,       (derive, schéma)
  vue, D7)                              ceb1fc47a4f9)           graine d'appel)          │
                                                                          ┌──────────────┴──────────────┐
                                                                     incident                       valide
                                                               (garder l'état de la veille)   appliquer (memoriser,
                                                                          │                    publier, adresser)
                                                                          └──────────> ombres (mêmes entrées, masque) ──> journaliser
```

| Élément | Description |
|---|---|
| État | Agent (profil, groupe, état, mémoire), monde au pas `t`, perception, réponse, décision, incident |
| Points de récupération mémoire | `percevoir` (L1, fil L3, vue) ; `recuperer_documents` (L2/L3) |
| Étape de décision | `appeler_modele` |
| Validation | `valider_reponse` (dérive, schéma JSON), puis `contrat.verifier` à l'écriture |
| Boucle | **Aucune** aujourd'hui. Les nouvelles tentatives sont dans le client HTTP, transport seul |

**Constat :** le parcours est une **chaîne linéaire avec un seul embranchement**. Le transcrire en graphe ne change rien d'observable. LangGraph n'apporterait quelque chose qu'avec des boucles : réflexion, nouvelle demande après une réponse invalide, outils. Ce serait un **nouveau comportement**, donc une condition expérimentale, pas une restructuration neutre.

**Coût mesuré** (`pip --dry-run`, 9/12) : `langgraph` 1.3.0 tire **38 paquets**, dont **`pydantic` 2.14** et **`langsmith`**, un client du service de traces de LangChain.

**Conflits :**

- avec la décision **« Pydantic jamais dans le moteur »** ;
- avec le principe « bibliothèque standard seulement » du moteur ;
- avec la reproductibilité : 38 versions à figer.

**Recommandation.** Ne pas l'intégrer au moteur. S'il faut une variante « agent réflexif », la faire comme une condition expérimentale explicite (boucle de réflexion d'un tour), avec son propre protocole. Deux voies sont possibles :

- en Python standard, dans le moteur ;
- avec LangGraph, dans un paquet séparé avec son environnement, qui écrit au même contrat.

**À décider.** Aucun agent n'utilise LangGraph, et ce document ne le prétend pas.

## 6. Langfuse : examiné, non intégré ; la trace est prête

**Ce que le journal garde déjà** (P3–P7, vérifié avec un vrai modèle) :

- l'empreinte du gabarit et l'archive (commit, prompts, corpus) ;
- le modèle, la température, la graine du run et la graine de chaque appel ;
- la requête et les documents récupérés ;
- chaque élément de mémoire injecté, avec sa provenance ;
- la réponse brute, mot pour mot ;
- la décision, l'incident, la latence réelle, `t_decision` / `t_effet` ;
- les ombres.

`trace_decisions.py` les réunit en **une trace par décision**, depuis le journal, sans service. C'est exactement ce que Langfuse afficherait. Le mode dégradé est donc le mode normal : sans Langfuse, rien ne manque, seule l'interface manque.

| Option | Conditions | Risques |
|---|---|---|
| Langfuse auto-hébergé (v3) | Web, worker, **PostgreSQL, ClickHouse, Redis, stockage S3 (MinIO)** | Quatre services, dont deux (PostgreSQL, MinIO) reportés après la soutenance par décision du 9/12 |
| Langfuse Cloud | Clés API ; les traces quittent la machine | Envoi à un tiers. Les textes sont fictifs, mais le contenu du projet sort quand même |
| SDK `langfuse` 5.3.0 | 28 paquets, dont **`pydantic`** et OpenTelemetry | Même conflit que LangGraph s'il est dans le moteur |
| **Exporteur hors du moteur (recommandé, plus tard)** | Lit `trace_decisions`, après le run, via l'API d'ingestion HTTP (urllib, sans SDK) | Aucun effet possible sur une simulation. Format à valider contre un vrai serveur |

**Rien n'est envoyé nulle part.** L'exporteur n'est pas écrit : un format que je ne peux pas vérifier contre un serveur réel serait une compatibilité affirmée, pas démontrée.

## 7. Évaluation scientifique

Le protocole est rédigé, **non gelé et non lancé** : `resultats/PROTOCOLE_PHASE3.md`. Il prévoit :

- des conditions **un facteur à la fois** (§4.2), plus les conditions « sans mémoire » (ombre `sans_souvenirs`) et « mémoire collective » (quand L2 dynamique existera) ;
- l'unité statistique = la graine, puis l'agent (`statistiques.py`) ;
- des mesures fixées d'avance.

Aucun résultat expérimental n'existe pour la Phase 3.

## 8. Décisions à prendre

1. **Brancher le récupérateur dans le moteur ?** Ce serait une variante désactivée par défaut, avec des prompts de référence identiques à l'octet (`test_memoire`). Cela impose une nouvelle série (D9).
2. **Quelles conditions, dans quel ordre, avec quel budget ?** Un run fait 46 à 60 min. Le protocole propose de commencer par C1, la requête situationnelle, seule.
3. **D1 à D4** (L2 et L3 dynamiques), toujours en attente de M. Baroud.
4. **LangGraph et Langfuse :** confirmer leur non-intégration au moteur (§5, §6), ou décider d'un paquet séparé.
5. **Annotation F2** et échantillon A/B : faits par l'étudiante, en aveugle.
6. **Calendrier :** la soutenance est le 18/12, et la décision du 9/12 place l'essai Windows et E5/C5 avant toute nouvelle migration.
