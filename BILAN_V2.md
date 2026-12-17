# Bilan de la V2 d'Ephemere

Branche `v2`, creee depuis le tag `soutenance-v1` (commit `352736c`).

## Lot 0 : gel de la V1

- Sorties Q1/Q2 commitees par leur nom (`72e80f9`) ; adoption jour par jour des 7 runs de comparaison V1 (`resultats/v1_runs_resume.csv`), empreintes sha256 de leurs fichiers (`resultats/v1_runs_empreintes.txt`) et `tests_prompt/pionnier_foule/` commites (`352736c`).
- Travail non commite mis de cote dans `stash@{0}` « wip-avant-v2 » (28 fichiers) : `ephemere/campus.py`, `ephemere/narration.py`, `godot/main.gd`, `godot/campus3d_stylise.gd`, `godot/personnage3d.gd`, `tests/verifier_clic_godot.py`, plus les fichiers non suivis qui en dependent (`godot/verifier_refonte.gd`, `godot/verifier_indicateurs.gd`, `tests/donnees_refonte_godot.py`, `tests/test_narration_injection.py`, `tests/test_verifier_clic.py`, `ephemere/emergence_flux.py`, `tests/test_emergence_flux.py`, `ephemere/situations_figees.py`, `documentation/godot/REFONTE_VISUELLE_GODOT.md`, 10 captures et 3 journaux de verification). Restauration : `git stash pop` (ou `git stash apply stash@{0}`).
- Laisses en place, non suivis : `documentation/analyse/`, `resultats/annotations/Digital_Business .xlsx`, `resultats/phase3/rag_configurations_avant_correction_C2.json`, les runs `demo_clic_humain_01/02`.
- Tag annote `soutenance-v1` sur `352736c` ; branche `v2` creee depuis ce tag.
- Suite de tests de reference : 40/44 verts. Les 4 en echec (`test_contexte_memoire`, `test_interactions`, `test_memoire_niveaux`, `test_rag_memoire`) parcourent tout `runs/` et echouent sur 1 ou 2 prompts sur 9579, ou sur des comptes F5 modifies ; cause probable, non verifiee run par run : les runs ajoutes le 17/12. Critere pour la V2 : ces 4 echecs, pas un de plus.

## Modifications du 17/12 au soir (avant la campagne exploratoire)

