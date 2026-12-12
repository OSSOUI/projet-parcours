# Phase 3 : finalisation de la mémoire des agents (12/12/2026)

**Périmètre décidé le 12/12.**
- La mémoire de la Phase 3 reste **indépendante du moteur**.
- Le constructeur de contexte est finalisé et testé hors simulation et en rejeu, **sans intégration au moteur**.
- L2 et L3 restent **statiques**. Leur évolution est conçue ici (§ 8), sans être implémentée.

**Verdict.** **Finalisée techniquement, hors moteur.**
- Les onze cas exigés sont testés (§ 6).
- Le rejeu de 7 863 contextes réels redonne le prompt réel.
- Aucune fuite sur les données réelles.
- **La mémoire n'est pas validée expérimentalement.** Son efficacité sur les décisions reste à mesurer par des expériences contrôlées (`resultats/PROTOCOLE_PHASE3.md`, non lancé).

Documents de départ : [PHASE3_MEMOIRE.md](PHASE3_MEMOIRE.md) (9/12), `resultats/ARCHITECTURE_MEMOIRE.md`, `resultats/DECISIONS_MEMOIRE_ENCADRANT.md`. Ce document ne répète que ce qui est nécessaire.

## 1. Livrables

| Fichier | Rôle |
|---|---|
| `contexte_memoire.py` (nouveau) | Constructeur de contexte : statut épistémique, provenance obligatoire, double contrôle d'accès, composants indisponibles explicites, trace, association lexicale, rejeu d'un journal |
| `tests/test_contexte_memoire.py` (nouveau) | 52 vérifications : les onze cas du § 5.4 de la mission, puis les garde-fous |
| `documentation/integration/FINALISATION_P3.md` | Ce document : architecture, flux, conception de L2/L3, limites |

**Inchangés et réutilisés :**
- `memoire_niveaux.py` (niveaux, `lisible()`, provenance, audit) ;
- `rag_memoire.py` (récupérateur C0–C4) ;
- `trace_decisions.py` ;
- `ephemere/rag.py`.

Aucun fichier du moteur ni du gel n'a été modifié.

## 2. Architecture de la mémoire, actualisée

