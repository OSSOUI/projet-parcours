# Gel des tests T1 et T2

Le gel a été fait le 25 novembre 2026, **avant le premier appel** au modèle. Protocole : [PROTOCOLE_T1_T2.md](PROTOCOLE_T1_T2.md).

## Contrôles faits avant le gel, sans appel (`python3 test_t1_t2.py verifier`)

- **T1 :** 17 non-porteurs. Leurs prompts de J02 sont **identiques entre B1 et le run 04, 17 sur 17**.
- **Perceptions :** la perception recalculée est identique au journal pour tous les prompts.
- **T2 :** le prompt de Salma à J03 diffère entre B1 et le run 04.
- **Appels prévus :** 458, soit 229 en 3B et 229 en 7B.
- **Empreinte de l'ensemble des prompts :** `6b0e46f99efa2ea00dac7949bbfcb8c0f4689baea8ad54c02bb62d9211af4286`.
- **Ollama 0.40.17.** Les empreintes des modèles sont conformes : `357c53fb659c` et `845dbda0ea48`. Les runs ont tourné en 0.40.16 : c'est un écart connu et déclaré dans la partie 2 du protocole.

## Empreintes

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_T1_T2.md` | `f044e6bfa98bd3a559b3af473d7ae0329f07a7a9508251026a19ef5808aa96a9` |
| `test_t1_t2.py` | `5a3a771fbb191534ddf57f30ad4e38c49290bb14b563d2a2b78861a618fc632b` |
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

Le code du simulateur n'a pas changé depuis le commit `62e661e`, antérieur aux deux runs : `git diff 62e661e -- ephemere simuler.py` est vide.
