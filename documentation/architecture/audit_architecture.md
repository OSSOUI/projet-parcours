# Audit de l'architecture actuelle (10 novembre 2026)

**Méthode.** Lecture du code de la branche `rendu-realiste` (commit `62e661e`) : imports, appels, fichiers lus et écrits. Lecture des journaux de `runs/` pour confirmer ce qui a réellement tourné. Aucune simulation, aucun appel au modèle, aucun fichier du projet modifié.

**Statuts.**
- **validé** : implémenté, et vérifié dans le code et par des journaux ou des tests.
- **partiel** : implémenté en partie, ou avec une limite qui change sa portée.
- **optionnel** : implémenté, désactivé par défaut.
- **expérimental** : variante de mesure, hors configuration de référence.
- **non vérifié** : présent dans le code, mais sans preuve d'usage réel.

| Composant | Implémentation réelle | Fichiers concernés | Statut | Limites ou remarques |
|---|---|---|---|---|
| Point d'entrée de la simulation | `main()` : population, base documentaire, décideurs, monde, journal, boucle | `simuler.py` | validé | La branche v2 passe par `executer_v2` |
| Population hybride | Tirage par profil, groupe et moteur depuis la configuration | `ephemere/population.py`, `config/tessaline.json` | validé | Moteur fixé au lancement, jamais changé en cours de run |
| Boucle synchrone | Décisions sur l'état précédent, application après ; pionnières un pas sur deux | `simuler.tourner_synchrone` | validé | Mode de toutes les séries de référence |
| Boucle asynchrone | Échéancier ; latence convertie en temps simulé | `simuler.tourner_asynchrone`, `ephemere/horloge.py` | non vérifié | Aucun journal asynchrone dans `runs/` ; la narratrice refuse ce mode |
| Agents à règles v1 | Seuils sur l'adoption perçue, lassitudes | `ephemere/regles_v1.py` | validé | Ne parlent pas, ne lisent pas leur mémoire |
| Agents LLM | Prompt, appel, dérives, sortie structurée en option | `ephemere/agents_llm.py` | validé | Deux tailles (`qwen2.5:7b`, `qwen2.5:3b`) |
| Client LLM | HTTP compatible OpenAI, sans dépendance ; graine par appel, essais, mesures | `ephemere/llm.py` | validé (Ollama) ; non vérifié (Groq, OpenRouter, Colibri) | Aucun run récent avec un autre fournisseur qu'Ollama |
| Récupération documentaire | BM25 maison, filtres de jour et de groupe, k = 3 | `ephemere/rag.py`, `corpus/` | validé | Requête fondée sur le profil et l'état, pas sur la situation ; corpus statique |
| Mémoire individuelle | Liste par agent, plafonds 8 et 30 ; sélection de 4 récents plus le plus ancien échange | `ephemere/monde.py` (`memoriser`), `agents_llm.choisir_souvenirs` | validé | Mémoire vive, reconstructible depuis le journal (`audit_memoire.py`) |
| Variante « sens de la veille » | Affiche le sens donné la veille dans les souvenirs | `--memoire-sens`, `agents_llm.souvenirs` | expérimental | Condition E de l'expérience mémoire, en cours |
| Mémoire de groupe | Chartes statiques réservées à un groupe ; filtre de portée « groupe » en lecture seulement | `corpus/charte_*.md`, `Monde.fil_visible` | partiel | Aucun code n'écrit avec la portée « groupe » |
| Mémoire publique | Fil public en mémoire vive ; articles de La Criée statiques | `Monde.publier`, `fil_visible`, `corpus/criee_*`, `journal_*` | partiel | Rien de produit pendant le run ne devient un document |
| Niveaux L1 à L4 | Proposés, non implémentés comme tels | `resultats/ARCHITECTURE_MEMOIRE.md` | non implémenté | À ne pas présenter comme existant |
| Publications et messages privés | Publication sur le fil, ou message à une personne nommée, qui va dans sa mémoire | `simuler.enregistrer`, `Monde.adresser` | validé | Agents LLM seulement |
| Conversations | Répliques entre deux agents LLM | `ephemere/dialogue.py`, `--conversation N` | optionnel | Désactivées dans la référence ; non rejouées par `rejeu_integration.py` |
| Ombres (témoins asservis) | La même décision reposée avec un masque, journalisée, jamais appliquée | `simuler._decider`, `DecideurLLM.ombre`, `--ombres` | validé (optionnel) | Neutralité prouvée par le rejeu à réponses inversées ; environ 67 à 75 % des appels |
| Détection des dérives et incidents | Réponse inexploitable : l'agent garde son état | `agents_llm.detecter_derive`, `incident.v1` | validé | L'incident est quand même mémorisé comme décision |
| Contrôle de cohérence temporelle (C6) | Comptage des informations venues du futur, par perception et sur tout le run | `controler_c6`, `_controler_coherence`, `coherence.v1` | validé | À la journée près pour les documents |
| Contrat d'événements | Schémas versionnés (1.10.0), enveloppe, `seq` | `ephemere/contrat.py` | validé | Ajout de versions, jamais de modification |
| Journal JSONL | Source de vérité ; rejets isolés ; refus des schémas d'observateur | `ephemere/journal.py`, `runs/` | validé | Seuls `exp_*` et `demo_*` sont versionnés |
| Identifiants `run#seq` | `seq` dans l'enveloppe depuis 1.9.0 ; déduit et vérifié pour les anciens journaux | `journal.lire`, `journal.identifiant` | validé | Les perceptions ne citent pas leurs sources par `run#seq` (`resultats/TRACABILITE.md`) |
| Télémétrie et énergie | Appels en direct ; CodeCarbon s'il est installé | `simuler.Telemetrie`, `simuler.Energie` | validé / optionnel | `energie.v1` écrit même sans mesure |
| Kafka, producteur | Un message par événement conforme, après écriture sur disque ; bilan envoyés / confirmés / perdus | `ephemere/bus.py`, `--kafka` | validé (optionnel) | Modèle v1 seulement |
| Kafka, broker | Un nœud KRaft | `docker-compose.yml` | validé | Sans volume : topic non persistant ; rétention réelle à vérifier |
| Kafka, consommateurs | Pont ; vérificateur C1 | `pont.py` (`lire_kafka`), `verifier_kafka.py` | validé | — |
| Injections depuis la scène | Godot → pont → `ephemere.commandes` → `Ecoute` → monde entre deux pas | `ephemere/commandes.py`, `pont.py` | validé (optionnel) | Refusées en rejeu, avec `--sans-injections` et en v2 ; le texte de certaines injections n'est pas journalisé |
| Pont WebSocket | État reconstruit depuis les événements ; rattrapage des `seq` dans le journal ; rejeu piloté (pause, jour) | `pont.py`, `ephemere/campus.py` | validé | Rattrapage seulement si le pont voit le fichier (même machine) |
| Scène Godot | Plan 2D, vue 3D, inspection, récit à trois canaux, boutons d'injection, contrôles de rejeu | `godot/main.gd`, `godot/campus3d.gd` | validé | Ligne du récit qui déborde quand le panneau est plein |
| Scène témoin | Client WebSocket qui trace ce que reçoit Godot | `scene_temoin.py` | validé | Ce n'est pas Godot |
| Narratrice | Faits calculés, synthèse par le modèle, validation, sources `run#seq` ; constats, hypothèses, incertitudes | `narratrice.py`, `ephemere/narration.py` | validé (optionnel) | Il faut le modèle pour narrer, pas pour rejouer ; refuse le mode asynchrone en suivi |
| Second évaluateur des narrations | Recalcule les constats indépendamment | `verifier_narrations.py` | validé | — |
| Rejeu sans modèle | Monde, ombres, narrations et scène rejoués | `rejeu_integration.py`, `pont.py --rejeu`, `narratrice.py --rejeu` | validé | Conversations non rejouées |
| Indicateur d'émergence | Seuil à persistance (modèle nul de Markov), écart réel − ombre avec permutation | `emergence.py`, `ephemere/indicateurs.py` | validé | Relecture du 3 novembre : 0 run sur 6 émergent en six sens avec ce seuil (`experience.py`) |
| Expériences | Configurations nommées ; expérience mémoire gelée | `experience.py`, `experience_memoire.py`, `resultats/memoire_gel.json` | validé | Expérience mémoire interrompue (A100 à A105 faits, 14 runs restants) |
| Tableau de bord et suivi | Pages HTML servies en local, à partir des fichiers | `tableau.py`, `direct.py`, `vues.py`, `analyser.py` | validé | Ne parlent ni à Kafka ni au modèle |
| Évaluations hors simulation | Évaluation humaine, architecture hybride, point zéro du sens | `evaluation_humaine.py`, `evaluation_hybride.py`, `sens_a_priori.py` | expérimental | `sens_a_priori.py` appelle le modèle |
| Benchmark de parallélisation | Prompts reconstruits envoyés à N requêtes simultanées | `benchmark_parallele.py` | expérimental | Critères non atteints, rien d'intégré |
| Modèle social v2 | Réseau, trois canaux identifiés, règles à score | `ephemere/boucle_v2.py`, `monde_v2.py`, `regles_v2.py`, `population_v2.py`, `reseau.py`, `graines.py` | partiel | Règles seulement, synchrone, sans Kafka ni injection |
| Colibri / GLM-5.2 (profil Docker) | Service Docker et fournisseur `colibri` | `docker-compose.yml`, `ephemere/llm.py` | non vérifié | Aucun run ne le montre dans `runs/` |
| Tests hors ligne | 17 fichiers, modèle simulé quand il en faut un | `tests/` | validé | Non relancés pour cet audit |

