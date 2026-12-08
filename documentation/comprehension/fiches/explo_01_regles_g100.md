# Fiche : exploration 01, un campus entièrement à règles

**Statut : lancée le 10 novembre 2026 à 11:08, puis analysée.** Toutes les valeurs ci-dessous viennent du journal `runs/explo_01_regles_g100.jsonl`.

## 1. Configuration réelle

```bash
python3 simuler.py --agents 20 --jours 25 --graine 100 --tout-regles --energie non --nom explo_01_regles_g100
```

| Élément | Valeur relevée |
|---|---|
| Population | 20 agents : 3 pionniers, 1 figure populaire, 3 ironiques, 3 réfractaires, 10 suiveurs |
| Moteur | Règles pour les 20 (`regles_v1.Regles`) |
| Mode | Synchrone, 1 décision par jour (pionniers : 1 jour sur 2) |
| Durée réelle | Moins d'une seconde ; 0 appel au modèle |
| Événements | 493 conformes, 0 rejet : 462 `decision.v1`, 26 `indicateurs.v1`, plus l'en-tête et les bilans |

## 2. Déroulement observé

**Observations** (lues dans le journal, sans interprétation) :
- **J1.** Les 3 pionnières de l'atelier de design portent le ruban : adoption de 15 %.
- **J2 à J12.** Les suiveurs adoptent l'un après l'autre. Maya dès J2, puis Ayoub, Rayan, Salma, Aya, Ilyas…, et enfin Lina et Zakaria à J12. L'adoption monte jusqu'à 75 % à J12.
- **Figure populaire (Ines).** Elle porte le ruban du J4 au J7, puis « ringard » jusqu'à la fin, et ne le reporte plus.
- **Ironiques.** Léa (J9) et Sofia (J8) portent le ruban jusqu'à la fin. Karim (atelier de design) alterne : 2 jours avec, 2 jours sans.
- **Réfractaires.** Ils ne portent jamais le ruban. Dès J5 ou J6, ils répondent « suivre la foule ».
- **Pionnières.** Yanis et Nora alternent porter / abandonner à chaque décision (une décision tous les 2 jours). Adam abandonne définitivement à partir de J13.
- **À partir de J13, le campus entre dans un cycle exact de 4 jours.** Adoption : 65 %, 60 %, 70 %, 75 %, puis de nouveau 65 %… Les relevés de J13, J17, J21 et J25 sont identiques. Le sens dominant est « suivre la foule », à 60–65 %.

| Jour | Adoption | Sens dominant | Part du sens dominant |
|---|---|---|---|
| J1 | 15 % | aucun_sens | 85 % |
| J5 | 45 % | tendance | 35 % |
| J8 | 55 % | suivre_la_foule | 30 % |
| J12 | 75 % | suivre_la_foule | 50 % |
| J13 → J26 | 60–75 % (cycle de 4 jours) | suivre_la_foule | 60–65 % |

## 3. Résultat de reproductibilité

**Observation.**
- Les 462 décisions et les 26 relevés sont **identiques**, champ par champ (agent, instant, geste, sens, adoption, répartition), à ceux de `exp_socle_baseline_01`, lancé le 21 octobre avec la même graine.
- La population est identique.
- Seuls l'en-tête et les `seq` diffèrent, car le contrat d'événements a évolué depuis : `run.v1` est devenu `run.v2`.

**Conclusion démontrée.** Pour cette graine, le monde à règles est déterministe, et le code actuel reproduit exactement celui du 21 octobre.

## 4. Mécanismes qui expliquent ce qu'on voit (dans `ephemere/regles_v1.py`)

Chaque agent calcule une **adoption perçue** : `0,4 × part de son groupe qui porte (lui compris) + 0,6 × part du campus qui porte (lui compris)` (`Monde.adoption_percue`, poids dans `config/tessaline.json`). *Corrigé le 10 novembre : la première version disait « lui exclu ». Le recalcul des 12 décisions de Yanis montre qu'il se compte lui-même (voir `anatomie_decision_yanis_J13.md`).* Puis :

| Profil | Règle | Sens qu'il donne |
|---|---|---|
| Pionnier | Porte si l'adoption perçue est **sous** son seuil (tiré entre 0,4 et 0,6) | `cercle_creatif` s'il porte, sinon `ringard` |
| Suiveur | Porte si l'adoption perçue dépasse son seuil ; une fois adopté, garde le ruban tant qu'elle reste à 20 % ou plus | `suivre_la_foule` si l'adoption perçue est à 60 % ou plus ; sinon `tendance` s'il porte, `aucun_sens` s'il ne porte pas |
| Figure populaire | Porte dès le seuil, puis se lasse après 4 jours de port (5 760 min) | `tendance` ; puis `ringard` une fois lassée |
| Réfractaire | Ne porte jamais | `suivre_la_foule` si l'adoption perçue est à 30 % ou plus |
| Ironique | Porte si l'adoption perçue est à 50 % ou plus | `ironie` s'il porte |

