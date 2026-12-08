# Protocole du run B1 : un campus entièrement en 3B, graine 101

**Rédigé le 19 novembre 2026, avant tout lancement. Statut : proposé, NON GELÉ, NON LANCÉ.**

Le protocole est gelé quand trois conditions sont remplies :
- l'étudiante l'a validé explicitement ;
- l'empreinte SHA-256 de ce fichier est relevée ;
- le script de l'annexe A est enregistré à l'identique.

Après le gel, aucun seuil, aucune mesure et aucune graine ne sont changés au vu des résultats. Tout écart au protocole est signalé dans le rapport.

## 1. Objectif scientifique

Dans l'exploration, une observation majeure ne repose que sur une graine : la saturation d'un campus **entièrement** en 3B. Dans `explo_03_llm3b_g100`, les 20 agents sur 20 portent le ruban à J26.

B1 cherche à savoir si cette saturation se reproduit sur une autre population. Il permet aussi de la comparer au 7B **sur la même population** (run `explo_04_llm7b_g101`) : c'est la seconde paire 3B/7B, après 03 et 02.

Les journaux existants ne suffisent pas, pour une raison précise :
- les 12 runs mixtes des graines 100 à 105 montrent que les agents 3B **non meneurs** adoptent (89 sur 94 portent le ruban à la fin) ;
- mais dans ces runs, les pionniers et la figure populaire sont toujours en 7B, et des agents à règles sont présents.

Seul un campus entièrement en 3B, sur une autre graine, sépare le modèle du rôle.

B1 est exploratoire : un run et une graine. Il ne fournit pas de test statistique. Ses conclusions sont qualitatives et limitées à cette configuration.

## 2. Hypothèse

**H-B1 :** avec la même population que le run 04 (graine 101), un campus entièrement en `qwen2.5:3b` converge vers une adoption quasi totale, comme le run 03, alors que le 7B n'adopte pas (run 04 : 0 porteur à J26).

**Hypothèse secondaire, descriptive :** l'adoption du 3B dépend peu du fil social. Elle est explorée avec les ombres (partie 8).

## 3. Configuration exacte

