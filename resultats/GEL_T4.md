# Gel du test T4

Le gel a été fait le 1er décembre 2026, **avant le premier appel** au modèle. Protocole : [PROTOCOLE_T4.md](PROTOCOLE_T4.md).

## Contrôles faits avant le gel, sans appel au modèle (`python3 test_t4.py verifier`)

- **10 suiveurs** non-porteurs. Leurs prompts de J02 sont **identiques entre B1 et le run 04, 10 sur 10**.
- **Perceptions :** la perception recalculée est identique au journal pour tous les prompts.
- **Ligne campus :** la ligne d'origine est présente exactement une fois dans chaque prompt, et c'est la **seule ligne qui diffère** dans les 40 prompts modifiés.
- **Ligne du groupe :** 0 porteur pour 8 suiveurs, 3 sur 4 pour Hiba et Ayoub (atelier_design).
- **Appels prévus :** 480, soit 240 en 3B et 240 en 7B.
- **Empreinte de l'ensemble des prompts :** `9abbdb8ba7aa8c9d7f0c6b6baa0a69d929aec8a97b547dc1123ab4a15933518e`.
- **Ollama 0.40.19.** Les empreintes des modèles sont conformes : `357c53fb659c` et `845dbda0ea48`. C'est un écart de version connu, déclaré dans la partie 2 du protocole.
- **Analyse testée sur des réponses fictives**, hors du dossier de résultats. Le test de tendance, la permutation, et le cas « 7B sans aucun `porte = true` » (test non défini, H-b non appuyée) fonctionnent.

## Empreintes

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_T4.md` | `607af4092a5e4d95258c14c5864172e8e40373f60bc5ef470de0f74daaf49066` |
| `test_t4.py` | `bf8ad8f6139da4958bb4c61f41e917c5e3c5ecae9a8d2954b7c14c659a369753` |
| `test_t1_t2.py` (importé) | `5a3a771fbb191534ddf57f30ad4e38c49290bb14b563d2a2b78861a618fc632b` |
| `documentation/comprehension/outils/reconstituer_prompt.py` | `39bd689a3bc6a46611b2e6b41e3f2368995d478663071e656e0bca307795dd06` |
| `ephemere/agents_llm.py` | `fbd475665aba9f891172febbbb77131e7aaa285cf9b0ee2e6dd15f20e942720d` |
| `ephemere/llm.py` | `c2a17a8502824faf732e155aadd4c4db66b97bc18f5e69843f040581056f721b` |
| `ephemere/rag.py` | `cddbf81bd6ca1d9fe2800b6937c616b7f31800deadfcf2ff0eb55bbac51b054f` |
| `ephemere/population.py` | `ee94bc46fc626ade7704805cbe72777d8550b792b59314f97d15b54b090d1248` |
| `config/tessaline.json` | `f619f8d505d09c1c9431605578d09c3bd1fe18eb9d86345db5eb0bc91157df0c` |
| `config/explo_03_tout_petit.json` | `5769b78291b80d21a5c3df2a63ac4f7127551e279bd9ed7b013192bda8e7a897` |
| `corpus/*.md` (empreinte de la liste des empreintes) | `6b648a183c3338868b7f61790e6c4deb6844bdaa8a34e386ffda3675063938a3` |
| `runs/explo_06_llm3b_g101.jsonl` | `22a02601e377e6abb8e6005732d0225a9064e9e808b3333e8e4ddd7d96e3b8a7` |
| `runs/explo_04_llm7b_g101.jsonl` | `d3492abc47543e6bab4e7822a2762800445414ba24d087bf886960150fa412e8` |

Les empreintes partagées avec T1 et T2 sont identiques à celles de [GEL_T1_T2.md](GEL_T1_T2.md). Le code du simulateur n'a pas changé depuis le commit `62e661e` : `git diff 62e661e -- ephemere simuler.py` est vide.
