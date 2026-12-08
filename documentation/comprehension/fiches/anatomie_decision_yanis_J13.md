# Anatomie d'une décision : Yanis, J13 (exploration 01)

**Décision étudiée :** l'événement `explo_01_regles_g100#221`, une ligne réelle du journal. Tous les chiffres ci-dessous sont **recalculés** depuis le journal et comparés à ce que le simulateur a écrit. On peut refaire le calcul :

```bash
python3 documentation/comprehension/outils/anatomie_decision.py runs/explo_01_regles_g100.jsonl yanis --graine 100
```

## La chaîne en un schéma

```mermaid
flowchart LR
    A["1. État avant J13<br/>Yanis porte le ruban<br/>atelier : 3 porteurs sur 4<br/>campus : 15 sur 20"] --> B["2. Perception<br/>groupe 3/4 = 0,75<br/>campus 15/20 = 0,75"]
    B --> C["3. Calcul<br/>0,4 × 0,75 + 0,6 × 0,75<br/>= 0,75"]
    C --> D{"4. Règle du pionnier<br/>porter si perçu &lt; seuil<br/>0,75 &lt; 0,474 ?"}
    D -->|"non"| E["5. Décision<br/>il ABANDONNE<br/>sens : ringard"]
    E --> F["6. Conséquence<br/>campus : 15 → 13 porteurs<br/>adoption 75 % → 65 %<br/>(Nora abandonne aussi)"]
```

## 1. État initial : que sait-on de Yanis avant sa décision ?

| Élément | Valeur | D'où ça vient |
|---|---|---|
| Profil, groupe | Pionnier, atelier de design | `population.v1` |
| Porte-t-il le ruban ? | Oui : il l'a repris à J11 (`#182`) | Sa décision précédente |
| Seuil personnel | **0,474** | Tiré au hasard au lancement entre 0,4 et 0,6 (`population.py`, `rng.uniform`, graine 100). **Il n'est pas écrit dans le journal** : on le retrouve en retirant la population avec la même graine |
| Rythme | Une décision tous les 2 jours (J3, J5, …, J25) | `tourner_synchrone` : les pionnières alternent |

**Ce qu'une règle ne connaît pas** : sa mémoire, le fil, les documents. Une règle v1 ne lit **qu'un seul nombre**, l'adoption perçue.

## 2. Perception : que voit-il ?

En mode synchrone, tous les agents de J13 décident sur **le même état** : celui d'après le pas de J12, quand l'adoption était de 75 % (relevé `#216`).

| | Porteurs | Part |
|---|---|---|
| Son groupe (Karim, Yanis, Adam, Nora), **lui compris** | Yanis, Adam, Nora = 3 sur 4 | 0,75 |
| Le campus entier, lui compris | 15 sur 20 | 0,75 |

Code : `Monde.taux_dans_groupe()` et `Monde.taux_adoption()`, dans `ephemere/monde.py`.

## 3. Calcul : l'adoption perçue

```
adoption perçue = 0,4 × groupe + 0,6 × campus        (Monde.adoption_percue)
                = 0,4 × 0,75 + 0,6 × 0,75
                = 0,30 + 0,45 = 0,75
```

Les poids 0,4 et 0,6 viennent de `config/tessaline.json` (`perception`) : « surtout son groupe, mais le campus compte aussi ».

**Contrôle.** Le simulateur a écrit, dans le champ `raison` de la décision : « regle a seuil, adoption percue 75% ». **Le recalcul retombe exactement sur ce chiffre**, et c'est le cas pour les 12 décisions de Yanis.

## 4. Règle : comment son seuil décide

Règle du pionnier (`regles_v1.Regles.decider`) :

```python
porte = percu < agent["seuil"]                       # il porte tant que ce n'est pas banal
cat = "cercle_creatif" if porte else "ringard"
```

0,75 < 0,474 ? **Non.** Le ruban est devenu trop banal pour lui.

