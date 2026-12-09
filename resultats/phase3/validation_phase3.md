# Validation de la Phase 3, premiers composants (9 décembre 2026)

**Conclusion : composants VALIDÉS EN TANT QU'OUTILS D'ANALYSE ET DE TRACE ; Phase 3 NON VALIDÉE EXPÉRIMENTALEMENT.**

- Les composants livrés sont testés sur données construites, sur les 44 runs LLM existants, et avec un vrai modèle : la mémoire L1–L4 avec contrôle d'accès et provenance, la mesure du RAG, le récupérateur candidat hors ligne, la trace de décision et le module statistique.
- **Aucun n'est branché au moteur.** Aucune expérience n'a été lancée. On ne peut donc pas encore dire que la mémoire améliore les décisions.

Branche `integration/docker-essai`, commit `3957609` plus l'arbre de travail. Aucune opération Git.

## 1. Ce qui a été exécuté

| Commande | Résultat |
|---|---|
| `python3 tests/test_memoire_niveaux.py` | 37 vérifications, toutes réussies |
| `python3 tests/test_rag_memoire.py` | 38 vérifications, toutes réussies |
| `python3 tests/test_trace_decisions.py` | 11 vérifications, toutes réussies |
| `python3 tests/test_statistiques.py` | 18 vérifications, toutes réussies |
| `python3 memoire_niveaux.py` | 44 runs, 7 863 prompts : 0 accès refusé, 33 éléments sans provenance (injections D3) |
| `python3 rag_memoire.py --mesurer` et `--evaluer` | Voir `documentation/integration/PHASE3_MEMOIRE.md` §4 |
| `python3 tests/integration_llm_phase3.py` (Ollama 0.40.21, qwen2.5:3b `357c53fb659c` et qwen2.5:7b `845dbda0ea48`) | 2 runs identiques de 8 agents sur 3 jours, graine 4242, ombre `sans_souvenirs`. Toutes les vérifications passent (§3) |
| `python3 reference_phase2.py --comparer` | **Aucune régression** : 30 fichiers de test à code 0, 1 118 vérifications ; `runs/`, contrat, P0 et comportement identiques à la référence 2.0 |

## 2. Distinction des niveaux de preuve

| | Implémenté | Testé avec mocks / données construites | Testé sur journaux réels | Testé avec un vrai modèle | Infra réelle | Validé expérimentalement |
|---|---|---|---|---|---|---|
| Niveaux L1–L4, `lisible()`, provenance | Oui | Oui | Oui | Oui | — | Non |
| Mesure du RAG actuel | Oui | — | Oui | Oui (C0_journal = prompt réel) | — | Sans objet |
| Récupérateur candidat C1–C4 | Hors ligne | Oui | Oui (rejeu) | **Non** | — | **Non** |
| Trace de décision | Oui | Oui | Oui | Oui | Sans service | Sans objet |
| Module statistique | Oui | Oui | — | — | — | — |
| LangGraph | Non | — | — | — | — | — |
| Langfuse | Non | — | — | — | Non déployé | — |

## 3. Essai avec le vrai modèle

| Vérification | Résultat |
|---|---|
| Contrat | 75 et 75 événements, tous conformes |
| Traces | 12 décisions LLM sur 12, chacune avec perception, récupération, réponse brute, **latence réelle** (médiane 2,98 s, maximum 3,56 s), **`t_decision`**, **archive**, empreinte du gabarit, modèle (nom et empreinte), graine de l'appel et ombre |
| Mémoire | 12 prompts : 24 éléments L1, 6 L2, 37 L3 et 12 agrégats D7 ; 0 accès refusé, 0 sans provenance |
| RAG | C0_journal redonne le prompt réel : souvenirs 100 %, documents 100 % |
| Reproductibilité | Décisions identiques 12 sur 12 ; réponses brutes identiques mot pour mot, 12 sur 12 |

C'est le **premier run LLM qui exerce la traçabilité P3–P7** (latence, `t_decision`, archive). Tous les runs LLM de `runs/` sont antérieurs au 8/12.

**Écart observé, non expliqué.** Lors d'une première exécution du même test, interrompue ensuite par une erreur de mon script (§4), les deux runs avaient 74 et 75 événements. Ils n'étaient donc pas identiques. La seconde exécution donne deux runs identiques. Il pourrait s'agir du premier chargement des modèles, mais **ce n'est pas établi** : les journaux de la première exécution étaient dans un dossier temporaire, effacé. À refaire avant toute série, avec conservation des journaux. Le contrôle de reproduction du protocole (§3 de `PROTOCOLE_PHASE3.md`) est prévu pour mesurer ce plancher.

## 4. Défauts trouvés en cours de route (et corrigés)

| Défaut | Où | Correction |
|---|---|---|
| Jointure décision / perception impossible au fil de l'eau : `decision.v1` est écrite avant sa perception | `trace_decisions.py` | Deux passages |
| Candidat RAG : messages nouveaux du fil en concurrence avec les documents | `rag_memoire.py` | Le fil reste à part, comme dans le prompt actuel |
| Candidat RAG : raison de la décision absente du texte indexé | `memoire_niveaux.py` | Raison ajoutée à l'élément |
| C2 changeait à la fois le choix et le nombre de souvenirs (facteur confondu) | `rag_memoire.py` | Même nombre que la règle actuelle |
| Le script d'essai LLM supposait un nom de modèle sous forme de chaîne | `integration_llm_phase3.py` | Corrigé, puis relancé |

## 5. Limites

1. Rien n'est branché au moteur. Le récupérateur candidat n'a jamais été montré à un modèle.
2. Pertinence non mesurée : F2 n'est pas annoté, et l'échantillon A/B n'est ni tiré ni jugé.
3. L2 et L3 dynamiques ne sont pas implémentés (D1–D4).
4. L'essai avec le vrai modèle est un test d'intégration (12 décisions), pas une expérience.
5. Écart de reproduction non expliqué lors de la première exécution (§3).
6. L'agrégat D7 reste une voie L4 vers les agents v1. Il est compté, pas supprimé.
