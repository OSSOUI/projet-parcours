# Proposition P-OI : des ombres identiques, pour mesurer le bruit de base des ombres

**Statut : proposition, rédigée le 25 novembre 2026. NON GELÉE, NON LANCÉE.** Elle attend la validation de M. Baroud. Aucun code n'est modifié tant qu'elle n'est pas validée.

## 1. Le problème

Une ombre repose la décision d'un agent au même instant, avec une partie du prompt masquée. On compare ensuite sa réponse à la décision réelle ([agents_llm.py:555-575](../ephemere/agents_llm.py#L555-L575)).

Dans B1, la **catégorie** de l'ombre diffère de celle de la décision réelle une fois sur deux. Elle est identique dans 54,6 % des cas pour `sans_discours` et 51,6 % pour `sans_social` ([B1_RESULTATS.md](B1_RESULTATS.md), partie 8). On ne sait pas quelle part de cet écart vient du masque, et quelle part viendrait de **n'importe quel second tirage**.

Deux faits mesurés précisent le problème :
- **Une ombre réutilise la graine de la décision réelle** (clé `decision:<agent>:<t>`). À prompt identique et graine identique, la réponse est identique au caractère près : 36 sur 36 dans T1 et T2 ([T1_T2_RESULTATS.md](T1_T2_RESULTATS.md)). Mais dès qu'un seul mot du prompt change, la même graine produit un tirage différent. L'écart d'une ombre mêle donc l'effet du masque et un nouveau tirage.
- **Le bruit de rééchantillonnage est élevé, au moins à J02.** Dans T1, avec le même prompt et une autre graine, le tirage garde le geste et la catégorie de la graine d'origine dans les proportions suivantes :

| | Même geste | Même catégorie | Tirages |
|---|---|---|---|
| 3B | 71,2 % | 61,6 % | 146 |
| 7B | 100 % | 72,7 % | 165 |

Pour la catégorie, ce bruit est du même ordre que l'écart attribué aux masques dans B1. Mais J02 est le jour le plus incertain. Ces chiffres ne valent donc pas pour tout un run : il faut une mesure sur tout le run.

## 2. Question et hypothèse

**Question :** l'écart entre une ombre masquée et la décision réelle dépasse-t-il celui d'une ombre **non masquée**, tirée avec une autre graine ?

**H-OI :** pour la catégorie, l'accord entre l'ombre `sans_social` et la décision réelle n'est pas inférieur à celui de l'ombre identique avec une autre graine. Autrement dit, l'écart de catégorie observé dans B1 relève du bruit. Cette hypothèse est formulée pour pouvoir être **réfutée**.

## 3. Conception

**Deux nouvelles ombres, sans aucun masque :**

| Ombre | Prompt | Graine | Ce qu'elle mesure |
|---|---|---|---|
| `identique` | celui de la décision réelle | la même (`decision:<agent>:<t>`) | le plancher de déterminisme. Attendu : environ 100 % d'accord |
| `identique_autre_graine` | celui de la décision réelle | une autre (`ombre:<agent>:<t>`) | le bruit d'un second tirage, sans rien masquer |

**Run proposé :** la configuration de B1, rejouée avec ces deux ombres **en plus** des deux masques existants.
- Commande : `--graine 101 --config config/explo_03_tout_petit.json --ombres sans_discours sans_social identique identique_autre_graine`.
- Les graines des décisions réelles ne changent pas. La trajectoire devrait donc reproduire celle de B1, ce qui sera vérifié décision par décision.
- **Option à valider :** la même chose sur la population du run 04 en 7B (`--tout-grand`), où le bruit sur le geste semble nul.

**Modification de code nécessaire, minimale :**
- ajouter `identique` et `identique_autre_graine` à `MASQUES` ;
- dans `ombre()`, ne rien masquer pour ces deux valeurs, et utiliser la clé `ombre:<agent>:<t>` pour la seconde.

Ni le gabarit ni l'empreinte du prompt (`ceb1fc47a4f9`) ne changent. Les options par défaut sont inchangées. **L'expérience A/E n'est pas touchée** : ses commandes ne demandent pas ces ombres. On le vérifierait par un rejeu sans appel, avant tout lancement.

## 4. Mesures, fixées d'avance

Elles portent sur les paires où l'ombre et la décision réelle sont toutes deux valides.
1. Accord sur le geste et sur la catégorie, pour chacune des quatre ombres.
2. **Écart principal :** l'accord de catégorie de `sans_social` moins celui d'`identique_autre_graine`, puis la même chose pour `sans_discours`. On calcule un IC 95 % par bootstrap sur les agents (10 000 tirages), parce que les décisions d'un même agent ne sont pas indépendantes.
3. **Lecture :**
   - si l'IC est entièrement sous 0, le masque a un effet au-delà du bruit ;
   - sinon, l'écart de catégorie dû au masque ne se distingue pas du bruit d'un second tirage.

   On fait la même chose pour le geste.
4. **Contrôle :** l'accord d'`identique` avec la décision réelle, attendu proche de 100 %. Les décisions réelles du run sont comparées à celles de B1.

## 5. Coût

- B1 faisait 1 386 appels : 462 décisions et 2 ombres par décision, en 94 min.
- Avec 4 ombres : 462 × 5 = **2 310 appels, soit environ 2 h 30 en 3B.**
- Avec l'option 7B en plus : environ 4 h 30.
- Le run ne tourne **jamais en même temps** que la série A/E.

## 6. Limites

- Une ombre reste un contrefactuel d'un seul pas.
- Un seul run par configuration.
- `identique_autre_graine` mesure le bruit d'un **second tirage**. Ce n'est pas tout à fait le bruit d'un **prompt légèrement différent** à graine égale, qui est le cas des ombres masquées. On pourrait ajouter une ombre « placebo », qui change un détail neutre du prompt, mais la proposition s'en tient à ces deux ombres pour rester simple.

## 7. À valider par M. Baroud

1. Le principe des deux ombres identiques, et la modification de code.
2. La configuration : B1 seule, ou B1 et le 7B.
3. Le regroupement éventuel avec la proposition P-SS (`sans_souvenirs`) dans un même run, pour diviser le coût.