## Incohérences entre la documentation et le code

| # | Documentation | Code |
|---|---|---|
| 1 | README, partie « Arborescence » : `ephemere/regles.py` | Le fichier s'appelle `regles_v1.py`, et il existe aussi `regles_v2.py` |
| 2 | README : un message adressé va à « une personne précise **de son groupe** » | `Monde.adresser()` (v1) accepte n'importe quel agent nommé. La restriction au groupe ne joue qu'en configuration cloisonnée. En v2, elle porte sur les voisins du réseau |
| 3 | Commentaire de `ephemere/rag.py` : « un corpus de dix documents » | 9 documents chargés (25 passages), hors `00_README.md`. Le README (« neuf documents ») est juste ; c'est le commentaire du code qui est faux. *Corrigé le 10 novembre : la première version de cet audit affirmait l'inverse.* |
| 4 | README : aucune mention de la narratrice, de `rejeu_integration.py`, de `demo_integration.py` ni des ombres | Ces composants existent et sont documentés seulement dans `resultats/` |
| 5 | README, « Couverture des exigences » : titré « État à l'étape 1 » ; E3 « rejeu sans appel LLM : `pont.py --rejeu` » | Le tableau mélange les étapes. `pont.py --rejeu` rejoue l'affichage, et c'est `rejeu_integration.py` qui rejoue le monde |
| 6 | README, « Suite » : l'étape 6 (protocole, runs répétés) n'est pas cochée | Les séries `exp_socle_*`, `exp_reference_*` et `exp_complet_*` existent |
| 7 | README : « Kafka (`ephemere/bus.py`) » sans réserve sur le modèle v2 | `executer_v2` ouvre le journal sans bus : pas de Kafka en v2 |
