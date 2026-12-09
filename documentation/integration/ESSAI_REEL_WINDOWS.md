# Essai réel Ollama + Kafka + Godot sur Windows (RTX 5090)

Procédure préparée le 9 décembre 2026 sur la branche `integration/docker-essai`. Elle part de `main` à `52c1d77`.

**Ce que fait l'essai :**
- la simulation, le pont, la narratrice et le suivi tournent dans Docker (WSL2) ;
- Ollama tourne dans Docker, sur le GPU NVIDIA ;
- Kafka tourne dans Docker ;
- Godot reste installé sous Windows et se connecte au pont par `ws://localhost:8765`.

## 1. Statut scientifique : une nouvelle série

Les runs faits sur cette machine forment une **série expérimentale distincte** des références du Mac.

- **Le matériel change.** Les références ont tourné sur un Mac (Ollama.app, calcul sur la puce Apple). Ici, le calcul se fait en CUDA sur la RTX 5090. À graine égale, les réponses des modèles ne sont pas garanties identiques d'une machine à l'autre. Aucune comparaison réponse par réponse avec un run du Mac n'est donc permise.
- **Le mode est synchrone.** En mode asynchrone, la latence réelle des appels devient du temps simulé. La RTX 5090 est beaucoup plus rapide que le Mac, donc la dynamique du run changerait. En mode synchrone, le pas de temps est fixe (`--pas-min`) et la latence est seulement mesurée.
- **Les noms de runs commencent par `w5090_`.** Ce préfixe sépare la série des runs du Mac. Les runs `exp_*` et `demo_*` sont suivis par git (`.gitignore`) ; les runs `w5090_*` ne le sont pas. Il faut les sauvegarder (section 7).
- **Rien ne change dans le moteur.** Le moteur, les graines, les configurations et les paramètres sont ceux de `main`. Les graines et la durée d'un run de mesure sont fixées par le protocole, pas par cette procédure.
- **La reproductibilité se contrôle sur cette machine** (section 6), avant toute interprétation.

## 2. Versions retenues et vérifications (9/12/2026)

| Composant | Version | Vérification |
|---|---|---|
| Ollama | `ollama/ollama:0.40.19`, épinglée par empreinte (`sha256:7e8c7ba3…`) | Dernière version des références du Mac (T4, T5). Prise en charge de la RTX 5090 vérifiée dans les sources de la v0.40.19 : `docs/gpu.mdx` liste la RTX 5090 (compute capability 12.0) ; le build Linux CUDA 12.8 (`llama/server/CMakePresets.json`) est compilé pour l'architecture `120` ; un build CUDA 13.0 existe aussi. Pilote demandé : 550 ou plus pour Ollama, mais la RTX 5090 elle-même exige la branche 570 ou plus. |
| Modèles | `qwen2.5:7b` (`845dbda0ea48`) et `qwen2.5:3b` (`357c53fb659c`) | Ceux de `config/tessaline.json` (`modeles.ollama`). Le 9/12, les manifestes du registre Ollama ont encore ces empreintes. Le service `verifier-modeles` les contrôle après téléchargement. |
| Python | `python:3.15.0-slim-bookworm`, épinglée par empreinte | Même version que l'environnement de référence (`.venv` du Mac : 3.15.0). Le `Dockerfile` existant (3.12) n'est pas utilisé. |
| Paquets | `kafka-python==2.3.3`, `websockets==17.3` | Versions exactes du `.venv` de référence. Des roues existent pour Python 3.15 sous Linux x86_64, donc rien n'est compilé. |
| Kafka | `apache/kafka:3.8.0` (KRaft, un seul nœud) | Version inchangée par rapport à `docker-compose.yml`. |
| Godot | 4.7, moteur Forward+ | `godot/project.godot`. Installé sous Windows. |

**Parallélisme d'Ollama :** `OLLAMA_NUM_PARALLEL` et `OLLAMA_MAX_LOADED_MODELS` ne sont **pas définis** pour ce premier essai. Ce sont les valeurs par défaut, comme sur le Mac de référence (`resultats/benchmark_parallele/etat_ollama_initial.json`).

