# Bilan de la V2 d'Ephemere

Branche `v2`, creee depuis le tag `soutenance-v1` (commit `352736c`).

## Lot 0 : gel de la V1

- Sorties Q1/Q2 commitees par leur nom (`72e80f9`) ; adoption jour par jour des 7 runs de comparaison V1 (`resultats/v1_runs_resume.csv`), empreintes sha256 de leurs fichiers (`resultats/v1_runs_empreintes.txt`) et `tests_prompt/pionnier_foule/` commites (`352736c`).
- Travail non commite mis de cote dans `stash@{0}` « wip-avant-v2 » (28 fichiers) : `ephemere/campus.py`, `ephemere/narration.py`, `godot/main.gd`, `godot/campus3d_stylise.gd`, `godot/personnage3d.gd`, `tests/verifier_clic_godot.py`, plus les fichiers non suivis qui en dependent (`godot/verifier_refonte.gd`, `godot/verifier_indicateurs.gd`, `tests/donnees_refonte_godot.py`, `tests/test_narration_injection.py`, `tests/test_verifier_clic.py`, `ephemere/emergence_flux.py`, `tests/test_emergence_flux.py`, `ephemere/situations_figees.py`, `documentation/godot/REFONTE_VISUELLE_GODOT.md`, 10 captures et 3 journaux de verification). Restauration : `git stash pop` (ou `git stash apply stash@{0}`).
- Laisses en place, non suivis : `documentation/analyse/`, `resultats/annotations/Digital_Business .xlsx`, `resultats/phase3/rag_configurations_avant_correction_C2.json`, les runs `demo_clic_humain_01/02`.
- Tag annote `soutenance-v1` sur `352736c` ; branche `v2` creee depuis ce tag.
- Suite de tests de reference : 40/44 verts. Les 4 en echec (`test_contexte_memoire`, `test_interactions`, `test_memoire_niveaux`, `test_rag_memoire`) parcourent tout `runs/` et echouent sur 1 ou 2 prompts sur 9579, ou sur des comptes F5 modifies ; cause probable, non verifiee run par run : les runs ajoutes le 17/12. Critere pour la V2 : ces 4 echecs, pas un de plus.

## Lot 1 : personnalites, tirage, prompt, RAG

(Resume ecrit a la fin du test de validation 1.4, voir plus bas.)

## Lot 2 : dynamique sociale (`71b0edb`)

- Perception imparfaite (`ephemere/perception_v2.py`, bloc `ephemere_v2.perception`) : chaque jour, un agent voit son groupe avec les noms et 4 contacts tires hors de son groupe (flux `contacts:<graine>:<agent>:<jour>`), plus la figure populaire, visible de tous ; le prompt V2 ne donne plus de compteur du campus, seulement « parmi les N personnes que tu as croisees… » et l'observation precedente de l'agent lui-meme.
- Agents a regles (`ephemere/regles_ephemere_v2.py`) : perception = 0,7 x groupe + 0,3 x contacts + bruit gaussien sigma 0,05 (flux `bruit:<graine>:<agent>:<t_sim>`), bornee a [0, 1], puis melangee a l'etat de la figure (poids 0,25) des qu'elle a pris position ; les regles par profil sont celles de la V1 (`Regles.regle`, extraite sans changement).
- Seuil des suiveurs : borne basse 0,15 dans la config V2 (`[0.15, 0.45]`, 0,05 en V1), meme nombre de tirages.
- `--lassitude-proba` (nouvelle option, agents a regles seulement, exclusive de `--lassitude-suiveurs`, qui garde son comportement) : p = borne(0,02 + 0,02 x jours de port + 0,15 x [aucun meneur observe], 0, 0,5) pour les suiveurs, un tirage par decision (flux `lassitude:<graine>:<agent>:<t_sim>`).
- Tests : `tests/test_v2_dynamique.py` (39 verifications : bornes, coherence des observations avec le monde, flux separes, aucun abandon simultane des 10 suiveurs sur 200 graines, figure dans les deux sens, cas « elle porte mais la mode ne prend pas » sur 20 graines, refus des combinaisons, prompt LLM) ; reproductibilite V1 toujours verte ; suite : 43 verts, les 4 echecs de reference.

## Lot 3 : temps asynchrone (`ec842f3`)

- Bloc `ephemere_v2.temps_decision` : duree simulee de chaque decision fixee par moteur (`llm_grand` 60 min, `llm_petit` 30, `regles` 0) ou constante ; elle remplace, en asynchrone seulement, la conversion latence reelle x `--minutes-par-seconde`.
- Les deux temps restent journalises dans `decision.v1` : `latence_s` (reelle, mesuree) et `reflexion_min` (simulee) ; `t_effet = t_decision + duree`.
- Sans le bloc (config V1) : comportement V1 inchange ; en synchrone, le bloc n'est pas lu.
- Test obligatoire (`tests/test_v2_temps.py`) : LLM simule a latence aleatoire non graine, meme graine -> trajectoire simulee identique alors que les latences different ; temoin sans le bloc -> trajectoires differentes.
- Fragile : l'invariant I5 du regime strict du contrat (`reflexion_min = int(latence_s x minutes_par_seconde)`) refuserait ces decisions si le contrat passait en 2.x ; le contrat est en 1.x, ou I5 ne s'applique pas. A traiter avant tout passage en 2.0.
