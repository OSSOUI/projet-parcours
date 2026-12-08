# Déroulement d'une décision d'agent (état actuel, modèle social v1)

**Ce que décrit ce document :** ce que fait **réellement** le code au 10 novembre 2026, branche `rendu-realiste`, quand un agent décide. Fonctions de référence : `simuler._decider()`, `simuler.enregistrer()`, `simuler.appliquer()`, `regles_v1.Regles.decider()`, `agents_llm.DecideurLLM.decider()` et `_consigne()`.

## 1. Diagramme

```mermaid
flowchart TD
    classDef sim fill:#dbeafe,stroke:#1d4ed8,color:#0b1b3f
    classDef llm fill:#fef9c3,stroke:#a16207,color:#422006
    classDef regle fill:#e0e7ff,stroke:#4338ca,color:#1e1b4b
    classDef store fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef opt stroke-dasharray:5 4

    T["Boucle : c'est le tour de l'agent<br/>synchrone : chaque pas, pionnières un pas sur deux<br/>asynchrone : réveil par l'échéancier"]:::sim
    T --> M{"Moteur de l'agent<br/>(tiré au lancement selon le profil)"}

    M -->|"regles"| R1["Regles.decider<br/>adoption perçue = 0,4 × groupe + 0,6 × campus<br/>seuil du profil, lassitudes"]:::regle
    R1 --> R2["Décision : porte, catégorie, sens<br/>publication = '' (jamais de parole)"]:::regle

    M -->|"llm_grand ou llm_petit"| L1["1. Récupération documentaire<br/>requete_de(agent) = angle du profil + état<br/>Base.chercher : jour ≤ jour courant, groupe autorisé, k = 3"]:::llm
    L1 --> L2["2. Contexte (_consigne)<br/>situation · porteurs du groupe · campus N sur M + tendance<br/>fil_visible : nouveaux messages (6 au plus)<br/>choisir_souvenirs : 4 récents + plus ancien échange<br/>documents retrouvés"]:::llm
    L2 --> L3["3. Contrôle C6 : rien ne vient du futur<br/>(violations comptées dans la perception)"]:::llm
    L3 --> L4["4. ClientLLM.json → Ollama<br/>graine decision:agent:t, 3 essais"]:::llm
    L4 --> L5{"Réponse exploitable ?<br/>detecter_derive · schéma (option)"}
    L5 -->|"non"| L6["Incident : l'agent garde son état de la veille<br/>valide = false"]:::llm
    L5 -->|"oui"| L7["Décision : porte, catégorie, sens,<br/>raison, publication, destinataire"]:::llm
    L7 -.->|"--ombres"| O["Ombres : même prompt masqué, même graine<br/>sans_discours / sans_social / sans_souvenirs<br/>JAMAIS appliquées"]:::opt

    R2 --> E
    L6 --> E
    L7 --> E
    O -.-> E
    E["enregistrer() → Journal.ecrire<br/>decision.v1 · recuperation.v1 · perception.v1<br/>incident.v1 · ombre.v1"]:::sim

    E --> P{"Publication non vide ?<br/>(agents LLM seulement)"}
    P -->|"destinataire connu"| P1["Monde.adresser → mémoire du destinataire<br/>publication.v1 portée personne"]:::sim
    P -->|"pas de destinataire"| P2["Monde.publier → fil public<br/>publication.v1 portée campus"]:::sim
    P -->|"vide"| A
    P1 -.->|"--conversation N"| D["Dialogue : répliques entre les deux agents<br/>replique.v1 → mémoire de chacun"]:::opt
    P1 --> A
    P2 --> A
    D -.-> A
    A["appliquer() : état de l'agent mis à jour<br/>+ souvenir de décision (memoriser, ≤ 8)"]:::sim

    E --> J[("runs/&lt;run&gt;.jsonl<br/>écrit d'abord")]:::store
    J -.->|"--kafka"| K["Kafka ephemere.evenements<br/>→ pont → Godot"]:::opt
```

**Ordre en mode synchrone.** Toutes les décisions du pas sont prises d'abord (étapes 1 à 5, et ombres). Ensuite seulement, pour chaque agent dans l'ordre : `enregistrer`, puis `appliquer`. Viennent ensuite les conversations, puis le relevé `indicateurs.v1`. Une décision ne voit donc jamais une autre décision du même pas.