**Version d'Ollama sur le Mac :** elle est passée de 0.40.19 à 0.40.21 depuis T5. Ce point est à signaler si de nouveaux runs sont faits sur le Mac.

## 3. Fichiers

| Fichier | Rôle |
|---|---|
| `docker-compose.essai.yml` | Se **superpose** à `docker-compose.yml`, qui reste inchangé. Profil `essai`. |
| `Dockerfile.essai` | Image Python 3.15.0 avec git. Le code n'est pas copié dans l'image : le dépôt est monté en `/app`. |
| `requirements-essai.txt` | Versions exactes des paquets. |
| `pont.py` | Option `--hote` (défaut `localhost`, comportement inchangé). Dans le conteneur : `--hote 0.0.0.0`. |

**Services (profil `essai`)**
| Service | Rôle | Port sur l'hôte |
|---|---|---|
| `kafka` | Broker. Deux écoutes : `localhost:9092` pour WSL, `kafka:19092` pour les conteneurs. | 9092 |
| `ollama-gpu` | Ollama sur le GPU | 127.0.0.1:11434 |
| `modeles-init` | Télécharge les deux modèles, puis s'arrête | — |
| `verifier-modeles` | Sort en échec si une empreinte diffère | — |
| `simulation` | `simuler.py` et les vérifications, lancés à la demande | — |
| `pont` | Kafka → WebSocket pour Godot | 127.0.0.1:8765 |
| `narratrice` | Narration au fil du journal | — |
| `suivi` | `direct.py` | 127.0.0.1:8770 |

**Données conservées**
- Le dépôt est monté en `/app`. Les journaux, archives, télémétrie, bilans et narrations s'écrivent dans `runs/` sur le disque de WSL et survivent aux conteneurs.
- Les poids des modèles sont dans le volume `ollama-essai`.
- Kafka n'a pas de volume : le journal fait foi, et le pont y rattrape tout événement absent du topic.

**Logs :** la sortie console de chaque service est limitée à 5 fichiers de 10 Mo. On la lit avec `dc logs <service>`. Les résultats ne sont jamais dans ces logs.

## 4. Préparer la machine (une seule fois)

1. **Pilote NVIDIA** Windows, branche 570 ou plus récente. Vérifier dans PowerShell avec `nvidia-smi`.
2. **WSL2** avec Ubuntu, puis **Docker Desktop** avec le moteur WSL2 et l'intégration WSL activée pour Ubuntu.
3. **Ollama natif Windows arrêté**, s'il est installé : il occuperait le port 11434.
4. **Dépôt cloné dans WSL**, pas sur `C:` :
   - les fins de ligne restent celles du dépôt, donc les empreintes du moteur, de la configuration et du corpus ne changent pas ;
   - les accès disque sont plus rapides ;
   - le pont détecte une narratrice relancée par l'inode du fichier, ce qui n'est pas fiable sur un disque Windows monté.

   ```bash
   git clone -c core.autocrlf=false https://github.com/OSSOUI/projet-parcours.git ~/projet-parcours
   cd ~/projet-parcours
   git switch integration/docker-essai   # une fois la branche publiée ; sinon la récupérer autrement
   ```
5. **Godot 4.7** sous Windows. Le projet `godot/` peut être ouvert depuis `\\wsl$\Ubuntu\home\<utilisateur>\projet-parcours\godot`, ou depuis une copie de ce seul dossier : la scène ne lit aucun fichier de `runs/`.

Dans chaque terminal WSL :
```bash
cd ~/projet-parcours
alias dc='docker compose -f docker-compose.yml -f docker-compose.essai.yml'
export ESSAI_UID=$(id -u) ESSAI_GID=$(id -g)   # fichiers de runs/ à l'utilisateur WSL
```

## 5. Tests de validation, dans l'ordre

Chaque test doit passer avant le suivant.

**T1. Environnement**
```bash
nvidia-smi                                   # dans WSL : la RTX 5090 est visible
git status --porcelain                       # vide
git ls-files --eol | grep -c 'w/crlf'        # 0
dc --profile essai config -q && echo OK
dc --profile essai build simulation
```

