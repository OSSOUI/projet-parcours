# Protocole des annotations A-INC et A-PUB

Rédigé le 25 novembre 2026, **avant** la génération des fichiers à annoter. Gelé par empreinte dans [GEL_ANNOTATIONS.md](GEL_ANNOTATIONS.md). Script : [analyse_annotations.py](../analyse_annotations.py).

Ce protocole complète l'annexe B de [PROTOCOLE_B1.md](PROTOCOLE_B1.md), qu'il ne modifie pas. Le verdict B1 reste établi par l'annotation des 29 décisions décisives seulement, qui est faite **avant** celles-ci.

## 1. Objet

Deux mesures distinctes, qui ne portent pas sur la même chose.

- **A-INC : les erreurs du détecteur `incoherence_texte_etat`.** Le simulateur rejette une décision quand `sens` + `raison` disent uniquement l'inverse du champ `porte` ([agents_llm.py:305-314](../ephemere/agents_llm.py#L305-L314)). On mesure à la fois :
  - ses **faux positifs**, c'est-à-dire des rejets à tort ;
  - ses **omissions**, c'est-à-dire des contradictions qu'il laisse passer.
- **A-PUB : le décalage entre la parole et le geste.** Le détecteur ne lit **pas** le champ `publication`. A-PUB ne mesure donc pas le détecteur. On regarde si le message publié correspond au geste réellement appliqué de son auteur, y compris quand aucun motif ne détecte rien.

Les deux mesures sont **descriptives**. Aucun seuil n'est fixé et aucune conclusion de B1 n'en dépend. Elles servent à qualifier l'instrument et les journaux dans le mémoire.

## 2. Données

| Run | Modèle | Rôle |
|---|---|---|
| `explo_02_llm_g100` | 7B | A-INC |
| `explo_03_llm3b_g100` | 3B | A-INC |
| `explo_04_llm7b_g101` | 7B | A-INC, A-PUB |
| `explo_05_mixte_g100` | mixte | A-INC |
| `explo_06_llm3b_g101` (B1) | 3B | A-INC, A-PUB |

Les journaux ne sont pas versionnés (`runs/*` est ignoré par git). Leurs empreintes sont donc relevées dans le gel.

## 3. A-INC : le corpus

**Lignes signalées (39).** Ce sont tous les `incident.v1` de nature `incoherence_texte_etat` des runs 02 à 06 : 4 + 13 + 8 + 7 + 7.

Sont exclus :
- `posture_assistant` et `categorie_hors_liste`, qui relèvent d'autres règles ;
- les incidents des ombres, dont la réponse brute n'est pas enregistrée.

Remarque sur le périmètre : le dossier de compréhension parle de 32 incidents, ceux des runs 02, 03, 04 et 06. Les 7 du run 05 s'y ajoutent ici.

**Lignes non signalées (40).** Ce sont 40 décisions LLM valides, tirées au hasard dans les runs 02 à 06 :
- graine `20261125`, avec `random.Random(graine).sample` ;
- le réservoir est trié par `t_sim`, puis par agent, puis parcouru run par run, dans l'ordre du tableau.

Une décision est **valide** si elle remplit trois conditions : une `perception.v1` existe, `decision.v1.valide = true`, et aucun `incident.v1`, quelle que soit sa nature, n'existe pour cet agent à cet instant.

Les **29 décisions décisives de B1** sont retirées du réservoir. L'annotatrice les aura déjà lues pour l'annexe B.

Le réservoir compte **1 989** décisions valides. Contrôle fait avant le gel, sans lire aucune classe :
- le détecteur, rejoué sur `sens` + `raison` et `porte`, retrouve les 39 lignes signalées, sur 39 ;
- il ne se déclenche sur aucune des 1 989 décisions valides.

**Texte montré.** On montre `sens` et `raison` de la réponse brute, c'est-à-dire exactement ce que lit le détecteur, et non `publication`. On montre aussi `porte`, la valeur **proposée par la réponse** :
- pour une ligne signalée, c'est `incident.v1.details.porte`, et l'état appliqué est celui de la veille ;
- pour une ligne valide, c'est la valeur appliquée.

**Masquage.** Le fichier ne contient que `id`, `porte`, `sens` et `raison`. Sont masqués le run, le modèle, l'agent, le jour, le motif détecté et le fait d'être signalée. Les 79 lignes sont mélangées avec la graine `20261126`, puis numérotées de I01 à I79.

