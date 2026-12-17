"""Phase 2.0 : reference de non-regression, relevee AVANT toute modification.

    python3 reference_phase2.py --relever     # ecrit resultats/phase2/reference_2_0.json
    python3 reference_phase2.py --comparer    # releve a nouveau et compare a la reference
    python3 reference_phase2.py --historique-avant
        # 2.5 : empreintes de la base F5 (tables, requetes) construite par
        # historique.py AVANT sa modification, dans un dossier temporaire ;
        # ecrit resultats/phase2/historique_avant_2_5.json (jamais ecrase)

Ce qui est releve (aucun appel au modele, aucun reseau) :
  tests        chaque tests/test_*.py : code de sortie, verifications ok / ECHEC ;
               OLLAMA_URL est retire de l'environnement (test_agents verifie l'URL
               par defaut d'Ollama) ;
  p0           rejeu_reference.py --verifier : statut de chaque run (lecture seule) ;
  empreintes   prompt des agents, prompt de la narratrice, fichiers du moteur,
               version du contrat ;
  contrat      verdict de contrat.verifier sur chaque evenement de chaque journal
               de runs/, avec le regime de son en-tete : comptes et empreinte de la
               suite (seq, ok, raison) ;
  comportement runs a regles v1 et v2, graines fixes, executes dans une COPIE
               temporaire du code : runs/ n'est jamais ecrit. Empreinte de la suite
               d'evenements, sans les champs d'horloge reelle ;
  runs         SHA-256 de chaque fichier de runs/ : preuve qu'aucune donnee
               experimentale n'a ete modifiee.

La comparaison ignore les durees. Elle echoue (code 1) si un statut, un verdict,
une empreinte, un comportement ou un fichier de runs/ differe. Un fichier
APPARU dans runs/ est signale sans etre une regression (runs/ n'est pas ecrit
par ce script, mais un run lance a la main peut y apparaitre).
"""
import argparse
import copy
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(RACINE, "runs")
SORTIE = os.path.join(RACINE, "resultats", "phase2", "reference_2_0.json")
ANNEXES = (".direct.jsonl", ".traitement.jsonl", ".rejets.jsonl", ".narration.jsonl",
           ".scene_temoin.jsonl", ".checkpoints.jsonl")
# Champs d'horloge reelle ou de duree : ils changent a chaque execution.
INSTABLES = ("t_emission", "t_traitement", "duree_run_s")
# Runs de comportement : (nom, options de simuler.py). Graines et durees fixes.
COMPORTEMENT = [
    ("v1_regles_g42", ["--tout-regles", "--agents", "20", "--jours", "25", "--graine", "42"]),
    ("v1_regles_g100", ["--tout-regles", "--agents", "20", "--jours", "25", "--graine", "100"]),
    ("v1_regles_async_g7", ["--tout-regles", "--agents", "20", "--jours", "10", "--graine", "7",
                            "--mode", "asynchrone"]),
    ("v2_regles_g3", ["--modele-social", "v2", "--tout-regles", "--jours", "25", "--graine", "3"]),
    ("v2_regles_g100", ["--modele-social", "v2", "--tout-regles", "--jours", "25",
                        "--graine", "100"]),
]
# Ce que la copie temporaire du code doit contenir pour qu'un run tourne.
A_COPIER = ("simuler.py", "narratrice.py", "ephemere", "config", "corpus")


def sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def sha256_json(valeur):
    return hashlib.sha256(json.dumps(valeur, ensure_ascii=False, sort_keys=True)
                          .encode("utf-8")).hexdigest()


