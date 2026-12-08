# Trois protocoles soumis à la validation de M. Baroud (25 novembre 2026)

**Aucun n'est gelé, aucun n'est lancé.** Rien n'est implémenté ni lancé sans validation. Aucun ne touche à l'expérience A/E (protocole, gel, scripts ou série), et aucun ne tourne en même temps qu'elle.

| | Proposition | Question | Code à modifier | Coût |
|---|---|---|---|---|
| P-OI | [Ombres identiques](PROPOSITION_OMBRES_IDENTIQUES.md) | L'écart d'une ombre masquée dépasse-t-il le bruit d'un second tirage ? | Deux valeurs d'ombre sans masque | environ 2 h 30 (3B) ; 4 h 30 avec le 7B |
| P-SS | [`sans_souvenirs` en référence](PROPOSITION_SANS_SOUVENIRS.md) | Sans le rappel du sens, la mémoire change-t-elle la décision d'un pas ? | Aucun : l'ombre existe | environ 1 h (graine 105) |
| P-PH | [Phases d'Adam et de Yanis](PROPOSITION_PHASES_PIONNIERS.md) | L'abandon précoce d'Adam tient-il à sa phase ou à l'agent ? | Une option `--phases-pionniers` | environ 1 h 50, plus 2 min pour le test à un instant |

## Pourquoi ces trois propositions maintenant

- **P-OI.** Dans B1, la catégorie d'une ombre diffère de la décision réelle une fois sur deux. Or le test T1 montre qu'un simple second tirage, à prompt identique, change déjà la catégorie dans 28 à 38 % des cas à J02. Sans ombre identique, les écarts des ombres ne sont pas interprétables.
- **P-SS.** La mémoire est injectée, mais on n'a jamais mesuré, dans la condition de référence, si le modèle s'en sert. Le protocole A/E le reconnaît.
- **P-PH.** Dans les trois runs à pionniers en 7B, c'est toujours Adam qui abandonne le premier. Or c'est aussi toujours lui qui décide seul à J02. À la graine 101, Adam et Yanis ne diffèrent que par le prénom et la phase.

## Regroupements possibles

- P-OI et P-SS peuvent partager le même run : condition A, graine 105, ombres `sans_discours`, `sans_social`, `sans_souvenirs` et `identique_autre_graine`. Cela fait environ 1 h 15 au lieu de 3 h 30. On mesure alors le bruit de base sur la condition de référence, et non sur B1.
- La vérification à un seul instant de P-PH coûte 20 appels et peut être faite avant tout le reste.

## Décisions attendues

1. Les propositions retenues, et leurs options : 7B pour P-OI, seconde graine pour P-SS, graine 100 pour P-PH.
2. L'accord sur les deux modifications de code (P-OI et P-PH). Elles sont additives et inactives par défaut, et elles sont vérifiées par un rejeu sans appel.
3. L'ordre par rapport à la série A/E.

Une fois une proposition validée, elle reçoit un protocole gelé par empreinte avant le premier appel, comme B1 et T1/T2.