**À retenir.** Le pionnier fait **l'inverse** d'un suiveur : plus il y a de porteurs, moins il veut le porter.

## 5. Décision

`decision.v1` `#221` : `porte = false`, `categorie = "ringard"`. Yanis **abandonne** le ruban.

## 6. Conséquence : ce que la décision change dans le monde

1. **L'application se fait après toutes les décisions du pas.** Les 19 décisions de J13 (`#217` à `#235` ; Adam ne décide pas ce jour-là) sont toutes prises sur l'état de J12, puis appliquées une à une (`simuler.appliquer`). Yanis ne « voit » donc pas l'abandon de Nora, qui décide au même instant pour la même raison (`#222`).
2. **L'état de Yanis change** : `porte = false`, `categorie = ringard`. Un souvenir « j'ai décidé de ne pas porter le ruban » s'ajoute à sa mémoire, qu'une règle ne lit jamais.
3. **Le relevé de J13** (`indicateurs.v1`, `#236`) est écrit juste après les décisions :
   - **porteurs : 15 → 13**. Seuls Yanis et Nora ont changé de geste ce jour-là ;
   - **adoption : 75 % → 65 %** ;
   - sens dominant `suivre_la_foule` : 50 % → 65 %. Cela ne vient pas de Yanis, mais des suiveurs dont l'adoption perçue a dépassé 60 % : ils ont changé de *sens*, pas de *geste*.
4. **Le monde change pour tous à la décision suivante.** L'atelier de design se vide : Karim, ironique du groupe, abandonne. À J15, Yanis voit son groupe à **0 sur 4** et le campus à 12 sur 20 : perception de **0,36 < 0,474**, donc **il reprend le ruban** (`#260`). La boucle recommence. C'est le cycle de 4 jours observé dans la fiche de l'exploration 01.

## Ce que cette reconstruction démontre, et ce qu'elle ne démontre pas

| Type | Énoncé |
|---|---|
| **Démontré** | La décision de Yanis à J13 découle entièrement d'un calcul déterministe : deux comptages, une moyenne pondérée, une comparaison au seuil. Le recalcul redonne le chiffre du journal pour ses 12 décisions |
| **Démontré** | Yanis se compte lui-même dans son groupe (3 sur 4) : sans cela, la perception aurait été 0,4 × 2/3 + 0,6 × 0,75 ≈ 0,72 à J13, et 0,39 au lieu de 0,42 à J3 |
| **Interprétation** | L'oscillation vient de la règle à contre-courant des pionnières, combinée au rythme d'un jour sur deux |
| **Non démontré** | Que de vrais étudiants se comportent ainsi : c'est une hypothèse de modélisation (inspirée de Granovetter, 1978, selon `regles_v1.py`), pas un résultat |

## Vérifie par toi-même

1. Dans le journal : `grep '"seq": 221,' runs/explo_01_regles_g100.jsonl`. Tu dois retrouver `"agent": "yanis"`, `"porte": false`.
2. Avec le script : refais l'anatomie de **Nora**. Son seuil est plus bas (0,432) : abandonne-t-elle aux mêmes moments que Yanis ?
3. **Question pour toi** : Adam a un seuil de 0,481, plus haut que celui de Yanis. Pourtant, il cesse d'alterner après J13. Avec le script, pour `adam`, regarde ce qu'il voit les jours où il décide (J14, J16, …). Pourquoi ne reprend-il jamais le ruban ?

---

## Complément : pourquoi Adam reste dehors (comparaison Yanis / Adam, J8 à J26)

**Reconstruit le 10 novembre** depuis le journal, avec les seuils retrouvés par `population.construire` (graine 100). Aucun run.

### Ce que les deux pionniers ont en commun, et ce qui les distingue

| | Yanis | Adam |
|---|---|---|
| Groupe | Atelier de design | **Le même** : Karim (ironique), Yanis, Adam, Nora |
| Perception un jour donné | 0,4 × porteurs de l'atelier / 4 + 0,6 × porteurs du campus / 20 | **La même formule, sur le même état : la même valeur** |
| Seuil personnel | 0,474 | 0,481 |
| Jours de décision | **Impairs** (J3, J5, …, J25) | **Pairs** (J2, J4, …, J26) |

