# Glossaire d'ÉPHÉMÈRE

Les termes sont définis tels que le **code** les emploie. Le fichier ou la fonction de référence est entre parenthèses.

| Terme | Définition |
|---|---|
| **Run** | Une simulation complète, de J1 à la fin, identifiée par son nom (`--nom`). Elle produit `runs/<nom>.jsonl` |
| **Graine** | Le nombre qui fixe le hasard d'un run : tirage de la population, ordre, et graine des appels au modèle. Même graine et même code donnent le même monde à règles (`--graine`) |
| **Journal** | Le fichier JSONL d'un run, un événement par ligne. C'est la source de vérité (`ephemere/journal.py`) |
| **JSONL** | Un fichier texte où chaque ligne est un objet JSON complet |
| **Événement** | Une ligne du journal, avec son `schema` (par exemple `decision.v1`) et son enveloppe : `run`, `seq`, `t_sim`, `t_emission` (`ephemere/contrat.py`) |
| **`seq`** | Le rang d'un événement dans son run, à partir de 0. `run#seq` identifie un événement de façon unique |
| **`t_sim`** | Le temps **simulé**, en minutes depuis J1 00:00. À ne pas confondre avec `t_emission`, l'heure réelle d'écriture |
| **Relevé** | Un événement `indicateurs.v1`, écrit une fois par jour simulé |
| **Adoption (taux d'adoption)** | La part des agents qui portent le ruban au moment du relevé (`Monde.taux_adoption`) |
| **Adoption perçue** | Ce qu'un agent v1 *croit* voir : 0,4 × la part de son groupe qui porte le ruban (**lui compris**) + 0,6 × la part du campus qui le porte (lui compris). C'est l'entrée des règles (`Monde.adoption_percue`, `taux_dans_groupe`). À ne pas confondre avec les « porteurs du groupe » affichés dans le prompt d'un agent LLM, qui l'excluent (`porteurs_du_groupe`) |
| **Sens (catégorie)** | Ce que le ruban veut dire pour l'agent, choisi dans une liste fermée de six : `cercle_creatif`, `tendance`, `suivre_la_foule`, `ringard`, `ironie`, `aucun_sens` (`contrat.SENS`) |
| **Sens dominant, part du sens dominant** | Le sens le plus fréquent dans le campus, et la part des agents qui le donnent, `aucun_sens` compris (`Monde.indicateurs`) |
| **Accord partagé** | La part du campus sur le sens le plus fréquent **autre que** `aucun_sens`. Les non-porteurs restent au dénominateur. C'est ce qu'affiche le tableau de bord (`experience.accord_partage`) |
| **Profil** | Le rôle social d'un agent : pionnier, figure populaire, suiveur, réfractaire, ironique (`config/tessaline.json`) |
| **Groupe** | Le lieu de vie d'un agent : atelier de design, résidence A, cafétéria, etc. |
| **Moteur** | Ce qui fait décider un agent : `regles`, `llm_grand` (qwen2.5:7b) ou `llm_petit` (qwen2.5:3b). Il est tiré au lancement selon le profil |
| **Agent à règles** | Un agent qui décide par des seuils (`regles_v1.py`). Il ne parle pas et ne lit pas sa mémoire |
| **Agent LLM** | Un agent qui décide en interrogeant un modèle de langage, avec un prompt (`agents_llm.py`) |
| **Prompt (consigne)** | Le texte envoyé au modèle : situation, entourage, fil, souvenirs, documents, puis la question. Son gabarit est fixé, avec l'empreinte `ceb1fc47a4f9` |
| **Mode synchrone** | Chaque jour, tous les agents décident sur l'état de la veille, puis on applique toutes les décisions |
| **Mode asynchrone** | Chaque agent décide à sa cadence ; le temps de réponse du modèle devient du temps simulé |
| **Baseline** | Un run où tous les agents sont à règles (`--tout-regles`) : la référence sans modèle (exigence E1) |
| **Ombre (témoin asservi)** | La même décision LLM, reposée avec une partie du contexte masquée. Elle est journalisée, jamais appliquée au monde. Elle sert à mesurer l'effet du social (`--ombres`) |
| **Incident** | Une réponse du modèle inexploitable. L'agent garde alors son état de la veille (`incident.v1`) |
| **Rejeu** | Relire un run enregistré sans le recalculer : pour l'affichage (`pont.py --rejeu`), ou pour tout revérifier sans modèle (`rejeu_integration.py`) |
| **Pont** | Le programme qui reconstruit l'état du campus à partir des événements et l'envoie à Godot par WebSocket (`pont.py`) |
| **WebSocket** | Une connexion réseau ouverte en permanence, qui permet au pont d'envoyer chaque événement à la scène dès qu'il arrive |
| **Kafka** | Un système de transport de messages. Ici, il transporte les événements du simulateur vers le pont pendant un run en direct. Ce n'est pas un stockage |
| **Narratrice** | Un programme externe qui lit le journal et écrit des synthèses vérifiées (constats, hypothèses, incertitudes), sans jamais agir sur le monde (`narratrice.py`) |
| **Déterministe** | Qui redonne exactement le même résultat avec les mêmes entrées. Les règles le sont ; le modèle de langage ne l'est pas strictement d'une série à l'autre |