**T2. Code identique, sans LLM ni Kafka**
```bash
dc --profile essai run --rm --no-deps simulation sh -c \
  'for f in tests/test_*.py; do env -u OLLAMA_URL python3 "$f" > /dev/null 2>&1 && echo "ok $f" || echo "ECHEC $f"; done'
dc --profile essai run --rm --no-deps simulation python3 rejeu_reference.py --verifier
```
Résultats attendus :
- les 21 fichiers de tests passent ;
- le rejeu donne `{"identique": 35, "non_rejouable": 5, "herite": 1, "diverge": 0}` et « regressions : aucune ».

`env -u OLLAMA_URL` est nécessaire parce que `tests/test_agents.py` vérifie l'adresse par défaut d'Ollama, et la variable fixée par le conteneur la masque. Sans `env -u`, ce seul test échoue.

**T3. Ollama sur le GPU, modèles et empreintes**
```bash
dc --profile essai up -d --wait ollama-gpu
dc logs ollama-gpu | grep -iE 'inference compute|cuda'   # la RTX 5090 doit être détectée
curl -s localhost:11434/api/version                     # {"version":"0.40.19"}
dc --profile essai run --rm modeles-init
dc --profile essai run --rm verifier-modeles            # deux lignes OK, code 0
```
Après le premier appel (T6), `docker exec $(dc ps -q ollama-gpu) ollama ps` doit montrer `100% GPU`.

**T4. Kafka, sur ses deux écoutes**
```bash
dc up -d --wait kafka
dc --profile essai run --rm simulation python3 verifier_kafka.py --kafka kafka:19092 \
    --run c1_regles_w5090 -- --tout-regles --agents 20 --jours 25
```
`verifier_kafka.py` exige un nom en `c1_*`, donc la série est marquée par le suffixe `_w5090`. Attendu : aucun événement perdu. Depuis WSL, `localhost:9092` doit aussi répondre (outils hors conteneur).

**T5. Chaîne complète sans LLM, avec Godot**
```bash
export ESSAI_RUN=w5090_chaine_regles
dc --profile essai up -d pont suivi
dc --profile essai run --rm simulation python3 simuler.py --tout-regles --agents 20 --jours 25 \
    --kafka kafka:19092 --nom $ESSAI_RUN
```
Lancer la scène dans Godot sous Windows et ouvrir `http://localhost:8770`. Attendu :
- la scène affiche le run ;
- le bilan Kafka indique « 0 perdus » ;
- `dc stop pont` écrit `runs/$ESSAI_RUN.pont.json` sans aucun trou.

Arrêter le pont avant de changer de run : `ESSAI_RUN` est lu au démarrage.

**T6. Court run LLM, synchrone (smoke test)**
```bash
export ESSAI_RUN=w5090_court_sync
dc --profile essai up -d --force-recreate pont
dc --profile essai run --rm simulation python3 simuler.py --agents 20 --jours 3 \
    --mode synchrone --fournisseur ollama --kafka kafka:19092 --nom $ESSAI_RUN
dc --profile essai run --rm --no-deps simulation python3 rejeu_complet.py runs/$ESSAI_RUN.jsonl
```
Attendu :
- l'en-tête du journal porte les empreintes des modèles ;
- `runs/$ESSAI_RUN.archive.json` contient `git_commit` = HEAD et `git_propre: true` (branche commitée, arbre propre) ;
- le rejeu complet est identique, sans appeler le modèle ;
- dans Godot, la scène suit le run en direct.

**T7. Injection depuis Godot (D3)**

Pendant un run LLM en cours, cliquer sur « Relais massif » dans la scène. Attendu :
- un accusé « envoyée » s'affiche ;
- le journal contient un `injection.v1` dont le `commande_id` est celui de l'accusé.

**T8. Narratrice et suivi**

`dc --profile essai up -d narratrice` pendant un run. Attendu : `runs/$ESSAI_RUN.narration.jsonl` se remplit, et la scène affiche les narrations.

## 6. Contrôle de reproductibilité, sur cette machine

