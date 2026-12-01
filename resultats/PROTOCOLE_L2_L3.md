# Protocole expérimental L2/L3 : projet (10 novembre 2026, non gelé)

**Statut.** Projet de protocole, à discuter avec l'encadrant. **Rien n'est implémenté ni lancé.**
- Le protocole suppose les décisions recommandées dans `DECISIONS_MEMOIRE_ENCADRANT.md` (D2 b, D3 a avec i, D4 a, D7 a, D9). Si l'une d'elles change, les conditions et hypothèses concernées sont à revoir **avant** le gel.
- Il sera gelé comme `PROTOCOLE_MEMOIRE.md` (empreintes SHA-256, lanceur qui vérifie le gel) avant le premier run analysé.
- Il ne commencera qu'après la fin et l'analyse de l'expérience mémoire A/E.

## 1. Questions

- **Q-L3.** Une mémoire publique produite pendant le run (des numéros de La Criée construits à partir du fil) augmente-t-elle l'accord du campus sur le sens du ruban ? Et cela tient-il à son **contenu**, plutôt qu'à la simple présence d'un texte de plus ?
- **Q-L2.** Une mémoire de groupe (des comptes rendus quotidiens réservés aux membres) augmente-t-elle l'accord **à l'intérieur** des groupes, et la **différence** entre groupes ?

## 2. Variables

| Type | Variable | Valeurs |
|---|---|---|
| Indépendante (phase 1) | Mémoire publique L3 | Absente / présente / placebo |
| Indépendante (phase 2) | Mémoire de groupe L2 | Absente / présente / placebo |
| Contrôlées | Population, réseau, profils, modèles (`qwen2.5:7b` `845dbda0ea48`, `qwen2.5:3b` `357c53fb659c`), température 0,9, mode synchrone, 20 agents, 25 jours, corpus initial (empreinte), gabarit de prompt (`ceb1fc47a4f9`), ombres | Identiques dans toutes les conditions |
| Appariement | Graine | 10 graines nouvelles, 200 à 209, communes à toutes les conditions |
| Exclues | Conversations (`--conversation 0`), injections (interdites, D11), `--memoire-sens` | — |

## 3. Conditions

**Phase 1 (L3), 3 conditions × 10 graines = 30 runs :**

| Code | Condition | Rôle |
|---|---|---|
| R | Référence de la nouvelle série : options de `llm_reference`, avec la traçabilité ajoutée (`perception.v3`), sans L2 ni L3 | Contrôle principal, tourné dans la même période |
| L3 | R, plus La Criée (un numéro tous les 3 jours, à 08:00, à partir du fil public de la période) | Traitement |
| P3 | R, plus des numéros **placebo** : même calendrier, même longueur, même canal, mais un contenu neutre, sans rapport avec le fil (à écrire à la manière de `corpus_neutre/`) | Sépare l'effet du contenu de celui d'un document de plus |

**Phase 2 (L2)**, même plan : R, L2 (compte rendu quotidien par groupe, lisible le lendemain à 08:00) et P2 (placebo de groupe). R peut être partagé avec la phase 1 si les deux phases tournent dans la même période ; sinon, il est retourné.

**Témoins asservis (ombres)**, dans toutes les conditions : `sans_discours` et `sans_social`, comme la référence. Plus une nouvelle ombre `sans_collectif`, qui retire les documents L2 et L3 et laisse tout le reste. Elle est **à implémenter**, sur le modèle de `sans_souvenirs`.

**Ordre d'exécution :** entrelacé par graine (R200, L3‑200, P3‑200, R201, …), pour que la dérive possible de l'état du serveur Ollama touche toutes les conditions de la même façon.

## 4. Indicateurs

Tous existent déjà dans `ephemere/indicateurs.py` et `emergence.py`, sauf mention contraire. Ils sont calculés sur les seuls agents LLM.

| Code | Indicateur | Définition | Usage |
|---|---|---|---|
| I0 | **Exposition** (contrôle de manipulation, nouveau) | Part des prompts LLM qui contiennent au moins un document L2 ou L3 (P pour le placebo) ; et part des agents exposés au moins une fois | Si I0 < 30 % des prompts, la condition est déclarée **non testée** |
| I1 | Accord exprimé sur le campus | `accord_exprime`, moyen sur les relevés des jours 13 à 25 | Q-L3 (principal) |
| I2 | Émergence à persistance | `seuil_persistance` de `emergence.py` (modèle nul de Markov) | Q-L3 (secondaire) |
| I3 | Écart réel − ombre `sans_collectif` | Comme `ecart_ombres`, par agent, avec permutation | Usage de L2 ou L3 par le modèle |
| I4 | Accord intra-groupe (nouveau) | `accord_exprime` dans chaque groupe d'au moins `MIN_GROUPE` sens exprimés, en moyenne sur les groupes | Q-L2 (principal) |
| I5 | Convergence inter-groupes | `convergence_groupes` (1 − JSD moyenne entre groupes) | Q-L2 : une **baisse** marque une différenciation |
| I6 | Écart réel − ombre `sans_social` | Comme la référence (H6) | Effet du social, conservé |
| I7 | Taux d'adoption, persistance du sens individuel | Comme la référence | Descriptif |
| I8 | Coût | Appels, jetons, durée, incidents | Descriptif |

## 5. Hypothèses (fixées avant le gel)

