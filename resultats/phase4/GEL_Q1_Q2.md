# Gel des expériences Phase 4 : Q1 et Q2

Protocole : [PROTOCOLE_EXPERIMENTAL.md](../../documentation/phase4/PROTOCOLE_EXPERIMENTAL.md), Partie 2. Plan exécutable : `experiences_phase4.py`.

## Partie 1 : gel avant tout run (9 décembre 2026)

Le gel a été fait **avant** le premier run `p4_exp_*`. Aucun run de Q1 ou de Q2 n'existe. Aucune valeur de mesure n'a été comparée entre conditions : le pilote (graines 800 à 804, hors du dépôt) n'a servi qu'à vérifier que les mesures sont définies et que les manipulations ont lieu. Python 3.15.0. Base Git : `8ee593f`, plus des modifications non commitées, dont les empreintes suivent.

**Ce qui est figé :**

| Élément | Valeur |
|---|---|
| Modèle | v2, tous les agents à règles, 50 agents, 25 jours, `config/tessaline_v2.json`, sans énergie |
| Graines | 300 à 329, les mêmes pour les trois conditions |
| Conditions | `temoin` (aucune option), `cloisonne` (`--cloisonne`), `public_coupe` (`--canal-public-coupe`) |
| Runs | `runs/p4_exp/p4_exp_<condition>_n50_g<graine>.jsonl`, 90 au total, jamais écrasés |
| Q1 | `temoin` contre `cloisonne` ; primaires `divergence_js_exces_finale`, `assortativite_sens_finale` |
| Q2 | `temoin` contre `public_coupe` ; primaires `ringard_profondeur_attribuee`, `ringard_jour_mi_diffusion`, `ringard_adoptions` |
| Contrôles de manipulation | `experiences_phase4.controle_manipulation` : drapeaux de `run.v2`, liens entre groupes de `reseau.v1`, publications perçues. Tous doivent passer avant l'analyse |
| Test | Permutation de la différence des moyennes, 9 999 permutations, graine 0 ; bilatéral ; α = 0,05 ; Holm sur les primaires de la question |
| Autres paramètres | 99 tirages du modèle nul de modularité ; fenêtre d'exposition de 3 jours |
| Sensibilité (non confirmatoire) | Fenêtres de 1 et 7 jours ; p appariée par graine ; toutes les autres mesures, en secondaires |
| Sorties | `resultats/phase4/q1.json`, `resultats/phase4/q2.json` (refus d'écraser) |

**Empreintes (SHA-256) :**

| Fichier | SHA-256 |
|---|---|
| `experiences_phase4.py` | `33dc80bb22f19754c0a27d02098bb24e98f479073670ac0d91dd26e3b41a0c6f` |
| `analyse_phase4.py` | `6a2e09001dbf66a6b80d55c61aaac4084bde94a29abce6e9e8519f9de6959f18` |
| `phenomenes.py` | `25d7480dd40a0b38949bc04a3d9118f4b9f24ff7f03aad830556465bbaffd21d` |
| `reseaux.py` | `ba026d4fc734e53beb6a8d369b45e0300212e299c685992c0425310dc8b628a1` |
| `graphe_social.py` | `01b024a0770e7cf9af2243e9eb6f69a70ab4b181ad5b9d8c71ffd717d5e4fd1d` |
| `statistiques.py` | `059c67b0bad26d16a4b49ab94ed1bade6a6fbb7193e54c607951c9f5ea501e27` |
| `interactions_sociales.py` | `3e98ba1c5048223e25e7a5de24e92378dbb50037676fa6771a30e406136f235c` |
| `simuler.py` | `a4d7a709d95fff1c6870ea4616649c246ba354fb860cbec08a3882cb9d0f9e5d` |
| `ephemere/monde_v2.py` | `c741a332a9f3f73f03148ce59bbd770cf0c9fef45bb1bb395ff9a9915d49bc6d` |
| `ephemere/regles_v2.py` | `f677b892a0789b132b3e123beb97438bbb30c2aeb3c7cb8c439e7276da1b52ba` |
| `ephemere/boucle_v2.py` | `5b0ccd2b045967c5699d2cca8740914a0acf9e3b474060bb2aa4abd47f70a845` |
| `ephemere/population_v2.py` | `9ba3ad19393bbece821b5d482222dd54ed79f8d150d9650e8af34aba9aff05ab` |
| `ephemere/reseau.py` | `1470cbfdd70ec8d855e5173720b3b03b5539730f57c82c5c27ddbc809cd194ed` |
| `config/tessaline_v2.json` | `f432854047a356b368fb238d4275772db4d428868d9fc91a48b05c87f9474810` |
| `documentation/phase4/PROTOCOLE_EXPERIMENTAL.md` | `2e6d504eaa55deb432286455876e0a06c0ce2bd780cfbd09e8fc972df0eb8c8e` |
| `resultats/phase4/calibrage_aa_final.json` | `adbbc862eab82f6bcd4812ab3c82959b248c9ca653d9934718119ca164c9fb40` |

**Vérifier :** `shasum -a 256 <fichier>`. Avant de lancer les runs, toutes les empreintes doivent être identiques à celles-ci. Si un fichier a changé, on écrit d'abord un additif daté dans une nouvelle partie de ce document, qui dit quoi et pourquoi.

**État au gel :**
- Suite `tests/test_*.py` : 36 fichiers, 36 au code 0 (`.venv/bin/python`).
- `reference_phase2.py --comparer` : aucune régression (`resultats/phase4/comparaison_phase2_apres_gel.txt`).
- A/A final : 0 mesure après Holm ; faux positifs 3,6 % en moyenne.

**Ordre d'exécution :**

    python3 experiences_phase4.py --simuler
    python3 experiences_phase4.py --verifier      # 90 conformes, sinon arret
    python3 experiences_phase4.py --analyser Q1
    python3 experiences_phase4.py --analyser Q2