Ce contrôle passe avant tout run de mesure. Il faut faire deux runs **strictement identiques** (mêmes arguments, même graine, Kafka coupé pour ne garder que le calcul), puis les comparer.
```bash
for x in a b; do
  dc --profile essai run --rm simulation python3 simuler.py --agents 20 --jours 3 \
      --mode synchrone --fournisseur ollama --nom w5090_repro_$x
done
dc --profile essai run --rm --no-deps -T simulation python3 - <<'EOF'
import json
def lire(n):
    ev = [json.loads(l) for l in open(f"runs/{n}.jsonl", encoding="utf-8")]
    rep = [(e.get("agent"), e.get("t_sim"), e.get("reponse_brute")) for e in ev if e.get("schema") == "perception.v1"]
    dec = [(e.get("agent"), e.get("t_sim"), e.get("porte"), e.get("categorie"), e.get("sens")) for e in ev if e.get("schema") == "decision.v1"]
    return rep, dec
(ra, da), (rb, db) = lire("w5090_repro_a"), lire("w5090_repro_b")
same = sum(x == y for x, y in zip(ra, rb))
print(f"reponses brutes identiques : {same}/{max(len(ra), len(rb))}")
print(f"decisions identiques : {sum(x == y for x, y in zip(da, db))}/{max(len(da), len(db))}")
diff = next((i for i, (x, y) in enumerate(zip(ra, rb)) if x != y), None)
print("premiere divergence :", "aucune" if diff is None else ra[diff][:2])
EOF
```
Lecture du résultat :
- **Tout est identique** : la série RTX 5090 est reproductible sur cette machine, et l'essai peut continuer.
- **Une divergence apparaît** : on la note telle quelle, sans rien régler. La suite (paramètres d'Ollama, nombre de répétitions) se décide avant tout run de mesure.

Le parallélisme d'Ollama reste non défini pendant ce contrôle.

## 7. Conservation des journaux et des archives

Chaque run écrit dans `runs/` : `<nom>.jsonl` (journal, source de vérité), `<nom>.archive.json` (P3), `<nom>.direct.jsonl`, `<nom>.kafka.json`, `<nom>.pont.json` et, le cas échéant, `<nom>.narration.jsonl`.

Les runs `w5090_*` ne sont pas suivis par git. À la fin de chaque séance, il faut les copier hors du dépôt, avec leurs empreintes :
```bash
d=~/sauvegardes_ephemere/w5090_$(date +%Y%m%d_%H%M%S); mkdir -p "$d"
cp -p runs/w5090_* runs/c1_*_w5090* "$d"/ && (cd "$d" && sha256sum * > SHA256SUMS)
dc logs --no-color > "$d/docker_logs.txt"
```
Ne jamais supprimer un run, même raté : un échec est un résultat de l'essai.

## 8. Arrêt

```bash
dc stop pont narratrice suivi        # le pont écrit son bilan à l'arrêt
dc --profile essai down              # garde le volume des modèles (ne pas ajouter -v)
```

## 9. Points connus

- **`container_name: ephemere-kafka`** est fixé dans `docker-compose.yml`, et `demo_integration.py` l'utilise. Si un autre projet a déjà un conteneur de ce nom sur la machine, Kafka ne démarre pas : il faut libérer ce nom, sans supprimer le conteneur d'un autre projet sans vérifier.
- **`demo_integration.py`** ne tourne pas dans un conteneur : il appelle `.venv/bin/python` et `docker stop`. Il faut le lancer depuis un `.venv` dans WSL, ou s'en tenir aux tests T5 à T8.
- **Mesure d'énergie (E4).** CodeCarbon n'est pas installé dans l'image ; le champ `energie.v1` indique alors l'absence d'outil. À décider avant de l'ajouter, car dans un conteneur la mesure du GPU peut être partielle.
- **Tags locaux.** `reference-v1` et `ref-phase1` n'existent que sur le Mac et ne sont pas utiles à cette procédure.
- **Pare-feu Windows.** Les ports sont publiés sur `127.0.0.1` seulement, donc aucune règle entrante n'est nécessaire.