**Ordre en mode asynchrone.** Pour un agent LLM, la décision est prise, puis **mise en attente** pendant son temps de réflexion (latence × `--minutes-par-seconde`). Elle n'est enregistrée et appliquée qu'à son retour par l'échéancier. Le monde a pu changer entre-temps.

## 2. Les étapes

| Étape | Ce qui se passe | Fonction |
|---|---|---|
| Informations disponibles | **Règles** : seulement l'adoption perçue (groupe et campus) et, avec `--lassitude-suiveurs`, la présence de meneurs porteurs. **LLM** : son état, les porteurs de son groupe (lui exclu), le chiffre du campus et sa tendance, les nouveaux messages du fil, ses souvenirs, des documents | `Monde.adoption_percue`, `porteurs_du_groupe`, `tendance`, `fil_visible` |
| Construction du contexte | Agents LLM seulement : un prompt fixe (empreinte `ceb1fc47a4f9`), rempli avec ces éléments | `DecideurLLM._consigne` |
| Mémoire et documents | Mémoire : la sienne seule, 4 souvenirs récents plus le plus ancien échange. Documents : BM25 sur une requête qui ne dépend **que du profil et de l'état** de l'agent, pas de sa situation | `choisir_souvenirs`, `requete_de`, `Base.chercher` |
| Choix du mécanisme | **Ce n'est pas un choix de l'agent.** Le moteur est tiré une fois au lancement, selon le profil et `config/tessaline.json`, ou imposé par une option | `population.construire`, `fabriquer_decideurs` |
| Décision | Geste (porter ou non) et sens dans la liste fermée. Une réponse inexploitable devient un **incident** : l'agent garde son état, et le monde continue | `Regles.decider`, `DecideurLLM.decider` |
| Action, interaction | Agents LLM seulement : publication sur le fil, ou message privé à une personne nommée. Le message entre dans la mémoire du destinataire. Avec `--conversation`, des répliques suivent | `enregistrer`, `Monde.adresser`, `Monde.publier`, `Dialogue.mener` |
| Mise à jour | État de l'agent (`porte`, `categorie`, `sens`, temps de port) et souvenir de décision, **pour tous les agents** : les agents à règles aussi, même s'ils ne lisent jamais leur mémoire, et pour un incident aussi (raison « aucune décision exploitable ») | `appliquer`, `memoriser` |
| Journalisation | Chaque événement est vérifié par le contrat, écrit avec `seq`, et isolé dans `.rejets.jsonl` s'il n'est pas conforme | `Journal.ecrire` |
| Transmission | Avec `--kafka`, après l'écriture sur disque. Le pont, la narratrice et les analyses lisent ensuite ; aucun ne renvoie d'information à l'agent, sauf une injection humaine depuis la scène | `bus.Bus.publier` |

## 3. Règles et LLM : ce qui change

| Aspect | Agent à règles | Agent LLM |
|---|---|---|
| Profils concernés | 60 % des suiveurs, 30 % des réfractaires (selon le tirage) | Pionniers et figure populaire (`llm_grand`) ; ironiques, 70 % des réfractaires, 40 % des suiveurs (`llm_petit`) |
| Entrées | Adoption perçue (agrégat pondéré), seuil du profil | Prompt complet : situation, porteurs du groupe, chiffre du campus, fil, souvenirs, documents |
| Mémoire | Écrite, **jamais lue** | Lue (sélection de 5 au plus) |
| Documents | Aucun | BM25, filtres de temps et de groupe |
| Parole | Aucune (`publication` vide) | Publication ou message privé, en texte libre |
| Ombres | Aucune | Avec `--ombres` |
| Traces | `decision.v1` seulement | `decision.v1`, `recuperation.v1`, `perception.v1` (avec la réponse brute), plus éventuellement `incident.v1` et `ombre.v1` |
| Coût | Aucun appel | 1 appel, plus 1 par ombre, plus les répliques |
| Rejouable sans modèle | Oui, déterministe | Oui, à partir de la réponse brute enregistrée (`rejeu_integration.py`) |

**Hors du diagramme :**
- **Modèle social v2.** Agents à règles seulement (`regles_v2.ReglesV2`). Ils perçoivent par trois canaux identifiés (`MondeV2.observer` : observations, messages, publications) et produisent `decision.v2` et `perception.v2`. Il n'y a pas d'agent LLM en v2.
- **Narratrice.** Elle n'intervient à aucune étape de la décision.
