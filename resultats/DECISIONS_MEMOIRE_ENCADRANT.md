# Mémoire d'ÉPHÉMÈRE : décisions à valider (10 novembre 2026)

**Objet.** Ce document rassemble les choix qui conditionnent l'évolution de la mémoire et l'expérience L2/L3. Pour chacun : le contexte, les options, leurs conséquences et notre recommandation. Rien n'est implémenté tant que ces points ne sont pas tranchés.

**Documents d'appui :**
- `AUDIT_ARCHITECTURE_MEMOIRE.md` : état des lieux ;
- `ARCHITECTURE_MEMOIRE.md` : spécification ;
- `TRACABILITE.md` : mesures ;
- `PROTOCOLE_L2_L3.md` : projet de protocole.

**Rappel de l'existant.**
- L1 (individuel) et L4 (observateur) existent et sont solides.
- L3 (public) se limite à un fil de publications et à un corpus de La Criée écrit avant le run.
- L2 (groupe) se limite à trois chartes statiques.
- Rien de ce qui se dit pendant un run ne devient un document de groupe ou public.

## Récapitulatif

| # | Décision | Recommandation | Bloque |
|---|---|---|---|
| D1 | L2 et L3 deviennent-ils dynamiques ? | Oui, en variante désactivée par défaut | Tout le reste |
| D2 | Qui écrit la mémoire de groupe ? | Une règle de consolidation (« secrétaire de groupe ») | Protocole L2 |
| D3 | Rôle de La Criée | Une règle déterministe, à partir des seuls événements publics | Protocole L3 |
| D4 | Par quel canal les agents lisent-ils L2 et L3 ? | Le canal documentaire existant, gabarit inchangé, avec contrôle d'exposition | Comparabilité avec la référence |
| D5 | Choix de stockage | Journal JSONL seule source ; SQLite en index facultatif ; pas de PostgreSQL ni de pgvector | Coût d'intégration |
| D6 | Consolidation par modèle de langage ? | Non dans le protocole ; éventuellement une variante ultérieure | Vérifiabilité |
| D7 | Agrégat du campus donné aux agents v1 | Le garder dans la nouvelle référence, pour rester comparable | Interprétation de L3 |
| D8 | Délais de disponibilité | À la minute pour les nouveaux documents ; L2 le lendemain 08:00 ; La Criée tous les 3 jours | Schéma `document.v1` |
| D9 | Nouvelle série, ou extension de la série gelée ? | Nouvelle série, avec sa propre référence | Validité des comparaisons |
| D10 | Critère pour envisager un index vectoriel | Rappel BM25 inférieur à 70 % sur un jeu de jugements de pertinence | Recours à pgvector |
| D11 | Injections humaines pendant les séries d'analyse | Interdites | Étanchéité L4 → L3 |
| D12 | Budget de calcul | Phase 1 (L3) d'abord, environ 27 h | Calendrier |

## D1. L2 et L3 doivent-ils être produits pendant le run ?

- **Contexte.** Aujourd'hui, la mémoire collective est figée avant le run. La demande porte sur quatre niveaux réellement distincts.
- **Options.**
  - (a) Dynamiques, en variante désactivée par défaut.
  - (b) Statiques, en documentant la limite.
- **Conséquences.**
  - (a) Demande des schémas nouveaux, des producteurs, des tests d'étanchéité et une expérience.
  - (b) Ne coûte rien, mais les quatre niveaux restent en partie nominaux.
- **Recommandation : (a).** C'est la seule option qui permet de mesurer un effet de la mémoire collective.

## D2. Qui écrit la mémoire de groupe (L2) ?

- **Options.**
  - (a) **Les agents eux-mêmes.** Ils choisissent la portée « groupe » d'une publication. Le filtre de lecture existe déjà.
  - (b) **Une règle de consolidation.** Un compte rendu quotidien par groupe, construit uniquement sur ce que le groupe peut savoir : publications et messages de ses membres, porteurs qu'ils ont vus.
  - (c) Les deux.
- **Conséquences.**
  - (a) **Change le prompt** (un champ « portée » dans la réponse), donc impose une nouvelle référence. Le contenu L2 dépend aussi de la volonté du modèle d'utiliser ce champ, ce qui donne une variable mal contrôlée.
  - (b) Ne touche pas au gabarit. C'est déterministe, sans appel au modèle, et chaque phrase est traçable jusqu'à ses sources.
  - (c) Cumule le coût de (a).
- **Recommandation : (b).** (a) pourrait faire l'objet d'une expérience ultérieure.
- **Question associée.** Le compte rendu peut-il mentionner **qui** porte le ruban dans le groupe, comme une information « vue » par les membres ? Ou seulement ce qui a été **dit** ? Nous proposons : ce qui a été dit, plus les porteurs vus par au moins un membre.

## D3. Le rôle de La Criée

- **Contexte.** La Criée est aujourd'hui un corpus de 5 articles écrits à la main, dont un seul paraît pendant le run (jour 9).
- **Options sur le producteur.**
  - (a) **Une règle déterministe** : un numéro tous les K jours, qui reprend les sujets les plus repris du fil et cite de courts extraits avec leur auteur.
  - (b) **Un agent journaliste LLM**, dans le monde, avec son propre prompt.
  - (c) Aucun changement.
- **Options sur ce que La Criée a le droit de savoir.**
  - (i) Seulement le fil public.
  - (ii) Le fil, plus ce qu'un observateur croise sur le campus (un échantillon de porteurs, comme un agent v2).
  - (iii) Le taux d'adoption exact, que nous **déconseillons** : c'est une information d'observateur (L4).
