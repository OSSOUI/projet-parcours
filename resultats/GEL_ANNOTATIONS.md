# Gel des annotations A-INC et A-PUB

Protocole : [PROTOCOLE_ANNOTATIONS.md](PROTOCOLE_ANNOTATIONS.md).

## Partie 1 : gel avant génération (25 novembre 2026)

Le gel a été fait **avant** l'exécution de `analyse_annotations.py generer`. Aucune classe automatique ni humaine n'a été lue sur ces lignes. Python 3.15.0.

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_ANNOTATIONS.md` | `7cfd786d51762b6e7373cce9ba0f5aeb26d69c14c51a671de01d43a9a22721c3` |
| `analyse_annotations.py` | `d7c425fe44fd034ccc02cec44adfbc10322ac24a5d46fcdb74a7d184f0d34a27` |
| `analyse_b1.py` (importé, inchangé depuis GEL_B1) | `1023bb370798a4c043c65d82f410a301d2cc007ba7672866b8ba478c27e939b3` |
| `ephemere/agents_llm.py` (motifs du détecteur) | `fbd475665aba9f891172febbbb77131e7aaa285cf9b0ee2e6dd15f20e942720d` |
| `resultats/b1/annotation_b1_a_remplir.csv` (encore vide : il sert à exclure les 29 décisions) | `6e90c4170d6c0476391e1bdbe16a27cf429582fdf498796e61b1d401ed9e84bf` |
| `runs/explo_02_llm_g100.jsonl` | `1db6c4e861e25426cdf8582784fb3b002c8fb07b45577d4b7eaa1f89656d4681` |
| `runs/explo_03_llm3b_g100.jsonl` | `96c615dd371a17bb3d217e7510c845e1707a8654f2b8eeece104e40dada19fe5` |
| `runs/explo_04_llm7b_g101.jsonl` | `d3492abc47543e6bab4e7822a2762800445414ba24d087bf886960150fa412e8` |
| `runs/explo_05_mixte_g100.jsonl` | `16c793e6a443be505cf96b28a848cc2bbf147f3fe719a8115d83f78d43fd83da` |
| `runs/explo_06_llm3b_g101.jsonl` | `22a02601e377e6abb8e6005732d0225a9064e9e808b3333e8e4ddd7d96e3b8a7` |

**Vérifier :** `shasum -a 256 <fichier>`.

**Remarque :** l'empreinte du CSV de B1 changera une fois l'annotation des 29 décisions faite. Le script n'en lit que les colonnes `agent` et `t_sim`, qui ne changent pas. La génération qui suit a été faite avec le fichier encore vide.

## Partie 2 : fichiers générés (25 novembre 2026)

La commande `python3 analyse_annotations.py generer` a été lancée deux fois. Les empreintes sont identiques d'une fois à l'autre : la génération est déterministe.

| Fichier | Lignes | SHA-256 |
|---|---|---|
| `resultats/annotations/incidents_a_annoter.csv` | 79 | `eab2f5c9a779b453492b834760fd7b1c6adcbaee3a6bfb87628726a02817e8eb` |
| `resultats/annotations/publications_a_annoter.csv` | 80 | `fb07f921ec5dea80d2ae0760741ddc7ebcd0d9882fb1c1a596f3a6a54fa41f5d` |
| `resultats/annotations/cle_ne_pas_ouvrir.json` | — | `f887d0bb232a9c96a68150a362f4048b307c0fe8654304d2dca855e13de30167` |

La clé n'est pas à ouvrir avant la fin des deux annotations. Elle se régénère à l'identique avec les journaux et le script listés en partie 1.

## Partie 3 : regel après l'additif (25 novembre 2026, avant toute annotation A-INC et A-PUB)

Deux modifications ont été faites. Les CSV ne sont **pas** régénérés et leurs empreintes de la partie 2 sont inchangées.

1. **Additif au protocole :** une tournure de l'échantillon A-PUB a déjà été lue. La phrase « Les modes, ils viennent et ils partent. #PasDeRuban » se trouve dans 18 lignes sur 80. Le passage « aucune de ces publications n'a été commentée ailleurs » est remplacé par ce constat.
2. **Déplacement de la clé :** `resultats/annotations/cle_ne_pas_ouvrir.json` est déplacée dans `~/projet-parcours_sauvegardes/cle_ne_pas_ouvrir.json`, par `mv`, sans réécriture. Son empreinte est inchangée. `analyse_annotations.py` lit et écrit désormais la clé à ce chemin : c'est sa seule modification, à la ligne `F_CLE`.

**Contrôle :** `analyser` trouve la clé et s'arrête comme prévu sur la première classe vide (`I01`).

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_ANNOTATIONS.md` (remplace l'empreinte de la partie 1) | `eb93fbefd007483b73247f9de51ca8497a6dbb4a6ef8b05e1d5fbd187037841a` |
| `analyse_annotations.py` (remplace l'empreinte de la partie 1) | `0ab97f72d424219995488406eb7eeb4cc758b94f5ddfb352e842f8512a84e9bb` |
| `~/projet-parcours_sauvegardes/cle_ne_pas_ouvrir.json` (inchangée) | `f887d0bb232a9c96a68150a362f4048b307c0fe8654304d2dca855e13de30167` |
| `resultats/annotations/incidents_a_annoter.csv` (inchangé) | `eab2f5c9a779b453492b834760fd7b1c6adcbaee3a6bfb87628726a02817e8eb` |
| `resultats/annotations/publications_a_annoter.csv` (inchangé) | `fb07f921ec5dea80d2ae0760741ddc7ebcd0d9882fb1c1a596f3a6a54fa41f5d` |

## Partie 4 : correction de la référence (25 novembre 2026, avant toute annotation A-INC et A-PUB)

L'additif citait un dossier de compréhension. Il cite désormais la source exacte : le document en ligne « ÉPHÉMÈRE — Du campus à une décision de Salma (poupées russes) », rédigé le 25 novembre 2026, <https://claude.ai/artifact/CqYhRmRdBR3Q4UmkhWdQSX>. Ce document est hors du dépôt.

Le chemin `documentation/comprehension/` est retiré du protocole, dans l'additif et dans la règle `deja_vu` de la partie 4. Le reste du protocole ne change pas. Le script, les CSV et la clé ne changent pas non plus.

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_ANNOTATIONS.md` (remplace l'empreinte de la partie 3) | `c7178853a894552275d8218cf36fbf3125ffb12b530a348fbbf442759f2d2890` |
| `analyse_annotations.py` (inchangé depuis la partie 3) | `0ab97f72d424219995488406eb7eeb4cc758b94f5ddfb352e842f8512a84e9bb` |

## Partie 5 : formulation de la règle deja_vu (25 novembre 2026, avant toute annotation A-INC et A-PUB)

La règle `deja_vu` de la partie 4 du protocole dit désormais :

> « On met `oui` si l'on a déjà lu un verdict ou un commentaire sur ce cas précis, où que ce soit, en particulier dans le dossier en ligne cité dans l'additif (section « Les quatre problèmes d'audit ») et dans les fiches de `documentation/comprehension/`. »

Le reste du protocole ne change pas. Le script, les CSV et la clé ne changent pas non plus.

| Fichier | SHA-256 |
|---|---|
| `resultats/PROTOCOLE_ANNOTATIONS.md` (remplace l'empreinte de la partie 4) | `56cbd5bebf626ccc0533d0ed2e976ef37ea4387bfe4b0230bdf9b92c64ea2f0f` |
| `analyse_annotations.py` (inchangé depuis la partie 3) | `0ab97f72d424219995488406eb7eeb4cc758b94f5ddfb352e842f8512a84e9bb` |
