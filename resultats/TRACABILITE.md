# Audit de traçabilité : du souvenir, du document et de la décision à l'événement source (10 novembre 2026)

**Périmètre.** Lecture seule de 15 journaux. Aucun appel au modèle, aucun fichier du dépôt modifié. Le script d'audit est hors du dépôt (bloc-notes de session, `audit_tracabilite.py`). Il utilise `ephemere.journal.lire` et `ephemere.rag.Base` sans les modifier.

**Journaux audités :**
- les 5 runs de référence (`exp_reference_llm_reference_01` à `05`) ;
- `exp_memoire_A_g105` ;
- les 5 `exp_complet_llm_synchrone` ;
- `essai_dialogue_107` (conversations) ;
- `c1_llm_01` (Kafka) ;
- `demo_d3_direct_llm_106` (injections de la scène) ;
- `demo_fumee`.

En tout : 3 241 décisions LLM, 2 543 décisions à règles, 10 870 souvenirs de décision et 1 089 souvenirs d'échange injectés, 12 363 messages publics lus, 8 302 documents injectés, 3 258 ombres. S'y ajoutent les 922 sources citées par les narrations de `runs/`.

## Conclusion

- **Aujourd'hui, tout ce qu'un agent LLM a vu se relie à un événement du journal, sans ambiguïté, sauf les messages injectés par la scène.**
- **Ces liens sont implicites.** Le journal ne cite presque jamais l'identifiant `run#seq` de la source. Le lien se reconstruit en croisant agent, `t_sim` et texte. Il est unique dans tous les journaux audités, mais seulement parce que le mode synchrone garantit une décision par agent et par pas.
- **Ce qui manque le plus :**
  - le texte de certaines injections ;
  - l'empreinte du corpus ;
  - toute citation, par une décision, de ce qui l'a motivée.

## 1. Chaînes de traçabilité et résultats