- **Conséquences.**
  - (a) est explicable, rejouable, sans coût de calcul ; ses textes sont plus pauvres.
  - (b) écrit des articles plus vraisemblables, mais leur texte n'est plus vérifiable par construction. Il faudrait un validateur comme celui de la narratrice, et plus d'appels.
- **Recommandation : (a) avec (i).** Le cas (ii) pourrait faire l'objet d'une condition secondaire.
- **Garde-fou, dans tous les cas.** La Criée ne lit jamais la narratrice ni les indicateurs.

## D4. Règles de publication et canal de lecture

- **Contexte.** Le prompt a déjà une section « Ce que tu as lu ou entendu dire sur le campus », alimentée par BM25. Faire passer L2 et L3 par ce canal laisse le gabarit inchangé (empreinte `ceb1fc47a4f9`).
- **Risque mesurable.** La requête BM25 dépend du profil, pas de la situation (`requete_de`). Un article peut donc n'être presque jamais retrouvé. Dans ce cas, l'absence d'effet serait un artefact, pas un résultat.
- **Options.**
  - (a) Canal existant, avec un **contrôle d'exposition** fixé d'avance : si moins de 30 % des prompts contiennent un document L2 ou L3, la condition est déclarée « non testée ».
  - (b) Une rubrique dédiée (« Le dernier numéro de La Criée »), donc un nouveau gabarit et une nouvelle référence.
- **Recommandation : (a), avec repli sur (b)** si le contrôle d'exposition échoue lors d'un essai de mise au point non analysé.
- **Règles de publication proposées :**
  - au plus un compte rendu L2 par groupe et par jour ;
  - au plus un numéro de La Criée tous les K = 3 jours, à 08:00 ;
  - aucun document sans source ;
  - aucun document produit pendant le cloisonnement, qui ne traverse pas les groupes.

## D5. Choix de stockage

- **Mesuré.**
  - Moins de 1 100 événements par run ; 9 documents de corpus (25 passages) ; au plus 38 souvenirs par agent.
  - Un seul écrivain ; 102 Mo pour 230 journaux.
- **Options.**
  - (a) Journal JSONL seule source, projections en mémoire vive, BM25.
  - (b) La même chose, plus SQLite comme index d'analyse reconstruit.
  - (c) PostgreSQL comme source.
  - (d) pgvector ou un autre index vectoriel.
- **Recommandation : (a) maintenant, (b) seulement si une requête d'analyse mesurée est trop lente, (c) et (d) non.**
  - (c) ajoute un état hors du journal et menace le rejeu.
  - (d) ajoute un modèle d'embeddings, donc une source de variance de plus, sans besoin démontré.

## D6. Consolidation par modèle de langage

- **Options.**
  - (a) Non : les règles déterministes seulement.
  - (b) Oui, en variante, avec un validateur et des sources obligatoires.
- **Recommandation : (a) pour le protocole L2/L3.** Un résumé LLM introduit dans la mémoire des agents un texte non vérifié par construction. La narratrice montre ce que coûte de le rendre vérifiable.

## D7. L'agrégat de campus en v1

- **Contexte.** Les agents v1 lisent « N étudiants sur M le portent, en hausse ». C'est une mesure globale, calculée sur l'état du monde, que la v2 interdit. Elle joue déjà le rôle d'une mémoire publique très puissante.
- **Options.**
  - (a) La garder dans la nouvelle référence.
  - (b) La retirer, ce qui change le prompt et rompt la comparabilité avec toute la base gelée.
- **Recommandation : (a), en le signalant comme limite.** L'effet de L3 se mesure **en plus** de cet agrégat. Une condition sans agrégat pourrait venir ensuite.

## D8. Délais de disponibilité

- **Proposé :**
  - à la minute pour les nouveaux documents (`dispo_t`), à la journée pour le corpus initial (inchangé) ;
  - compte rendu L2 lisible le lendemain à 08:00 ;
  - La Criée à 08:00, tous les 3 jours.
- **À valider :** ces valeurs, et le principe qu'aucun document ne soit lisible le jour même de sa production.

## D9. Nouvelle série ou extension ?

- **Contexte.** Qwen n'est pas strictement déterministe d'une série à l'autre : 96,3 % de décisions identiques après un changement d'état du serveur (`BENCHMARK_PARALLELE.md`).
- **Recommandation.** Une **nouvelle série**, avec ses propres graines et sa propre condition de référence, tournée dans la même période que les conditions L2 et L3. On ne compare jamais une condition L2 ou L3 à la série gelée de novembre.

## D10. Index vectoriel

- **Recommandation.** Ne l'envisager que si, sur un jeu de jugements de pertinence établi à la main (comme F2) pour les documents L2 et L3, BM25 retrouve moins de 70 % des documents jugés pertinents. Le seuil est à fixer.

## D11. Injections humaines

- **Contexte.** Un humain qui lit la narration dans Godot peut injecter un message dans le fil. C'est tracé (`injection.v1`), mais cela crée une voie L4 → L3.
- **Recommandation.** Les injections sont **interdites** pendant les séries d'analyse : le lanceur refuse un journal qui en contient. Elles restent autorisées pendant les démonstrations.

## D12. Budget et ordre

- **Coût d'un run :** environ 46 à 60 minutes.
- **Proposé :** d'abord la phase L3 (référence, L3, placebo L3), sur 10 graines, soit environ 27 h. Puis la phase L2, puis éventuellement leur combinaison.
- **Préalable :** l'expérience mémoire en cours (A/E) est terminée et analysée avant tout changement du moteur.