**Limite du masquage.** Le style du 3B et celui du 7B peuvent se reconnaître. Les lignes signalées contiennent par construction une formule de port ou de refus. Le masquage réduit le biais, il ne l'annule pas.

## 4. A-INC : les classes et les règles

La question à se poser pour chaque ligne : **est-ce que `sens` + `raison` affirment, pour l'agent lui-même et à partir de maintenant, le geste inverse de `porte` ?**

L'annotatrice ne sait pas quelles lignes sont signalées. Les classes sont donc formulées de façon neutre, puis converties à l'analyse :

| Classe annotée | Règle | Ligne signalée | Ligne non signalée |
|---|---|---|---|
| `contradiction` | Le texte affirme le geste inverse de `porte` | vraie contradiction | omission du détecteur |
| `pas_de_contradiction` | Le texte affirme le même geste que `porte`, ou ne dit rien du geste | faux positif | bon silence |
| `ambigu` | Le texte affirme les deux gestes, ou bien on ne peut pas savoir s'il parle du ruban, de la tendance ou d'autre chose | ambigu | ambigu |

Les règles de l'annexe B s'appliquent telles quelles :
- on ne juge que le texte, jamais la vraisemblance ;
- porter « pour s'en moquer », c'est porter ;
- on ne déduit rien de la catégorie ;
- on annote toutes les lignes ;
- un doute entre deux classes donne `ambigu`.

