# Predictions de la V2 d'Ephemere

## Question de recherche

« Comment les personnalités, la perception et la mémoire influencent-elles l'émergence et la disparition d'une pratique et de son sens ? »

## Protocole (lot 9)

Trois configurations, definies dans `config/campagne_v2.json` et lancees par
`lancer_campagne_v2.py`. Tout est identique entre elles (meme fichier
`config/tessaline_ephemere_v2.json` : population, personnalites, tirage sans
remise, perception, RAG, tous les LLM en 7B ; 20 agents, 25 jours, mode
synchrone), sauf la variable etudiee.

| Configuration | Lassitude probabiliste | Memoire | Option(s) |
|---|---|---|---|
| A, V2 complete | Oui | Oui | `--lassitude-proba` |
| B, sans lassitude | Non | Oui | (aucune) |
| C, sans memoire | Oui | Non | `--lassitude-proba --sans-memoire` |

Graines 1, 2 et 3, lancees par graine (A1, B1, C1, puis A2, B2, C2, puis A3, B3, C3).

Mesures : pic d'adoption, jour du pic, jour du declin (au moins 20 points sous le
pic, tenu 3 releves ; `null` si jamais atteint), niveau final (resume de chaque
run, `ephemere/metriques_v2.py`) ; indice de sens partage au jour 25 = part des
descriptions valides du jour 25 dans la plus grande grappe de sens, avec un seul
classement des sens commun a tous les runs de la campagne (`ephemere/sens_v2.py`).
Adoption en part des 20 agents (0 a 1) ; jours numerotes comme les releves (0 =
depart, 25 = fin).

Regles :
- Les champs de prediction ci-dessous sont remplis par l'etudiante et son
  encadrant, et commites AVANT la campagne. Le lanceur refuse de demarrer tant
  qu'un seul d'entre eux est vide.
- Forme lisible par l'analyse : un nombre (`0,45` ou `45 %` pour une part ;
  `12` pour un jour), un intervalle (`0,3 - 0,5`), ou `null` pour un declin
  jamais atteint. Une valeur sous une autre forme est gardee telle quelle et
  n'est pas comparee.
- Le script d'analyse ne modifie jamais ce fichier : il lit les predictions, les
  compare aux valeurs mesurees et ecrit les ecarts dans ses propres sorties.

## Predictions chiffrees

### Configuration A — V2 complète

- Pic :
- Jour du pic :
- Jour du déclin :
- Niveau final :
- Indice de sens partagé au jour 25 :

### Configuration B — Sans lassitude

- Pic :
- Jour du pic :
- Jour du déclin :
- Niveau final :
- Indice de sens partagé au jour 25 :

### Configuration C — Sans mémoire

- Pic :
- Jour du pic :
- Jour du déclin :
- Niveau final :
- Indice de sens partagé au jour 25 :

## Hypotheses

Formulees sans prediction de resultat : elles disent ce qui est compare et ce qui
compterait comme un effet, pas dans quel sens il irait.

### Hypothese 1 : effet de la lassitude (A contre B)

- Enonce : la lassitude probabiliste des suiveurs a regles modifie la trajectoire de
  la pratique (pic, jour du pic, jour du declin, niveau final) et celle de son sens
  (indice de sens partage, diversite, stabilite individuelle), par rapport a la
  meme population sans lassitude.
- Comparaison : A contre B, appariees par graine (meme population, memes
  personnalites, memes contacts tires), sur les graines ou les deux runs sont valides.
- Hypothese nulle : les ecarts A - B ne depassent pas la variation d'une graine a
  l'autre.
- Limite : la lassitude ne s'applique qu'aux suiveurs a regles (6 agents environ
  sur 20) ; les agents LLM n'en ont pas.

### Hypothese 2 : effet de la memoire (A contre C)

- Enonce : la memoire injectee dans le prompt (souvenirs de decisions, souvenirs
  d'echanges, historique du sens) modifie la stabilite individuelle du sens, le
  sens partage (indice, diversite) et la trajectoire de la pratique, par rapport a
  la meme population sans memoire.
- Comparaison : A contre C, appariees par graine, sur les graines ou les deux runs
  sont valides. Mesures de H5 (similarite entre agents et avec soi-meme, reference
  de hasard) en complement.
- Hypothese nulle : les ecarts A - C ne depassent pas la variation d'une graine a
  l'autre.
- Limite : sans memoire, l'agent voit encore son observation precedente (« a ton
  passage precedent… ») et la duree de son port (« depuis N jour(s) ») : ce sont
  des observations et un etat, gardes identiques par le protocole.

Note : Ce protocole permet d'étudier séparément l'effet de la lassitude et celui de la mémoire. Il ne mesure pas l'interaction entre ces deux mécanismes.

