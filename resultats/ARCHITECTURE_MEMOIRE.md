# Architecture des quatre niveaux de mémoire : spécification (10 novembre 2026, à valider)

**Statut.** Spécification, sans implémentation. Elle précise la partie 5 de `AUDIT_ARCHITECTURE_MEMOIRE.md`, qui reste la référence pour l'état des lieux. Les choix qui dépendent de l'encadrant sont signalés par leur numéro de décision (Dx, voir `DECISIONS_MEMOIRE_ENCADRANT.md`). La traçabilité s'appuie sur les mesures de `TRACABILITE.md`.

## 1. Principes

1. **Une seule source de vérité : le journal du monde** (`runs/<run>.jsonl`). Toute écriture dans une mémoire L1 à L3 est un événement du journal, ou découle d'événements du journal par une règle déterministe.
2. **Les mémoires L1 à L3 sont des projections.** Elles vivent en mémoire vive pendant le run, et se reconstruisent à l'identique depuis le journal, comme le fait déjà `audit_memoire.py` pour L1.
3. **Chaque élément de mémoire porte :**
   - `source`, ou `sources` (`run#seq`) ;
   - `niveau` ;
   - `portee` ;
   - `dispo_t` (la minute simulée à partir de laquelle il est lisible) ;
   - pour un texte, son empreinte.
4. **Les index sont dérivés et jetables.** C'est le cas de BM25 aujourd'hui, et le serait d'un éventuel SQLite demain. Ils ne sont jamais une source.
5. **Un seul point de contrôle d'accès** : `lisible(lecteur, element, t_sim)`.
6. **L4 est hors du monde.** Aucun producteur ni lecteur de L1 à L3 n'importe un module de L4 ni ne lit un fichier de L4.
7. **Tout ajout est désactivé par défaut.** Sans option, un run produit exactement les mêmes prompts qu'aujourd'hui (`tests/test_memoire.py`).

## 2. Les quatre niveaux

### L1 : mémoire individuelle

| Rubrique | Spécification |
|---|---|
| Contenu | Souvenirs de décision (geste, raison, et catégorie si `--memoire-sens`). Souvenirs d'échange (message privé reçu, réplique reçue) |
| Producteurs | Le simulateur, pour la décision de l'agent (`appliquer`). Le monde, pour un message reçu (`adresser`) |
| Lecteurs | **L'agent lui-même, seul.** Ni ses pairs, ni les producteurs L2 et L3 |
| Source | `decision.v1`, `publication.v1` (portée `personne`), `replique.v1` |
| Projection | `agent["memoire"]`, une liste en mémoire vive, avec en plus `source: run#seq` |
| Index | Aucun : moins de 40 éléments, sélection par règle explicite |
| Disponibilité | Dès l'événement. En pratique, à la décision suivante de l'agent |
| Sélection pour le prompt | Celle de la référence : les 4 plus récents, plus le plus ancien échange (`choisir_souvenirs`) |
| Consolidation (option `--l1-consolider`, désactivée) | Une suite de souvenirs de décision consécutifs de même geste devient un seul souvenir (« du J3 au J7, j'ai porté le ruban »), avec la liste des sources. Règle déterministe, sans modèle (D6) |
| Oubli | Plafonds de la référence : 8 décisions et 30 échanges. En option (`--l1-epinglage-max N`), l'épinglage du plus ancien échange cesse après N jours |

### L2 : mémoire de groupe

| Rubrique | Spécification |
|---|---|
| Contenu | (a) Statique : les chartes, telles qu'aujourd'hui. (b) Dynamique : des **comptes rendus de groupe**, et, selon D2, des publications de portée « groupe » |
| Producteurs | Selon D2 : une **règle de consolidation** (« secrétaire de groupe », proposée), les membres eux-mêmes, ou les deux. **Jamais la narratrice, jamais une analyse** |
| Ce que le producteur a le droit d'utiliser | Uniquement ce que **le groupe peut savoir** : les publications et messages de ses membres, et ce que les membres ont vu (porteurs croisés, d'après `perception`). **Jamais** l'état interne des agents (`categorie`, `sens`) ni un agrégat du campus |
| Lecteurs | Les membres **actuels** du groupe. En configuration cloisonnée : idem (L2 ne traverse jamais un groupe) |
| Source | `document.v1 {niveau: "L2", groupe, sources}` (nouveau schéma) |
| Projection | Documents du groupe en mémoire vive, ajoutés à la base documentaire avec `groupes = {g}` |
| Index | BM25, le même que pour le corpus, filtré par groupe (`lisible_par`) |
| Disponibilité | `dispo_t = t_production + délai_L2` ; par défaut, compte rendu de fin de journée lisible le lendemain matin (D8) |
| Accès dans le prompt | Par le canal documentaire existant (« Ce que tu as lu ou entendu dire sur le campus »), **sans changer le gabarit** (D4) |
| Consolidation | Un compte rendu par groupe et par jour, s'il s'est passé quelque chose de dicible |
| Oubli | Les documents restent dans le journal. La recherche ne considère que les N derniers jours (paramètre ; par défaut, tout) |

