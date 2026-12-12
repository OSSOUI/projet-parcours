"""Portabilite du rejeu (E3) : un clone neuf, sans tag local ni git, rejoue les runs versionnes.

Le rejeu P0 lit la config et le corpus de la reference ref-phase1. Ce tag n'existait
que sur la machine d'origine ; ses fichiers sont maintenant archives dans
references/ref-phase1/ avec un manifeste (reference_figee.py). Ce test verifie :

  1. l'archive est intacte (manifeste : empreintes, aucun fichier en trop ou absent) ;
  2. avec l'historique git, elle est octet pour octet celle du commit de reference
     (sinon le test le dit, sans compter la verification comme reussie) ;
  3. donnees_reference marche sans git, depuis l'archive seule ;
  4. une archive alteree rend le run non rejouable, sans repli silencieux sur git ;
  5. une copie du depot SANS .git ni git utilisable rejoue a l'identique des runs
     versionnes ; la meme copie sans archive ne le peut pas (c'est l'archive qui
     rend le rejeu portable).

Aucun appel au modele, rien n'est ecrit dans le depot (copies en dossier temporaire).

    python3 tests/test_portabilite.py
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import reference_figee as F  # noqa: E402
import verifier_comparabilite as V  # noqa: E402
from ephemere import population  # noqa: E402

REFERENCE = V.REFERENCE
# Runs versionnes, courts, classes "identique" dans resultats/rejeu/reference_p0.json :
# un run LLM sans ombre, un avec l'ombre sans_souvenirs, un avec ombres et injections.
RUNS_PORTABLES = ("exp_x0_repro_a", "demo_essai_reparti", "demo_fumee")
echecs = []
non_verifiees = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok  ' if condition else 'ECHEC'} {nom}")
    if not condition:
        echecs.append(nom)
        if detail != "":
            print(f"        {str(detail)[:600]}")


def non_verifiable(nom, raison):
    print(f"  ---- {nom} : NON VERIFIABLE ICI ({raison})")
    non_verifiees.append(nom)


def git(*args):
    try:
        p = subprocess.run(["git", "-C", RACINE, *args], capture_output=True)
    except OSError:
        return None
    return p.stdout if p.returncode == 0 else None


print("1. L'archive figee de la reference est intacte")
verifier(f"references/{REFERENCE}/MANIFESTE.json present", F.existe(REFERENCE))
m = F.lire_manifeste(REFERENCE)
verifier("le manifeste nomme la reference et un commit complet",
         m["reference"] == REFERENCE and len(m["commit"]) == 40, m.get("commit"))
verifier("config, corpus et corpus_neutre archives",
         set(m["arbres"]) == {"config", "corpus", "corpus_neutre"}, sorted(m["arbres"]))
verifier("toutes les empreintes concordent, aucun fichier en trop ni absent",
         F.ecarts(REFERENCE) == [], F.ecarts(REFERENCE)[:5])
attr = git("check-attr", "text", f"references/{REFERENCE}/corpus/charte_atelier.md")
if attr is None:
    non_verifiable("fins de ligne protegees par .gitattributes", "git indisponible")
else:
    verifier("les fichiers archives ne sont jamais convertis (text: unset)",
             attr.decode().strip().endswith("text: unset"), attr)

print("\n2. L'archive est celle du commit de reference")
if git("cat-file", "-e", f"{m['commit']}^{{commit}}") is None:
    non_verifiable("archive = commit de reference", "historique git absent (copie sans .git)")
else:
    for chemin, arbre in m["arbres"].items():
        verifier(f"{chemin} : meme arbre git qu'au commit",
                 git("rev-parse", f"{m['commit']}:{chemin}").decode().strip() == arbre)
    brut = git("archive", "--format=tar", m["commit"], *m["arbres"])
    with tempfile.TemporaryDirectory() as d:
        with tarfile.open(fileobj=io.BytesIO(brut)) as t:
            t.extractall(d, filter="data")
        differents = [c for c in m["fichiers"]
                      if open(os.path.join(d, c), "rb").read()
                      != open(os.path.join(F.dossier(REFERENCE), c), "rb").read()]
        verifier("chaque fichier archive est octet pour octet celui du commit",
                 not differents, differents[:5])
    tag = git("rev-parse", f"{REFERENCE}^{{commit}}")
    if tag is None:
        print(f"  info : le tag {REFERENCE} est absent ici ; l'archive suffit")
    else:
        verifier(f"le tag local {REFERENCE} designe le commit du manifeste",
                 tag.decode().strip() == m["commit"])

print("\n3. donnees_reference sans git : l'archive seule suffit")
vrai_run = V.subprocess.run


def sans_git(*a, **k):
    raise FileNotFoundError("git absent (simule par le test)")


V.subprocess.run = sans_git
try:
    with tempfile.TemporaryDirectory() as d:
        V.donnees_reference(d, ["config", "corpus"])
        agents, _ = population.construire(os.path.join(d, "config", "tessaline.json"), 20, 100)
        verifier("config et corpus extraits sans appeler git",
                 os.path.isfile(os.path.join(d, "corpus", "charte_atelier.md")) and len(agents) == 20)
        verifier("seuls les chemins demandes sont extraits",
                 not os.path.exists(os.path.join(d, "corpus_neutre")))
    verifier("la source annoncee est l'archive", "archive figee" in V.source_reference())
    with tempfile.TemporaryDirectory() as d:
        try:
            V.donnees_reference(d, ["config"], "reference_inexistante")
            cause = None
        except V.NonRejouable as e:
            cause = str(e)
    verifier("sans archive ni git, le run est non rejouable avec sa cause",
             cause is not None and "ni git" in cause, cause)
finally:
    V.subprocess.run = vrai_run

print("\n4. Une archive alteree n'est jamais utilisee, ni remplacee en silence par git")
with tempfile.TemporaryDirectory() as racine:
    shutil.copytree(F.dossier(REFERENCE), os.path.join(racine, REFERENCE))
    vrai_dossier = F.DOSSIER
    F.DOSSIER = racine
    try:
        cible = os.path.join(racine, REFERENCE, "config", "tessaline.json")
        with open(cible, "ab") as f:
            f.write(b" ")
        try:
            with tempfile.TemporaryDirectory() as d:
                V.donnees_reference(d, ["config"])
            cause = None
        except V.NonRejouable as e:
            cause = str(e)
        verifier("fichier modifie : non rejouable, empreinte citee",
                 cause is not None and "empreinte differente : config/tessaline.json" in cause, cause)
        os.remove(cible)
        verifier("fichier retire : ecart detecte",
                 "fichier absent : config/tessaline.json" in F.ecarts(REFERENCE))
        open(os.path.join(racine, REFERENCE, "corpus", "intrus.md"), "w").close()
        verifier("fichier ajoute : ecart detecte",
                 "fichier en trop : corpus/intrus.md" in F.ecarts(REFERENCE))
    finally:
        F.DOSSIER = vrai_dossier

print("\n5. Une copie du depot sans .git ni git rejoue les runs versionnes")
EXCLUS = {".git", ".venv", "runs", "resultats", "__pycache__", ".godot", "documentation"}
SCRIPT = r"""
import json, sys
sys.path.insert(0, ".")
import rejeu_integration as R
import verifier_comparabilite as V
sortie = {"source": V.source_reference(), "runs": {}}
for nom in sys.argv[1:]:
    evs = R.lire(f"runs/{nom}.jsonl")
    r = {"monde": R.rejouer_monde(evs), "narrations": {"rejoue": False}, "scene": R.rejouer_scene(evs)}
    sortie["runs"][nom] = {"identique": R.identique(r), "raison": r["monde"].get("raison"),
                           "ecart": r["monde"].get("premier_ecart")}