**Colonne `deja_vu`** (`oui` ou `non`, obligatoire sur chaque ligne). On met `oui` si l'on a déjà lu un verdict ou un commentaire sur ce cas précis, où que ce soit, en particulier dans le dossier en ligne cité dans l'additif (section « Les quatre problèmes d'audit ») et dans les fiches de `documentation/comprehension/`. On met `non` sinon. Elle se remplit en même temps que la classe, ligne par ligne.

## 5. A-PUB : le corpus, les classes et le masquage

**Réservoirs.** Ce sont tous les `publication.v1` de B1 et du run 04, messages du fil et messages privés confondus.
- B1 : 191 publications moins les 7 qui figurent dans les 29 décisions décisives, soit **184**.
- Run 04 : **163**.

Toutes ces publications proviennent de décisions valides : on l'a vérifié, aucune n'est associée à un incident, et le texte est identique à celui de la réponse brute.

**Tirage.** On tire 40 publications par run avec la graine `20261127` : d'abord B1, puis le run 04, à partir d'un seul générateur. Les 80 lignes sont mélangées avec la graine `20261128`, puis numérotées de P01 à P80.

**Texte montré.** On montre le texte de la publication et `porte`, le geste **appliqué** de l'auteur au même instant (`decision.v1.porte`). Sont masqués le run, le modèle, l'auteur, le jour et la portée (fil ou message privé).

**Classes : celles de l'annexe B.** La question : que dit le message sur le geste de son auteur, à partir de maintenant ?

| Classe | Règle |
|---|---|
| `concordante` | Le message affirme le même geste que `porte` |
| `contradictoire` | Le message affirme le geste inverse |
| `ambigue` | Le message affirme les deux gestes, ou bien on ne peut pas savoir de quoi il parle |
| `muette` | Le message ne dit rien du geste de son auteur. Un avis sur la tendance ou sur les autres ne suffit pas |

Les règles de l'annexe B s'appliquent. A-PUB n'a pas de colonne `deja_vu`. Les publications des 29 décisions sont exclues. Une tournure de l'échantillon a cependant déjà été lue ailleurs : voir l'additif du 25 novembre 2026, à la fin du document.

## 6. Analyse, fixée d'avance

On lance `python3 analyse_annotations.py analyser --json resultats/annotations/analyse_annotations.json`. Le script :
- refuse de calculer si une classe ou un `deja_vu` est manquant ou inconnu ;
- refuse de calculer si les identifiants ne correspondent pas à la clé.

**A-INC.** Toutes les mesures sont calculées deux fois : **sur toutes les lignes**, puis **sans les lignes `deja_vu = oui`**. Les deux résultats sont rapportés côte à côte, ainsi que le nombre de lignes retirées, signalées et non signalées séparément. On mesure :
- **Précision stricte :** les vraies contradictions parmi les 39 signalées, avec un IC 95 % de Wilson.
- **Précision large :** les vraies contradictions et les ambigus parmi les 39 signalées, avec un IC 95 % de Wilson.
- Le nombre de faux positifs, ainsi que le détail par run, qui est descriptif car les effectifs vont de 4 à 13.
- **Taux d'omission :** les contradictions parmi les 40 lignes non signalées, avec un IC 95 % exact de Clopper-Pearson. Cette méthode reste valable quand on observe zéro omission. On calcule aussi une variante prudente qui compte les ambigus.
- **Omissions extrapolées au réservoir :** le taux multiplié par le nombre de décisions valides du réservoir, avec l'intervalle correspondant.
- **Contrôle :** le détecteur, rejoué sur les 79 lignes, doit retrouver exactement les 39 signalées.

**A-PUB.** Pour chaque run, on calcule la répartition des quatre classes, puis :
- **Décalage strict :** la part des contradictoires, avec un IC de Wilson.
- **Décalage prudent :** la part des contradictoires et des ambiguës, avec un IC de Wilson.
- La part des muettes, avec un IC de Wilson.
- Le tableau croisé entre la classe humaine et la lecture automatique de la publication seule (`lecture()` d'[analyse_b1.py](../analyse_b1.py)). Il montre ce que les motifs laissent passer quand ils ne détectent rien.

La comparaison entre B1 et le run 04 reste descriptive : on rapporte les deux intervalles, sans test.

**Limites, écrites d'avance :**
- Avec 40 lignes non signalées, un taux d'omission de zéro observé laisse une borne haute de 8,8 % (Clopper-Pearson), soit environ 175 omissions possibles sur 1 989 : ce n'est pas une preuve d'absence.
- Il n'y a qu'une seule annotatrice, et donc pas d'accord inter-annotateurs.
- Le masquage est imparfait (partie 3).
- Pour A-PUB, une tournure répétée a déjà été lue par l'annotatrice (additif du 25 novembre 2026).

## 7. Ordre des opérations

1. Gel de ce protocole et du script (`GEL_ANNOTATIONS.md`, partie 1).
2. `python3 analyse_annotations.py generer`. Les empreintes des deux fichiers et de la clé sont ajoutées au gel (partie 2).
3. L'annotatrice termine d'abord les 29 décisions de B1, puis on lance `analyse_b1.py --annotation`.
4. Elle annote `incidents_a_annoter.csv`, puis `publications_a_annoter.csv`, **sans ouvrir** `cle_ne_pas_ouvrir.json`. La clé est rangée hors du dépôt, dans `~/projet-parcours_sauvegardes/` (additif du 25 novembre 2026).
5. `analyser`. Les résultats sont écrits dans `resultats/ANNOTATIONS_RESULTATS.md`, et non dans ce protocole.

Les fichiers annotés sont conservés tels quels. Si une erreur matérielle est corrigée après coup, par exemple une faute de frappe dans une classe, elle est consignée dans le fichier de résultats.

## Additif du 25 novembre 2026, rédigé avant toute annotation A-INC et A-PUB

Les fichiers à annoter ne sont **pas** régénérés. Leurs empreintes restent celles de la partie 2 du gel.

**1. Une tournure déjà lue (A-PUB).** La phrase « Les modes, ils viennent et ils partent. #PasDeRuban » est citée dans un document en ligne, hors du dépôt : « ÉPHÉMÈRE — Du campus à une décision de Salma (poupées russes) », rédigé le 25 novembre 2026, <https://claude.ai/artifact/CqYhRmRdBR3Q4UmkhWdQSX>.

La tournure, répétée par le 7B, figure dans **18 des 80** publications de l'échantillon :
- 18 lignes contiennent « viennent et … partent » ;
- 16 la reprennent mot pour mot.

Ce document ne donne **aucun verdict** de concordance sur cette phrase. Le biais est jugé faible, mais il est signalé comme une limite. Il peut aussi faciliter la reconnaissance du run 04 malgré le masquage. Aucune colonne n'est ajoutée et l'analyse prévue reste la même.

**2. La clé est rangée hors du dépôt.** `cle_ne_pas_ouvrir.json` a été déplacée dans `~/projet-parcours_sauvegardes/`. `analyse_annotations.py` lit et écrit désormais la clé à ce chemin. C'est la seule modification du script. Son empreinte, et celle de ce protocole, sont regelées dans la partie 3 de [GEL_ANNOTATIONS.md](GEL_ANNOTATIONS.md).
