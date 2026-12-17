# Bilan de la V2 d'Ephemere

Branche `v2`, creee depuis le tag `soutenance-v1` (commit `352736c`).

## Lot 0 : gel de la V1

- Sorties Q1/Q2 commitees par leur nom (`72e80f9`) ; adoption jour par jour des 7 runs de comparaison V1 (`resultats/v1_runs_resume.csv`), empreintes sha256 de leurs fichiers (`resultats/v1_runs_empreintes.txt`) et `tests_prompt/pionnier_foule/` commites (`352736c`).
- Travail non commite mis de cote dans `stash@{0}` « wip-avant-v2 » (28 fichiers) : `ephemere/campus.py`, `ephemere/narration.py`, `godot/main.gd`, `godot/campus3d_stylise.gd`, `godot/personnage3d.gd`, `tests/verifier_clic_godot.py`, plus les fichiers non suivis qui en dependent (`godot/verifier_refonte.gd`, `godot/verifier_indicateurs.gd`, `tests/donnees_refonte_godot.py`, `tests/test_narration_injection.py`, `tests/test_verifier_clic.py`, `ephemere/emergence_flux.py`, `tests/test_emergence_flux.py`, `ephemere/situations_figees.py`, `documentation/godot/REFONTE_VISUELLE_GODOT.md`, 10 captures et 3 journaux de verification). Restauration : `git stash pop` (ou `git stash apply stash@{0}`).
- Laisses en place, non suivis : `documentation/analyse/`, `resultats/annotations/Digital_Business .xlsx`, `resultats/phase3/rag_configurations_avant_correction_C2.json`, les runs `demo_clic_humain_01/02`.
- Tag annote `soutenance-v1` sur `352736c` ; branche `v2` creee depuis ce tag.
- Suite de tests de reference : 40/44 verts. Les 4 en echec (`test_contexte_memoire`, `test_interactions`, `test_memoire_niveaux`, `test_rag_memoire`) parcourent tout `runs/` et echouent sur 1 ou 2 prompts sur 9579, ou sur des comptes F5 modifies ; cause probable, non verifiee run par run : les runs ajoutes le 17/12. Critere pour la V2 : ces 4 echecs, pas un de plus.