### L3 : mémoire collective publique

| Rubrique | Spécification |
|---|---|
| Contenu | (a) Le fil public (existant). (b) Le corpus public statique (existant). (c) **Les articles de La Criée produits pendant le run** (nouveau). (d) Les injections de la scène (existant, tracées) |
| Producteurs | (a) Les agents (portée `campus`). (c) **La Criée**, règle ou agent journaliste selon D3, **jamais la narratrice**. (d) La scène, par un humain |
| Ce que La Criée a le droit d'utiliser | Uniquement les événements **publics** : publications de portée `campus`, injections, et, selon D3, ce qu'un observateur sur le campus pourrait voir (un échantillon de porteurs croisés, comme un agent v2). **Jamais** `indicateurs.v1`, ni le taux d'adoption exact, ni L1, ni L2 |
| Lecteurs | Tous les agents. En configuration cloisonnée : seulement les publications de son groupe (règle actuelle), et pas d'articles (proposé) |
| Source | `publication.v1` ; `document.v1 {niveau: "L3", sources}` ; `injection.v2` (avec le texte, voir `TRACABILITE.md`, T3) |
| Projection | `Monde.fil` (existant), et les articles ajoutés à la base documentaire avec `groupes = "tous"` |
| Index | Fil : chronologique (existant). Articles : BM25 (existant) |
| Disponibilité | Fil : immédiate, comme aujourd'hui. Articles : `dispo_t = parution` ; un numéro tous les K jours à heure fixe (D8) |
| Accès dans le prompt | Fil : section existante. Articles : canal documentaire existant, gabarit inchangé (D4) |
| Consolidation | Un article tous les K jours, à partir du fil de la période : sujets les plus repris, citations courtes de publications avec auteur (D3) |
| Oubli | Fil : chaque agent ne voit que les nouveaux messages (6 au plus, existant). Articles : conservés, récupérés par pertinence |

### L4 : mémoire de l'observateur

| Rubrique | Spécification |
|---|---|
| Contenu | Journal complet, rejets, narrations, traces d'intégration, analyses, index d'analyse facultatif |
| Producteurs | `Journal` (le simulateur), seul écrivain du journal. La narratrice, seule écrivaine de `.narration.jsonl`. Les analyses écrivent dans `resultats/` |
| Lecteurs | Les humains, la narratrice, le pont et Godot, les analyses |
| Stockage | Fichiers JSONL (source). Kafka `ephemere.evenements` (transport, copie). SQLite facultatif (index reconstruit, D5) |
| Disponibilité | Immédiate pour l'observateur |
| Consolidation, oubli | Aucune ; tout est gardé. Seuls les `exp_*` et `demo_*` sont versionnés |
| Étanchéité | Existante et testée (`tests/test_narratrice.py`, parties 1 à 3). À étendre à tout nouveau module L2 ou L3 : il ne doit importer ni `narration`, ni `narratrice`, ni `emergence`, ni `indicateurs` |

## 3. Matrice des droits d'accès

L = lecture, E = écriture, — = interdit.

| Acteur ↓ / Mémoire → | L1 de soi | L1 d'autrui | L2 de son groupe | L2 d'un autre groupe | L3 | L4 |
|---|---|---|---|---|---|---|
| Agent (LLM ou règles) | L ; E par ses décisions | E par un message adressé (il ne la lit pas) | L ; E si D2 (b ou c) | — | L ; E (publication) | — |
| Secrétaire de groupe (règle) | — | — | E, à partir du seul contenu dicible du groupe | — | L (publications publiques des membres) | — |
| La Criée (règle ou agent) | — | — | — | — | L (événements publics seulement) ; E (articles) | — |
| Scène / humain | — | — | — | — | E (injection tracée) | L |
| Narratrice | — | — | — | — | — | L ; E (son fichier seulement) |
| Analyses, pont, Godot | — | — | — | — | — | L |

**Règle de lecture**, appliquée par `lisible` :

```
lisible(lecteur, element, t_sim) =
      element.dispo_t <= t_sim
  and portee_ok(lecteur, element)     # soi | groupe(lecteur.groupe) | public
  and reseau_ok(lecteur, element)     # voisins en v2 ; cloisonnement
  and element.niveau != "L4"
```

