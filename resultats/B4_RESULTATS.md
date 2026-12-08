# B4 : les échanges qui précèdent une variation marquée de l'indicateur (2 décembre 2026)

**Aucun appel au modèle.** Le script `b4_echanges.py` relit les journaux existants qui ont des ombres : les 5 runs de référence (`exp_reference_llm_reference_01` à `05`, graines 100 à 104) et B1 (`explo_06_llm3b_g101`). Les sorties sont dans `resultats/b4/`.

```bash
python3 b4_echanges.py
```

## Méthode

1. **L'indicateur.** C'est l'accord exprimé des agents LLM à chaque relevé, lu exactement comme dans `emergence.py`, en six sens et en lecture regroupée.
2. **Les variations marquées.** Pour chaque run et chaque lecture, on retient les 3 plus fortes variations d'un relevé au suivant.
3. **Les bascules.** Ce sont les agents LLM qui changent de sens dans ce pas, vers le sens dominant si l'accord monte.
4. **Pour chaque bascule :**
   - ce que l'agent a lu (`perception.v1` : fil, échanges en mémoire, adoption vue) ;
   - le sens qu'exprimait l'auteur de chaque message à ce moment-là ;
   - la décision de ses deux ombres. Elles sont posées au même instant, avec **la même graine**, mais avec un masque : `sans_discours` retire le fil et les échanges, `sans_social` retire aussi l'adoption vue.
5. **La classification d'une bascule :**

| Lecture | Ce que font les ombres | Interprétation |
|---|---|---|
| **discours** | `sans_discours` ne donne pas le nouveau sens | Sans les messages, le même tirage ne bascule pas |
| **adoption** | `sans_discours` bascule, `sans_social` non | C'est l'adoption vue qui compte, pas les messages |
| **propre** | les deux ombres basculent | Le social n'était pas nécessaire |
| **ombre_hs** | une ombre est en incident | Non classée |

## Cas 1 : un seul message suffit (run 03, graine 102, jour 4 → 5)

**L'accord exprimé passe de 45 % à 82 % (+36 points) en un pas**, vers « ironie ». C'est la plus forte hausse des 6 runs.

La veille au soir, Sofia (ironique, 3B) publie sur le campus :

> « Le ruban est de retour. Une fois de plus, je choisis de détourner cette mode pour marquer mon opinion. C'est de l'ironie quoi, c'est de l'ironie ! »

C'est **le seul message nouveau** que lisent les quatre agents qui basculent :

| Agent | Profil, modèle | Avant → après | Ombre sans discours | Ombre sans social | Lecture |
|---|---|---|---|---|---|
| Ines | figure populaire, 7B | tendance → **ironie** | suivre la foule | suivre la foule | discours |
| Théo | réfractaire, 3B | aucun sens → **ironie** | suivre la foule | suivre la foule | discours |
| Ayoub | suiveur, 3B | (incident) → **ironie** | suivre la foule | tendance | discours |
| Ilyas | suiveur, 3B | suivre la foule → **ironie** | suivre la foule | incident | non classée |

Ce qu'on peut argumenter :
- **Les quatre ont lu le même message, et lui seul.** Leur adoption vue est la même pour tous (« 10 étudiants sur 20, en hausse »).
- **Sans ce message, avec la même graine, aucune des trois ombres classables ne choisit « ironie ».** Toutes restent sur « suivre la foule » ou « tendance ».
- **Le message change surtout l'étiquette, moins la croyance.** Les phrases de sens des agents ne parlent pas vraiment d'ironie. Ayoub écrit : « je choisis de ne pas porter le ruban pour ne pas me précipiter » et classe pourtant ce sens en « ironie ». Le mot martelé par Sofia (« c'est de l'ironie ! ») est repris comme **catégorie**, pas comme raisonnement. C'est une **contamination lexicale** plus qu'une conversion. Pour B1 (« ce que le ruban veut dire »), cela doit être dit : une partie de l'accord mesuré est un accord sur le **mot**.

## Cas 2 : un fil unanime (run 05, graine 104, jour 12 → 13)

