# Predictions de la V2 d'Ephemere

Hypotheses a trancher par les campagnes de la V2. Ce fichier ne contient AUCUNE
prediction ni aucun resultat : les champs « Prediction » sont a remplir et a
commiter AVANT de lancer les runs ; les champs « Resultat », apres, sans retoucher
la prediction.

Mesures (lot 5) : resume par run (`<run>.resume.json` : pic, jour du pic, jour du
declin, niveau final), agregation par condition (`agreger_v2.py`), indice de sens
partage (`classer_sens.py`), fidelite des roles (`fidelite_roles.py`). Regle de
declin par defaut : au moins 20 points sous le pic, tenu 3 releves.

Conditions : V2 complete = `config/tessaline_ephemere_v2.json` avec
`--lassitude-proba` ; V2 sans lassitude = meme config, sans l'option. Graines et
nombre de runs a fixer avec la prediction.

---

## H1 : lassitude probabiliste et declin

- Question : la lassitude probabiliste des suiveurs a regles produit-elle un declin
  (au sens de la regle ci-dessus), absent sans elle ?
- Comparaison : V2 complete contre V2 sans lassitude, memes graines, meme mode.
- Mesures : part des runs avec un jour de declin non nul ; jour du declin ; niveau final.
- Prediction :
- Resultat :

## H2 : temps asynchrone

- Question : le mode asynchrone (durees simulees fixees par la config) change-t-il
  le pic ou son jour par rapport au synchrone ?
- Comparaison : V2 complete, synchrone contre asynchrone, memes graines.
- Mesures : pic, jour du pic, jour du declin.
- Prediction :
- Resultat :

## H3 : perception imparfaite

- Question : sans compteur exact du campus (groupe + 4 contacts par jour), la
  mode monte-t-elle moins haut ou plus tard ?
- Comparaison : V2 complete contre la meme config sans le bloc `ephemere_v2.perception`
  (a creer comme copie nommee, jamais en modifiant la config V2).
- Mesures : pic, jour du pic.
- Prediction :
- Resultat :

## H4 : poids de la figure populaire

- Question : la figure populaire visible de tous accelere-t-elle l'adoption
  quand elle porte, et l'abandon quand elle enleve ?
- Comparaison : `poids_figure` 0,25 contre 0 (copie nommee de la config).
- Mesures : jour du pic ; adoption des suiveurs a regles dans les 2 jours qui
  suivent son changement d'etat.
- Prediction :
- Resultat :

## H5 : sens partage

- Question : l'indice de sens partage (part de la plus grande grappe de sens
  libres) suit-il l'adoption, la precede-t-il ou s'en detache-t-il ?
- Comparaison : series jour par jour de l'adoption et de l'indice, par run.
- Mesures : indice par jour ; ecart en jours entre le pic d'adoption et le pic de l'indice.
- Prerequis : un modele d'embedding installe (`ollama pull bge-m3`) et une
  structure retenue au seuil de silhouette (sinon, l'hypothese ne se tranche pas).
- Prediction :
- Resultat :

## H6 : abandon des pionniers

- Question : les pionniers LLM (trois variantes de personnalite) abandonnent-ils
  quand l'adoption qu'ils observent augmente, et cela differe-t-il selon la variante ?
- Comparaison : decisions des pionniers selon l'adoption observee (perception.v1.vue),
  par variante.
- Mesures : taux d'abandon par tranche d'adoption observee, par variante.
- Prediction :
- Resultat :

## H7 : fidelite des roles

- Question : chaque profil reste-t-il fidele a son role, par moteur ?
- Comparaison : profils a attente claire (refractaire variante 0, agents a regles)
  et profils ambivalents (juge LLM a l'aveugle).
- Mesures : part de decisions conformes, score du juge ; profils sous le seuil 0,7.
- Prediction :
- Resultat :

## H8 : variabilite entre graines

- Question : a condition egale, quelle dispersion d'une graine a l'autre ?
- Comparaison : min et max par condition (`agreger_v2.py`).
- Mesures : ecart max - min du pic et du jour du pic.
- Prediction :
- Resultat :
