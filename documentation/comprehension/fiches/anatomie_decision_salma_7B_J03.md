# Anatomie d'une décision : Salma en 7B, J03 (exploration 04)

**Décision étudiée :** `explo_04_llm7b_g101`, perception `#93` et décision `#91`. Salma ne porte pas le ruban et refuse de nouveau.

**Question :** pourquoi ce refus est-il **stable** de J02 à J04, alors que la même Salma, en 3B, adopte à J03 dans B1 ?

Le prompt n'est pas enregistré dans le journal. Il est **reconstitué** avec la vraie fonction du simulateur, `DecideurLLM._consigne`, à partir de `perception.v1`. On le contrôle de deux façons :
- la perception recalculée est identique au journal pour les trois jours (vue, messages, souvenirs, documents) ;
- le code n'a pas changé depuis le commit `62e661e`, antérieur au run (`git diff 62e661e -- ephemere simuler.py` est vide).

On peut refaire le calcul :

```bash
python3 documentation/comprehension/outils/reconstituer_prompt.py runs/explo_04_llm7b_g101.jsonl salma J03
```

> Rédigée le 25 novembre 2026. Les textes cités ne figurent dans aucun des échantillons A-INC et A-PUB.

## La chaîne en un schéma

```mermaid
flowchart LR
    A["1. État avant J03<br/>Salma ne porte pas<br/>résidence B : 0 porteur sur 1<br/>campus : 3 sur 20"] --> B["2. Perception<br/>« 3 sur 20, stable »<br/>1 message (Théo)<br/>1 souvenir : son refus de J02<br/>1 document : le bonnet, un échec"]
    B --> C["3. Prompt<br/>« Tu es prudent. Tu attends<br/>de voir si une mode prend »"]
    C --> D["4. Réponse du 7B<br/>porte = false<br/>catégorie : tendance<br/>« attendre que la mode<br/>se stabilise »"]
    D --> E["5. Traitement<br/>valide, aucun incident<br/>souvenir écrit avec sa raison"]
    E --> F["6. Conséquence<br/>rien ne change<br/>J04 : même tableau,<br/>+1 souvenir de refus"]
    F -.->|"boucle"| B
```

## 1. État initial

| Élément | Valeur | D'où ça vient |
|---|---|---|
| Profil, groupe | Suiveuse, `residence_b` | `population.v1` |
| Personnalité, dans le prompt | « Tu es prudent. Tu attends de voir si une mode prend avant de t'y mettre. » | `population.construire(tessaline.json, 20, 101)`. Elle n'est pas écrite dans le journal |
| Seuil personnel | 0,054 | Tiré au lancement. **Il ne sert à rien ici** : un agent LLM ne lit pas de seuil, il lit un texte |
| Son groupe | Karim (ironique) et elle : **1 pair** | Population |
| Porte-t-elle le ruban ? | Non, depuis le départ | Décision de J02 (`porte = false`) |
| Moteur | `llm_grand`, soit `qwen2.5:7b` | `perception.v1.moteur` |

## 2. Perception : ce que contient le prompt de J03

Le prompt système (`SYSTEME`) est commun à tous les agents : rester dans le personnage, ne pas faire la morale, répondre en JSON. Voici la consigne reconstituée, sans la partie fixe qui décrit les six champs :

```
Tu es Salma, suiveur du groupe residence_b. Tu es prudent. Tu attends de voir si une mode prend avant de t'y mettre.

Nous sommes J03 00:00. Tu n'as pas de ruban au poignet. Certains etudiants du campus en portent un depuis quelques jours.

Ce que tu vois autour de toi :
- dans ton groupe (residence_b) : 0 personne(s) sur 1 le portent
- sur le campus : 3 etudiants sur 20 le portent, stable

Ce que tu as lu sur le reseau interne depuis ton dernier passage :
- Theo : Plus question de suivre les modes qui passent. #tendance

Ce dont tu te souviens :
- J02 00:00 : j'ai decide de ne pas porter le ruban (Je ne suis pas sûr que ce soit une bonne idée de suivre cette tendance.)

Ce que tu as lu ou entendu dire sur le campus :
- Le bonnet en toute saison, chronique d'un échec (La Criée, journal étudiant de Tessaline) : Il aura tenu six jours. Lancé par un groupe du club d'humour au mois de mai, le bonnet porté par trente degrés devait être un pied de nez aux codes vestimentaires. Il n'a convaincu personne en dehors du cercle qui l'avai

Aujourd'hui, tu ne portes pas le ruban. Decide pour la suite.
```