Ce point unique **regroupe** les filtres d'aujourd'hui sans en changer le comportement : `existe_au_jour`, `lisible_par`, `fil_visible`, `voisins`, `AccesInterdit`. Il compte aussi chaque élément pour le contrôle C6 (`controler_c6`).

## 4. Stockage par niveau

| Niveau | Source de vérité | Projection pendant le run | Index | Technologie nouvelle |
|---|---|---|---|---|
| L1 | Journal (`decision.v1`, `publication.v1`, `replique.v1`) | Liste en mémoire vive | Aucun | Aucune |
| L2 | Journal (`document.v1`) | Documents en mémoire vive | BM25 (existant) | Aucune |
| L3 | Journal (`publication.v1`, `document.v1`, `injection.v2`) | Fil et documents en mémoire vive | BM25 (existant) | Aucune |
| L4 | Fichiers JSONL | — | SQLite reconstruit (facultatif, D5) | SQLite, seulement si un besoin est mesuré |

**Pas de PostgreSQL ni de pgvector** sans besoin démontré : volumes inférieurs à 1 Mo par run, un seul écrivain, et une exigence de rejeu à l'identique (D5, D10).

## 5. Schémas d'événements à ajouter (ajouts seuls, contrat 1.11.0)

```
document.v1    {document, niveau: "L2"|"L3", portee: "groupe"|"public", groupe: str|null,
                auteur: str, regle: str, titre: str, texte: str, dispo_t: int,
                sources: [run#seq], empreinte_texte: str}
perception.v3  = perception.v1 + chaque souvenir, message et document : {source: run#seq}
                 + documents : {niveau, empreinte}
injection.v2   = injection.v1 + {texte_ajoute: str|null, message: id|null}
run.v2         + champs facultatifs : empreinte_corpus, memoire: {l1, l2, l3: options actives}
```

**Calendrier.** Aucun de ces schémas n'est émis avant la fin de l'expérience mémoire, dont les runs doivent garder le format de A100 à A105. Ensuite, ils ne servent qu'aux nouvelles séries (D9).

## 6. Règles de consolidation et d'oubli

| Règle | Niveau | Déclencheur | Entrée autorisée | Sortie | Paramètres (valeur par défaut) |
|---|---|---|---|---|---|
| Fusion des décisions répétées | L1 | Nouvelle décision de même geste que la précédente | Souvenirs L1 de l'agent | Un souvenir consolidé, avec ses sources | Désactivée |
| Fin de l'épinglage | L1 | Âge du plus ancien échange supérieur à N jours | Souvenirs L1 | L'échange redevient ordinaire | Désactivée (N = ∞) |
| Compte rendu de groupe | L2 | Fin de journée simulée | Publications et messages des membres, observations des membres | `document.v1` L2 | Désactivée ; délai : lendemain 08:00 |
| Numéro de La Criée | L3 | Tous les K jours | Événements publics de la période | `document.v1` L3 | Désactivée ; K = 3 ; parution à 08:00 |
| Fenêtre de récupération | L2, L3 | À chaque récupération | Documents | Documents plus anciens que N jours ignorés | Tout (N = ∞) |

**Une règle de consolidation ne crée jamais d'information absente de ses sources.** Chaque phrase d'un document L2 ou L3 doit se ramener à un ou plusieurs `run#seq` cités, comme les constats de la narratrice. Un test le vérifie pour chaque document.

## 7. Garde-fous de validité

| Garde-fou | Mécanisme | Test |
|---|---|---|
| L4 inaccessible aux agents | Pas d'import ni de lecture de fichier L4 dans le monde | Extension de `test_narratrice.py`, partie 1, aux nouveaux modules |
| La narratrice n'écrit dans aucune mémoire | Le journal refuse les schémas d'observateur ; les producteurs L2 et L3 n'acceptent que des événements du journal | Test : une narration présente n'entre dans aucun document L2 ou L3 |
| Délais respectés | `dispo_t` contrôlé par `lisible`, compté par C6 | Test à la minute (invisible à `dispo_t − 1`, visible à `dispo_t`) |
| Droits de groupe respectés | `portee_ok` | Test : un agent d'un autre groupe ne reçoit jamais un document L2 |
| Traçabilité | `sources` obligatoire, non vide, antérieur à `dispo_t` | Audit `TRACABILITE.md` : 100 % de liens explicites |
| Référence intacte | Options désactivées par défaut | `test_memoire.py` : prompts identiques à l'octet ; empreinte `ceb1fc47a4f9` |