print(json.dumps(sortie))
"""


def copie_sans_git(dossier, avec_archive=True):
    for nom in os.listdir(RACINE):
        if nom in EXCLUS or (nom == "references" and not avec_archive):
            continue
        source = os.path.join(RACINE, nom)
        if os.path.isdir(source):
            shutil.copytree(source, os.path.join(dossier, nom),
                            ignore=shutil.ignore_patterns("__pycache__", ".godot"))
        else:
            shutil.copy2(source, dossier)
    os.makedirs(os.path.join(dossier, "runs"))
    for nom in RUNS_PORTABLES:
        shutil.copy2(os.path.join(RACINE, "runs", f"{nom}.jsonl"), os.path.join(dossier, "runs"))


def rejouer_dans(dossier):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_DIR=os.path.join(dossier, "pas_de_depot"), GIT_CEILING_DIRECTORIES=dossier,
               PYTHONDONTWRITEBYTECODE="1")
    env.pop("OLLAMA_URL", None)
    p = subprocess.run([sys.executable, "-c", SCRIPT, *RUNS_PORTABLES], cwd=dossier, env=env,
                       capture_output=True, text=True, timeout=900)
    if p.returncode:
        return {"erreur": p.stderr[-800:]}
    return json.loads(p.stdout.strip().splitlines()[-1])


manquants = [n for n in RUNS_PORTABLES
             if git("ls-files", "--error-unmatch", f"runs/{n}.jsonl") is None
             and not os.path.exists(os.path.join(RACINE, "runs", f"{n}.jsonl"))]
if manquants:
    verifier("les runs du test sont presents", False, manquants)
else:
    with tempfile.TemporaryDirectory() as d:
        copie_sans_git(d)
        verifier("la copie n'a pas de .git", not os.path.exists(os.path.join(d, ".git")))
        r = rejouer_dans(d)
        verifier("le rejeu tourne dans la copie", "erreur" not in r, r.get("erreur"))
        if "erreur" not in r:
            verifier("la reference vient de l'archive figee", "archive figee" in r["source"],
                     r["source"])
            for nom, x in r["runs"].items():
                verifier(f"{nom} : monde, ombres et scene identiques, sans git ni modele",
                         x["identique"], x)
    with tempfile.TemporaryDirectory() as d:
        copie_sans_git(d, avec_archive=False)
        r = rejouer_dans(d)
        causes = [x["raison"] or "" for x in r.get("runs", {}).values()]
        verifier("sans l'archive, la meme copie ne rejoue rien (cause : reference introuvable)",
                 causes and all("introuvables" in c for c in causes), r)

print()
if non_verifiees:
    print(f"{len(non_verifiees)} verification(s) non faite(s) ici : {non_verifiees}")
if echecs:
    print(f"{len(echecs)} verification(s) en echec.")
    sys.exit(1)
print("Toutes les verifications faites passent.")
