# Gel du test T5

Le gel a été fait le 1er décembre 2026, **avant le premier appel** au modèle. `resultats/t5/` n'existe pas encore. Protocole : [PROTOCOLE_T5.md](PROTOCOLE_T5.md).

## Contrôles faits avant le gel, sans appel au modèle (`python3 test_t5.py verifier`)

- **4 suiveurs** (Lina, Zakaria, Aya et Omar). Leurs prompts de J02 sont **identiques entre B1 et le run 04, 4 sur 4**.
- **Perceptions :** la perception recalculée est identique au journal pour tous les prompts.
- **Lignes groupe et campus :** les lignes d'origine sont présentes exactement une fois. Ce sont les **seules lignes qui diffèrent** dans les 12 prompts.
- **Cohérence :** le campus est cohérent avec le groupe pour les 12 prompts.
- **Le niveau 0 est identique au prompt de T4 à N = 3** pour les 4 agents.
- **Appels prévus :** 164, dont 20 de contrôle de reproduction, soit 82 en 3B et 82 en 7B.
- **Empreinte de l'ensemble des prompts :** `54fb9c50035c598aaf90b48b44f99f44b12de1d09ec171c29fded45d6c3f97d5`.
- **Ollama 0.40.19.** Les empreintes des modèles sont conformes : `357c53fb659c` et `845dbda0ea48`.
- **Analyse testée sur des réponses fictives,** hors du dossier de résultats. Le test de tendance, le verdict et le contrôle de reproduction fonctionnent.

## Empreintes

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_T5.md` | `bae5f4b7f131edb995b43191132d1dbbe1f7ee754ffb44f002741a124bae9535` |
| `test_t5.py` | `25c87c1da931a2030e72383a971338eec8db61489f421e3b8201e0fccbb2e093` |
| `test_t4.py` (importé, inchangé depuis le gel de T4) | `bf8ad8f6139da4958bb4c61f41e917c5e3c5ecae9a8d2954b7c14c659a369753` |
| `test_t1_t2.py` (importé) | `5a3a771fbb191534ddf57f30ad4e38c49290bb14b563d2a2b78861a618fc632b` |
| `documentation/comprehension/outils/reconstituer_prompt.py` | `39bd689a3bc6a46611b2e6b41e3f2368995d478663071e656e0bca307795dd06` |
| `ephemere/agents_llm.py` | `fbd475665aba9f891172febbbb77131e7aaa285cf9b0ee2e6dd15f20e942720d` |
| `ephemere/llm.py` | `c2a17a8502824faf732e155aadd4c4db66b97bc18f5e69843f040581056f721b` |
| `ephemere/rag.py` | `cddbf81bd6ca1d9fe2800b6937c616b7f31800deadfcf2ff0eb55bbac51b054f` |
| `ephemere/population.py` | `ee94bc46fc626ade7704805cbe72777d8550b792b59314f97d15b54b090d1248` |
| `corpus/*.md` (empreinte de la liste des empreintes) | `6b648a183c3338868b7f61790e6c4deb6844bdaa8a34e386ffda3675063938a3` |
| `runs/explo_06_llm3b_g101.jsonl` | `22a02601e377e6abb8e6005732d0225a9064e9e808b3333e8e4ddd7d96e3b8a7` |
| `runs/explo_04_llm7b_g101.jsonl` | `d3492abc47543e6bab4e7822a2762800445414ba24d087bf886960150fa412e8` |

Le code du simulateur n'a pas changé depuis le commit `62e661e` : `git diff 62e661e -- ephemere simuler.py` est vide.
