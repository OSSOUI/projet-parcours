# C7 : délai entre un événement et sa prise en compte, sous charge (2 décembre 2026)

**Aucun appel au modèle.** La charge vient de runs 100 % à règles, qui publient aussi vite que la machine le permet. Script : `c7_charge.py`. Données : `resultats/c7/c7_charge.json`, `runs/c7k_20261202*` et `runs/c7_20261202*`. Machine : Mac15,6, 12 cœurs, 18 Go ; Kafka 3.8.0 dans Docker, un nœud.

## Ce qu'on mesure

| Délai | Définition | Source |
|---|---|---|
| **traitement** | `t_traitement − t_emission` : le temps pour qu'un événement soit appliqué à l'état que voit la scène | `runs/<run>.traitement.jsonl`, écrit par le pont |
| **vers l'indicateur** | `t_traitement` du prochain `indicateurs.v1` − `t_emission` de l'événement : le temps pour qu'il compte dans un indicateur affiché | idem |

En mode synchrone, le relevé est émis au même temps simulé que les décisions du pas. Le délai vers l'indicateur n'a donc **aucune composante de temps simulé** : c'est du temps réel uniquement.

## 1. Chaîne complète simulateur → Kafka → pont

Modèle v1, plafonné à 60 agents. La charge monte de deux façons :
- **la taille** du run suivi ;
- **des runs concurrents** de 60 agents, qui publient au même moment dans le même topic. Le pont les lit puis les écarte.

Tous les messages sont passés par Kafka : 0 rattrapé depuis le journal, 0 perdu.

| Run | Agents | Concurrents | Émission (évt/s) | Traitement : médiane | p95 | max | Vers l'indicateur : médiane | p95 |
|---|---|---|---|---|---|---|---|---|
| **Runs LLM réels** (explo 03, 04, 06) | 20 | 0 | **0,5 – 0,8** | **25 – 34 ms** | 37 – 53 ms | ≤ 101 ms | 34 – 48 ms | 44 – 65 ms |
| règles | 20 | 0 | 352 | 12 ms | 30 ms | 36 ms | 17 ms | 37 ms |
| règles | 40 | 0 | 1 108 | 17 ms | 58 ms | 66 ms | 25 ms | 64 ms |
| règles | 60 | 0 | 852 | 243 ms | 656 ms | 708 ms | 288 ms | 679 ms |
| règles | 60 | 3 | 623 | 811 ms | 1,69 s | 1,74 s | 841 ms | 1,71 s |
| règles | 60 | 6 | 487 | 1,93 s | 2,79 s | 2,82 s | 2,00 s | 2,82 s |

**Note sur la ligne 60 / 0.** Un premier essai (`c7k_20261202_n60`) s'est figé 958 s au démarrage du simulateur, entre `population.v1` et le premier relevé. La cause n'est pas identifiée ; Kafka a bien confirmé les 1 443 messages. Le point a été refait sous un nom neuf (`c7k_20261202b_n60`) et le blocage n'est pas revenu. Les délais des deux essais concordent : médiane 223 ms puis 243 ms. Le tableau donne le second essai.

## 2. Débit maximal du pont selon la taille

Modèle v2, de 20 à 1 000 agents.

**Limite à connaître :** `simuler.py` **ignore `--kafka` en v2**. `executer_v2` ouvre le `Journal` sans bus. Le pont reçoit donc tout par rattrapage depuis le journal, mais il applique chaque événement par le **même** chemin (`Pont.diffuser`). On mesure ici son coût par événement, pas le délai Kafka.

| Agents | Événements | Traités en moins de 10 min | Débit du pont (évt/s) | Agents × débit |
|---|---|---|---|---|
| 20 | 1 088 | tous | 1 869 | 37 000 |
| 50 | 2 672 | tous | 930 | 46 000 |
| 100 | 5 322 | tous | 430 | 43 000 |
| 200 | 10 357 | tous | 239 | 48 000 |
| 500 | 26 081 | **8 842** | 85 | 42 000 |
| 1 000 | 51 650 | **961** | ≈ 1 | — |

**Le débit du pont est inversement proportionnel au nombre d'agents** (agents × débit ≈ 40 000 jusqu'à 500 agents). Au-delà, il s'effondre : à 1 000 agents, le pont a été arrêté après 10 minutes.

**Cause, lue dans le code.** À chaque événement, `diffuser` sérialise **l'état complet du campus** (`self.etat()` : tous les agents, avec ce que chacun a vu), même quand aucune scène n'est connectée ([pont.py:109](../pont.py#L109)). Le coût d'un événement croît donc avec N, et celui d'un run comme N². Le champ « vu » de chaque agent grossit en plus au fil des jours, ce qui explique l'effondrement à 1 000 agents.

## Ce qu'on en conclut

1. **Le délai naît d'une file d'attente.** Tant que l'émission reste sous la capacité du pont (environ 40 000 / N évt/s), le délai reste de l'ordre de 10 à 50 ms. Dès qu'elle la dépasse, les événements s'accumulent et le délai croît pendant toute la rafale : de 12 ms à 20 agents à 243 ms à 60 agents, puis 0,8 s et 1,9 s avec 3 et 6 runs concurrents.
2. **Sous la charge réelle d'un run LLM, on est loin de cette limite.** Un run LLM émet 0,5 à 0,8 évt/s, plus de 1 000 fois sous la capacité du pont à 20 agents. Le délai vers l'indicateur reste sous 65 ms au p95, et l'observateur ne le voit pas. C'est le LLM qui fixe le rythme, pas la chaîne.
3. **Le goulet est le pont, pas Kafka.** Kafka a acheminé sans perte des rafales de 1 100 évt/s.
4. **Pour passer à l'échelle** (non implémenté) : n'envoyer l'état complet qu'à chaque relevé ou à la connexion d'une scène, et seulement l'événement entre deux. Le coût par événement deviendrait alors indépendant de N.

## Relancer

```bash
docker start ephemere-kafka          # ou docker compose up -d kafka
.venv/bin/python c7_charge.py --lancer kafka capacite
```

Changer `prefixe` dans `SERIES` avant de relancer : avec `--run`, le pont relit le topic depuis le début, et des messages restés sous le même nom fausseraient les délais. C'est ce qui est arrivé à un premier essai, écarté.