def git(*args):
    p = subprocess.run(["git", "-C", RACINE, *args], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


# ---------------------------------------------------------------- tests
def relever_tests():
    env = {k: v for k, v in os.environ.items() if k != "OLLAMA_URL"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    sortie = {}
    for nom in sorted(os.listdir(os.path.join(RACINE, "tests"))):
        if not (nom.startswith("test_") and nom.endswith(".py")):
            continue
        t0 = time.perf_counter()
        p = subprocess.run([sys.executable, os.path.join("tests", nom)], cwd=RACINE, env=env,
                           capture_output=True, text=True)
        lignes = (p.stdout + p.stderr).splitlines()
        sortie[nom] = {
            "code": p.returncode,
            "ok": sum(1 for l in lignes if l.lstrip().startswith("ok ")),
            "echecs": [l.strip()[:200] for l in lignes if "ECHEC" in l][:20],
            "duree_s": round(time.perf_counter() - t0, 1),
        }
        print(f"  {nom:32s} code {p.returncode}  ok {sortie[nom]['ok']:4d}  "
              f"echecs {len(sortie[nom]['echecs'])}")
    return sortie


# ---------------------------------------------------------------- p0
def relever_p0():
    p = subprocess.run([sys.executable, "rejeu_reference.py", "--verifier"], cwd=RACINE,
                       capture_output=True, text=True)
    statuts = {}
    for l in p.stdout.splitlines():
        m = re.match(r"^(identique|non_rejouable|herite|diverge)\s+(\S+)", l)
        if m:
            statuts[m.group(2)] = m.group(1)
    compte = {}
    for s in statuts.values():
        compte[s] = compte.get(s, 0) + 1
    regression = re.search(r"regressions : (.*)", p.stdout)
    print(f"  P0 : {compte}  regressions : {regression.group(1) if regression else '?'}")
    return {"code": p.returncode, "par_statut": compte, "statuts": statuts,
            "regressions": regression.group(1) if regression else None}


# ---------------------------------------------------------------- empreintes
def relever_empreintes():
    sys.path.insert(0, RACINE)
    from ephemere import archive, contrat, narration
    return {"prompt_agents": archive.prompts_actuels()["EMPREINTE_PROMPT"],
            "prompt_narratrice": narration.EMPREINTE_PROMPT,
            "version_contrat": contrat.VERSION_CONTRAT,
            "moteur": archive.empreintes_moteur(RACINE)}


# ---------------------------------------------------------------- contrat
def journaux():
    """Journaux du monde : runs/<run>.jsonl, sans autre point dans le nom (les
    annexes ont un double suffixe : .direct.jsonl, .godot.jsonl, ...)."""
    return sorted(n for n in os.listdir(RUNS) if n.endswith(".jsonl") and n.count(".") == 1)


def relever_contrat():
    sys.path.insert(0, RACINE)
    from ephemere import contrat
    sortie = {}
    total = {"journaux": 0, "evenements": 0, "conformes": 0}
    for nom in journaux():
        verdicts, regime, illisibles = [], None, 0
        with open(os.path.join(RUNS, nom), encoding="utf-8") as f:
            for i, ligne in enumerate(f):
                if not ligne.strip():
                    continue
                try:
                    evt = json.loads(ligne)
                except ValueError:
                    illisibles += 1
                    continue
                if i == 0 and evt.get("schema") in contrat.SCHEMAS_RUN:
                    try:
                        regime = contrat.regime(evt)
                    except ValueError:
                        regime = None
                ok, raison = contrat.verifier(copy.deepcopy(evt), regime)
                verdicts.append([evt.get("seq", i), ok, raison])
        n_ok = sum(1 for v in verdicts if v[1])
        sortie[nom] = {"evenements": len(verdicts), "conformes": n_ok, "illisibles": illisibles,
                       "premier_refus": next((v for v in verdicts if not v[1]), None),
                       "empreinte": sha256_json(verdicts)}
        total["journaux"] += 1
        total["evenements"] += len(verdicts)
        total["conformes"] += n_ok
    print(f"  contrat : {total}")
    return {"total": total, "par_journal": sortie}


# ---------------------------------------------------------------- comportement
def copier_code(dest):
    for nom in A_COPIER:
        src = os.path.join(RACINE, nom)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dest, nom),
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(src, os.path.join(dest, nom))
    os.makedirs(os.path.join(dest, "runs"))


def normaliser(evt):
    """Un evenement sans ses champs d'horloge reelle ni l'archive (commit, date)."""
    e = {k: v for k, v in evt.items() if k not in INSTABLES}
    if e.get("schema") in ("run.v1", "run.v2"):
        e.pop("archive", None)
    if e.get("schema") == "population.v1" and isinstance(e.get("agents"), list):
        # Lot 1 (D2) : le seuil des agents a regles est publie pour l'inspection.
        # Ajout pur, absent de la reference 2.0 : retire ici, et seulement lui ;
        # tout autre ecart de population.v1 reste une regression.
        e["agents"] = [{k: v for k, v in a.items() if k != "seuil"} if isinstance(a, dict) else a
                       for a in e["agents"]]
    return e


def empreinte_run(chemin):
    with open(chemin, encoding="utf-8") as f:
        evts = [normaliser(json.loads(l)) for l in f if l.strip()]
    schemas = {}
    for e in evts:
        schemas[e["schema"]] = schemas.get(e["schema"], 0) + 1
    return {"evenements": len(evts), "schemas": dict(sorted(schemas.items())),
            "empreinte": sha256_json(evts)}


def relever_comportement(options_communes=()):
    sortie = {}
    with tempfile.TemporaryDirectory(prefix="ephemere_p2_") as tmp:
        copier_code(tmp)
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        for nom, options in COMPORTEMENT:
            p = subprocess.run([sys.executable, "simuler.py", "--energie", "non", "--nom", nom,
                                *options, *options_communes],
                               cwd=tmp, env=env, capture_output=True, text=True)
            chemin = os.path.join(tmp, "runs", f"{nom}.jsonl")
            if p.returncode or not os.path.exists(chemin):
                sortie[nom] = {"erreur": (p.stdout + p.stderr)[-500:]}
            else:
                sortie[nom] = empreinte_run(chemin)
            print(f"  {nom:22s} {sortie[nom].get('evenements', 'ERREUR')} evenements  "
                  f"{sortie[nom].get('empreinte', '')[:16]}")
    return sortie


# ---------------------------------------------------------------- runs/
def relever_runs():
    sortie = {}
    for base, dossiers, fichiers in os.walk(RUNS):
        dossiers.sort()
        for n in sorted(fichiers):
            chemin = os.path.join(base, n)
            sortie[os.path.relpath(chemin, RUNS)] = sha256_fichier(chemin)
    print(f"  runs/ : {len(sortie)} fichiers")
    return sortie


def relever():
    t0 = time.perf_counter()
    print("runs (avant)"); runs = relever_runs()
    print("tests");        tests = relever_tests()
    print("p0");           p0 = relever_p0()
    print("empreintes");   empreintes = relever_empreintes()
    print("contrat");      contrat_ = relever_contrat()
    print("comportement"); comportement = relever_comportement()
    print("runs (apres)"); runs_apres = relever_runs()
    # Le releve lui-meme ne doit rien ecrire dans runs/ (tests compris).
    ecrits = sorted(f for f in set(runs) | set(runs_apres) if runs.get(f) != runs_apres.get(f))
    if ecrits:
        print(f"  !! runs/ modifie pendant le releve : {ecrits[:10]}")
    return {"format": "reference_phase2.v1",
            "runs_modifies_pendant_releve": ecrits,
            "contexte": {"commit": git("rev-parse", "HEAD"), "branche": git("branch", "--show-current"),
                         "fichiers_modifies": (git("status", "--porcelain") or "").splitlines(),
                         "python": platform.python_version(), "plateforme": platform.platform(),
                         "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
                         "duree_releve_s": round(time.perf_counter() - t0, 1)},
            "tests": tests, "p0": p0, "empreintes": empreintes, "contrat": contrat_,
            "comportement": comportement, "runs": runs}


def comparer(ref, neuf):
    """Liste des regressions (texte) et des remarques (sans gravite)."""
    regressions, remarques = [], []
    if neuf["runs_modifies_pendant_releve"]:
        regressions.append(f"runs/ modifie pendant le releve : {neuf['runs_modifies_pendant_releve'][:10]}")
    for nom, r in ref["tests"].items():
        n = neuf["tests"].get(nom)
        if n is None:
            regressions.append(f"test disparu : {nom}")
        elif r["code"] and not n["code"] and set(n["echecs"]) < set(r["echecs"]):
            remarques.append(f"test {nom} corrige : echecs {r['echecs']} -> {n['echecs']}")
        elif n["code"] != r["code"] or n["echecs"] != r["echecs"]:
            regressions.append(f"test {nom} : code {r['code']} -> {n['code']}, "
                               f"echecs {r['echecs']} -> {n['echecs']}")
        elif n["ok"] != r["ok"]:
            remarques.append(f"test {nom} : {r['ok']} -> {n['ok']} verifications ok")
    for nom in sorted(set(neuf["tests"]) - set(ref["tests"])):
        n = neuf["tests"][nom]
        (regressions if n["code"] else remarques).append(
            f"test nouveau : {nom} (code {n['code']}, ok {n['ok']})")
    if neuf["p0"]["statuts"] != ref["p0"]["statuts"]:
        diff = {k: (ref["p0"]["statuts"].get(k), neuf["p0"]["statuts"].get(k))
                for k in set(ref["p0"]["statuts"]) | set(neuf["p0"]["statuts"])
                if ref["p0"]["statuts"].get(k) != neuf["p0"]["statuts"].get(k)}
        regressions.append(f"P0 : {diff}")
    for cle in ("prompt_agents", "prompt_narratrice", "version_contrat"):
        if neuf["empreintes"][cle] != ref["empreintes"][cle]:
            regressions.append(f"empreinte {cle} : {ref['empreintes'][cle]} -> {neuf['empreintes'][cle]}")
    mr, mn = ref["empreintes"]["moteur"], neuf["empreintes"]["moteur"]
    for f in sorted(set(mr) | set(mn)):
        if mr.get(f) != mn.get(f):
            remarques.append(f"fichier du moteur modifie : {f}")
    for nom, r in ref["contrat"]["par_journal"].items():
        n = neuf["contrat"]["par_journal"].get(nom)
        if n is None or n["empreinte"] != r["empreinte"]:
            regressions.append(f"verdicts du contrat changes : {nom}")
    for nom, r in ref["comportement"].items():
        n = neuf["comportement"].get(nom, {})
        if n.get("empreinte") != r.get("empreinte"):
            regressions.append(f"comportement change : {nom} ({r.get('evenements')} -> "
                               f"{n.get('evenements')} evenements)")
    for f, h in ref["runs"].items():
        if neuf["runs"].get(f) != h:
            regressions.append(f"runs/{f} modifie ou supprime")
    for f in sorted(set(neuf["runs"]) - set(ref["runs"])):
        remarques.append(f"runs/{f} apparu")
    return regressions, remarques


# ---------------------------------------------------------------- historique (F5), Phase 2.5
SORTIE_HISTORIQUE = os.path.join(RACINE, "resultats", "phase2", "historique_avant_2_5.json")
TABLES_F5 = ("runs", "agents", "indicateurs", "decisions", "incidents", "ombres")


def construire_historique(code, journaux_choisis, tmp):
    """Construit la base F5 avec le fichier historique.py `code`, dans `tmp`, a partir
    des seuls journaux choisis (liens symboliques vers runs/, en lecture). Renvoie le
    chemin de la base. resultats/f5/ n'est jamais ecrit."""
    os.makedirs(os.path.join(tmp, "runs"))
    for n in journaux_choisis:
        os.symlink(os.path.join(RUNS, n), os.path.join(tmp, "runs", n))
    os.symlink(os.path.join(RACINE, "requetes"), os.path.join(tmp, "requetes"))
    for n in ("ephemere", "interactions_sociales.py"):
        if os.path.exists(os.path.join(RACINE, n)):
            os.symlink(os.path.join(RACINE, n), os.path.join(tmp, n))
    shutil.copy2(code, os.path.join(tmp, "historique.py"))
    p = subprocess.run([sys.executable, "historique.py", "--construire"], cwd=tmp,
                       capture_output=True, text=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if p.returncode:
        raise SystemExit(f"construction impossible :\n{p.stdout}\n{p.stderr}")
    return os.path.join(tmp, "resultats", "f5", "historique.sqlite")


def empreintes_historique(base):
    """Empreinte du contenu des tables F5 d'origine (lignes triees) et des requetes."""
    import sqlite3
    con = sqlite3.connect(base)
    tables = {t: sha256_json(sorted(map(list, con.execute(f"SELECT * FROM {t}").fetchall()),
                                    key=repr))
              for t in TABLES_F5}
    comptes = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES_F5}
    requetes = {}
    for n in sorted(os.listdir(os.path.join(RACINE, "requetes"))):
        if n.endswith(".sql"):
            cur = con.execute(open(os.path.join(RACINE, "requetes", n), encoding="utf-8").read())
            requetes[n] = sha256_json([[d[0] for d in cur.description]] + [list(r) for r in cur.fetchall()])
    return {"tables": tables, "comptes": comptes, "requetes": requetes}


def relever_historique_avant():
    """Empreintes de la base F5 construite par historique.py tel qu'il est AVANT 2.5."""
    choisis = journaux()
    with tempfile.TemporaryDirectory(prefix="ephemere_f5_") as tmp:
        base = construire_historique(os.path.join(RACINE, "historique.py"), choisis, tmp)
        e = empreintes_historique(base)
    return {"format": "historique_avant_2_5.v1", "commit": git("rev-parse", "HEAD"),
            "historique_py": sha256_fichier(os.path.join(RACINE, "historique.py")),
            "journaux": {n: sha256_fichier(os.path.join(RUNS, n)) for n in choisis}, **e}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--historique-avant", action="store_true",
                   help="2.5 : empreintes de la base F5 actuelle (avant modification de historique.py)")
    g.add_argument("--relever", action="store_true", help="ecrit la reference (refuse d'ecraser)")
    g.add_argument("--comparer", action="store_true", help="compare l'etat actuel a la reference")
    p.add_argument("--rapport", help="avec --comparer : ecrit le releve et le bilan dans ce fichier")
    args = p.parse_args()
    if args.historique_avant:
        if os.path.exists(SORTIE_HISTORIQUE):
            raise SystemExit(f"deja releve, jamais ecrase : {SORTIE_HISTORIQUE}")
        h = relever_historique_avant()
        with open(SORTIE_HISTORIQUE, "x", encoding="utf-8") as f:
            json.dump(h, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"{len(h['journaux'])} journaux ; comptes {h['comptes']}")
        print(f"ecrit : {os.path.relpath(SORTIE_HISTORIQUE, RACINE)}")
        return 0
    if args.relever:
        if os.path.exists(SORTIE):
            raise SystemExit(f"reference deja presente, jamais ecrasee : {SORTIE}")
        ref = relever()
        os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
        with open(SORTIE, "x", encoding="utf-8") as f:
            json.dump(ref, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"ecrit : {os.path.relpath(SORTIE, RACINE)}")
        return 0
    with open(SORTIE, encoding="utf-8") as f:
        ref = json.load(f)
    neuf = relever()
    regressions, remarques = comparer(ref, neuf)
    print("\n== remarques"); [print("  " + r) for r in remarques] or print("  aucune")
    print("== regressions"); [print("  " + r) for r in regressions] or print("  aucune")
    if args.rapport:
        with open(args.rapport, "x", encoding="utf-8") as f:
            json.dump({"releve": neuf, "regressions": regressions, "remarques": remarques},
                      f, ensure_ascii=False, indent=1)
    return 1 if regressions else 0


if __name__ == "__main__":
    sys.exit(main())