---

## Annexe : hypotheses de la V2 (lot 5), hors de ce protocole

Ecrites avant ce protocole. Le lanceur n'exige pas leurs champs. H1 recouvre
l'hypothese 1 ci-dessus ; les mesures de H5 servent a l'hypothese 2 ; H8 se lit
dans les minimums et maximums du tableau de resultats. H2, H3, H4 demandent des
conditions qui ne sont pas dans ce protocole.

Mesures (lot 5) : resume par run (`<run>.resume.json` : pic, jour du pic, jour du
declin, niveau final), agregation par condition (`agreger_v2.py`), indice de sens
partage (`classer_sens.py`), fidelite des roles (`fidelite_roles.py`).

### H1 : lassitude probabiliste et declin

- Question : la lassitude probabiliste des suiveurs a regles produit-elle un declin
  (au sens de la regle ci-dessus), absent sans elle ?
- Comparaison : V2 complete contre V2 sans lassitude, memes graines, meme mode.
- Mesures : part des runs avec un jour de declin non nul ; jour du declin ; niveau final.
- Prediction :
- Resultat :

### H2 : temps asynchrone

- Question : le mode asynchrone (durees simulees fixees par la config) change-t-il
  le pic ou son jour par rapport au synchrone ?
- Comparaison : V2 complete, synchrone contre asynchrone, memes graines.
- Mesures : pic, jour du pic, jour du declin.
- Prediction :
- Resultat :

### H3 : perception imparfaite

- Question : sans compteur exact du campus (groupe + 4 contacts par jour), la
  mode monte-t-elle moins haut ou plus tard ?
- Comparaison : V2 complete contre la meme config sans le bloc `ephemere_v2.perception`
  (a creer comme copie nommee, jamais en modifiant la config V2).
- Mesures : pic, jour du pic.
- Prediction :
- Resultat :

### H4 : poids de la figure populaire

- Question : la figure populaire visible de tous accelere-t-elle l'adoption
  quand elle porte, et l'abandon quand elle enleve ?
- Comparaison : `poids_figure` 0,25 contre 0 (copie nommee de la config).
- Mesures : jour du pic ; adoption des suiveurs a regles dans les 2 jours qui
  suivent son changement d'etat.
- Prediction :
- Resultat :

### H5 : sens partage

- Question : les agents en viennent-ils a dire la meme chose du ruban, au-dela de
  ce que chacun repete de lui-meme ?
- Mesure principale (`classer_sens.py`, `h5_similarites.csv`) : par run et par jour,
  similarite cosinus moyenne entre descriptions d'agents DIFFERENTS le meme jour
  (inter), comparee a la similarite d'un agent avec sa propre description
  precedente (intra). Deux courbes jour par jour.
- Mesure secondaire : indice de grappe par agents distincts (part des agents du
  jour dans la grappe la plus representee ce jour-la) ; nombre d'agents distincts
  par grappe.
- Reference de hasard, pour les deux : descriptions melangees entre toutes les
  cases (agent, jour) du run, 1000 permutations, graine fixe ; moyenne, intervalle
  2,5 %-97,5 %, p unilateral. Les valeurs absolues de cosinus ne se lisent pas seules
  (bge-m3 donne environ 0,65 entre deux phrases quelconques sur le ruban) : seul
  l'ecart au hasard compte.
- Comparaison sans historique du sens : configuration C du protocole.
- Limite connue : avec peu d'agents LLM par jour, p par jour est grossier (5 agents :
  rarement sous 0,02) ; lire les courbes sur l'ensemble des jours.
- Prediction :
- Resultat :

### H6 : abandon des pionniers

- Question : les pionniers LLM (trois variantes de personnalite) abandonnent-ils
  quand l'adoption qu'ils observent augmente, et cela differe-t-il selon la variante ?
- Comparaison : decisions des pionniers selon l'adoption observee (perception.v1.vue),
  par variante.
- Mesures : taux d'abandon par tranche d'adoption observee, par variante.
- Prediction :
- Resultat :

### H7 : fidelite des roles

- Question : chaque profil reste-t-il fidele a son role, par moteur ?
- Comparaison : profils a attente claire (refractaire variante 0, agents a regles)
  et profils ambivalents (juge LLM a l'aveugle).
- Mesures : part de decisions conformes, score du juge ; profils sous le seuil 0,7.
- Prediction :
- Resultat :

### H8 : variabilite entre graines

- Question : a condition egale, quelle dispersion d'une graine a l'autre ?
- Comparaison : min et max par condition (`agreger_v2.py`).
- Mesures : ecart max - min du pic et du jour du pic.
- Prediction :
- Resultat :
