# Mini-protocole T1 et T2 : séparer le modèle et le monde, sur un seul instant de décision

Rédigé le 25 novembre 2026, **avant le premier appel**. Gelé par [GEL_T1_T2.md](GEL_T1_T2.md). Script : [test_t1_t2.py](../test_t1_t2.py).

Ce test ne touche ni au simulateur ni au protocole A/E. Il importe tels quels `ClientLLM`, `SYSTEME` et `detecter_derive`. Les prompts sont refabriqués par [reconstituer_prompt.py](../documentation/comprehension/outils/reconstituer_prompt.py), à partir des journaux `explo_06_llm3b_g101` (B1) et `explo_04_llm7b_g101` (run 04).

## 1. Questions et hypothèses

- **T1, le modèle.** À prompt identique, le 3B met-il `porte = true` plus souvent que le 7B ?
  - Prompts : ceux de J02 des **17 non-porteurs** du départ. Ils sont identiques entre B1 et le run 04, 17 sur 17, ce qui a été vérifié par égalité des textes reconstitués.
  - **H-T1 :** la part de `porte = true` est plus élevée avec le 3B qu'avec le 7B.
- **T2, le monde.** À modèle fixé, le prompt de Salma à J03 dans B1 fait-il adopter plus souvent que celui du run 04 ?
  - Le prompt de B1 affiche « 6 étudiants sur 20, en hausse » et contient 4 messages.
  - Celui du run 04 affiche « 3 sur 20, stable » et contient 1 message.
  - **H-T2 :** pour chaque modèle, la part de `porte = true` est plus élevée avec le prompt de B1.

## 2. Plan d'appels (458)

| Test | Cas | Modèles | Graines par cas | Appels |
|---|---|---|---|---|
| T1 | 17 prompts de J02 | 3B et 7B | 10 nouvelles et 1 d'origine | 17 × 2 × 11 = 374 |
| T2 | 2 prompts de Salma à J03 (B1, run 04) | 3B et 7B | 20 nouvelles et 1 d'origine | 2 × 2 × 21 = 84 |

**Graines d'appel :** `int(sha256("101:<clé>")[:8], 16)`, comme dans le simulateur (`ClientLLM.graine_appel`).
- **Graine d'origine :** clé `decision:<agent>:<t_sim>`, la graine de la décision du run, qui est la même pour les deux runs.
- **Nouvelles graines :** clés `test_t1:<agent>:1440:<k>` et `test_t2:salma:2880:<k>`, avec k = 1 à 10 ou 1 à 20. Ce sont les mêmes clés pour les deux modèles, donc des tirages appariés.

**Paramètres identiques aux runs :**
- `qwen2.5:3b`, empreinte `357c53fb659c`, et `qwen2.5:7b`, empreinte `845dbda0ea48`, en Q4_K_M ;
- température 0,9, `response_format = json_object`, sans schéma, `pause = 0` ;
- même prompt système et même consigne, reconstituée.

L'ordre des appels est fixe : tout le 3B, puis tout le 7B. Si une empreinte diffère au lancement, le script s'arrête.

**Écart connu avant le premier appel :** Ollama est en **0.40.17**, alors que les runs ont tourné en **0.40.16**. Les poids des modèles sont les mêmes, car les empreintes sont identiques. La graine d'origine sert de contrôle : elle dira si la mise à jour change les réponses.

## 3. Enregistrement

Chaque appel ajoute une ligne à `resultats/t1_t2/reponses.jsonl`. Une ligne contient :
- le test, le cas, l'agent, le modèle, k, la clé et la graine ;
- la version d'Ollama, l'empreinte et la température ;
- la **réponse brute** complète ;
- `porte` et `categorie` ;
- l'incident selon `detecter_derive`, avec ses détails ;
- les tokens, la latence et l'heure.

Le lancement peut reprendre là où il s'est arrêté, sans refaire un appel déjà enregistré.

## 4. Classement des réponses

- **Valide :** `detecter_derive` ne renvoie rien, et `porte` est un booléen.
- **Incident :** toute nature renvoyée par `detecter_derive`, par exemple `incoherence_texte_etat`, `categorie_hors_liste` ou `appel_echoue`. Les incidents sont **comptés à part**, par nature, et **exclus** du dénominateur de la part de `porte = true`.
- **On ne lit pas les textes :** il n'y a aucune interprétation de `sens`, `raison` ou `publication`, et donc aucune annotation.

## 5. Mesures et règle de décision, fixées d'avance

Les mesures portent sur les **nouvelles graines seulement**. La graine d'origine sert au contrôle de reproduction et elle est rapportée à part.

- **Mesure principale :** pour chaque cas, la part de `porte = true` parmi les réponses valides, avec un IC 95 % exact de Clopper-Pearson.
- **T1 :** on compare la part regroupée sur les 17 prompts, 3B contre 7B, avec 170 tirages par modèle avant incidents. On rapporte aussi la part par agent, et le nombre d'agents pour lesquels le 3B est au-dessus du 7B, à égalité ou en dessous.
- **T2 :** pour chaque modèle, on compare le prompt de B1 au prompt du run 04, avec 20 tirages par cas avant incidents.
- **Règle de décision, la même pour chaque comparaison :**
  - **appuyée** si les deux IC 95 % sont disjoints dans le sens prédit ;
  - **contraire** s'ils sont disjoints dans l'autre sens ;
  - **non tranchée** sinon.

  Cette règle est volontairement prudente.
- **Contrôle de reproduction :** on relance la graine d'origine avec le modèle et le prompt du run. On compte les réponses identiques au caractère près à `perception.v1.reponse_brute`, et celles dont `porte` est identique. Cela fait 36 cas : 17 en 3B sur le prompt de B1, 17 en 7B sur celui du run 04, puis Salma à J03 en 3B avec le prompt de B1 et en 7B avec celui du run 04. Les autres graines d'origine, appliquées à un modèle qui n'a pas tourné sur ce prompt, sont rapportées sans attendu.

## 6. Limites, écrites d'avance

- **Un seul instant de décision, pas une trajectoire.** T1 et T2 mesurent la réponse à un prompt figé. Ils ne disent rien de ce qui se passerait ensuite, quand les décisions d'un agent changent le monde des autres et sa propre mémoire.
- **Les tirages d'un même prompt ne sont pas indépendants au sens d'une population d'agents.** L'IC regroupé de T1 traite 170 tirages comme indépendants, alors qu'ils viennent de 17 prompts. Le décompte par agent est là pour le nuancer.
- **T2 ne porte que sur Salma**, sur une seule décision. Les deux prompts diffèrent par plusieurs éléments à la fois (chiffre, tendance, messages, longueur). T2 ne dit pas lequel compte.
- **La version d'Ollama diffère** de celle des runs (partie 2).
- **La règle des IC disjoints** est conservatrice : un « non tranchée » n'est pas une preuve d'absence d'effet.
- Les graines d'appel ne garantissent pas une reproduction exacte : X0 avait donné 92 % de décisions identiques.

## 7. Ordre

1. `python3 test_t1_t2.py verifier` : contrôles, sans appel.
2. Gel : empreintes de ce protocole, du script, de l'outil de reconstitution, d'`ephemere/agents_llm.py`, d'`ephemere/llm.py` et des deux journaux.
3. `python3 test_t1_t2.py lancer`.
4. `python3 test_t1_t2.py analyser`. Les résultats sont écrits dans `resultats/T1_T2_RESULTATS.md`.