**Pourquoi ces jours-là.** Dans `tourner_synchrone`, les pionnières reçoivent une phase selon leur rang : `phase = {aid: i % 2 …}`. L'ordre est Yanis (0), Adam (1), Nora (0). Yanis et Nora décident donc les mêmes jours, et Adam les autres.

### L'état de l'atelier jour par jour (avant les décisions du jour)

| Jour | Porteurs de l'atelier | Campus | Perception | Qui décide | Décision |
|---|---|---|---|---|---|
| J13 | 3/4 (Karim, Yanis, Nora) | 15/20 | 0,4 × 0,75 + 0,6 × 0,75 = **0,750** | Yanis (et Nora) | 0,750 ≥ 0,474 : il **quitte** |
| J14 | 1/4 (Karim) | 13/20 | 0,4 × 0,25 + 0,6 × 0,65 = **0,490** | Adam | 0,490 ≥ 0,481 : il **reste dehors** |
| J15 | 0/4 | 12/20 | 0,4 × 0 + 0,6 × 0,60 = **0,360** | Yanis (et Nora) | 0,360 < 0,474 : il **reprend** |
| J16 | 2/4 (Yanis, Nora) | 14/20 | 0,4 × 0,50 + 0,6 × 0,70 = **0,620** | Adam | 0,620 ≥ 0,481 : il **reste dehors** |
| J17 | 3/4 (Karim, Yanis, Nora) | 15/20 | **0,750** | Yanis | Il quitte : le cycle recommence |

Les lignes J17 à J20, J21 à J24 et J25 à J26 sont **identiques** à J13 à J16 (vérifié jusqu'à J26).

### Explication

**Observation.** L'atelier repasse, tous les 4 jours, par quatre états : 0,75 → 0,49 → 0,36 → 0,62.

**Mécanisme démontré par le tableau.**
- **Yanis ne voit que les jours impairs**, donc les états 0,75 et 0,36. L'un est au-dessus de son seuil, l'autre en dessous : il **alterne**.
- **Adam ne voit que les jours pairs**, donc les états 0,49 et 0,62. **Les deux sont au-dessus de son seuil** (0,481) : il **ne revient jamais**.
- **Ce n'est pas son seuil qui le distingue de Yanis** (il est même un peu plus haut). **C'est son calendrier** : il décide toujours le lendemain d'un mouvement des deux autres pionnières.

**D'où viennent 49 % et 62 %.**
- **J14, 0,49 : le lendemain d'un départ.** Yanis et Nora viennent de quitter. Karim, l'ironique de l'atelier, porte encore : il a décidé à J13 en voyant 0,75, et un ironique porte dès 0,5.
- **J16, 0,62 : le lendemain d'un retour.** Yanis et Nora viennent de reprendre le ruban (ils ont vu 0/4 à J15), alors que Karim l'a quitté (il a vu 0,36 à J15).

**À quel point c'est fragile.** À J14, Adam est au-dessus de son seuil de **0,009 seulement**. Avec un seuil à 0,49 ou plus, il aurait repris le ruban ce jour-là, et la dynamique de l'atelier aurait été différente. C'est une hypothèse, non testée ; on pourrait la vérifier sans modèle, mais il faudrait modifier un seuil, donc toucher au monde.

### Un détail du code découvert en chemin

**Le seuil personnel tiré pour Karim (0,633) ne sert pas.** La règle de l'ironique compare l'adoption perçue au seuil **commun** `seuil_banalite = 0,5` de la classe `Regles`, pas au seuil de l'agent (`regles_v1.py`). Seuls les pionniers et les suiveurs (et la figure populaire) utilisent leur seuil personnel. C'est une observation sur le code, pas une anomalie démontrée : il faudrait savoir si c'est voulu.