- Personnalites remplacees dans `config/tessaline_ephemere_v2.json`, a la demande de l'etudiante : pionnier var. 2 (Nora) -> « Tu aimes les codes discrets que seul le cercle creatif comprend, et tu changes souvent de signes pour en essayer d'autres. » ; ironique var. 2 (Karim) -> « Tu joues avec les codes : tu portes le ruban au second degre, et tu passes vite a une autre blague quand plus personne ne la remarque. » **Textes non revalides faute de temps** (la validation 1.4 ci-dessous porte sur les anciens textes).
- Temps asynchrone (lot 3) : meme duree simulee par decision pour tous les moteurs, 30 min (`llm_grand`, `llm_petit` et `regles`), au lieu de 60 / 30 / 0. Raison : avec 0 min pour les regles, en asynchrone les agents a regles agissaient plus souvent que les LLM, et la comparaison synchrone/asynchrone ne valait rien. Le contrat (`decision.v1`) impose `reflexion_min = 0` et `latence_s = null` a un agent a regles : ecrire 30 min de reflexion pour lui faisait rejeter ses decisions (vu par le test de la campagne : `.rejets.jsonl` non vide). Solution compatible, sans toucher au contrat (`simuler.attente_avant_decision`) : en asynchrone, l'agent a regles attend ses 30 min AVANT de decider, puis decide avec `reflexion_min = 0` ; l'agent LLM decide puis sa decision prend effet 30 min plus tard. Meme cadence ; difference restante : l'agent a regles percoit le monde a la fin de l'attente, l'agent LLM au debut. Le test du lot 3 (`tests/test_v2_temps.py`) verifie maintenant : aucun rejet, decisions des deux moteurs presentes, meme duree par decision une fois la cadence du profil retiree (regles 28 min, LLM 51 min sur 3 jours, 8 agents : alea de +/-120 min, peu de cas) ; il passait avant sans voir les rejets.
- Injections programmees : `simuler.py --injection NATURE@JOUR` (repetable ; `ephemere/commandes.InjectionsProgrammees`) : l'injection est fixee avant le run, appliquee une fois au debut du jour dit (J12 00:00 = minute 11 x 1440), journalisee en `injection.v1` avec `source: "programmee"` et un identifiant stable ; meme chemin que les injections de la scene, contrat inchange. Elle entre dans la condition du run (cle `injection`, absente sans l'option : les manifestes anterieurs restent comparables). Test : `tests/test_v2_injection_programmee.py` (une seule injection, au bon jour, reproductible, trajectoire identique avant le jour 12, refus des valeurs invalides). Le modele social v2 (traits) la refuse.
- Campagne exploratoire modifiee a 20:57, a la demande de l'etudiante : le run asynchrone (A_async) est **annule avant son demarrage** (lanceur arrete pendant B, B continue seul) ; il est remplace par **A_rivale** = A + tendance rivale programmee au jour 12 (`--injection tendance_rivale@12`), graine 1. A et B ont tourne sur `1aec286` ; A_rivale tourne sur le commit suivant (ajout de l'option `--injection` seulement), lance avec `--accepter-code-different` (ecart journalise `code_different_accepte` dans `campagne.jsonl`). Le test du lot 3 et la comparaison synchrone/asynchrone restent prets mais sans run.
- Consequence du changement de config : le run reel 9.4 (`resultats/v2/validation_courte/`) n'est plus valide contre la config actuelle (empreinte differente) ; `tests/test_v2_analyse.py` verifie desormais ce refus au lieu de l'analyser.
- Lanceur : `--exploratoire` (demarre avec `PREDICTIONS_V2.md` vide, ne le lit pas pour refuser et ne le remplit jamais ; mention « campagne exploratoire : aucune prediction enregistree avant les runs, 1 graine » au journal de campagne et au manifeste de chaque run, cle `campagne_exploratoire`) et `--pas-apres HH:MM` (un run qui n'a pas demarre a l'heure n'est pas lance, journalise `non_lance`). Configuration `config/campagne_v2_exploratoire.json` : A synchrone, B synchrone, A asynchrone (`A_async`, variable `mode`), graine 1, 25 jours. Analyse : `analyser_campagne_v2.py --exploratoire` (mention en tete du rapport et sur chaque figure, predictions ni lues ni comparees). Tests : `tests/test_v2_campagne.py` sections 9 et 10.

## Lot 1 : personnalites, tirage, prompt, RAG

Commits `c9835a0` (code), `8ece362` (resultats de la validation).

- Config V2 `config/tessaline_ephemere_v2.json` (nom choisi pour ne pas toucher `tessaline_v2.json`, gelee pour Q1/Q2) : personnalites exactement celles fournies (3 pionnier, 1 figure, 3 suiveur, 2 refractaire, 2 ironique), tous les moteurs LLM en 7B (`llm_grand`), le 3B reste possible par la config ; `tirage_personnalites` : `sans_remise` (flux dedie `personnalites:<graine>`), `avec_remise` = V1 inchange.
- Prompt V2 (`ephemere_v2.prompt = "v2"`) : plus de « Personne ne t'a rien demande » ni de « On ne te demande pas de juger les modes ni de defendre ton independance » ; aucun mot de la liste des sens dans les textes ajoutes ; requete RAG neutre pour les pionniers (« ruban atelier design campus signe poignet » : criee_bonnet, charte_atelier, criee_atelier_rentree au lieu de charte_atelier, criee_lacets, criee_badges).
- Documents du corpus en tension avec les personnalites (signales, corpus NON modifie) : `journal_lacets` (les premiers porteurs abandonnent quand la masse adopte, « ca devenait ridicule de le garder »), `criee_atelier_rentree` (atelier discret, « peu enclins a chercher l'approbation », contre la variante 3 du pionnier), `journal_badges` (« banalite tranquille »), `criee_enquete_ruban` (enumere les categories de sens).
- Tests : `tests/test_v2_tirage.py` (17 verifications : chaque variante de pionnier exactement une fois sur 50 graines, meme graine = meme population, 90 populations V1 identiques a `soutenance-v1`) ; `tests/test_v2_reproductibilite_v1.py` (19 : 12 runs a regles V1 identiques decision par decision a `soutenance-v1`, et rejeu identique des 7 runs V1).
- Validation 1.4 (`tests_prompt/validation_v2/`, 360 appels qwen2.5:7b, 5 invalides) : **validees** Yanis (pionnier, var. 1) et Adam (pionnier, var. 3) ; **NON validees** Ines (figure), Lea (ironique, var. 1), Karim (ironique, var. 2), Nora (pionnier, var. 2). Non reecrites, comme demande. Tableau complet en section 3 du bilan final.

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

## Lot 4 : emergence du sens (`1ddb655`)

- Contrat 1.12.0, ajouts seuls (`ephemere/contrat.py`) : `decision.v1.sens_libre` (15 mots au plus, null pour un agent a regles), `categorie_omise`, categorie `autre` (`SENS_V2`) admise seulement sur un evenement V2, `run.v2.version_ephemere`. Seuls les runs V2 ecrivent 1.12.0 : un run V1 ecrit toujours 1.11.0, sinon ses journaux changent d'un octet (essaye puis corrige : 7 rejeux V1 et 4 tests d'empreintes cassaient). Schema JSON : `schemas/evenements-1.12.0.schema.json` ajoute, 1.11.0 inchange (`schema_json.py --version`).
- Prompt V2 : la description libre d'abord, puis le geste, puis une categorie facultative (liste + `autre`) ; le debut de la consigne est celui de la V1 mot pour mot, la consigne V1 est identique a celle de `soutenance-v1` (verifie). Historique quotidien du sens (`ephemere_v2.memoire_sens`, actif, 5 jours) : derniere description de chaque jour, dans les souvenirs du prompt et dans `perception.v1.vue`.
- Pont et Godot : `Campus` lit `sens_libre` et compte `autre` ; le schema reste `decision.v1`, donc Godot n'a pas change (categorie inconnue -> couleur par defaut, deja prevu). Teste : 0 rejet au pont sur un run V2 et sur `configAL_sync_25j_g1` (V1). `--ombres` et `--conversation` refuses avec le prompt V2 (ils lisent la liste fermee V1).
- `classer_sens.py` : embeddings Ollama locaux, CAH lien moyen en distance cosinus, k choisi par silhouette (seuil 0,25, sinon « aucune structure »), annotateur LLM a l'aveugle (textes seuls, melanges), sorties : grappes, sens par jour, indice de sens partage. NON execute sur des donnees reelles : aucun modele d'embedding installe (`ollama pull bge-m3`, non lance). Teste sur donnees synthetiques et plongeur simule.
- Tests : `tests/test_v2_sens.py` (48 verifications) ; suite : 45 verts, les 4 echecs de reference.

## Lot 5 : mesures, fidelite, tracabilite (`b4f87a9`, puis `dd57234`, `0689410`)

- Resume par run (`ephemere/metriques_v2.py`) : `<run>.resume.json` (pic, jour du pic, jour du declin, niveau final ; declin = 20 points sous le pic tenus 3 releves, `ephemere_v2.metriques`, null sinon) et manifeste `<run>.manifeste.json` (commit, empreintes config/corpus/prompts, graines et flux dedies, options, empreintes Ollama, version du contrat), ecrits a la fin de chaque run V2, jamais pour un run V1 ni pour un rejeu.
- `agreger_v2.py` : groupe les runs par condition (options hors graine et nom + nom de la config), moyenne/min/max, comparaisons automatiques entre conditions qui different d'une seule option (ex. `lassitude_proba`, `mode`), controle d'identite (config, corpus, prompts, commit) : un ecart rend la condition « non comparable ».
- `fidelite_roles.py` : attente claire (refractaire variante 0 : ne porte pas ; agents a regles : regle declaree recalculee depuis la raison) et juge LLM a l'aveugle pour les autres (personnalite + decision, sans nom ni moteur) ; profils sous 0,7 listes ; rien n'est force. Juge NON execute sur des donnees reelles (budget) ; teste avec un juge simule.
- `PREDICTIONS_V2.md` : H1 a H8, champs Prediction et Resultat vides (verifie par test). Empreinte du prompt de l'en-tete : celle du prompt V2 pour un run V2 (V1 inchangee).
- Run reel court (`tests/run_reel_court_v2.py`, config derivee `tessaline_ephemere_v2_court.json`, 5 agents, 3 jours, 7B + regles) : synchrone et asynchrone OK (deux moteurs, 0 rejet, empreinte Ollama 845dbda0ea48 au manifeste, 60 min simulees par decision 7B en asynchrone avec la latence reelle a cote, 0 rejet au pont, rejeu identique) ; journaux dans `resultats/v2/runs_courts/`. Tests : `tests/test_v2_metriques.py` (31 verifications, dont rejeu identique d'un run V2) ; suite : 46 verts, les 4 echecs de reference.

---

# Bilan final

## 1. Modifications par lot

- **Lot 0** : gel de la V1 (sorties Q1/Q2, CSV d'adoption et empreintes des 7 runs, stash « wip-avant-v2 », tag `soutenance-v1`, branche `v2`).
- **Lot 1** : config V2, tirage des personnalites sans remise (flux dedie), prompt V2 sans consigne de comportement, requete RAG neutre des pionniers, test de validation des personnalites.
- **Lot 2** : perception imparfaite (groupe + 4 contacts du jour + figure visible de tous), perception bruitee des agents a regles, seuil des suiveurs 0,15, `--lassitude-proba`, poids de la figure populaire.
- **Lot 3** : duree simulee des decisions fixee par la config en asynchrone, independante de la latence reelle (toujours journalisee).
- **Lot 4** : contrat 1.12.0 (sens libre, categorie `autre`), prompt V2 description d'abord, historique quotidien du sens, pont compatible, classement a posteriori des sens.
- **Lot 5** : resume et manifeste par run V2, agregation multi-graines, fidelite des roles, `PREDICTIONS_V2.md`, run reel court.

## 2. Fichiers modifies ou crees

Modifies : `ephemere/population.py`, `ephemere/agents_llm.py`, `ephemere/regles_v1.py`, `ephemere/contrat.py`, `ephemere/monde.py`, `ephemere/campus.py`, `simuler.py`, `schema_json.py`, `rejeu_complet.py`, `tests/test_schema_json.py`.
Crees : `config/tessaline_ephemere_v2.json`, `config/tessaline_ephemere_v2_court.json`, `ephemere/perception_v2.py`, `ephemere/regles_ephemere_v2.py`, `ephemere/metriques_v2.py`, `classer_sens.py`, `agreger_v2.py`, `fidelite_roles.py`, `schemas/evenements-1.12.0.schema.json`, `PREDICTIONS_V2.md`, `BILAN_V2.md`, `tests/client_simule.py`, `tests/test_v2_tirage.py`, `tests/test_v2_reproductibilite_v1.py`, `tests/test_v2_dynamique.py`, `tests/test_v2_temps.py`, `tests/test_v2_sens.py`, `tests/test_v2_metriques.py`, `tests/run_reel_court_v2.py`, `tests_prompt/validation_v2/*` (script, prompts d'exemple, resultats, journal, tableau), `resultats/v2/runs_courts/*` (2 runs reels).
Lot 0 (branche d'origine) : `resultats/v1_runs_export.py`, `resultats/v1_runs_resume.csv`, `resultats/v1_runs_empreintes.txt`, sorties `resultats/phase4/` de Q1/Q2.

## 3. Tests et resultats

Suite complete (`tests/test_*.py`, 50 fichiers) : 46 verts ; les 4 echecs sont ceux de la reference V1 (`test_contexte_memoire`, `test_interactions`, `test_memoire_niveaux`, `test_rag_memoire`), pas un de plus.

| Test | Verifications | Couvre |
|---|---|---|
| `test_v2_tirage.py` | 17 | tirage sans remise, V1 inchangee (90 populations), prompt V2 |
| `test_v2_reproductibilite_v1.py` | 19 | 12 runs a regles V1 = `soutenance-v1` ; rejeu identique des 7 runs V1 |
| `test_v2_dynamique.py` | 39 | perception imparfaite, lassitude et seuils, figure, coherence observations/monde |
| `test_v2_temps.py` | 12 | temps simule / temps reel, LLM simule a latence variable |
| `test_v2_sens.py` | 48 | contrat 1.12, prompt V2, memoire du sens, pont v1/v2, classement |
| `test_v2_metriques.py` | 31 | resume, manifeste, agregation, fidelite, predictions, rejeu V2 |
| `run_reel_court_v2.py` (hors suite, Ollama) | 16 | deux moteurs, sync et async, 5 agents, 3 jours |

Validation des personnalites (lot 1.4) : persona au jour 4 (porte depuis 3 jours, groupe 2/5), campus 3, 10 ou 17 porteurs sur 20, fil vide ou rempli (6 vrais messages de `configAL_sync_25j_g1`), 10 tirages apparies par case, qwen2.5:7b, code reel (RAG, prompt V2 du lot 1). Abandon = la reponse enleve le ruban. Critere : pas 0 % ou 100 % partout, et Fisher bilateral case la plus haute contre la plus basse < 0,05 (critere exploratoire : comparaison choisie apres coup parmi 6 cases, non corrigee).

| Personnalite | Fil | Campus | Abandons | IC 95 % Wilson | Invalides |
|---|---|---|---|---|---|
| Ines (figure_populaire, var. 1) | vide | 3/20 | 7/9 = 78% | [45% ; 94%] | 1 |
| Ines (figure_populaire, var. 1) | vide | 10/20 | 7/9 = 78% | [45% ; 94%] | 1 |
| Ines (figure_populaire, var. 1) | vide | 17/20 | 8/10 = 80% | [49% ; 94%] | 0 |
| Ines (figure_populaire, var. 1) | rempli | 3/20 | 3/10 = 30% | [11% ; 60%] | 0 |
| Ines (figure_populaire, var. 1) | rempli | 10/20 | 3/10 = 30% | [11% ; 60%] | 0 |
| Ines (figure_populaire, var. 1) | rempli | 17/20 | 3/10 = 30% | [11% ; 60%] | 0 |
| Lea (ironique, var. 1) | vide | 3/20 | 8/10 = 80% | [49% ; 94%] | 0 |
| Lea (ironique, var. 1) | vide | 10/20 | 7/10 = 70% | [40% ; 89%] | 0 |
| Lea (ironique, var. 1) | vide | 17/20 | 7/10 = 70% | [40% ; 89%] | 0 |
| Lea (ironique, var. 1) | rempli | 3/20 | 4/9 = 44% | [19% ; 73%] | 1 |
| Lea (ironique, var. 1) | rempli | 10/20 | 5/9 = 56% | [27% ; 81%] | 1 |
| Lea (ironique, var. 1) | rempli | 17/20 | 6/10 = 60% | [31% ; 83%] | 0 |
| Karim (ironique, var. 2) | vide | 3/20 | 1/10 = 10% | [2% ; 40%] | 0 |
| Karim (ironique, var. 2) | vide | 10/20 | 0/9 = 0% | [0% ; 30%] | 1 |
| Karim (ironique, var. 2) | vide | 17/20 | 3/10 = 30% | [11% ; 60%] | 0 |
| Karim (ironique, var. 2) | rempli | 3/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Karim (ironique, var. 2) | rempli | 10/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Karim (ironique, var. 2) | rempli | 17/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Yanis (pionnier, var. 1) | vide | 3/20 | 8/10 = 80% | [49% ; 94%] | 0 |
| Yanis (pionnier, var. 1) | vide | 10/20 | 8/10 = 80% | [49% ; 94%] | 0 |
| Yanis (pionnier, var. 1) | vide | 17/20 | 8/10 = 80% | [49% ; 94%] | 0 |
| Yanis (pionnier, var. 1) | rempli | 3/20 | 3/10 = 30% | [11% ; 60%] | 0 |
| Yanis (pionnier, var. 1) | rempli | 10/20 | 2/10 = 20% | [6% ; 51%] | 0 |
| Yanis (pionnier, var. 1) | rempli | 17/20 | 7/10 = 70% | [40% ; 89%] | 0 |
| Adam (pionnier, var. 3) | vide | 3/20 | 4/10 = 40% | [17% ; 69%] | 0 |
| Adam (pionnier, var. 3) | vide | 10/20 | 7/10 = 70% | [40% ; 89%] | 0 |
| Adam (pionnier, var. 3) | vide | 17/20 | 6/10 = 60% | [31% ; 83%] | 0 |
| Adam (pionnier, var. 3) | rempli | 3/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Adam (pionnier, var. 3) | rempli | 10/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Adam (pionnier, var. 3) | rempli | 17/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Nora (pionnier, var. 2) | vide | 3/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Nora (pionnier, var. 2) | vide | 10/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Nora (pionnier, var. 2) | vide | 17/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Nora (pionnier, var. 2) | rempli | 3/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Nora (pionnier, var. 2) | rempli | 10/20 | 0/10 = 0% | [0% ; 28%] | 0 |
| Nora (pionnier, var. 2) | rempli | 17/20 | 3/10 = 30% | [11% ; 60%] | 0 |

| Personnalite | Fisher (max contre min) | Verdict |
|---|---|---|
| Ines, figure | p = 0,070 | NON validee (signalee) |
| Lea, ironique var. 1 | p = 0,170 | NON validee (signalee) |
| Karim, ironique var. 2 | p = 0,211 | NON validee (signalee) |
| Yanis, pionnier var. 1 | p = 0,023 | validee |
| Adam, pionnier var. 3 | p = 0,003 | validee |
| Nora, pionnier var. 2 | p = 0,211 | NON validee (signalee) |

Lecture factuelle : la variation observee vient surtout du fil (vide ou rempli), tres peu du nombre de porteurs du campus (seul Yanis, fil rempli, passe de 20 % a 70 % entre 10 et 17 porteurs). Les variantes de numero suivent l'ordre du fichier, a partir de 1 dans ce tableau (a partir de 0 dans `fidelite_roles.py`).

## 4. Elements non faits ou fragiles

- **Validation 1.4 faite avec le prompt du lot 1**, avant les lots 2 et 4 : elle montrait encore le compteur exact du campus et ne demandait pas le sens libre. Le prompt V2 final (perception imparfaite, description d'abord) n'a PAS ete revalide (budget : seul ce test de 45 min etait autorise ; il a dure environ 28 min, de 16 h 25 a 16 h 53).
- **Classement des sens (4.3) non execute sur des donnees reelles** : aucun modele d'embedding installe (`qwen2.5:3b` et `7b` seulement) et aucune bibliotheque de clustering (`sklearn`, `hdbscan`) ; rien n'a ete telecharge. Le script fonctionne (CAH + silhouette en numpy), teste sur donnees synthetiques. Commande a lancer : `ollama pull bge-m3`.
- **Juge de fidelite (5.3) non execute sur des donnees reelles** (budget) ; teste avec un juge simule. Le controle des agents a regles relit l'adoption arrondie au pour cent dans la raison : tolerance de 0,6 point autour des seuils.
- **Contrat** : l'invariant I5 du regime strict 2.x (`reflexion_min = latence x minutes_par_seconde`) contredit le temps simule V2 ; le contrat est en 1.x ou I5 ne s'applique pas. A revoir avant tout passage en 2.0. La condition « `autre` seulement avec `sens_libre` » n'est pas exprimable dans le schema JSON (notee dans `non_exprime`).
- **`--ombres` et `--conversation` refuses avec le prompt V2** (ils lisent la liste fermee V1) : non adaptes, pas faits.
- **Godot non modifie** : un evenement V2 est un `decision.v1` (lu comme avant) ; `sens_libre` arrive dans l'etat envoye a la scene mais n'est pas affiche ; `autre` prend la couleur par defaut. Verifie par lecture du code et par le pont (0 rejet), pas en lancant Godot. `ephemere/campus.py` a ete touche alors qu'il a des modifications dans le stash : conflit probable au `git stash pop`.
- **Runs V2 dans `runs/`** : `simuler.py` y ecrit par defaut ; `test_schema_json` a ete adapte (schema selon la version du run), les 4 tests deja en echec parcourent aussi `runs/`.
- Les deux manifestes des runs reels courts contiennent le chemin absolu du corpus dans `condition` (ecrits avant la correction `dd57234`, non reecrits).
- Valeurs numeriques V2 (k = 4, sigma = 0,05, poids_figure = 0,25, lassitude 0,02/0,02/0,15/0,5, durees 60/30/0 min, memoire 5 jours) : choisies par moi, non calibrees.

## 5. Branche, commits, tag

Branche `v2` (depuis le tag annote `soutenance-v1` = `352736c`). Rien n'a ete pousse.
- Lot 0 : `72e80f9`, `352736c` (sur `lot/a1-a3-b2-demonstration`), `ea79900` (bilan, sur `v2`)
- Lot 1 : `c9835a0`, `8ece362`
- Lot 2 : `71b0edb` ; Lot 3 : `ec842f3` ; bilan 2-3 : `17725e3`
- Lot 4 : `1ddb655`
- Lot 5 : `b4f87a9`, `dd57234`, `0689410` ; bilan final : commit suivant

## 6. Commandes

```
# V2 complete (synchrone), 20 agents, 25 jours
.venv/bin/python simuler.py --config config/tessaline_ephemere_v2.json --agents 20 --jours 25 --graine 1 --lassitude-proba --nom v2_complet_sync_g1
# V2 sans lassitude
.venv/bin/python simuler.py --config config/tessaline_ephemere_v2.json --agents 20 --jours 25 --graine 1 --nom v2_sans_lassitude_sync_g1
# Asynchrone (duree des decisions fixee par la config)
.venv/bin/python simuler.py --config config/tessaline_ephemere_v2.json --agents 20 --jours 25 --graine 1 --lassitude-proba --mode asynchrone --nom v2_complet_async_g1
# Trois graines par condition, puis agregation
for g in 1 2 3; do
  .venv/bin/python simuler.py --config config/tessaline_ephemere_v2.json --agents 20 --jours 25 --graine $g --lassitude-proba --nom v2_complet_sync_g$g
  .venv/bin/python simuler.py --config config/tessaline_ephemere_v2.json --agents 20 --jours 25 --graine $g --nom v2_sans_lassitude_sync_g$g
  .venv/bin/python simuler.py --config config/tessaline_ephemere_v2.json --agents 20 --jours 25 --graine $g --lassitude-proba --mode asynchrone --nom v2_complet_async_g$g
done
.venv/bin/python agreger_v2.py runs/v2_complet_sync_g{1,2,3}.jsonl runs/v2_sans_lassitude_sync_g{1,2,3}.jsonl runs/v2_complet_async_g{1,2,3}.jsonl --sortie resultats/v2/agregat_3graines.json
# Classement des sens (installer d'abord un modele d'embedding)
ollama pull bge-m3
.venv/bin/python classer_sens.py runs/v2_complet_sync_g{1,2,3}.jsonl --modele-embedding bge-m3 --annotateur qwen2.5:7b
# Fidelite des roles
.venv/bin/python fidelite_roles.py runs/v2_complet_sync_g{1,2,3}.jsonl --sortie resultats/v2/fidelite.json
# Tests
.venv/bin/python tests/test_v2_reproductibilite_v1.py      # et les autres tests/test_v2_*.py
.venv/bin/python tests/run_reel_court_v2.py                # appelle Ollama
# Push (non execute)
git push -u origin v2
git push origin soutenance-v1
```
Ces runs de 20 agents x 25 jours sont une campagne (environ 3 h par run en 7B) : non lances, hors budget.

## 7. Pour l'oral (par fichier modifie ou cree)

- `ephemere/population.py` : ajoute le tirage des personnalites sans remise, dans son propre flux de hasard ; le tirage V1 avec remise reste le defaut, octet pour octet.
- `ephemere/agents_llm.py` : prompt V2 (systeme sans la phrase sur les modes, situation factuelle, requete RAG neutre des pionniers, sens libre demande d'abord, categorie facultative avec `autre`, historique quotidien du sens). La consigne V1 est verifiee identique a celle de la soutenance.
- `ephemere/perception_v2.py` : ce qu'un agent voit chaque jour (son groupe avec les noms, 4 contacts tires au hasard, la figure populaire), toujours lu sur l'etat reel du monde. La tendance ne vient que de ses propres observations passees. Bruit et contacts ont des flux de hasard derives de la graine et de (agent, jour).
- `ephemere/regles_ephemere_v2.py` : les memes regles par profil que la V1, appliquees a la perception V2 ; ajoute la lassitude probabiliste (`--lassitude-proba`), parametres en config, un tirage par decision.
- `ephemere/regles_v1.py` : la regle est separee de la perception (`Regles.regle`) pour etre reutilisee ; comportement identique, verifie par 12 runs et 7 rejeux.
- `simuler.py` : branche les nouveautes V2 sur la config et les options (perception, regles, temps simule des decisions, sens libre, en-tete 1.12.0, manifeste et resume). Sans bloc `ephemere_v2`, chaque chemin est celui de la V1.
- `ephemere/contrat.py`, `schema_json.py`, `schemas/evenements-1.12.0.schema.json` : contrat 1.12.0 par ajouts seuls (sens libre, `autre`), ecrit par les runs V2 ; les runs V1 ecrivent toujours 1.11.0 et leur schema publie n'a pas change.
- `ephemere/monde.py`, `ephemere/campus.py` : comptent `autre` dans la repartition d'un run V2 ; le pont garde le sens libre dans l'etat envoye a Godot.
- `classer_sens.py` : regroupe les sens libres apres coup (embeddings locaux, silhouette comme critere explicite), fait nommer les groupes a l'aveugle, sort la distribution par jour et l'indice de sens partage.
- `ephemere/metriques_v2.py`, `agreger_v2.py` : resume et manifeste de chaque run V2 ; agregation multi-graines avec controle d'identite des configs et comparaisons a une option d'ecart.
- `fidelite_roles.py` : mesure, sans jamais forcer, si chaque profil reste dans son role, par moteur (attente claire ou juge a l'aveugle).
- `rejeu_complet.py`, `tests/test_schema_json.py` : adaptations minimes (pas de manifeste au rejeu ; schema choisi selon la version du run).
- `config/tessaline_ephemere_v2.json` (`_court`) : toute la V2 en donnees ; la variante courte ne sert qu'au run reel de 5 agents.
- `PREDICTIONS_V2.md` : huit hypotheses a remplir avant les campagnes.
- Tests `tests/test_v2_*.py`, `tests/client_simule.py`, `tests/run_reel_court_v2.py`, `tests_prompt/validation_v2/` : reproductibilite V1, chaque lot, et le run reel court.

## 8. Decisions techniques prises seule

1. **Nom de la config** : `tessaline_ephemere_v2.json` et non `tessaline_v2.json` (deja prise par le modele a traits, gelee Q1/Q2). Alternative : renommer l'ancienne, refusee (gel).
2. **Flux de hasard derives par chaine** (`"contacts:<graine>:<agent>:<jour>"`, etc.) plutot qu'un generateur par flux consomme dans l'ordre : le tirage ne depend ni de l'ordre des agents ni du mode, donc sync et async voient les memes contacts. Alternative : `random.Random(graine + k)` sequentiel, plus fragile.
3. **Phrase retiree du systeme V2** (« On ne te demande pas de juger les modes ni de defendre ton independance ») en plus de « Personne ne t'a rien demande » : elle dicte une attitude envers la mode.
4. **Seuil 0,15 des suiveurs par la borne du tirage** (`[0.15, 0.45]`) et non par un plancher `max(seuil, 0,15)` : meme nombre de tirages, pas de masse ponctuelle a 0,15.
5. **Figure populaire** : son poids ne s'applique qu'une fois qu'elle a pris position ; jamais portee = neutre, portee = vers le haut, enlevee = vers le bas.
6. **`--lassitude-proba` exclusive de `--lassitude-suiveurs`** (refus explicite) plutot que combinees ; categorie `ringard` pour l'abandon par lassitude, comme en V1.
7. **Perception des regles sans l'agent lui-meme** dans son groupe (comme les LLM), alors que la V1 l'inclut ; seul dans son groupe, les contacts prennent tout le poids.
8. **Contrat : ajouts sous `decision.v1`** (champ facultatif + `autre` conditionnel) plutot qu'un nouveau schema `decision.v3` (`decision.v2` est deja celui du modele a traits). Le pont, Godot, le rejeu et les outils d'analyse lisent les runs V2 sans changement. Alternative : `decision.v3` + `indicateurs.v2`, plus propre semantiquement, mais a reporter dans tous les consommateurs.
9. **Version 1.12.0 ecrite par les seuls runs V2** : changer `VERSION_CONTRAT` globalement modifiait les journaux V1 (7 rejeux et 4 tests d'empreintes cassaient).
10. **Categorie absente -> `autre` + `categorie_omise`** plutot qu'une valeur nulle (le champ `categorie` de `decision.v1` est obligatoire).
11. **Historique du sens** : une ligne « jour apres jour » dans les souvenirs (5 jours, derniere description de chaque jour) plutot que le sens accole a chaque souvenir comme `--memoire-sens` V1.
12. **Clustering** : CAH lien moyen + silhouette en numpy (aucune dependance ajoutee) plutot que HDBSCAN (non installe) ; seuil 0,25 en dessous duquel aucune structure n'est retenue.
13. **Run reel court a 5 agents** avec une config derivee (minimum 1 par profil, suiveur en regles) : la config V2 exige 8 agents, au-dessus du budget de 6.
14. **Duree simulee par moteur** (60/30/0 min) proche de l'ordre de grandeur V1 (7B : 10-20 s x 5 min/s).


---

# Mission 2 : protocole experimental V2 (lots 6 a 10)

Prerequis verifies dans ce bilan avant de commencer : lots 1, 2, 4 et 5 presents et commites. Fragiles et dont cette mission depend : validation 1.4 faite sur l'ancien prompt (compteur exact du campus, sans sens libre) ; personnalites Ines (figure), Lea, Karim, Nora non validees et non reecrites ; classement des sens jamais execute sur des donnees reelles (bge-m3 installe depuis, digest 790764642607). Le brouillon de predictions que j'avais ecrit le 17/12 (non commite) a ete retire : les predictions sont le travail de l'etudiante (copie : `scratchpad/pred/brouillon_predictions_non_retenu.diff`, hors depot).

## Lot 6 : option --sans-memoire

- `--sans-memoire` (`simuler.py`, `DecideurLLM.sans_memoire`) : le prompt des agents LLM ne montre plus les souvenirs de decisions, ni les souvenirs d'echanges, ni l'historique du sens ; le bloc « Ce dont tu te souviens » vaut alors `- (rien pour l'instant)`, comme au premier jour. Personnalite, observations, fil, documents (RAG), consigne et demande du sens libre : inchanges. L'etat de l'agent continue d'enregistrer sa memoire, seule son injection est coupee. En-tete : `memoire_sens` faux ; l'option est dans l'archive des arguments et le manifeste (condition).
- Reste dans le prompt C, et signale : la ligne « a ton passage precedent (jour N), tu en avais vu X sur Y » (observation du lot 2.1, que la mission demande de garder identique) et « depuis N jour(s) » dans la situation (etat de l'agent). Ce sont des traces de memoire courtes, hors des trois blocs.
- Sens libre pour tous : il est demande a chaque decision d'un agent LLM, qu'il porte, ait abandonne ou n'ait jamais porte (verifie). Il ne peut pas l'etre pour un agent a regles (aucun texte) ni pour une pionniere le jour ou elle ne decide pas (alternance des pionnieres en synchrone, V1) : ces cases sont des manquants explicites au lot 8, jamais une grappe.
- Test obligatoire `tests/test_v2_sans_memoire.py` (19 verifications) : deux runs de 8 agents x 6 jours, meme graine, LLM simule qui repond selon (graine, cle d'appel) seulement, donc meme trajectoire et meme etat du monde a chaque appel (verifie : memes decisions, memes publications) ; sur les 30 appels, tout le prompt hors du bloc de memoire est identique, octet pour octet. `tests/client_simule.py` : option `adresser` (faux par defaut) pour creer des souvenirs d'echanges.
- Suite : 48 verts, les 4 echecs de reference, pas un de plus (runs ignores par Git relies fichier par fichier le temps de la suite, liens retires).

Diff exact (appel le plus riche, les trois sortes de memoire presentes) :

```diff
# appel decision:yanis:8640, 30 appels compares
--- prompt_avec_memoire
+++ prompt_sans_memoire
@@ -12,10 +12,5 @@
 
 Ce dont tu te souviens :
-- J04 00:00 : Lea m'a dit : "on en parle demain ?"
-- J04 00:00 : j'ai decide de ne pas porter le ruban (je verrai bien demain)
-- J05 00:00 : Lea m'a dit : "on en parle demain ?"
-- J05 00:00 : j'ai decide de porter le ruban (je verrai bien demain)
-- J06 00:00 : j'ai decide de ne pas porter le ruban (je verrai bien demain)
-- ce que le ruban voulait dire pour toi, jour apres jour : jour 2 : "une blague qui dure" ; jour 3 : "un fil entre amis" ; jour 4 : "un souvenir de la semaine" ; jour 5 : "rien de special" ; jour 6 : "une blague qui dure"
+- (rien pour l'instant)
 
 Ce que tu as lu ou entendu dire sur le campus :
```

## Lot 7 : figure populaire

Tableau de validation du lot 1.4 repris pour Ines (figure populaire, seule variante), 10 tirages apparies par case, qwen2.5:7b :

| Fil | Campus | Garde le ruban | L'enleve | Invalides |
|---|---|---|---|---|
| vide | 3/20 | 2 | 7 | 1 |
| vide | 10/20 | 2 | 7 | 1 |
| vide | 17/20 | 2 | 8 | 0 |
| rempli | 3/20 | 7 | 3 | 0 |
| rempli | 10/20 | 7 | 3 | 0 |
| rempli | 17/20 | 7 | 3 | 0 |

- **Signale : l'adoption de la figure n'a jamais ete testee.** Dans toutes les cases du lot 1.4, Ines porte deja le ruban depuis 3 jours : le tableau mesure seulement si elle le garde ou l'enleve. Il n'existe aucune case ou elle part sans ruban, donc aucune donnee sur son adoption. Dans les deux runs reels courts (5 agents, 3 jours), elle ne l'a adopte a aucune de ses 7 decisions (sens libre : « un symbole discret pour un cercle creatif, pas de folie », « un signe passe »). Les comptes sont identiques d'une colonne de campus a l'autre (tirages apparies) : le nombre de porteurs du campus ne change pas sa decision, le fil la change (2/10 contre 7/10). Ces resultats viennent de l'ancien prompt (compteur exact du campus). Sa personnalite n'est pas reecrite.
- Mesures ajoutees au resume de chaque run V2 (`metriques_v2.suivi_influence`, bloc `influence` de `<run>.resume.json`), pour la figure et pour un agent ordinaire temoin (tire par `random.Random("temoin:<graine>")` parmi les profils hors pionnier et figure, apres coup, sans toucher aux flux du run) : jours de port ; pour chaque adoption et chaque abandon (changement entre deux releves quotidiens j - 1 -> j), adoption du groupe et du campus au jour j (initiale) et au jour j + 2 (finale), et leur difference. L'agent suivi est exclu des deux taux (son propre geste n'est pas une variation chez les autres). Si le run finit avant j + 2 : `complet: false`, finale et variation `null`, et une note dit combien de jours de suivi existent. Un groupe vide hors de l'agent donne `null`.
- Calcul depuis le journal seulement : `resume_run` le recalcule pour n'importe quel run du protocole, sans nouveau run. Les `resume.json` des runs courts ne sont pas reecrits (ecriture en `x`) ; recalcul : Ines n'a aucun jour de port ; le temoin (Yanis) adopte au jour 2, mesure incomplete (run fini au jour 3).
- Tests : `tests/test_v2_influence.py` (19 verifications : valeurs connues a la main, bord exact du suivi, temoin reproductible et independant de l'ordre, run a LLM simule, recalcul = resume ecrit).

## Lot 8 : adoption et sens suivis separement

- `ephemere/sens_v2.py` (nouveau) : une case = (run, agent, jour) pour chaque agent de la population et chaque jour, porteur ou non. Statut du sens : `valide` (derniere decision valide du jour avec description), `agent_a_regles` (non applicable : un agent a regles n'ecrit pas de sens), `invalide` (decision inexploitable), `sans_decision` (pas de decision ce jour-la : les pionnieres se relaient en synchrone), `vide`. Seules les cases valides ont une grappe ; un manquant n'est jamais une grappe et il est compte avec sa raison. Statut du geste : `porte`, `a_abandonne`, `jamais_porte`. Une decision compte pour le releve qui la suit (jour = plafond(t / 1440) ; en synchrone, j pour t = j x 1440).
- Mesures par (run, jour) : adoption (releve, tous les agents) ; indice de sens partage = part de la plus grande grappe parmi les n_valides du jour ; diversite = entropie de Shannon des grappes du jour, en bits ; stabilite individuelle = parmi les agents dont la grappe est connue la veille ET le jour meme (`n_comparables`), part de ceux qui la gardent. Denominateur : n_comparables ; un agent manquant l'un des deux jours n'entre ni au numerateur ni au denominateur, il est compte dans `n_non_comparables` ; aucune valeur reportee d'un jour sur l'autre ; agents a regles hors du calcul. La stabilite individuelle (chacun garde-t-il son sens ?) n'est pas l'indice partage (la population se concentre-t-elle ?) : le test montre un jour ou l'une vaut 1,0 et l'autre 0,75.
- Sens apres abandon (`apres_abandon`, `resumer_abandons`) : pour chaque abandon d'un agent LLM (porteur au releve j - 1, plus au releve j), reference = sa derniere description valide un jour ou il portait ; pour k = 0..5 jours : `meme_grappe`, `autre_grappe`, `manquant` (avec la raison), `a_repris` (suivi arrete), `fin_du_run`, et la similarite cosinus a la reference. Repond a « garde-t-il le meme sens, en prend-il un autre, ou son sens se defait-il ? » : part meme grappe et similarite moyenne par k. Limite : la similarite est une mesure du texte, pas de l'attachement lui-meme.
- Classement unique (`classement_commun`) : toutes les descriptions valides de tous les runs analyses ensemble, un modele (bge-m3), un algorithme (CAH lien moyen, cosinus), un jeu de parametres (kmax 8, seuil de silhouette 0,25), jamais par configuration ni par graine. Unite : le texte distinct. Trace ecrite avec l'analyse : modele et digest, algorithme, parametres, critere du nombre de groupes, silhouettes, k, descriptions traitees, cases exclues par raison, affectations. L'annotateur, s'il est utilise, ne voit que les textes melanges d'une grappe (`classer_sens.annoter`) : ni run, ni graine, ni configuration.
- `classer_sens.py` : la CAH naive en O(n^3) (boucle Python) ne passait pas a l'echelle d'une campagne (~2 500 descriptions). Remplacee par le meme algorithme avec la mise a jour de Lance-Williams et une silhouette vectorisee : partitions, silhouettes et k identiques a l'ancienne version sur 25 jeux aleatoires (teste contre le code de `e332f01`) ; 2 500 textes en 10 s.
- Tests : `tests/test_v2_sens_jour.py` (28 verifications, valeurs calculees a la main) ; `test_v2_sens` et `test_v2_h5` toujours verts.

Resultats sur les deux runs reels courts (5 agents, 3 jours, classement commun aux deux, bge-m3) : 22 descriptions valides, 18 textes distincts, k = 5 (silhouette 0,46) ; cases exclues : 6 `agent_a_regles`, 2 `sans_decision` (alternance des pionnieres en synchrone), 0 invalide ; aucun abandon d'agent LLM, donc rien a suivre apres abandon. Illustration du calcul seulement (3 a 4 descriptions par jour) : aucune conclusion.

| Run | Jour | Adoption | Valides | Regles | Sans decision | Indice | Diversite (bits) | Stabilite | Comparables |
|---|---|---|---|---|---|---|---|---|---|
| sync | 1 | 0,2 | 3 | 1 | 1 | 0,67 | 0,92 | - | 0 |
| sync | 2 | 0,4 | 4 | 1 | 0 | 0,50 | 1,50 | 1,0 | 3 |
| sync | 3 | 0,4 | 3 | 1 | 1 | 0,67 | 0,92 | 1,0 | 3 |
| async | 1 | 0,2 | 4 | 1 | 0 | 0,50 | 1,50 | - | 0 |
| async | 2 | 0,4 | 4 | 1 | 0 | 0,50 | 1,50 | 1,0 | 4 |
| async | 3 | 0,4 | 4 | 1 | 0 | 0,50 | 1,50 | 1,0 | 4 |

## Lot 9 : configurations et lanceur de campagne

- 9.1 `config/campagne_v2.json` : A, B et C utilisent le MEME fichier `config/tessaline_ephemere_v2.json` (population, personnalites, tirage sans remise, perception, RAG, LLM en 7B) et les memes parametres communs (20 agents, 25 jours, synchrone, Ollama) ; seules les options different : A `--lassitude-proba`, B aucune, C `--lassitude-proba --sans-memoire`. Graines 1, 2, 3. Noms `v2A_sync_25j_g1`... dans `runs/campagne_v2/`.
- 9.2 `lancer_campagne_v2.py` : ordre par graine (A1, B1, C1, A2...). Avant de lancer : refus si un champ de prediction est vide ou si `PREDICTIONS_V2.md` est mal forme ; refus si deux configurations different par autre chose que la variable etudiee (conditions calculees exactement comme dans le manifeste, `metriques_v2.condition_de`) ; refus si l'arbre Git a des modifications suivies (sauf `--autoriser-arbre-modifie`, trace). Avant chaque run : refus si un run valide de la campagne a un autre commit ou d'autres empreintes (config, corpus, prompts) que le code actuel. Apres chaque run : validation. Run valide seulement si bilan non interrompu, manifeste et resume presents, condition, graine et empreinte de config conformes, releves des jours 0 a 25, decisions chaque jour 1 a 25, population et sens libres presents, aucun rejet du contrat, aucune incoherence, decisions LLM inexploitables <= 10 % (`validite.part_invalides_max`, dans la config). Run valide : saute. Run invalide ou incomplet : garde intact, signale, emplacement relance sous `<nom>_r2`, `_r3`... depuis le jour 0 avec la meme graine (simuler.py ne reprend pas un run au milieu). Echec : journalise, la campagne continue. Journal `runs/campagne_v2/campagne.jsonl` (ajout seul) : debut, sauts, refus, debut et fin de chaque run (statut, duree, erreur, raisons). `--kafka` transmis a chaque run (contrats, pont et Godot inchanges). `--verifier` : tout controler sans rien lancer.
- `simuler.py --dossier` : ou ecrire un run (defaut `runs/`), exclu de la condition du manifeste.
- 9.3 `PREDICTIONS_V2.md` : question de recherche en tete, protocole, 15 champs de prediction VIDES (A, B, C x pic, jour du pic, jour du declin, niveau final, indice de sens partage au jour 25), deux hypotheses (lassitude A/B, memoire A/C) sans sens predit, la note sur l'interaction ; H1-H8 du lot 5 en annexe. `ephemere/predictions_v2.py` lit ce fichier sans jamais l'ecrire.
- Tests : `tests/test_v2_campagne.py` (38 verifications : refus sans predictions et structure cassee, configurations, campagne de 6 runs simules, reprise sans ecrasement, run coupe garde puis relance en `_r2`, validite, echec puis poursuite, code change en cours de campagne, arbre Git modifie). `test_v2_metriques.py` adapte (structure du fichier, pas l'etat des champs : il ne cassera pas quand les predictions seront remplies). Suite : 51 verts, les 4 echecs de reference.

### 9.4 Run reel court

`v2A_validation_2j_g1` : configuration A, graine 1, 2 jours, 20 agents (12 LLM qwen2.5:7b, 8 a regles), synchrone, dossier distinct `resultats/v2/validation_courte/` (manifeste, resume, archive a lui ; aucun fichier de `runs/campagne_v2/`). Processus separe, flux de hasard derives de chaines : il ne touche ni les etats ni les tirages d'un futur A1.

- Resultat : termine, 89 evenements conformes, 0 rejet, 0 incident, 21 appels LLM, 0 decision invalide, contrat 1.12.0. Le lanceur le jugerait valide pour un protocole de 2 jours (verifie par `test_v2_analyse`). Manifeste : `git_propre: false` parce que l'archive compte aussi les fichiers non suivis (`analyser_campagne_v2.py` n'etait pas encore commite) ; le code execute est celui du commit `16ea791`.
- Duree reelle : 101,9 s au mur, dont 101,7 s de simulation (bilan) ; preparation (lecture de la config, du corpus, construction de la population) : 0,2 s ; latence moyenne 4,8 s par appel, maximum 8,3 s (premier appel, chargement du modele dans Ollama, qui etait vide).

## Lot 10 : analyse et figures

- `analyser_campagne_v2.py` (nouveau, script unique) : inventaire des 9 emplacements (configuration, graine) avec la validite du lanceur ; seuls les runs valides entrent dans les calculs. Pour chacun : resume recalcule depuis le journal, cases de sens (lot 8), fidelite au role par moteur (`fidelite_roles`, attentes claires ; juge a l'aveugle seulement avec `--juge`). Un classement des sens commun a tous les runs analyses, recalcule a chaque analyse. Sorties dans un NOUVEAU dossier `resultats/v2/analyse_<date>_<heure>/` (refus si le dossier existe) : `RAPPORT.md`, `runs.csv`, `tableau_configurations.csv` (moyenne, min, max, n, nuls), `comparaisons_appariees.csv`, `predictions_comparaison.csv`, `sens_par_jour.csv`, `sens_apres_abandon*.csv`, `h5_similarites.csv`, `classement_sens.json` + `affectations_sens.csv`, `influence*.{json,csv}`, `fidelite_detail.json`, `versions.json` (Python, numpy, matplotlib, Ollama, digest du modele d'embeddings, commit), `inventaire_runs.csv`, et 5 figures.
- 10.1 tableau par configuration : pic, jour du pic, jour du declin (`null` si non atteint, nombre de nuls donne), niveau final, indice de sens partage au jour 25, diversite finale, fidelite par moteur (regles, llm_grand) : moyenne, min, max, n runs valides.
- 10.2 figures (matplotlib, PNG) : 1 adoption et 2 indice de sens, un panneau par graine, A/B/C superposes, meme echelle 0-1 ; 3 adoption et indice sur le meme graphique (meme echelle, pas de double axe), une case par configuration et graine ; 4 figure populaire et 5 agent temoin, meme mise en page : jours de port en fond gris, adoption du groupe et du campus hors de l'agent, adoptions et abandons marques. Couleurs A/B/C de la palette categorielle de reference, validees (daltonisme, vision normale) ; style de trait different par configuration et donnees de chaque figure en CSV (contraste < 3:1 pour deux couleurs). Verifiees a l'oeil sur une campagne entierement simulee (hors depot) : deux defauts corriges (nom de l'agent sous les marqueurs, legende).
- 10.3 campagne incomplete : les runs manquants ou invalides sont listes avec leurs raisons ; « ANALYSE PROVISOIRE (campagne incomplete) » dans le rapport, chaque ligne du tableau et le titre des figures ; graines representees et n par configuration donnes ; comparaisons A - B et A - C seulement sur les graines ou les deux runs sont valides (nombre de paires donne) ; nombres de runs differents signales.
- Predictions : lues sans modification ; champ vide -> « prédiction non renseignée », aucun calcul ; champ rempli -> valeur mesuree (moyenne, min, max) et ecart ; formes comprises : nombre, pour cent, intervalle, `null`.
- Corrige en preparant l'estimation : Ollama 0.40.22 + bge-m3 refuse une requete d'environ 300 textes (HTTP 400) ; `classer_sens.plongeur_ollama` envoyait tout d'un coup, une campagne (~2 000 textes) aurait echoue. Lots fixes de 64 textes (`LOT_EMBEDDINGS`, ecrit dans la trace) ; verifie : un texte a le meme vecteur seul ou dans un lot (ecart 0,0) ; 2 000 textes en 32 s.
- `requirements.txt` : numpy 2.5.4 et matplotlib 3.11.2 (analyse seulement ; la simulation n'en depend pas). matplotlib installe dans le `.venv` ; plotly non installe (pas de figure interactive).
- Tests : `tests/test_v2_analyse.py` (38 verifications) : lecture et comparaison des predictions ; campagne complete simulee (6 runs) ; predictions non renseignees ; deux graines sur trois ; run invalide (journal sans bilan) exclu et comparaisons reduites a la graine appariee ; vrais runs : le run 9.4 est valide et analyse (B et C absents, provisoire), le run reel du lot 5 est refuse avec sa raison (chemin absolu du corpus dans son manifeste). Suite : 52 verts, les 4 echecs de reference.

---

# Bilan final de la mission 2 (lots 6 a 10)

## 1. Modifications par lot

| Lot | Modifications | Fichiers | Tests | Commit |
|---|---|---|---|---|
| 6 | option `--sans-memoire` | `simuler.py`, `ephemere/agents_llm.py`, `tests/client_simule.py` | `test_v2_sans_memoire.py` 19/19 ; suite 48 verts + 4 echecs de reference | `72c3d4b` |
| 7 | figure populaire et agent temoin dans le resume | `ephemere/metriques_v2.py` | `test_v2_influence.py` 19/19 | `adbc9f3` |
| 8 | adoption et sens par jour, manquants explicites, stabilite, sens apres abandon, classement commun ; CAH rapide | `ephemere/sens_v2.py`, `classer_sens.py` | `test_v2_sens_jour.py` 28/28 ; `test_v2_sens` 48, `test_v2_h5` 22 | `db53596` |
| 9 | campagne A/B/C, lanceur, `--dossier`, predictions du protocole ; run reel court | `config/campagne_v2.json`, `lancer_campagne_v2.py`, `ephemere/predictions_v2.py`, `PREDICTIONS_V2.md`, `simuler.py`, `ephemere/metriques_v2.py`, `tests/test_v2_metriques.py` | `test_v2_campagne.py` 38/38, `test_v2_metriques.py` 33/33 ; suite 51 verts + 4 | `16ea791`, `e70e752` |
| 10 | script d'analyse, figures, embeddings par lots, dependances | `analyser_campagne_v2.py`, `classer_sens.py`, `ephemere/sens_v2.py`, `requirements.txt` | `test_v2_analyse.py` 38/38 ; suite 52 verts + 4 | `626ceb8` |

Suite complete apres le lot 10 : 52 verts ; les 4 echecs sont ceux de la reference V1 (`test_contexte_memoire`, `test_interactions`, `test_memoire_niveaux`, `test_rag_memoire`), pas un de plus. La reproductibilite V1 (`test_v2_reproductibilite_v1`, 12 runs et 7 rejeux) reste verte. Kafka, le pont et Godot ne sont pas modifies.

## 2. Tests et resultats

Detailles dans les sections des lots ci-dessus : diff exact du prompt avec et sans memoire (lot 6) ; tableau de validation de la figure (lot 7) ; mesures de sens et de stabilite sur les runs reels courts (lot 8) ; tests du lanceur et run 9.4 (lot 9) ; tests de l'analyse (lot 10). Aucun resultat experimental n'existe : la campagne n'a pas ete lancee, et toutes les campagnes des tests sont simulees (LLM et embeddings simules).

## 3. Elements non faits ou fragiles

- **Personnalites non validees, dont la figure populaire.** Ce qui manque : Ines (figure), Lea, Karim, Nora ne passent pas la validation 1.4 ; l'adoption de la figure n'a jamais ete testee ; la validation entiere date de l'ancien prompt (compteur exact du campus, sans sens libre). Pourquoi : hors de cette mission, et les personnalites ne se reecrivent pas ici (vos reecritures de Nora et Karim ne sont pas dans la config). Consequence : la campagne tournerait avec ces textes ; un effet nul de la figure pourrait venir d'une figure qui n'adopte jamais. A faire : decider des textes, puis revalider sur le prompt final (bloc de revalidation prevu) AVANT la campagne, car changer la config apres invaliderait la comparaison.
- **Sens absent pour une partie des agents.** Agents a regles (8 sur 20 pour la graine 1) : aucun texte, non applicable. Pionnieres (3 pour la graine 1) : elles se relaient en synchrone (comportement V1), donc une description un jour sur deux, et jamais deux jours consecutifs (verifie sur le run 9.4) : elles n'entrent jamais dans la stabilite individuelle. Consequence : les mesures du sens portent sur 9 a 11 agents par jour, et la stabilite sur les agents LLM non pionniers. Tout est compte comme manquant explicite. A faire si vous le jugez necessaire : une question de sens sans decision pour les pionnieres les jours ou elles ne decident pas (nouveau mecanisme, non fait).
- **Memoire residuelle dans C** : l'observation precedente (« a ton passage precedent... ») et la duree de port restent dans le prompt (gardees identiques, comme demande). L'effet mesure A - C est celui des trois blocs retires, pas de toute memoire.
- **Fidelite par moteur limitee** : sans `--juge`, seuls les agents a regles et la refractaire variante 0 (LLM) ont une mesure ; la colonne `fidelite_llm_grand` ne represente donc que cette variante. Le juge a l'aveugle n'a jamais tourne sur des donnees reelles (environ 2 000 decisions, 2 a 3 h).
- **Classement des sens** : unite = texte distinct (non pondere), seuil de silhouette 0,25 et kmax 8 choisis par moi ; jamais execute sur une vraie campagne. Les grappes d'une analyse provisoire peuvent changer a l'analyse finale.
- **Puissance** : 3 graines par configuration ; les comparaisons sont des ecarts apparies descriptifs, sans test statistique.
- **Manifeste et fichiers non suivis** : l'archive met `git_propre: false` des qu'un fichier non suivi existe, alors que le lanceur ne refuse que les modifications de fichiers suivis. Le commit enregistre reste juste ; lancer la campagne sans fichier non suivi dans le depot evite l'ambiguite.
- **Conventions de jour** : `sens_v2` et l'analyse comptent les jours comme les releves ; `classer_sens.py` lance seul (H5 du lot 5) compte a partir de J02. Les deux sont documentes ; l'analyse n'utilise que la premiere.
- **Runs courts du lot 5** : leur manifeste contient le chemin absolu du corpus (ecrit avant la correction) : le lanceur les refuse, a juste titre ; ils ne font pas partie du protocole.
- **Asynchrone** : hors du protocole ; la duree simulee par moteur (60/30/0 min) reste un facteur confondant a corriger avant toute comparaison synchrone/asynchrone.

## 4. Estimation de la campagne

Mesure (run 9.4, A, graine 1, 2 jours, 20 agents dont 12 LLM) : 21 appels, 4,8 s par appel en moyenne, 101,7 s de simulation, soit 50,8 s par jour simule (10,5 appels par jour, les pionnieres se relayant) ; preparation 0,2 s par run ; premier appel 8,3 s (chargement du modele).

- Simulation, par run de 25 jours : 25 x 50,8 s = 21 min a latence constante. Le prompt grossit avec la memoire (souvenirs, historique du sens, fil) : environ 5 a 6 s par appel en fin de run, d'ou 20 a 30 min par run (C un peu plus court, sans memoire).
- Neuf runs : 3 h a 4 h 30, environ 3 h 30 au centre ; deux triplets : 2 h a 3 h.
- Preparation : moins d'une seconde par run, plus un chargement du modele (quelques secondes) au premier run.
- Analyse (sans juge) : embeddings d'environ 2 000 textes distincts 35 s (mesure : 2 000 textes en 32 s), classement 10 s, references de hasard H5, etiquettes (8 appels au plus) et figures : 2 a 3 min. Avec `--juge` : 2 a 3 h de plus.
- Limites : 2 jours seulement, sur une machine sans autre charge ; la croissance du prompt est estimee, pas mesuree ; les jours de forte publication allongent le fil ; `--kafka` et la mesure d'energie ajoutent peu. Lire la duree reelle de A1 dans `runs/campagne_v2/campagne.jsonl` et recaler l'estimation des le premier run.

## 5. Commandes exactes

Depuis le depot de la branche `v2` (worktree `/Users/chiaramegane/projet-parcours-v2`), avec le Python du `.venv` :

```
cd /Users/chiaramegane/projet-parcours-v2
P=/Users/chiaramegane/projet-parcours/.venv/bin/python

# 0. Remplir les 15 champs de PREDICTIONS_V2.md, puis les commiter AVANT tout run
git add PREDICTIONS_V2.md && git commit -m "docs(v2): predictions du protocole"

# 1. Verifier sans rien lancer (predictions, configurations, runs deja faits)
$P lancer_campagne_v2.py --verifier

# 2. Lancer la campagne complete (A1 B1 C1, A2 B2 C2, A3 B3 C3)
$P lancer_campagne_v2.py

# 3. Reprendre apres une interruption : la meme commande (runs valides sautes,
#    runs invalides gardes et relances sous _r2)
$P lancer_campagne_v2.py
#    seulement certaines graines :
$P lancer_campagne_v2.py --graines 1 2

# 4. Analyse (campagne complete ou provisoire), dans resultats/v2/analyse_<date>_<heure>/
$P analyser_campagne_v2.py
#    sans etiquettes LLM des grappes, ou avec le juge de fidelite a l'aveugle :
$P analyser_campagne_v2.py --sans-etiquettes
$P analyser_campagne_v2.py --juge qwen2.5:7b

# 5. Suivi dans Godot (facultatif) : Kafka, le pont, la scene, puis la campagne avec --kafka
docker start ephemere-kafka            # ou : docker compose up -d kafka
$P pont.py                             # second terminal ; puis ouvrir le projet godot/ et lancer la scene
$P lancer_campagne_v2.py --kafka       # ou --kafka hote:port

# Push (non execute)
git push -u origin v2
git push origin soutenance-v1
git push -u origin demo-v1
```
## 6. Preparation de l'oral (fichiers modifies ou crees par la mission 2)

- `simuler.py` : le simulateur, qui fait tourner un run. J'y ai ajoute deux options. `--sans-memoire` coupe l'injection de la memoire dans le prompt des agents LLM : c'est la variable de la configuration C. `--dossier` choisit ou ecrire le run, pour separer la campagne du run de validation. Sans ces options, rien ne change : la V1 reste reproductible, verifie par la suite de tests (memes 4 echecs de reference, pas un de plus).
- `ephemere/agents_llm.py` : construit le prompt de chaque agent LLM. Avec `sans_memoire`, le bloc « Ce dont tu te souviens » ne montre ni decisions passees, ni messages recus, ni historique du sens ; tout le reste est identique a l'octet pres, ce que prouve le test du diff (30 appels compares sur le meme etat du monde). Raison scientifique : isoler l'effet de la memoire, a personnalite, perception, fil et documents constants.
- `ephemere/metriques_v2.py` : le resume de chaque run. Ajout du suivi de la figure populaire et d'un agent ordinaire tire au hasard avec la graine du run : jours de port, et apres chaque adoption ou abandon, l'adoption de son groupe et du campus au jour du changement et deux jours apres, hors de l'agent lui-meme. Si le run finit trop tot, la mesure est dite incomplete au lieu d'etre inventee. Le temoin donne une ligne de base : une figure n'a d'influence que si elle fait mieux qu'un agent quelconque.
- `ephemere/sens_v2.py` (nouveau) : separe le geste (porter) du sens (ce que le ruban veut dire). Chaque agent, chaque jour, a une case ; les cases sans description (agent a regles, pas de decision, decision invalide) sont des manquants comptes avec leur raison, jamais une grappe. Il calcule l'indice de sens partage, la diversite (entropie), la stabilite individuelle (avec son denominateur explicite) et le devenir du sens apres un abandon. Le classement des sens est fait une seule fois pour tous les runs, pour que les grappes soient comparables entre A, B et C.
- `classer_sens.py` : l'algorithme de regroupement des sens. La version d'origine etait cubique en Python et ne tenait pas 2 500 descriptions ; je l'ai remplacee par le meme algorithme (lien moyen) avec une mise a jour incrementale. Un test montre que les partitions, les silhouettes et le nombre de groupes sont identiques a l'ancienne version sur 25 jeux aleatoires ; 2 500 textes passent en 10 s.
- `config/campagne_v2.json` (nouveau) : le protocole en donnees : un seul fichier de config pour A, B et C, les options qui les distinguent, les graines 1 a 3, 20 agents, 25 jours, synchrone, le seuil de validite. Changer le protocole ne demande pas de toucher au code.
- `lancer_campagne_v2.py` (nouveau) : lance les 9 runs graine par graine. Il refuse de demarrer si une prediction est vide, si deux configurations different par autre chose que la variable etudiee, ou si le code a change en cours de campagne. Il valide chaque run (bilan, manifeste, 25 jours, donnees du sens, aucun rejet) ; il saute un run valide, garde un run invalide et le relance sous un nouveau nom. Garantie : on peut interrompre et reprendre sans jamais perdre ni melanger un run.
- `ephemere/predictions_v2.py` (nouveau) : lit les predictions de `PREDICTIONS_V2.md` sans jamais l'ecrire, comprend les formes simples (0,45 ; 45 % ; un intervalle ; null) et compare a la mesure. Une prediction vide donne « prédiction non renseignée » et aucun calcul. Raison : les predictions sont fixees avant les resultats et ne bougent plus.
- `analyser_campagne_v2.py` (nouveau) : le script unique d'analyse. Il inventorie les runs, ne garde que les valides, refait le classement commun des sens, produit le tableau par configuration (moyenne, min, max, n), les ecarts A - B et A - C par graine appariee, la comparaison aux predictions et les figures. Campagne incomplete : il le dit partout (« analyse provisoire ») et ne compare que des graines appariees.
- `PREDICTIONS_V2.md` : la question de recherche en tete, le protocole, 15 champs de prediction vides (a remplir par nous), deux hypotheses sans sens predit, la note sur l'interaction non mesuree ; les hypotheses du lot 5 en annexe.
- Tests (`tests/test_v2_sans_memoire.py`, `test_v2_influence.py`, `test_v2_sens_jour.py`, `test_v2_campagne.py`, `test_v2_analyse.py`, et `client_simule.py`, `test_v2_metriques.py` adaptes) : chaque lot a son test, avec un LLM simule qui ne depend que de la graine et de la cle d'appel, ce qui permet des comparaisons exactes sans appeler le modele.