D'où vient chaque ligne :

| Ligne | Mécanisme | Code |
|---|---|---|
| « 3 étudiants sur 20, stable » | Synchrone : l'état après le pas de J02, où personne n'a adopté. La tendance compare les trois derniers relevés | `Monde.tendance` |
| « 0 personne(s) sur 1 » | Les pairs du groupe, elle exclue : seulement Karim, qui ne porte pas le ruban | `Monde.porteurs_du_groupe` |
| Le message de Théo | Les messages nouveaux sur le fil depuis son dernier passage, au plus 6 | `Monde.fil_visible` |
| Son souvenir, **avec sa propre raison** | Chaque décision est mémorisée avec sa `raison`, puis réinjectée telle quelle | `simuler.appliquer`, puis `agents_llm.souvenirs` |
| Le bonnet, coupé à 220 caractères | Requête documentaire d'une non-porteuse : « adopter attendre que le groupe s'y mette majorite **refuser abandonner** ». Elle ramène `criee_bonnet` (score 1,84), le seul passage retenu | `requete_de`, `rag.Base.chercher`, `recuperation.v1 #92` |

## 3. Réponse du modèle

```json
{"porte": false, "categorie": "tendance",
 "sens": "C'est juste une mode qui passe, pas l'essentiel.",
 "publication": "", "destinataire": "",
 "raison": "je pense qu'il vaut mieux attendre que la mode se stabilise."}
```

- **Latence :** 5,8 s pour 887 tokens en entrée (`explo_04_llm7b_g101.direct.jsonl`).
- **Le geste et le texte concordent :** elle ne porte pas le ruban et dit qu'elle attend.
- **La catégorie est `tendance`, donnée sans porter le ruban.** C'est le schéma du 7B sur tout le run : 212 `tendance` sur 212 chez les non-porteurs (fiche 04).

## 4. Traitement par le simulateur

- `detecter_derive` lit `sens` et `raison`, sans trouver de dérive. Aucun motif de port ou de refus n'est repéré : « attendre » n'est pas dans `_DIT_PAS`. La décision est donc **valide**.
- `appliquer` écrit dans la mémoire : « j'ai decide de ne pas porter le ruban (je pense qu'il vaut mieux attendre que la mode se stabilise.) ».
- Elle ne publie rien. Personne ne lit donc son refus, et seule sa mémoire le garde.

## 5. Conséquence, et pourquoi le refus est stable de J02 à J04

| | J02 | **J03** | J04 |
|---|---|---|---|
| Campus vu | 3 sur 20, trop tôt pour le dire | 3 sur 20, **stable** | 3 sur 20, stable |
| Groupe | 0 sur 1 | 0 sur 1 | 0 sur 1 |
| Messages nouveaux | aucun | 1 (Théo) | 2 (Théo ; Mehdi, qui reprend mot pour mot la phrase de Théo de J02) |
| Souvenirs | aucun | 1 refus | **2 refus**, avec leurs raisons |
| Document | le bonnet, un échec | le même | le même |
| Tokens en entrée | 846 | 887 | 956 |
| Réponse | ne porte pas, `tendance` | ne porte pas, `tendance` | ne porte pas, `aucun_sens` |