**Interprétations**, fondées sur ces règles, mais sans démonstration pas à pas :
- **Le cycle de 4 jours** vient des pionnières. Leur règle va **à contre-courant** : elles abandonnent quand le ruban est trop porté, et le reprennent quand il l'est moins. Comme elles ne décident qu'un jour sur deux, leur oscillation dure 4 jours. Elle se transmet à Karim, ironique du **même groupe**, dont l'adoption perçue dépend de ses voisines pionnières, et à Aya, dont l'adoption perçue frôle 60 % et qui passe de `tendance` à `suivre_la_foule`.
- **L'« accord » sur `suivre_la_foule` n'est pas un sens construit entre agents.** C'est le seuil de 60 % des suiveurs et le seuil de 30 % des réfractaires qui produisent ce mot. Les trois réfractaires, qui ne portent pas le ruban, comptent dans cet accord.
- **Pas de déclin.** Les suiveurs ne se lassent jamais : l'option `--lassitude-suiveurs` est absente.

## 5. Anomalies relevées

| # | Anomalie | Gravité |
|---|---|---|
| 1 | La console et l'événement `population.v1` annoncent « moteurs : llm_grand 4, llm_petit 6, regles 10 », alors que les 20 agents sont à règles (liste `agents` de `population.v1` : 20 `regles`). Le résumé est calculé **avant** que `--tout-regles` ne s'applique (`simuler.main`, puis `fabriquer_decideurs`) | Faible : trompeur à la lecture, mais sans effet sur le monde |
| 2 | Le corpus est chargé (« 9 documents, 25 passages ») alors qu'aucun agent ne le lit dans ce run | Aucune |
| 3 | Le tableau de bord liste aussi des fichiers qui ne sont pas des journaux, comme `demo_sans_ombres_g200.scene_temoin` | Faible : il faut choisir le bon run dans la liste |

Aucune n'a été corrigée : on ne touche pas au code.

## 6. Limites de l'expérience

- **Une seule graine** : rien ne se généralise. La série `exp_socle_baseline_*` (30 graines) donne la dispersion.
- **Aucun langage, aucune mémoire lue, aucune publication.** Ce run ne dit rien des agents LLM, de la mémoire ni du discours.
- **Les sens sont des étiquettes produites par des seuils**, pas des significations.
- **Pas de direct** : le run est trop court. Godot ne peut le montrer qu'en **rejeu**.

## 7. Correspondance entre les trois niveaux d'observation

| Phénomène | Godot (rejeu) | Tableau de bord (http://localhost:8770) | Journal |
|---|---|---|---|
| Une pionnière abandonne, puis reprend | À observer : d'après le code, un agent qui change de choix « s'éclaire un instant ». Clic sur l'agent : sa dernière décision | « État de chaque agent », puis clic sur l'agent : ses décisions | `decision.v1` de `yanis` ou `nora`, `porte` qui alterne tous les 2 jours |
| Le cycle de 4 jours | Courbe ; flèches gauche et droite pour comparer J13 et J17 | Courbe « Adoption et accord » | `indicateurs.v1` de J13, J17, J21 et J25, identiques |
| Le sens qui bascule vers `suivre_la_foule` | Tableau des sens par groupe et par jour | « Ce que le ruban veut dire sur le campus, jour après jour » | `indicateurs.v1.repartition_sens` |
| Une publication ou un message | **Rien** (les règles ne parlent pas) | Rien | Aucune `publication.v1` |

## 8. Questions ouvertes

1. Pourquoi Adam cesse-t-il d'alterner à partir de J13, contrairement à Yanis et Nora ? Première hypothèse, « son seuil tiré est plus bas » : **réfutée**. Son seuil (0,481) est plus haut que ceux de Yanis (0,474) et de Nora (0,432). Question à reprendre avec `outils/anatomie_decision.py` (voir `anatomie_decision_yanis_J13.md`).
2. Le cycle de 4 jours existe-t-il pour d'autres graines ? À vérifier sans nouveau run, sur les 30 `exp_socle_baseline_*`.
3. Que change `--lassitude-suiveurs` (modèle v1.1) ? C'est une exploration possible, à coût nul.