| Élément vu ou produit | Comment il se relie à sa source | Résultat (15 journaux) |
|---|---|---|
| **Décision LLM** → contexte | `decision.v1` ↔ `perception.v1` et `recuperation.v1` de même `(agent, t_sim)` | **3 241 sur 3 241** : exactement une perception et une récupération par décision |
| **Souvenir de décision** (dans `perception.v1.souvenirs`) | `decision.v1` du même agent, au `t_sim` du souvenir, antérieure à la perception, de même geste (porter / ne pas porter) | **10 870 sur 10 870** : candidat unique |
| **Souvenir d'échange** | `publication.v1` de portée `personne`, ou `replique.v1` valide, adressée à l'agent, au même `t_sim`, dont le texte reproduit exactement le souvenir (« X m'a dit : "…" ») | **1 089 sur 1 089** : candidat unique |
| **Message public lu, écrit par un agent** | `publication.v1` de portée `campus`, même auteur, même `t_sim`, même texte, antérieure à la perception | **12 319 sur 12 319** : candidat unique |
| **Message public lu, injecté par la scène** | `injection.v1` au même `t_sim` | **11 sur 44** se relient par le texte. **33 restent ambigus** (plusieurs injections au même instant, sans texte journalisé : voir T3) |
| **Document injecté** | `(id, numero)` présent dans le corpus actuel, et dans la `recuperation.v1` de la même décision | **8 302 sur 8 302** dans le corpus, **8 302 sur 8 302** dans la récupération |
| **Ombre** → décision réelle | `ombre.v1.t_decision` + agent ↔ `decision.v1` de même geste et de même catégorie | **3 258 sur 3 258** : unique |
| **Affirmation de la narratrice** | Sources `run#seq` citées explicitement | **922 sur 922** existent dans le journal observé |
| **Mémoire L1 complète** (pas seulement la partie injectée) | Reconstruction par `audit_memoire.py` avec les fonctions du simulateur | 100 % des souvenirs injectés retrouvés sur 1 310 décisions (`MEMOIRE.md`) |

## 2. Lacunes

| # | Lacune | Constat | Conséquence |
|---|---|---|---|
| T1 | **Liens implicites** | Aucun souvenir, message ou document de `perception.v1` ne porte de `run#seq`. Le lien repose sur l'invariant « une décision par agent et par `t_sim` » | Vérifié en synchrone. **[Non vérifiable en asynchrone : aucun journal asynchrone avec agents LLM n'existe dans `runs/`]**. Un futur mode à plusieurs décisions par instant casserait la reconstruction |
| T2 | **Souvenir d'échange v1 sans source** | `Monde.adresser()` (v1) n'enregistre pas d'identifiant de message ; `MondeV2.adresser()` enregistre `source: m…` | Le lien passe par le texte. Deux messages identiques au même instant seraient indiscernables (jamais observé) |
| T3 | **Texte des injections absent** | `relais_massif` et `tendance_rivale` écrivent dans le fil un texte (par défaut ou fourni) qui n'est pas repris dans `injection.v1.details` (`{}` observé) | 33 messages lus par des agents ne se relient à leur injection que par l'instant et la nature, en supposant le code inchangé |
| T4 | **Texte des documents absent du journal** | Seuls `id`, `numero` et `jour` sont journalisés. L'en-tête nomme le corpus (`"corpus": "corpus"`) sans empreinte, et 10 des 15 journaux audités n'ont même pas ce champ | Le passage exact vu par l'agent suppose que le corpus n'a pas changé. Git le confirme (dernier changement de `corpus/` le 19 octobre 2026, avant tous les runs audités), mais **l'état de la copie de travail au moment du run n'est pas prouvable** |
| T5 | **Décision LLM sans sources** | `decision.v1` ne dit pas quel élément l'a motivée. `decision.v2` a `sources`, mais la v2 ne tourne qu'avec des agents à règles | On sait ce que l'agent a **vu**, pas ce qui l'a **fait changer**. L'attribution causale n'est que statistique (ombres) |
| T6 | **Prompts des ombres non journalisés** | Une ombre n'a pas de `perception` | Reconstructibles : le masque est déterministe (`evaluation_hybride.reconstruire()`) |
| T7 | **Décisions à règles sans perception** | 2 543 décisions sans `perception` | Leurs entrées sont des agrégats de l'état du monde, reconstructibles par rejeu (`rejeu_integration.py`), non citées |
| T8 | **`seq` absent des anciens journaux** | 12 des 15 journaux audités sont antérieurs au contrat 1.9.0 | Sans gravité : `journal.lire()` déduit `seq` et vérifie ses hypothèses, et ces 12 journaux passent tous la vérification |

## 3. Recommandations (non implémentées)

Toutes sont des **ajouts de schéma**, comme le prévoit `contrat.py`. **Aucune n'est à appliquer avant la fin de l'expérience mémoire**, dont les runs restants doivent produire des journaux de même format que A100 à A105.

| Priorité | Correction | Lacune | Effet sur le prompt |
|---|---|---|---|
| 1 | `perception.v3` : chaque souvenir, message et document porte `source: run#seq` (et `empreinte` pour un passage) | T1, T2, T4 | Aucun : seul le journal change |
| 1 | `injection.v2` : le texte effectivement ajouté au fil, et l'identifiant du message créé | T3 | Aucun |
| 1 | Empreinte SHA-256 du corpus dans l'en-tête de run (champ facultatif) | T4 | Aucun |
| 2 | Le simulateur garde la correspondance « élément de projection → `seq` » au moment de l'écriture (`Journal.ecrire()` renvoie déjà l'événement avec son `seq`) | T1 | Aucun |
| 3 | Test automatique : tout élément d'une perception a une source existante et antérieure | T1 à T4 | Aucun |
| — | Faire citer par l'agent LLM ce qui l'a fait changer (`sources`, comme `decision.v2`) | T5 | **Changement de prompt, donc nouvelle référence.** À décider (voir `DECISIONS_MEMOIRE_ENCADRANT.md`) |

**Contrôle de non-régression.** Le test d'identité des prompts (`tests/test_memoire.py`) doit rester vert à l'octet près. Le présent audit, relancé sur un run produit après les corrections, doit donner 100 % de liens **explicites**.