| Code | Hypothèse | Test |
|---|---|---|
| H-L3a | I1 est plus élevé en L3 qu'en R | Apparié par graine |
| H-L3b | I1 est plus élevé en L3 qu'en P3 (l'effet tient au contenu) | Apparié par graine |
| H-L3c | En L3, l'écart réel − ombre `sans_collectif` (I3) est positif | Permutation par agent, graine par graine |
| H-L2a | I4 est plus élevé en L2 qu'en R | Apparié |
| H-L2b | I5 est plus bas en L2 qu'en R (les groupes se différencient) | Apparié |
| H-L2c | I4 est plus élevé en L2 qu'en P2 | Apparié |
| H0 | Absence d'effet | **Rapportée telle quelle.** Les runs de référence de novembre ne montrent pas d'émergence (0 sur 6 avec le seuil à persistance), donc l'absence d'effet est plausible |

## 6. Statistiques et critères de décision (fixés avant le gel)

- **Unité :** la graine. Une valeur par run et par indicateur, puis la différence appariée (traitement − contrôle) par graine.
- **Critère principal**, pour H-L3a, H-L3b, H-L2a et H-L2c : **la différence est du signe attendu dans au moins 8 graines sur 10** (test exact des signes, unilatéral : p = 56/1 024 ≈ 0,055 avec 8 sur 10 ; p = 11/1 024 ≈ 0,011 avec 9 sur 10), **et** le test de Wilcoxon apparié donne p < 0,05.
  - À trancher avec l'encadrant : 8 sur 10, ou 9 sur 10 comme le protocole mémoire.
- **Correction des comparaisons multiples :** Holm, sur les 4 hypothèses principales de chaque phase.
- **Taille d'effet** rapportée : médiane des différences et intervalle de confiance par bootstrap apparié (10 000 tirages, graine fixée).
- **Interdits :**
  - aucune graine supplémentaire si le critère n'est pas atteint ;
  - aucun changement d'indicateur, de fenêtre ou de seuil au vu des résultats ;
  - un essai de mise au point (graine 199, non analysé) est autorisé **avant** le gel, uniquement pour vérifier I0 et le fonctionnement technique.

## 7. Critères de validité d'un run (recevabilité)

Un run est **recevable** si toutes les conditions suivantes sont remplies. Sinon il est relancé une seule fois, puis déclaré perdu et rapporté.

1. Le gel est intact : protocole, lanceur, gabarit et empreinte du corpus.
2. Les empreintes des modèles sont celles du protocole.
3. Les options sont exactement celles de la condition, avec les ombres attendues.
4. **C6 : 0 violation**, documents L2 et L3 compris (contrôle à la minute).
5. **Traçabilité : 100 % des éléments vus** (souvenirs, messages, documents) citent une source existante et antérieure. Chaque document L2 ou L3 cite au moins une source et n'en cite aucune postérieure à sa production (audit `TRACABILITE.md`).
6. **Étanchéité :**
   - aucun document L2 lu par un agent d'un autre groupe ;
   - aucun événement d'observateur dans le journal ;
   - aucune injection ;
   - les tests d'étanchéité (`test_narratrice.py`, étendu) passent.
7. Incidents inférieurs à 10 % des décisions LLM. Le seuil est à confirmer au vu des runs de référence : 6 à 13 par run aujourd'hui.
8. Le run n'est pas interrompu (`bilan.v1.interrompu = false`).

## 8. Validation technique avant le gel (sans appel au modèle)

- **Identité :** sans option, les prompts sont identiques à l'octet près à ceux de la référence (`test_memoire.py`), et `R` ne diffère de `llm_reference` que par le format de journal (`perception.v3`).
- **Rejeu :** un run L3 rejoué redonne les mêmes documents, octet par octet (règle déterministe).
- **Disponibilité :** un document est invisible à `dispo_t − 1` et visible à `dispo_t`.
- **Droits :** un agent hors du groupe ne reçoit jamais un document L2.
- **Placebo :** même calendrier, longueur comparable (écart inférieur à 20 % en mots), aucun mot du fil de la période.
- **Ombre `sans_collectif` :** elle ne retire que les documents L2 et L3 (sur le modèle du test de `sans_souvenirs`).

## 9. Coûts et calendrier

| Élément | Estimation |
|---|---|
| Un run (20 agents, 25 jours, 3 ombres) | Environ 50 à 60 min (A105 : 46 min avec 2 ombres ; environ +⅓ d'appels avec la 3ᵉ) |
| Phase 1 (30 runs) | Environ 27 h |
| Phase 2 (20 ou 30 runs, selon que R est partagé) | Environ 18 à 27 h |
| Conditions matérielles | Sur secteur, `caffeinate -dimsu`, écran ouvert, aucune mise à jour en cours (`BENCHMARK_PARALLELE.md`) |

## 10. Limites connues, à écrire dans le rapport

- **L'effet de L3 se mesure en plus de l'agrégat de campus v1** (« N sur M le portent »), déjà donné aux agents (D7).
- **Le canal documentaire passe par une requête BM25 qui dépend du profil, pas de la situation.** L'exposition (I0) est donc une contrainte du dispositif, contrôlée mais non choisie.
- **Les documents L2 et L3 produits par règle sont plus pauvres qu'une écriture libre.** C'est le prix de la vérifiabilité (D3, D6).
- **Le modèle n'est pas strictement déterministe d'une série à l'autre :** les comparaisons ne se font qu'à l'intérieur de la nouvelle série (D9).