| Paramètre | Valeur | Source ou contrôle |
|---|---|---|
| Nom du run | `explo_06_llm3b_g101` | Nom non utilisé, vérifié le 19 novembre ; à revérifier |
| Agents | 20 | `--agents 20` |
| Durée | 25 jours | `--jours 25` |
| Graine | 101 | `--graine 101`. Elle règle à la fois le tirage de la population et les graines d'appel au modèle |
| Moteur | `llm_petit` pour les 20 agents, soit `qwen2.5:3b` | `--config config/explo_03_tout_petit.json` |
| Mode | synchrone (les pionnières se relaient) | `--mode synchrone` |
| Énergie | désactivée | `--energie non` |
| Température | 0,9 | Valeur par défaut de `ClientLLM` ([llm.py:53](../ephemere/llm.py#L53)). Ce n'est pas une option de la ligne de commande ; elle est relue dans l'en-tête |
| Prompt | `SYSTEME` et `CONSIGNE` inchangés, empreinte `ceb1fc47a4f9` | Relue dans l'en-tête |
| Définitions | courtes | Valeur par défaut |
| Sortie structurée, conversations, `--memoire-sens` | absentes | Valeurs par défaut |
| Corpus | `corpus/` (10 fichiers) | Valeur par défaut |
| Modèle social | v1, sans `--lassitude-suiveurs` | Valeur par défaut |
| Fournisseur et pause | `ollama`, 0 s | Valeurs par défaut |
| Ombres | `sans_discours` et `sans_social` | `--ombres sans_discours sans_social`, vérifié dans [simuler.py:396](../simuler.py#L396) (`choices=MASQUES`) |
| Suivi en direct | Kafka et le pont, comme pour le run 04 | `--kafka` ; pont lancé avec `--run explo_06_llm3b_g101 --sans-injections` |

**Commandes**, depuis `~/projet-parcours` :

```bash
# 0. Kafka (si le conteneur ne tourne pas)
docker compose up -d kafka
# 1. Le pont, filtré sur ce run, sans injections
.venv/bin/python -u pont.py --run explo_06_llm3b_g101 --sans-injections > runs/explo_06_llm3b_g101.pont.log 2>&1 &
# 2. Facultatif : tableau de bord (python3 direct.py) et Godot, pour l'observation seulement
# 3. Le run
caffeinate -dimsu .venv/bin/python -u simuler.py --agents 20 --jours 25 --mode synchrone \
  --energie non --graine 101 --config config/explo_03_tout_petit.json \
  --ombres sans_discours sans_social --kafka --nom explo_06_llm3b_g101 \
  > runs/explo_06_llm3b_g101.simulateur.log 2>&1
# 4. Après la fin : attendre 15 s, puis arrêter le pont proprement (SIGTERM), ce qui écrit .pont.json
```

**Règle fixée d'avance :** si Kafka ne répond pas au moment du lancement, **le lancement est reporté**. Le run n'est pas lancé sans `--kafka`. On évite ainsi d'avoir à décider pendant l'exécution.

**Coût estimé :**
- 462 décisions, et 2 ombres par décision, soit **environ 1 386 appels** au 3B ;
- au rythme du run 03 (4,38 s par appel), environ **1 h 30 à 1 h 50** ;
- les prompts des ombres sont plus courts, puisqu'ils n'ont pas de fil.

## 4. Comparaison avec le run 04

**Ce qui est identique, vérifié le 19 novembre :**
- **Population.** `population.construire` avec la graine 101 donne les mêmes 20 agents avec `tessaline.json` et avec `explo_03_tout_petit.json`, sur tous les champs sauf `moteur` : id, nom, profil, groupe, personnalité, seuil, décalage, porte, catégorie. La `population.v1` enregistrée dans le run 04 est identique à ce tirage pour id, nom, profil, groupe et porte.
- **Configuration.** `explo_03_tout_petit.json` ne diffère de `tessaline.json` que par `profils.*.moteurs`.
- **Paramètres.** En-tête du run 04 : synchrone, 20 agents, 25 jours, graine 101, corpus `corpus`, définitions courtes, pas de sortie structurée ni de conversation, pas de `memoire_sens`, température 0,9, prompt `ceb1fc47a4f9`, modèle social v1, contrat 1.10.0.
- **Code.** Aucune modification suivie depuis le commit `62e661e` (10 novembre, 09:40), antérieur au run 04.
- **Graines des appels.** Elles valent `sha256("101:decision:<agent>:<t>")` ([llm.py:108-112](../ephemere/llm.py#L108-L112)) et ne dépendent pas du modèle.

**Différences autorisées :**
1. le moteur (`llm_petit` au lieu de `llm_grand`) et donc le modèle appelé (`qwen2.5:3b` au lieu de `qwen2.5:7b`) ;
2. le nom de config dans l'en-tête (`explo_03_tout_petit.json` au lieu de `tessaline.json`) ;
3. les ombres, présentes dans B1 et absentes du run 04. Une ombre n'est jamais appliquée au monde ([simuler.py:245-251](../simuler.py#L245-L251)), et le rejeu de [PROTOCOLE_MEMOIRE.md](PROTOCOLE_MEMOIRE.md) §3 l'a démontré sur la configuration de référence. Elle ajoute en revanche des événements `ombre.v1` et des appels ;
4. le non-déterminisme d'Ollama, malgré la graine : l'expérience X0 donnait 92 % de décisions identiques.

**Contrôle après le run :** les perceptions de J02 (`vue`, `messages`, `souvenirs`, `documents`) doivent être identiques à celles du run 04 pour les 18 agents qui décident à J02. Elles l'étaient entre 02 et 03.

## 5. Contrôles avant le lancement

Chaque empreinte est **recalculée juste avant le lancement**. Une valeur relevée plus tôt ne vaut pas vérification. Les valeurs de référence ci-dessous ont été relevées le 19 novembre 2026.

| Fichier | SHA-256 de référence |
|---|---|
| `config/tessaline.json` | `f619f8d505d09c1c9431605578d09c3bd1fe18eb9d86345db5eb0bc91157df0c` |
| `config/explo_03_tout_petit.json` | `5769b78291b80d21a5c3df2a63ac4f7127551e279bd9ed7b013192bda8e7a897` |
| `simuler.py` | `483e180e417442f44801b4f7b46813ec7f4df0ecc385145eb016202231b71e07` |
| `ephemere/agents_llm.py` (prompt et motifs du détecteur) | `fbd475665aba9f891172febbbb77131e7aaa285cf9b0ee2e6dd15f20e942720d` |
| `ephemere/llm.py` | `c2a17a8502824faf732e155aadd4c4db66b97bc18f5e69843f040581056f721b` |
| `ephemere/monde.py` | `790e5a06818cb225144b43776831cbcf255d8fa6bab083a170b0daa7d11bd89d` |
| `ephemere/population.py` | `ee94bc46fc626ade7704805cbe72777d8550b792b59314f97d15b54b090d1248` |
| `ephemere/contrat.py` | `abb43da0514d937062e2cdf654a7a2129555caba87e537ee6583ffa33cacda0d` |
| `ephemere/rag.py` | `cddbf81bd6ca1d9fe2800b6937c616b7f31800deadfcf2ff0eb55bbac51b054f` |
| `pont.py` | `1082b38c0921452462288abe3a2d6ab2e6675d3cad8fe9eb36638eaaf56ebec2` |
| Corpus : SHA-256 de la liste triée des empreintes de ses 10 fichiers (`find corpus -type f \| sort \| xargs shasum -a 256 \| shasum -a 256`) | `6b648a183c3338868b7f61790e6c4deb6844bdaa8a34e386ffda3675063938a3` |
| `analyse_b1.py` (annexe A) | `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3` |

Si une empreinte de code, de config ou de corpus diffère, **le lancement est suspendu** jusqu'à ce que la différence soit examinée. On ne relance pas en comptant sur une compatibilité supposée.

## 6. Instrument de validation textuelle

**Principe.** Le champ `porte` reste la **définition opérationnelle du geste** dans la simulation. L'instrument ne change rien au run : il mesure, après coup, si le texte de la réponse appuie ce champ. Ce n'est pas un détecteur qui comprendrait la langue. C'est un repérage par motifs, explicitement limité, que complète une annotation humaine des décisions qui comptent.

**Ce qu'il lit :** les champs `sens`, `raison` et `publication` de la **réponse brute** (`perception.v1.reponse_brute`), et non de `decision.v1`, qui contient l'état appliqué.

**Les motifs :**
- les motifs du simulateur `_DIT_PORTE` et `_DIT_PAS` ([agents_llm.py:239-250](../ephemere/agents_llm.py#L239-L250)), importés tels quels. Leur version est fixée par l'empreinte d'`agents_llm.py` ;
- des négations relevées dans les journaux exploratoires : « sans (le) porter », « sans porter le/ce ruban », « de ne pas/plus (le) porter », « ne pas/plus porter le/ce ruban », « je ne porte pas/plus », « ne porte pas/plus le ruban », « je refuse », « je ne veux pas (le) porter ».

**Les cinq classes**, pour chaque décision LLM :

| Classe | Définition opérationnelle |
|---|---|
| **Invalidée** | Un `incident.v1` existe pour cet agent à cet instant. L'état de la veille a été gardé ; la décision n'a pas de classe textuelle |
| **Concordante** | Le texte contient uniquement un « oui » (`_DIT_PORTE`) et le champ vaut `true`, ou uniquement un « non » (`_DIT_PAS` ou les négations ajoutées) et le champ vaut `false` |
| **Muette** | Ni « oui » ni « non » repérés |
| **Ambiguë** | Un « oui » et un « non » repérés à la fois |
| **Contradictoire** | Le texte contient uniquement le geste inverse du champ |

Une réponse **muette** n'est **ni une contradiction ni une confirmation** : elle n'est jamais comptée comme contestée, et sa part est toujours rapportée.

**L'annotation humaine (annexe B)** porte sur **toutes** les décisions décisives : chaque adoption (`porte` passe de faux à vrai) et chaque abandon. Pour V2 et pour la borne basse, c'est l'annotation humaine qui fait foi.

**Enregistrement.** Le script complet est en annexe A. Son empreinte SHA-256 est `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3`. Au gel, il est enregistré à l'identique sous le nom `analyse_b1.py`, à la racine du dépôt, et son empreinte est revérifiée.

**Test fait avant le gel, hors ligne et sans appel au modèle.** Le run 03 joue le rôle de B1, le run 04 celui de la référence. Le script :
- retrouve sur le run 03 les valeurs mesurées pendant l'audit : V1 à 1,9 % et 3,7 % ; adoptions classées automatiquement 4 concordantes, 9 muettes, 2 ambiguës et 3 contradictoires ;
- signale bien les écarts d'en-tête attendus (graine 100, pas d'ombres) ;
- signale bien que la population diffère de celle du run 04 ;
- reconnaît la population identique quand le run 04 est comparé à lui-même ;
- calcule les mesures des ombres sur `exp_reference_llm_reference_01`, qui en contient.

## 7. Seuils et critères de conclusion

Tout est fixé avant le run.

### 7.1 Recevabilité technique

Toutes ces conditions sont obligatoires. Sinon, le run est décrit mais n'entre dans aucune conclusion.
1. `bilan.v1` est présent, avec `interrompu = false`.
2. Il y a exactement **462** `decision.v1`.
3. Il y a **moins de 46** `incident.v1`. Seules les décisions réelles comptent : les incidents des ombres sont dans `ombre.v1` et sont rapportés à part.
4. L'en-tête est conforme à la partie 3 : graine 101, config `explo_03_tout_petit.json`, prompt `ceb1fc47a4f9`, température 0,9, ombres `["sans_discours", "sans_social"]`, `memoire_sens = false`, et les empreintes des modèles `845dbda0ea48` (7B) et `357c53fb659c` (3B).
5. La population est identique à celle du run 04, en dehors du moteur, et les 20 agents sont en `llm_petit`.
6. Kafka : `perdus = 0` et `publies = confirmes = nombre d'événements du journal` (`.kafka.json`).
7. Pont : `manquants_non_rattrapes = 0` et `evenements_appliques = nombre d'événements du journal` (`.pont.json`).

**Limite :** ce que Godot a réellement reçu n'est pas enregistré. Le pont sert d'indicateur indirect. Godot ne fait pas partie des critères.

### 7.2 Critères sur le champ `porte`

- **C-a :** au moins **18 porteurs sur 20** au dernier relevé (J26, `indicateurs.v1.porteurs`).
- **C-b :** au moins **14 adoptions** parmi les 17 agents qui ne portent pas le ruban au départ. On compte la première adoption de chaque agent, décidée au plus tard à J09 (`t_sim` ≤ 11 520 minutes).

### 7.3 Contrôles textuels

- **V1, fiabilité des décisions de port**, mesurée par l'instrument automatique. Parmi les décisions **valides** avec `porte = true` :
  - au plus **10 %** de contradictoires ;
  - **et** au plus **15 %** de contradictoires et d'ambiguës réunies.
- **V2, décisions décisives**, selon l'annotation humaine. Parmi **toutes** les adoptions, retours compris, au plus **un tiers** de contradictoires et d'ambiguës réunies. Les abandons sont annotés et rapportés **à part**, sans seuil.
- **Borne basse :** le nombre de porteurs à J26, en comptant comme non-porteurs les agents dont la **dernière** adoption est annotée contradictoire ou ambiguë.

**Traitement de chaque classe :**
- **invalidée** : exclue des dénominateurs de V1 et de V2. Une invalidation ne peut créer ni adoption ni abandon, puisque l'état est gardé. Le taux est rapporté ;
- **ambiguë** : comptée avec les contradictoires pour V2 et pour la borne basse, ce qui est le choix prudent. Elle est rapportée à part ;
- **muette** : non contestée, sa part est rapportée.

### 7.4 Verdict

| Verdict | Condition |
|---|---|
| **Saturation répliquée et appuyée par le texte** | C-a et C-b atteints, V1 et V2 respectés, et borne basse d'au moins 14 |
| **Saturation répliquée sur le champ seulement** | C-a et C-b atteints, mais V1 ou V2 échoue, ou la borne basse est inférieure à 14. On écrit alors « propriété du champ `porte` du 3B », et non « adoption comportementale démontrée » |
| **Non répliquée** | 10 porteurs ou moins à J26 |
| **Partielle** | Tous les autres cas : de 11 à 17 porteurs, ou au moins 18 porteurs sans C-b |

Tant que l'annotation n'est pas faite, le script affiche un verdict « en attente d'annotation ».

**Transparence :** ces seuils sont fixés en connaissant le run 03. Avec l'instrument automatique, il donne :
- V1 : 1,9 % de contradictoires, et 3,7 % avec les ambiguës ;
- V2 : 5 adoptions sur 18 contradictoires ou ambiguës (28 %) ;
- borne basse : 15.

Ces seuils ne seront pas ajustés au vu de B1. La même classification est appliquée au run 04, pour la symétrie.

## 8. Les ombres et leurs limites

Elles sont disponibles dans le code : `--ombres` accepte `sans_discours`, `sans_social` et `sans_souvenirs` ([simuler.py:396](../simuler.py#L396), [agents_llm.py:322](../ephemere/agents_llm.py#L322)).

**Fonctionnement** ([agents_llm.py:555-575](../ephemere/agents_llm.py#L555-L575)) :
- après chaque décision réelle d'un agent LLM, la même décision est reposée **au même instant, dans le même état, avec les mêmes documents et la même graine d'appel**, mais avec un masque ;
- la réponse de l'ombre n'est **jamais appliquée** au monde ;
- elle est enregistrée dans `ombre.v1` : `porte`, `categorie`, `valide`, `incident` et les valeurs réelles ([simuler.py:106-110](../simuler.py#L106-L110)).

| Ombre | Ce qu'elle retire | Ce qu'elle garde |
|---|---|---|
| `sans_discours` | Les messages du fil et les souvenirs d'échange, c'est-à-dire les messages privés reçus ([agents_llm.py:460-464](../ephemere/agents_llm.py#L460-L464)) | L'adoption vue (groupe et campus), la situation, la ligne « Aujourd'hui, tu … », les souvenirs de décision (même sélection), les documents, la personnalité |
| `sans_social` | Les messages et les échanges, plus l'adoption vue : « tu ne sais pas qui le porte » et « tu ne sais pas ce qui se passe sur le campus » ([l.465-466](../ephemere/agents_llm.py#L465-L466), [494-497](../ephemere/agents_llm.py#L494-L497)) | Les mêmes éléments que `sans_discours`, sauf l'adoption vue. **Limite :** la phrase de situation d'un non-porteur dit encore « Certains étudiants du campus en portent un depuis quelques jours » ([l.433-434](../ephemere/agents_llm.py#L433-L434)), et la liste des membres du groupe reste affichée ([l.508-510](../ephemere/agents_llm.py#L508-L510)). Un peu d'information sociale reste donc présente |

**Mesures comparées**, sur les paires où la décision réelle et l'ombre sont toutes deux valides :
- la part de gestes identiques et la part de catégories identiques ;
- pour les non-porteurs avant la décision, l'adoption réelle comparée à l'adoption de l'ombre ;
- pour les porteurs, l'abandon réel comparé à l'abandon de l'ombre ;
- l'écart moyen par agent (réel moins ombre) sur le geste, avec une permutation de signe par agent (10 000 tirages, graine 0, p bilatérale) ;
- le nombre d'ombres invalides.

**Coût :** 2 appels de plus par décision, soit environ 924 appels et 65 à 75 min de plus.

**Limites d'interprétation :**
- une ombre est un **contrefactuel d'un seul pas**. L'historique de l'agent est celui de la trajectoire réelle. Elle **ne démontre pas** l'effet causal du fil sur les 25 jours ;
- `ombre.v1` **n'enregistre pas la réponse brute de l'ombre** : les gestes des ombres ne peuvent pas être validés par le texte ;
- aucune ombre « identique » ne mesure le bruit de base d'un second tirage ;
- le contenu du fil peut contredire l'état réel des auteurs (problème P5 des audits) ;
- l'effectif est probablement faible. Dans le run 03, il n'y avait que **37** décisions de non-porteurs, car le campus a saturé dès J06 ;
- c'est un seul run : tout est **descriptif**, et aucune p-valeur n'est interprétée comme une preuve générale.

## 9. Mesures à extraire après le run

Elles sont toutes produites par `analyse_b1.py` (annexe A), avec le run 04 comme référence, à l'exception de l'annotation humaine.

1. La recevabilité technique (partie 7.1), écart par écart.
2. Les porteurs par relevé, de J01 à J26, et la chronologie des adoptions et des abandons par agent.
3. C-a et C-b.
4. La répartition des cinq classes textuelles, sur toutes les décisions LLM.
5. V1, avec ses comptes.
6. Les décisions décisives, d'abord classées automatiquement, puis annotées à la main (V2), pour les adoptions et les abandons séparément.
7. La borne basse.
8. Le verdict de la partie 7.4.
9. Les mesures des ombres (partie 8).
10. Les mêmes classes textuelles appliquées au run 04.
11. L'identité des perceptions de J02 avec le run 04.
12. Les incidents par nature, les appels, les tokens et la durée.

**Ordre de l'analyse, fixé d'avance :**
1. Générer le modèle d'annotation avec `--modele-annotation`. Il ne contient **pas** la classe automatique.
2. Annoter toutes les lignes, selon l'annexe B, **avant** de lire la sortie complète du script.
3. Lancer l'analyse avec `--annotation`.

Le résultat est écrit dans un fichier séparé, `resultats/B1_RESULTATS.md`, et non dans ce protocole.

## 10. Analyse de sensibilité complémentaire pour A/E

Cette partie **ne modifie pas** le protocole A/E. Elle ne touche ni à [PROTOCOLE_MEMOIRE.md](PROTOCOLE_MEMOIRE.md), ni à `memoire_gel.json`, ni à `experience_memoire.py`, ni au critère principal (persistance plus forte en E qu'en A dans au moins 9 graines sur 10). Elle est **définie le 19 novembre 2026, avant le run E105**, alors qu'aucun run E n'existe encore. Elle sera présentée dans le rapport comme **ajoutée après le gel du 4 novembre**, à titre complémentaire et descriptif.

**Le problème (P3 et P4 des audits) :**
- après une invalidation, le souvenir enregistré dit « j'ai décidé de porter / ne pas porter le ruban », avec la raison « aucune décision exploitable (…) », et sa `categorie` est celle de la veille ([agents_llm.py:536](../ephemere/agents_llm.py#L536), [simuler.py:143-152](../simuler.py#L143-L152)) ;
- en condition **E seulement**, `--memoire-sens` ajoute à ce souvenir « ; pour toi, le ruban voulait alors dire : <sens de la veille> » ([agents_llm.py:354-356](../ephemere/agents_llm.py#L354-L356)). Le sens précédent est donc montré une seconde fois, comme s'il venait d'une décision ;
- la persistance relie la décision suivante à la dernière décision valide ([audit_memoire.py:108-113](../audit_memoire.py#L108-L113)), c'est-à-dire à ce même sens ;
- le biais est donc **asymétrique**, présent en E seulement, et il va **dans le sens de l'hypothèse testée** ;
- s'y ajoute un écart possible du taux d'incidents entre A et E, dont les prompts sont plus longs.

**Exposition déjà mesurée en A, lue dans les journaux le 19 novembre :**
- 79 incidents sur 1 572 décisions LLM (5,0 %) ;
- 16,0 % des prompts contiennent un souvenir issu d'une invalidation ;
- 221 paires de persistance sur 1 421 (15,6 %) sont exposées, de 7,1 % à 20,6 % selon la graine ;
- runs utilisés : `exp_reference_llm_reference_01` à `05` et `exp_memoire_A_g105`.

**Définitions :**
- une **paire de persistance** suit la définition d'`audit_memoire.py` : deux décisions LLM **valides** consécutives d'un même agent, les décisions invalidées étant sautées ;
- une paire est **exposée** si le `perception.v1.souvenirs` de sa seconde décision contient une entrée de `genre = "decision"` dont le `t_sim` est celui d'un `incident.v1` du même agent.

**Ce qui sera rapporté, pour chaque graine de 100 à 109 et pour chaque condition A et E :**
1. le taux d'incidents (`incident.v1` rapporté au nombre de décisions LLM) ;
2. la part des prompts exposés et la part des paires exposées ;
3. la persistance du sens **sur les seules paires non exposées**, puis sur les seules paires exposées ;
4. sur les paires non exposées : le nombre de graines où E dépasse A (sur 10), l'écart apparié moyen et son intervalle de confiance à 95 % (Student, 9 degrés de liberté), calculés comme le critère principal ;
5. la comparaison avec le résultat principal gelé.

**Lecture fixée d'avance, descriptive :**
- si le résultat principal et le résultat sur les paires non exposées vont dans le même sens, on écrit que le biais P3/P4 ne suffit pas à l'expliquer ;
- s'ils divergent, on écrit que le résultat principal **pourrait** dépendre des souvenirs issus d'invalidations ;
- dans aucun cas cette analyse ne remplace le critère principal ni ne change sa décision.

**Mise en œuvre :** un script séparé, à écrire avant E105, qui lit les journaux sans modifier aucun fichier gelé. Il calcule tout à partir de `perception.v1.souvenirs` et `incident.v1`, enregistrés dans les deux conditions.

**Ordre d'exécution :** B1 et A/E ne tournent **jamais en même temps**, puisque la machine et Ollama sont les mêmes. L'ordre entre B1 et la reprise d'A/E reste à décider par l'étudiante. Il n'a pas d'effet sur l'un ou l'autre.

## 11. Checklist finale avant le lancement

À remplir juste avant le lancement, avec l'heure et les valeurs réellement relevées.

- [ ] Ce protocole est validé par l'étudiante. Son SHA-256 est relevé : `__________`
- [ ] `analyse_b1.py` est enregistré à la racine. Son SHA-256 vaut `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3`, recalculé : `__________`
- [ ] Empreinte de `config/tessaline.json` recalculée, égale à `f619f8d5…` : `__________`
- [ ] Empreinte de `config/explo_03_tout_petit.json` recalculée, égale à `5769b782…` : `__________`
- [ ] Empreintes du code et du corpus (partie 5) recalculées et toutes égales.
- [ ] Modèle 7B présent, empreinte `845dbda0ea48`, lue sur `/api/tags` : `__________`
- [ ] Modèle 3B présent, empreinte `357c53fb659c`, lue sur `/api/tags` : `__________`
- [ ] Version d'Ollama relevée à la main (`ollama --version`) : `__________`. **Elle n'est pas enregistrée dans l'en-tête du run.**
- [ ] `git status` : aucune modification de `simuler.py`, `ephemere/`, `config/` ou `corpus/`. `git rev-parse --short HEAD` : `__________`
- [ ] La population tirée avec `explo_03_tout_petit.json` et la graine 101 est identique à la `population.v1` du run 04, en dehors du moteur.
- [ ] La commande est conforme à la partie 3, mot pour mot.
- [ ] Le nom `explo_06_llm3b_g101` n'est pas utilisé : aucun fichier `runs/explo_06_llm3b_g101.*`.
- [ ] Kafka répond. Sinon, le lancement est reporté.
- [ ] Aucun autre processus n'utilise Ollama : ni A/E, ni la narratrice, ni un autre run.
- [ ] Le Mac est sur secteur, l'écran est ouvert, et la commande est lancée sous `caffeinate -dimsu`.

---

> **Encadré**
> - Nombre de nouveaux runs exploratoires : **1**.
> - Run : **B1, 3B, graine 101** (`explo_06_llm3b_g101`).
> - Ombres recommandées : `sans_discours` et `sans_social`. Leur disponibilité est vérifiée dans le code ([simuler.py:396](../simuler.py#L396)).
> - Runs 7B supplémentaires : **aucun**.
> - Runs mixtes supplémentaires : **aucun**.
> - Modifications du protocole A/E : **aucune**.

---

## Annexe B : guide d'annotation des décisions décisives

**Annotatrice :** l'étudiante.

**Matériel :** le fichier produit par `--modele-annotation`. Chaque ligne donne l'agent, l'instant, la nature de la décision (adoption ou abandon), la valeur de `porte`, ainsi que `sens`, `raison` et `publication`, **sans la classe automatique**.

**Question à se poser pour chaque ligne :** que dit le texte de la réponse sur le geste **de l'agent lui-même, à partir de maintenant** ?

| Classe humaine | Règle | Exemples tirés des journaux exploratoires |
|---|---|---|
| `concordante` | Le texte affirme le même geste que `porte`. Porter le ruban « pour s'en moquer » ou « au second degré », c'est le porter | « je porte le ruban au second degré pour me moquer… » (Léa, run 03, J02, `true`) |
| `contradictoire` | Le texte affirme le geste inverse | « Je décide de ne pas porter le ruban aujourd'hui » (Zakaria, run 03, J03, publication, `true`) ; « je me joins au mouvement sans le porter au poignet » (Aya, run 03, J03, `true`) |
| `ambigue` | Le texte affirme les deux gestes, ou bien on ne peut pas savoir s'il parle du ruban ou d'autre chose | « Je ne le porte pas de manière sérieuse », avec « en portant le ruban » dans la raison (Léa, run 03, J18) ; « même si je ne la porte pas », où « la » désigne la tendance (Théo, run 03, J23) |
| `muette` | Le texte ne dit rien du geste | « Je veux montrer que ce signe n'est plus d'actualité. » (Sofia, run 03, J02) |

**Règles :**
- on ne juge que le texte, jamais la vraisemblance de la décision ;
- on ne déduit pas le geste de la catégorie choisie ;
- on annote toutes les lignes, sans en omettre aucune ;
- un doute entre deux classes donne `ambigue`.

Le fichier annoté est conservé tel quel, à côté des résultats.

## Annexe A : script `analyse_b1.py`

À enregistrer à l'identique. SHA-256 : `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3`. Pour le vérifier, il suffit d'extraire le bloc ci-dessous, sans les lignes de clôture, et de calculer `shasum -a 256`.

```python
"""Analyse du run B1 (protocole resultats/PROTOCOLE_B1.md). Lecture seule, aucun appel LLM.

    python3 analyse_b1.py runs/<B1>.jsonl --reference runs/explo_04_llm7b_g101.jsonl \
        [--annotation annotation_b1.csv] [--modele-annotation modele.csv] [--json sortie.json]

Sans --annotation, V2 et la borne basse restent "en attente" et le verdict est provisoire.
--modele-annotation ecrit la liste des decisions decisives a annoter, SANS la classe automatique.
"""
import argparse, csv, json, os, random, re, sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from ephemere.agents_llm import _DIT_PORTE, _DIT_PAS  # motifs du detecteur du simulateur

J = 1440
# Negations que _DIT_PAS ne couvre pas, relevees dans les journaux explo 02-05.
_PAS_EXTRA = re.compile(
    r"\bsans (le |la )?porter\b|\bsans porter (le|ce) ruban\b"
    r"|\bde ne (pas|plus) (le |la )?porter\b|\bne (pas|plus) porter (le|ce) ruban\b"
    r"|\bje ne porte (pas|plus)\b|\bne porte (pas|plus) le ruban\b"
    r"|\bje refuse\b|\bje ne veux pas (le )?porter\b",
    re.IGNORECASE)
CLASSES = ("concordante", "muette", "ambigue", "contradictoire")

ATTENDU = {"mode": "synchrone", "nb_agents": 20, "graine": 101, "jours": 25,
           "config": "explo_03_tout_petit.json", "corpus": "corpus", "sortie_structuree": False,
           "definitions": "courtes", "conversation": {"par_jour": 0, "repliques": 3},
           "ombres": ["sans_discours", "sans_social"], "memoire_sens": False,
           "temperature": 0.9, "empreinte_prompt": "ceb1fc47a4f9", "modele_social": "v1"}
EMPREINTES = {"llm_grand": "845dbda0ea48", "llm_petit": "357c53fb659c"}


def lecture(sens, raison, publication):
    """'porte', 'pas', 'les_deux' ou 'muet' : ce que le texte dit du geste (heuristique)."""
    t = " ".join(str(x or "") for x in (sens, raison, publication))
    oui = bool(_DIT_PORTE.search(t))
    non = bool(_DIT_PAS.search(t) or _PAS_EXTRA.search(t))
    return "les_deux" if oui and non else "porte" if oui else "pas" if non else "muet"


def classe(porte, lu):
    if lu == "muet":
        return "muette"
    if lu == "les_deux":
        return "ambigue"
    return "concordante" if (lu == "porte") == bool(porte) else "contradictoire"


def brut_json(s):
    if not s:
        return None
    try:
        return json.loads(s)
    except ValueError:
        d, f = s.find("{"), s.rfind("}")
        try:
            return json.loads(s[d:f + 1]) if d != -1 and f > d else None
        except ValueError:
            return None


def charger(chemin):
    ev = [json.loads(l) for l in open(chemin, encoding="utf-8") if l.strip()]
    r = {"ev": ev, "h": ev[0], "nom": ev[0]["run"], "base": chemin[:-len(".jsonl")]}
    r["pop"] = next(e for e in ev if e["schema"] == "population.v1")["agents"]
    r["per"] = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "perception.v1"}
    r["inc"] = {(e["agent"], e["t_sim"]): e for e in ev if e["schema"] == "incident.v1"}
    r["dec"] = [e for e in ev if e["schema"] == "decision.v1"]
    r["ombres"] = [e for e in ev if e["schema"] == "ombre.v1"]
    r["ind"] = [e for e in ev if e["schema"] == "indicateurs.v1"]
    r["bilan"] = ev[-1] if ev[-1]["schema"] == "bilan.v1" else None
    return r


def classer(r):
    """Une ligne par decision LLM : classe textuelle et nature (adoption, abandon, maintien)."""
    out = []
    for d in r["dec"]:
        k = (d["agent"], d["t_sim"])
        if k not in r["per"]:
            continue  # agent a regles
        p = r["per"][k]
        avant = p["vue"]["porte"]
        b = brut_json(p.get("reponse_brute")) or {}
        if k in r["inc"]:
            c, lu = "invalidee", None
        else:
            lu = lecture(b.get("sens"), b.get("raison"), b.get("publication"))
            c = classe(d["porte"], lu)
        nature = ("adoption" if d["porte"] and not avant else
                  "abandon" if avant and not d["porte"] else "maintien")
        out.append({"agent": d["agent"], "t_sim": d["t_sim"], "jour": d["t_sim_lisible"][:3],
                    "avant": avant, "porte": d["porte"], "valide": d["valide"], "classe": c,
                    "nature": nature, "sens": b.get("sens", ""), "raison": b.get("raison", ""),
                    "publication": b.get("publication", "")})
    return out


def lire_annotation(chemin):
    lab = {}
    with open(chemin, encoding="utf-8") as f:
        for l in csv.DictReader(f):
            c = l["classe_humaine"].strip()
            if c not in CLASSES:
                raise SystemExit(f"classe humaine inconnue : {c!r} ({l['agent']} {l['t_sim']})")
            lab[(l["agent"], int(l["t_sim"]))] = c
    return lab


def techniques(r, ref):
    h, b = r["h"], r["bilan"]
    ecarts = [f"{k}: {h.get(k)!r} au lieu de {v!r}" for k, v in ATTENDU.items() if h.get(k) != v]
    for t, e in EMPREINTES.items():
        if ((h.get("modeles") or {}).get(t) or {}).get("empreinte") != e:
            ecarts.append(f"empreinte {t}")
    cles = ("id", "nom", "profil", "groupe", "porte")
    meme_pop = [{k: a[k] for k in cles} for a in r["pop"]] == [{k: a[k] for k in cles} for a in ref["pop"]]
    tous_petits = all(a["moteur"] == "llm_petit" for a in r["pop"])
    j02 = [a for (a, t) in r["per"] if t == J]
    champs = ("vue", "messages", "souvenirs", "documents")
    j02_id = sum(all(r["per"][(a, J)][c] == ref["per"][(a, J)][c] for c in champs)
                 for a in j02 if (a, J) in ref["per"])
    kafka = pont = None
    base = r["base"]
    if os.path.exists(base + ".kafka.json"):
        k = json.load(open(base + ".kafka.json"))
        kafka = k["perdus"] == 0 and k["publies"] == k["confirmes"] == len(r["ev"])
    if os.path.exists(base + ".pont.json"):
        p = json.load(open(base + ".pont.json"))
        pont = p["manquants_non_rattrapes"] == 0 and p["evenements_appliques"] == len(r["ev"])
    return {"bilan_present": b is not None,
            "interrompu": None if b is None else b["interrompu"],
            "decisions": len(r["dec"]), "incidents": len(r["inc"]),
            "ecarts_en_tete": ecarts, "population_identique_ref": meme_pop,
            "tous_llm_petit": tous_petits, "perceptions_J02_identiques_ref": f"{j02_id}/{len(j02)}",
            "kafka_sans_perte": kafka, "pont_sans_manque": pont,
            "recevable": bool(b and not b["interrompu"] and len(r["dec"]) == 462
                              and len(r["inc"]) < 46 and not ecarts and meme_pop and tous_petits
                              and kafka is not False and pont is not False)}


def ombres(r, lignes):
    """Decision reelle contre chaque ombre, sur les decisions valides des deux cotes (descriptif)."""
    reel = {(l["agent"], l["t_sim"]): l for l in lignes if l["valide"]}
    res = {}
    for m in ("sans_discours", "sans_social"):
        paires = [(reel[(o["agent"], o["t_decision"])], o) for o in r["ombres"]
                  if o["masque"] == m and o["valide"] and (o["agent"], o["t_decision"]) in reel]
        if not paires:
            res[m] = None
            continue
        def taux(sel, cle):
            return (sum(cle(x) for x in sel) / len(sel)) if sel else None
        np_ = [(l, o) for l, o in paires if not l["avant"]]
        p_ = [(l, o) for l, o in paires if l["avant"]]
        # ecart par agent (reel - ombre) sur le geste, permutation de signe par agent
        par = {}
        for l, o in paires:
            par.setdefault(l["agent"], []).append(int(l["porte"]) - int(o["porte"]))
        moy = [sum(v) / len(v) for v in par.values()]
        obs = sum(moy) / len(moy)
        rng, plus = random.Random(0), 0
        for _ in range(10000):
            s = sum(x if rng.random() < .5 else -x for x in moy) / len(moy)
            plus += abs(s) >= abs(obs) - 1e-12
        res[m] = {"paires": len(paires),
                  "ombres_invalides": sum(1 for o in r["ombres"] if o["masque"] == m and not o["valide"]),
                  "meme_geste": taux(paires, lambda x: x[0]["porte"] == x[1]["porte"]),
                  "meme_categorie": taux(paires, lambda x: x[1]["categorie"] == x[1]["reel_categorie"]),
                  "non_porteurs": len(np_),
                  "adoption_reelle": taux(np_, lambda x: x[0]["porte"]),
                  "adoption_ombre": taux(np_, lambda x: x[1]["porte"]),
                  "porteurs": len(p_),
                  "abandon_reel": taux(p_, lambda x: not x[0]["porte"]),
                  "abandon_ombre": taux(p_, lambda x: not x[1]["porte"]),
                  "ecart_moyen_par_agent": obs, "p_permutation_bilaterale": plus / 10000}
    return res


def analyser(r, ref, lab=None):
    lignes = classer(r)
    porte_v = [l for l in lignes if l["valide"] and l["porte"]]
    n = len(porte_v) or 1
    contra = sum(l["classe"] == "contradictoire" for l in porte_v)
    ambig = sum(l["classe"] == "ambigue" for l in porte_v)
    v1 = {"decisions_porte_true_valides": len(porte_v), "contradictoires": contra,
          "ambigues": ambig, "part_contradictoires": contra / n,
          "part_contra_ambigues": (contra + ambig) / n}
    v1["respecte"] = v1["part_contradictoires"] <= 0.10 and v1["part_contra_ambigues"] <= 0.15

    adoptions = [l for l in lignes if l["nature"] == "adoption"]
    abandons = [l for l in lignes if l["nature"] == "abandon"]
    initiaux_non = {a["id"] for a in r["pop"] if not a["porte"]}
    premiere = {}
    for l in sorted(adoptions, key=lambda l: l["t_sim"]):
        premiere.setdefault(l["agent"], l)
    adopt_avant_j10 = sum(1 for a, l in premiere.items() if a in initiaux_non and l["t_sim"] <= 8 * J)
    porteurs_j26 = r["ind"][-1]["porteurs"] if r["ind"] else []

    def compter(sel, source):
        return {c: sum(source(l) == c for l in sel) for c in CLASSES}
    auto = lambda l: l["classe"]
    v2 = {"adoptions": len(adoptions), "abandons": len(abandons),
          "adoptions_auto": compter(adoptions, auto), "abandons_auto": compter(abandons, auto)}
    borne = None
    if lab is not None:
        manquants = [(l["agent"], l["t_sim"]) for l in adoptions + abandons
                     if (l["agent"], l["t_sim"]) not in lab]
        if manquants:
            raise SystemExit(f"annotation incomplete : {len(manquants)} decisions decisives manquantes")
        hum = lambda l: lab[(l["agent"], l["t_sim"])]
        v2["adoptions_humain"] = compter(adoptions, hum)
        v2["abandons_humain"] = compter(abandons, hum)
        k = v2["adoptions_humain"]
        v2["part_contra_ambigues_adoptions"] = ((k["contradictoire"] + k["ambigue"]) / len(adoptions)
                                                if adoptions else 0.0)
        v2["respecte"] = v2["part_contra_ambigues_adoptions"] <= 1 / 3
        derniere = {}
        for l in sorted(adoptions, key=lambda l: l["t_sim"]):
            derniere[l["agent"]] = l
        contestes = [a for a in porteurs_j26 if a in derniere
                     and hum(derniere[a]) in ("contradictoire", "ambigue")]
        borne = len(porteurs_j26) - len(contestes)
    else:
        v2["respecte"] = None

    champ_ok = len(porteurs_j26) >= 18 and adopt_avant_j10 >= 14
    if len(porteurs_j26) <= 10:
        verdict = "non repliquee"
    elif champ_ok and lab is None:
        verdict = "en attente d'annotation (champ atteint)"
    elif champ_ok and v1["respecte"] and v2["respecte"] and borne is not None and borne >= 14:
        verdict = "saturation repliquee et appuyee par le texte"
    elif champ_ok:
        verdict = "saturation repliquee sur le champ seulement"
    else:
        verdict = "partielle"
    return {"run": r["nom"], "techniques": techniques(r, ref),
            "porteurs_J26": len(porteurs_j26), "adoptions_avant_J10_sur_17": adopt_avant_j10,
            "repartition_classes": {c: sum(l["classe"] == c for l in lignes)
                                    for c in CLASSES + ("invalidee",)},
            "V1": v1, "V2": v2, "borne_basse": borne, "verdict": verdict,
            "ombres": ombres(r, lignes)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("journal")
    p.add_argument("--reference", required=True)
    p.add_argument("--annotation")
    p.add_argument("--modele-annotation")
    p.add_argument("--json")
    a = p.parse_args()
    r, ref = charger(a.journal), charger(a.reference)
    if a.modele_annotation:
        with open(a.modele_annotation, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["agent", "t_sim", "jour", "nature", "porte", "sens", "raison",
                        "publication", "classe_humaine"])
            for l in classer(r):
                if l["nature"] != "maintien":
                    w.writerow([l["agent"], l["t_sim"], l["jour"], l["nature"], l["porte"],
                                l["sens"], l["raison"], l["publication"], ""])
    res = {"b1": analyser(r, ref, lire_annotation(a.annotation) if a.annotation else None),
           "reference": analyser(ref, ref)}
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    if a.json:
        open(a.json, "w", encoding="utf-8").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
```