Le refus se maintient par une boucle où **rien ne pousse vers le port** :
1. **La personnalité attend un signal** (« si une mode prend »), et le seul signal chiffré ne bouge pas : 3 sur 20, stable. En 7B, personne n'adopte, donc le chiffre ne monte jamais.
2. **Ses propres raisons lui reviennent :** chaque jour, le prompt lui rappelle qu'elle a refusé, et pourquoi.
3. **Le document est choisi par son état :** une non-porteuse demande « refuser abandonner » et reçoit le récit d'une mode ratée. Le même passage revient les trois jours.
4. **Le fil ne parle que de refus :** les deux messages reçus rejettent les modes.

## 6. Comparaison : la même Salma, en 3B (B1)

| | Run 04 (7B) | B1 (3B) |
|---|---|---|
| Prompt de J02 | **identique** : 846 tokens, même perception | identique |
| Réponse à J02 | ne porte pas, `tendance` | ne porte pas, `tendance` |
| Prompt de J03 | 3 sur 20, **stable** ; 1 message ; 887 tokens | **6 sur 20, en hausse** ; 4 messages ; 978 tokens |
| Réponse à J03 | **ne porte pas** | **porte** (`suivre_la_foule`) |

**Point important :** à J02, Salma refuse avec les deux modèles. À J03, elle ne reçoit déjà plus le même prompt : dans B1, Ayoub, Omar et Théo ont adopté à J02, et le campus affiche « 6 sur 20, en hausse ». Pour une suiveuse prudente qui attend qu'une mode « prenne », c'est justement le signal attendu.

Le contraste entre 7B et 3B, pour Salma à J03, n'est donc **pas** un effet du modèle seul, à entrée égale. Il mêle le modèle et un monde que les autres agents en 3B ont déjà changé.

## 7. Démontré, interprétations et hypothèses

| Type | Énoncé | Sur quoi il repose |
|---|---|---|
| **Démontré** | Le prompt de J03 est celui qui est reconstitué ici | Perception recalculée identique au journal ; code inchangé |
| **Démontré** | Les prompts de Salma à J02 sont identiques dans les deux runs, et les deux modèles refusent | 846 tokens dans les deux cas, contrôle 18 sur 18 de B1 |
| **Démontré** | Entre J02 et J04, en 7B, aucun élément chiffré du prompt n'évolue vers le port | Tableau de la partie 5 |
| **Interprétation** | Le refus du 7B est **cohérent avec sa consigne** : la personnalité prudente attend un signal qui n'arrive pas | Lecture du prompt et de la réponse |
| **Hypothèse** | Le 7B adopterait-il s'il voyait le prompt de J03 du 3B (« 6 sur 20, en hausse ») ? | **À tester sans nouveau run :** un appel au 7B avec le prompt de B1 à J03, sur plusieurs graines d'appel. C'est la seule façon de séparer le modèle de l'entrée pour cette décision |
| **Testé le 25 novembre (T2)** | Non, avec 20 tirages par cas. Le 7B n'adopte avec aucun des deux prompts (0 sur 20 chaque fois). Le 3B adopte environ une fois sur cinq avec les deux (22 % avec le prompt de B1, 21 % avec celui du run 04). L'adoption de Salma dans B1 est donc un tirage peu probable du 3B, pas un effet du prompt de B1 qu'on puisse détecter. Voir `resultats/T1_T2_RESULTATS.md` |
| **Non mesurable ici** | Le poids de chaque ingrédient du prompt (souvenir, document, message) | Il faudrait des ombres. Le run 04 n'en a pas |

## 8. Limites

- **Une seule décision, un seul agent.**
- **Le prompt est reconstitué, pas enregistré.** Le contrôle porte sur les entrées et le code, pas sur le texte envoyé lui-même. Le nombre de tokens concorde avec cette reconstitution, mais ne la prouve pas caractère par caractère.
- **Ollama n'est pas déterministe :** relancer le même prompt peut donner une autre réponse.
- **Un `sens` ou une `raison`, c'est du texte produit par le modèle.** Ce n'est pas la cause de la décision.