**L'accord exprimé passe de 46 % à 77 % (+31 points)**, vers « ironie ». Les quatre messages nouveaux du fil viennent tous d'agents qui expriment « ironie » (Léa, Sofia, Hiba, Maya), par exemple :

> Léa : « J'ai décidé de porter le ruban aujourd'hui. J'apprécie toujours cette ironie. »
> Maya : « J'ai décidé d'imiter Omar aujourd'hui. J'aime montrer mon ironie face à cette mode devenant inutile. »

| Agent | Profil, modèle | Avant → après | Ombre sans discours | Ombre sans social | Lecture |
|---|---|---|---|---|---|
| Ines | figure populaire, 7B | tendance → **ironie** | aucun sens | aucun sens | discours |
| Imane | réfractaire, 3B | suivre la foule → **ironie** | suivre la foule | suivre la foule | discours |
| Rayan | suiveur, 3B | suivre la foule → **ironie** | tendance | tendance | discours |
| Karim | ironique, 3B | suivre la foule → **ironie** | ironie | ironie | propre |

Ce qu'on peut argumenter :
- **Trois bascules sur quatre n'ont pas lieu sans le fil.** La quatrième est celle de Karim, dont le profil *est* ironique : il revient à son sens sans avoir besoin des autres. C'est cohérent avec A3.
- **La mémoire joue aussi.** Imane a en mémoire un échange de Sofia (jour 11) et un d'Adam (jour 6). Rayan en a un de Hiba (jour 9). Mais l'ombre `sans_discours` retire à la fois le fil et ces échanges : on ne peut pas séparer le rôle du fil du jour et celui des souvenirs d'échange. C'est exactement ce que mesurerait l'ombre `sans_souvenirs` proposée à M. Baroud.

## Les sauts sont-ils particuliers ? Comparaison avec toutes les bascules

Une ombre est **un seul tirage**. Même sans aucun effet des messages, elle peut ne pas reproduire la bascule. Il faut donc comparer à toutes les bascules du run, quel que soit le pas :

| 6 runs, bascules classables | Six sens | Regroupé |
|---|---|---|
| Toutes les bascules | discours 270 / 478 (56 %) | 166 / 302 (55 %) |
| Bascules des sauts **vers le haut** | **18 / 24 (75 %)** | **21 / 30 (70 %)** |
| Bascules des sauts vers le bas | 19 / 33 (58 %) | 10 / 19 (53 %) |

- **Les hausses marquées sont un peu plus « portées par le discours » que la moyenne** (test exact de Fisher unilatéral : p = 0,045 en six sens, 0,059 en regroupé).
- **Ce n'est pas une preuve.** Les sauts ont été choisis après coup, les effectifs sont petits et le seuil est à peine atteint. On le présente comme une **indication cohérente** avec les deux cas.
- **Les baisses ne se distinguent pas** : elles ne sont pas davantage expliquées par le discours que n'importe quelle bascule.
- **Plus de la moitié de toutes les bascules dépendent du discours.** Cela rejoint l'écart réel − ombre d'`emergence.py`, mais au niveau de la décision individuelle.

## Limites

- **Une ombre = un tirage.** Pour un agent 3B, le bruit de retirage est élevé (44 % de changement de sens à prompt identique, T1). La même graine réduit ce bruit sans l'annuler, puisque le prompt change. C'est pourquoi les cas présentés reposent sur **plusieurs agents qui basculent ensemble après le même message**, et pas sur un agent isolé.
- **Les ombres n'agissent pas sur le monde.** Elles disent ce qu'*un* agent aurait décidé sans les messages, pas ce que serait devenu le run entier.
- **Le sens « ironie » des cas 1 et 2 est en partie lexical** (voir le cas 1).
- **Les conversations privées** (`replique.v1`) sont absentes de ces runs : elles sont désactivées par défaut.

## Pour la soutenance

Montrer le cas 1 dans Godot en rejeu (`pont.py --rejeu runs/exp_reference_llm_reference_03.jsonl`) :
1. arrêter au jour 4 ;
2. afficher le message de Sofia ;
3. passer au jour 5 et montrer le saut de la barre de répartition ;
4. ouvrir l'inspection d'Ines ou de Théo ;
5. finir sur le tableau des ombres.
