# Proposition P-PH : échanger les phases de décision d'Adam et de Yanis

**Statut : proposition, rédigée le 25 novembre 2026. NON GELÉE, NON LANCÉE.** Elle attend la validation de M. Baroud. Aucun code n'est modifié tant qu'elle n'est pas validée.

## 1. Le constat

En mode synchrone, les pionniers se relaient : un sur deux réévalue à chaque pas. Leur phase vient de leur **ordre dans la population** ([simuler.py:266-267](../simuler.py#L266-L267)) :
- Yanis et Nora ont la phase 0 et décident à J03, J05, J07, etc. ;
- Adam a la phase 1 : il **décide seul à J02**, puis à J04, J06, etc.

Dans les trois runs où les pionniers sont en 7B, **Adam est toujours le premier à abandonner** :

| Run | Adam (décide à J02) | Yanis (décide à J03) | Nora (décide à J03) |
|---|---|---|---|
| 02 : 7B, graine 100 | abandonne à **J02** | ne l'abandonne jamais | abandonne à J05 |
| 04 : 7B, graine 101 | abandonne à **J04** | abandonne à J21 | abandonne à J15 |
| 05 : mixte, graine 100, pionniers en 7B | abandonne à **J02** | abandonne à J05 | abandonne à J07 |
| 03 : 3B, graine 100 | ne l'abandonne jamais | ne l'abandonne jamais | ne l'abandonne jamais |
| 06 (B1) : 3B, graine 101 | ne l'abandonne jamais | ne l'abandonne jamais | abandonne à J15, revient à J19 |

**Ce qui rend la graine 101 utile :** les trois pionniers y ont **la même personnalité** et le même groupe. Entre Adam et Yanis, seuls diffèrent le prénom et la phase. À la graine 100, Yanis a une personnalité à part (« Tu as lancé ce ruban avec une amie de l'atelier »).

## 2. Question et hypothèse

**Question :** l'abandon précoce d'Adam tient-il à sa **phase**, c'est-à-dire au fait de décider seul et le premier, sur « 3 sur 20, trop tôt pour le dire » ? Ou bien tient-il à **l'agent** ?

**H-PH :** à la graine 101, en 7B, si l'on échange les phases d'Adam et de Yanis, c'est **Yanis** qui abandonne le premier, et l'abandon d'Adam est retardé.

## 3. Conception

**Modification de code nécessaire :** une option `--phases-pionniers`, par exemple `--phases-pionniers yanis=1,adam=0`, qui remplace la phase tirée de l'ordre de la population.
- Par défaut, rien ne change.
- Ni le gabarit, ni les graines d'appel, ni la population ne changent.
- La phase est écrite dans l'en-tête du run.
- **L'expérience A/E n'est pas touchée**, puisqu'elle n'utilise pas cette option. On le vérifierait par un rejeu sans appel.

**Runs proposés (7B, `--tout-grand`) :**

| Run | Graine | Phases | Rôle |
|---|---|---|---|
| PH-101-échange | 101 | Yanis = 1, Adam = 0 | **condition principale** : personnalités identiques |
| PH-101-témoin | 101 | par défaut | refait le run 04, pour mesurer la dérive depuis le 10 novembre (non-déterminisme, version d'Ollama) |
| PH-100-échange (option) | 100 | Yanis = 1, Adam = 0 | personnalités différentes : le résultat mêle phase et personnalité |

**Une vérification à un seul instant, peu coûteuse et sans run :** on donne au 7B le prompt d'Adam à J02 du run 04 en remplaçant seulement le prénom par « Yanis », sur 20 graines, comme pour T1 et T2. Ce test sépare l'effet du prénom de celui de la situation, pour la décision de J02 seulement.

## 4. Mesures, fixées d'avance

1. Pour chaque pionnier : le jour de la première décision, le jour du premier abandon et l'état à J26.
2. **Lecture de H-PH, pour PH-101-échange :**
   - **appuyée** si Yanis abandonne avant Adam et que le premier abandon d'Adam est plus tardif qu'en PH-101-témoin ;
   - **contraire** si Adam abandonne encore le premier ;
   - **non tranchée** sinon.
3. Les trajectoires d'adoption et de sens, comparées entre l'échange et le témoin.
4. **Contrôle de dérive :** la part des décisions identiques entre PH-101-témoin et le run 04. X0 donnait 92 %, et la reproduction de T1 et T2 a donné 36 sur 36 à un seul instant.

## 5. Coût

- Un run 7B dure environ 53 min (run 04).
- Avec les deux runs principaux, cela fait environ **1 h 50**, et environ 2 h 40 avec l'option de la graine 100.
- La vérification à un seul instant demande 20 appels, environ 2 min.
- Ces runs ne tournent jamais en même temps que la série A/E.

## 6. Limites

- **Un run par condition.** La lecture est qualitative, sur une trajectoire.
- **En 7B, personne n'adopte.** On étudie donc le rythme de l'extinction, pas l'émergence. En 3B, les pionniers gardent le ruban : l'échange n'y aurait probablement rien à montrer, et ce n'est pas proposé.
- **Le prénom reste un facteur possible.** La vérification à un seul instant en mesure une partie.

## 7. À valider par M. Baroud

1. L'ajout de l'option `--phases-pionniers`.
2. Les runs : les deux principaux, et éventuellement celui de la graine 100.
3. La vérification à un seul instant, qui peut être faite avant tout run.