| Niveau | Contenu réel | Producteur | Accès (`lisible()`) | Statut dans le contexte | État |
|---|---|---|---|---|---|
| **L1** individuel | Ses décisions | `decision.v1` | Le propriétaire seul, après le pas | `souvenir_individuel` (vérifié) | Dynamique, utilisé par le moteur v1 |
| | Messages privés et répliques reçus | `publication.v1` « personne », `replique.v1` | Le destinataire seul | `rapporte` (non vérifié) | Dynamique |
| | Porteurs vus dans son groupe | État du monde à la fin du pas précédent | Lui seul | `observe` (vérifié) | Dynamique |
| **L2** groupe | Chartes du corpus | Corpus, écrit avant le run | Les membres du groupe | `souvenir_collectif` (non vérifié) | **Statique** |
| | Messages de portée « groupe » | `publication.v1` | Les membres | `souvenir_collectif` | Prévu, **jamais produit** (0 dans les journaux) |
| **L3** public | Fil du campus | `publication.v1` « campus » | Tous ; en cloisonnement, pas les messages d'un autre groupe | `public` (non vérifié) | Dynamique (fil) |
| | La Criée : 5 articles du corpus, et le règlement | Corpus | Tous, à partir du jour de parution | `public` | **Statique** |
| | Injections de la scène | `injection.v1` (texte écrit depuis l'étape P5 du 8/12) | Tous | `public` | Dynamique (v1 seulement) |
| **L4** observateur | Indicateurs, ombres, bilans, narrations, état des autres | Le moteur et les outils | **Jamais** | Jamais présenté | Étanche, sauf l'agrégat D7 (compté à part) |

**Source de vérité.** Le journal JSONL est la seule source.
- `memoire_niveaux.Projection` et `contexte_memoire` s'en déduisent et se reconstruisent à l'identique.
- Ni l'une ni l'autre n'écrit d'état : ce ne sont pas des sources concurrentes.

**Qui sert vraiment aux décisions ?** Le moteur v1 seul, avec sa mémoire vive :
- `monde.memoriser` ;
- `choisir_souvenirs`, qui garde les 4 plus récents et le plus ancien échange ;
- `fil_visible` ;
- BM25 avec une requête par profil.

`memoire_niveaux`, `rag_memoire` et `contexte_memoire` **ne sont importés par aucun fichier du moteur**, et les tests le vérifient. Le moteur v2 n'a aucun prompt, donc aucune mémoire présentée.

## 3. Flux

### 3.1 Moteur v1 (réel, inchangé)

```mermaid
flowchart LR
  E[événements du pas] --> M[monde.memoriser<br/>8 décisions, 30 échanges]
  M --> S[choisir_souvenirs<br/>4 récents + plus ancien échange]
  F[monde.fil_visible<br/>6 messages, portée, cloisonnement] --> P
  R[rag.Base.chercher<br/>requête = profil + état<br/>jour, groupe, k = 3] --> P
  S --> P[_consigne : prompt]
  V[porteurs du groupe<br/>agrégat D7] --> P
  P --> L[modèle] --> D[decision.v1]
  P --> J[(journal : perception.v1,<br/>recuperation.v1)]
  D --> J
```

### 3.2 Constructeur de contexte (hors moteur : rejeu, analyse)

```mermaid
flowchart TB
  J[(journal JSONL<br/>source de vérité)] --> PR[memoire_niveaux.Projection<br/>éléments L1–L3, provenance run#seq]
  C[(corpus)] --> PR
  PR --> PV{provenance ?}
  PV -- non --> X1[écarté, compté<br/>« sans provenance »]
  PV -- oui --> RC[rag_memoire.Recuperateur<br/>lisible sur chaque candidat]
  RC -- panne --> DG[composant « indisponible »<br/>contexte dégradé, explicite]
  RC --> SC{second contrôle<br/>lisible + statut}
  FIL[fil nouveau] --> SC
  OBS[porteurs vus du groupe] --> SC
  SC -- refus --> X2[écarté, compté<br/>avec la raison]
  SC --> CTX[contexte d'UN agent<br/>statut, vérifié ?, marque,<br/>provenance, destinataire]
  CTX --> TXT[texte : avertissement,<br/>origine de chaque ligne]
  CTX --> TR[trace : éléments présentés,<br/>filtres, composants, empreinte]
  CTX --> INF[association lexicale<br/>avec la raison : pas une cause]
```

### 3.3 Contrôle d'accès (`memoire_niveaux.lisible`, inchangé)

```mermaid
flowchart TB
  A[élément, lecteur, t] --> L4{L4 ?} -- oui --> N1[refus]
  L4 -- non --> T{déjà produit ?<br/>souvenir : t' < t<br/>message : t' ≤ t<br/>document : jour ≤ jour}
  T -- non --> N2[refus]
  T -- oui --> L1{L1 : propriétaire ?}
  L1 -- non --> N3[refus]
  L1 -- oui --> L2{L2 : membre du groupe ?}
  L2 -- non --> N4[refus]
  L2 -- oui --> CL{L3 message en cloisonnement<br/>d'un autre groupe ?}
  CL -- oui --> N5[refus]
  CL -- non --> OK[lisible]
```

## 4. Les huit capacités demandées (mission § 5.2)

| # | Capacité | Moteur v1 (réel) | Constructeur (rejeu) |
|---|---|---|---|
| 1 | Récupérer les souvenirs pertinents | Par récence, plus BM25 sur les documents | Au choix : C0 (le réel), récence ou pertinence (C2), requête situationnelle (C1) |
| 2 | Contrôler leur provenance | Non contrôlée au moment de la décision ; auditée après coup (`memoire_niveaux`) | **Obligatoire** : sans provenance, l'élément n'est jamais présenté |
| 3 | Vérifier le niveau d'accès | Règles du moteur (`fil_visible`, `lisible_par`, `existe_au_jour`) | `lisible()` dans le récupérateur, **puis un second contrôle** de chaque élément |
| 4 | Construire un contexte exploitable | `_consigne` | Contexte structuré et texte étiqueté |
| 5 | Le transmettre au bon agent | Implicite (un appel par agent) | Champ `destinataire` vérifié sur chaque élément |
| 6 | Tracer les souvenirs présentés | `perception.v1`, `recuperation.v1`, `trace_decisions` | Trace par contexte (présentés, filtres, composants, empreinte), `--jsonl` |
| 7 | Tracer une influence éventuelle, sans causalité | Non | `influence()` : mots communs entre la raison et les éléments, avec le niveau de preuve écrit |
| 8 | Conserver décisions et justifications | `decision.v1` (raison, réponse brute) | Lues dans le journal, jamais modifiées |

## 5. Distinguer les informations

| Statut | Origine | `verifie` | Étiquette dans le texte |
|---|---|---|---|
| `observe` | Ce que l'agent voit (porteurs de son groupe) | Oui | « tu l'as vu toi-même » |
| `souvenir_individuel` | Ses décisions | Oui | « ton souvenir » (avec « tu as changé d'avis depuis » si remplacé) |
| `rapporte` | Messages privés, répliques | Non | « on te l'a dit, non vérifié, par X » |
| `souvenir_collectif` | L2 | Non | « connaissance de ton groupe, non vérifiée » |
| `public` | Fil, La Criée, scène | Non | « information publique, non vérifiée » (avec l'auteur, ou « document ancien ») |
| `inconnu` | Sans provenance | — | **Jamais présenté** ; compté dans la trace |

Le texte commence par l'avertissement : « ce dont tu te souviens ou ce qu'on t'a rapporté : cela peut être inexact, incomplet ou dépassé ». « Vérifié » veut dire que l'agent est la source directe de l'information, pas qu'elle est encore vraie.

## 6. Les onze tests exigés (mission § 5.4)

Ils sont tous dans `tests/test_contexte_memoire.py`, en plus des tests existants.

| Cas | Ce qui est vérifié | Résultat |
|---|---|---|
| 1 Accès autorisé | Propres décisions, message privé reçu, message de son groupe, fil, injection, observation : présents, avec provenance et destinataire | ok |
| 2 Accès interdit | L4, message du futur, souvenir du pas même : absents, avec leur raison | ok |
| 3 Fuite entre agents | b ne voit ni les décisions de a ni le message adressé à a, et inversement ; aucun L1 d'un autre propriétaire | ok |
| 4 Fuite entre groupes | L2 d'un autre groupe absent ; si l'appelant passe **tout** le fil, le second contrôle refuse ; en cloisonnement, message d'un autre groupe refusé, injection gardée | ok |
| 5 Provenance manquante | Élément sans provenance jamais présenté, compté ; injection sans texte : aucun élément inventé | ok |
| 6 Souvenir contradictoire | Ancienne décision contraire marquée « remplacé », avec `contredit_par` ; le texte le dit | ok |
| 7 Souvenir obsolète | Document de plus d'un an marqué « ancien », gardé avec sa date ; le texte le dit | ok |
| 8 Sans résultat | Seule l'observation, aucune rubrique vide inventée | ok |
| 9 Plusieurs résultats | Documents au plus k = 3, rangés par score décroissant ; souvenirs chronologiques, chacun sa provenance | ok |
| 10 Indisponibilité | Récupérateur absent, récupérateur qui lève une erreur, corpus absent, base absente : contexte dégradé, composant nommé, texte « ne te revient pas », aucune exception | ok |
| 11 Rejeu et traces | 44 runs, 7 863 prompts : souvenirs identiques au réel (100 %) ; documents identiques hors du run « essai » ; observation identique ; 0 élément d'un autre agent ou groupe ; traces déterministes ; `--jsonl` jamais écrasé ; journaux intacts | ok |

Autres vérifications :
- huit fuites **plantées directement au second contrôle**, toutes refusées ;
- statuts : seuls l'observé et les propres décisions sont « vérifiés » ;
- association lexicale marquée « pas une causalité » ;
- le moteur n'importe pas le module.

**Les tests savent-ils échouer ?** Six défauts ont été réintroduits, chacun dans une copie du module :
- **5 sont détectés** : second contrôle supprimé, tout marqué vérifié, panne non rattrapée, contradiction muette, observation d'autres groupes.
- Le 6ᵉ (suppression du premier filtre de provenance) est un **mutant équivalent** : l'élément est arrêté plus loin par le second contrôle, sous la même étiquette. La défense est volontairement redondante.

## 7. Constats de l'expérience précédente

- **Les 8 fuites plantées** (`test_memoire_niveaux`) sont toujours **toutes détectées**. Ce sont des fuites construites pour prouver l'audit, pas des défauts présents. Sur les données réelles : **0 accès refusé** dans 7 863 prompts.
- **Les 33 éléments sans provenance** sont **toujours 33, tous dans un seul run** : `demo_d3_direct_llm_106` (28/10). Ce sont les injections dont le texte n'était pas encore écrit dans le journal.
  - Le journal est protégé : ils restent comptés, sans être corrigés.
  - **Aucun nouveau cas** depuis : les injections portent leur texte depuis l'étape P5 du 8/12, et une injection avec texte produit bien un élément avec provenance (test du cas 1).
  - Il n'y a aucun run LLM postérieur au 8/12 pour le constater sur données réelles.

## 8. Mémoire collective : conception de L2 et L3 dynamiques (non implémentée)

Décision du 12/12 : documenter les choix nécessaires à une évolution, **sans implémenter**. Les choix ci-dessous sont pris pour cette conception. Ils reprennent les recommandations de `DECISIONS_MEMOIRE_ENCADRANT.md`, qui n'avaient pas été tranchées.

| Question (mission § 5.3) | Choix de conception |
|---|---|
| **Création** | L2 : un **compte rendu de groupe** quotidien, produit par une règle déterministe (pas un modèle, D2 b et D6 a). L3 : **un numéro de La Criée tous les 3 jours**, par une règle déterministe (D3 a) |
| **Ce qu'ils ont le droit de savoir** | L2 : ce que les membres ont dit (fil de groupe, messages entre membres) et les porteurs vus par au moins un membre. L3 : **seulement le fil public** (D3 i). Jamais d'indicateur ni de narration (L4). **Pas de mémoire omnisciente** : chaque phrase cite des événements que le public visé pouvait lire |
| **Provenance** | Nouveau schéma `document.v1` dans le journal : id, niveau, groupe, `dispo_t`, `sources` (liste de `run#seq`, obligatoire et non vide), règle productrice et sa version. Un document sans source est rejeté par le contrat |
| **Conditions de partage** | L2 lisible par les membres seulement, le lendemain à 08:00 (D8). La Criée lisible par tous à 08:00. **Rien n'est produit pendant un cloisonnement** pour traverser les groupes |
| **Accès** | Par `lisible()`, sans règle nouvelle : niveau, groupe, `dispo_t`. Canal de lecture : la rubrique documentaire existante, gabarit inchangé (D4 a), avec un **contrôle d'exposition** (moins de 30 % de prompts exposés : condition « non testée ») |
| **Actualisation et vieillissement** | Un compte rendu remplace le précédent du même groupe, l'ancien est marqué « remplacé » mais reste daté. Un numéro de plus de 9 jours est marqué « ancien ». Rien n'est effacé du journal |
| **Contradictions** | Deux documents dont les sources se contredisent (par exemple un porteur déclaré puis un abandon) ne sont pas fusionnés : le plus récent l'emporte dans le texte, l'autre reste daté. Une contradiction entre ce qu'un agent a **vu** et ce qu'un document **dit** est montrée telle quelle, avec les deux statuts (`observe` contre `public`) |
| **Informations obsolètes** | Même marque « remplacé » ou « ancien » que pour les souvenirs et les documents (déjà testée, cas 6 et 7) |
| **Diffusion via La Criée** | Un sujet n'y entre que s'il a été repris par au moins 2 auteurs distincts du fil public, avec un court extrait cité et son auteur. La Criée ne lit jamais la narratrice |
| **Stockage** | Journal JSONL seul ; projections recalculées ; pas de PostgreSQL ni d'index vectoriel (D5 a, D10) |
| **Évaluation** | Une **nouvelle série** avec sa propre référence (D9), une variante désactivée par défaut, et des prompts de référence identiques à l'octet quand elle est désactivée |

**Ce qu'il faudrait écrire, si l'évolution était décidée :**
- le schéma `document.v1` dans le contrat ;
- deux producteurs déterministes hors des fichiers gelés ;
- l'ajout de `document.v1` à `memoire_niveaux.Projection` ;
- des tests d'étanchéité : aucun document de groupe lu par un autre groupe ; aucune phrase sans source lisible par le public visé ; rien produit pendant le cloisonnement ; rien de L4 ;
- le contrôle d'exposition.

Les tests de contradiction et d'obsolescence existent déjà pour le constructeur.

## 9. Limites restantes

1. **Hors moteur.** Le constructeur n'a jamais produit un prompt montré à un modèle. Ses statuts et étiquettes n'ont donc **aucun effet mesuré** sur les décisions. Le brancher serait une variante désactivée par défaut, puis une nouvelle série.
2. **Pertinence non mesurée.** Les jugements F2 ne sont pas annotés ; sans eux, aucune configuration ne peut être dite « meilleure ».
3. **L2 et L3 statiques.** Les niveaux « collectif » et « public » se limitent aux chartes, au fil, aux 5 articles de La Criée et aux injections. Aucun souvenir collectif ne naît pendant un run.
4. **Contradiction limitée au geste.** « Remplacé » ne compare que porter ou ne pas porter dans les décisions de l'agent. Les contradictions entre messages rapportés ne sont pas détectées : il faudrait interpréter les textes, ce qui est exclu sans validation humaine.
5. **Association lexicale faible.** 77 % des prompts réels ont au moins un élément présenté qui partage 2 mots avec la raison donnée : le vocabulaire du ruban est commun à tout. C'est un indice de lecture, pas une mesure d'influence.
6. **Agrégat D7.** Les agents v1 reçoivent toujours une mesure du campus (L4). Elle est comptée à part, jamais cachée.
7. **Moteur v2.** Sans prompt ni mémoire présentée, la Phase 3 ne le concerne pas.
8. **Traçabilité P3–P7** (latence, archive, graine) jamais exercée par un run LLM de `runs/` : tous sont antérieurs au 8/12.

## 10. Intégrité

| Contrôle | Résultat |
|---|---|
| Suite complète `tests/test_*.py` | **40 / 40** (dont `test_contexte_memoire` : 52 vérifications) |
| `reference_phase2.py --comparer` | **Aucune régression** (`resultats/phase2/validation/comparaison_phase2_apres_p3.txt`) |
| Gel Q1/Q2 | **16 / 16** empreintes identiques ; manifeste inchangé |
| `runs/`, `resultats/f5/` | Aucun fichier créé, modifié ni supprimé ; journaux relus avec empreintes identiques |
| Moteur, `memoire_niveaux`, `rag_memoire`, `trace_decisions` | Non modifiés |
| Git | Aucune opération |

| Fichier | SHA-256 |
|---|---|
| `contexte_memoire.py` | `ddba5ae9f9286bf8847964b70e21a5ffac5c04e70fa590ecb4e1cb9db781025f` |
| `tests/test_contexte_memoire.py` | `56de309f258ad9a883eedecb8027d65a61c0a89c21ca722875d92c9abcc7353b` |
