"""Archive d'un run (P3) : ce qu'il faut pour le reconstruire sans le modele.

Ecrite AVANT le run, en creation exclusive, dans <dossier>/<run>.archive.json :

  arguments   toutes les options de la ligne de commande
  parametres  run.v2.parametres (pas, releves, minutes par seconde, ...)
  config      nom et contenu du fichier de configuration
  corpus      nom du dossier et contenu de chacun de ses fichiers
  prompts     toutes les constantes du module agents_llm (consignes, schemas,
              definitions, masques), et EMPREINTE_PROMPT
  code        commit git, arbre propre ou non, diff des .py suivis par rapport
              au commit, contenu des .py non suivis, empreinte de chaque fichier
              du moteur (simuler.py, ephemere/*.py) ; sans git, leurs sources

L'en-tete du run (run.v2.archive, contrat 1.11.0) porte le nom du fichier et
les empreintes sha256 de la config, du corpus et des prompts : lire() les
recalcule et refuse une archive qui ne leur correspond plus. Les reponses du
modele ne sont pas ici : elles sont dans le journal (reponse_brute).
"""
import glob
import hashlib
import json
import os
import subprocess
from datetime import datetime

SUFFIXE = ".archive.json"
FORMAT = "ephemere.archive.v1"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Options de la ligne de commande qui ne sont pas des reglages (objets du run).
HORS_ARGUMENTS = {"telemetrie", "dialogue", "appels_ombres"}


class ArchiveInvalide(ValueError):
    """L'archive est absente, illisible ou ne correspond pas a l'en-tete du run."""


def _sha(octets):
    return "sha256:" + hashlib.sha256(octets).hexdigest()


def _canonique(valeur):
    return json.dumps(valeur, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _jsonable(valeur):
    """La valeur en JSON, ou None si elle ne s'y ecrit pas (regex, objets)."""
    if isinstance(valeur, (set, frozenset)):
        valeur = sorted(valeur)
    try:
        return json.loads(json.dumps(valeur, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError):
        return None


def _texte(chemin):
    with open(chemin, "rb") as f:
        octets = f.read()
    try:
        return octets.decode("utf-8")
    except UnicodeDecodeError as e:
        raise SystemExit(f"archive impossible : {chemin} n'est pas du texte UTF-8 ({e})")


def empreinte_config(contenu):
    return _sha(contenu.encode("utf-8"))


def empreinte_corpus(fichiers):
    return _sha(_canonique(fichiers))


def empreinte_prompts(prompts):
    return _sha(_canonique(prompts))


def prompts_actuels():
    """Les constantes du module agents_llm : tout ce qui entre dans un prompt."""
    from . import agents_llm
    prompts = {}
    for nom, valeur in sorted(vars(agents_llm).items()):
        if nom.isupper() and not callable(valeur):
            v = _jsonable(valeur)
            if v is not None:
                prompts[nom] = v
    sys_consigne = agents_llm.SYSTEME + agents_llm.CONSIGNE
    prompts["EMPREINTE_PROMPT"] = hashlib.sha256(sys_consigne.encode("utf-8")).hexdigest()[:12]
    return prompts


def fichiers_moteur(racine=RACINE):
    """Chemins relatifs du moteur : simuler.py et ephemere/*.py."""
    return ["simuler.py"] + sorted(os.path.relpath(p, racine)
                                   for p in glob.glob(os.path.join(racine, "ephemere", "*.py")))


def empreintes_moteur(racine=RACINE):
    sortie = {}
    for rel in fichiers_moteur(racine):
        with open(os.path.join(racine, rel), "rb") as f:
            sortie[rel] = _sha(f.read())
    return sortie


def _git(*args, racine=RACINE):
    p = subprocess.run(["git", "-C", racine, *args], capture_output=True)
    if p.returncode:
        return None
    return p.stdout.decode("utf-8", "replace")


def etat_code(racine=RACINE):
    """Commit, proprete de l'arbre (fichiers .py seulement), diff et .py non suivis."""
    commit = _git("rev-parse", "HEAD", racine=racine)
    commit = commit.strip() if commit else None
    moteur = empreintes_moteur(racine)
    if commit is None:
        sources = {rel: _texte(os.path.join(racine, rel)) for rel in moteur}
        return {"git_commit": None, "git_propre": False, "diff": None, "non_suivis": {},
                "moteur": moteur, "sources": sources}
    diff = _git("diff", "HEAD", "--binary", "--", "*.py", racine=racine) or ""
    liste = _git("ls-files", "--others", "--exclude-standard", "--", "*.py", racine=racine) or ""
    non_suivis = {rel: _texte(os.path.join(racine, rel))
                  for rel in sorted(l for l in liste.splitlines() if l.strip())}
    return {"git_commit": commit, "git_propre": not diff and not non_suivis, "diff": diff,
            "non_suivis": non_suivis, "moteur": moteur, "sources": None}


def creer(dossier, nom, args, chemin_config, chemin_corpus, racine=RACINE):
    """Ecrit <dossier>/<nom>.archive.json (creation exclusive). Renvoie run.v2.archive.

    Arrete le programme (SystemExit) si une archive de ce nom existe deja ou si
    la config ou le corpus ne se lisent pas : rien n'a encore tourne.
    """
    config = {"nom": os.path.basename(chemin_config), "contenu": _texte(chemin_config)}
    fichiers = {}
    if os.path.isdir(chemin_corpus):
        for n in sorted(os.listdir(chemin_corpus)):
            p = os.path.join(chemin_corpus, n)
            if os.path.isfile(p):
                fichiers[n] = _texte(p)
    corpus = {"nom": os.path.basename(os.path.normpath(chemin_corpus)), "fichiers": fichiers}
    prompts = prompts_actuels()
    code = etat_code(racine)
    fichier = f"{nom}{SUFFIXE}"
    entete = {"fichier": fichier, "config": empreinte_config(config["contenu"]),
              "corpus": empreinte_corpus(fichiers), "prompts": empreinte_prompts(prompts),
              "git_commit": code["git_commit"], "git_propre": code["git_propre"]}
    arguments = {}
    for cle, valeur in sorted(vars(args).items()):
        if cle in HORS_ARGUMENTS:
            continue
        v = _jsonable(valeur)
        if v is None and valeur is not None:
            raise SystemExit(f"archive impossible : argument {cle} non serialisable")
        arguments[cle] = v
    contenu = {"format": FORMAT, "run": nom,
               "cree": datetime.now().isoformat(timespec="milliseconds"),
               "arguments": arguments, "config": config, "corpus": corpus,
               "prompts": prompts, "code": code, "entete": entete}
    os.makedirs(dossier, exist_ok=True)
    try:
        with open(os.path.join(dossier, fichier), "x", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False, indent=1)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
    except FileExistsError:
        raise SystemExit(f"archive deja presente, run non lance : {os.path.join(dossier, fichier)}")
    return entete


def lire(dossier, entete_run):
    """Contenu verifie de l'archive d'un run, d'apres son en-tete. Leve ArchiveInvalide."""
    a = entete_run.get("archive")
    if not isinstance(a, dict):
        raise ArchiveInvalide("l'en-tete du run ne designe aucune archive")
    chemin = os.path.join(dossier, a["fichier"])
    if not os.path.exists(chemin):
        raise ArchiveInvalide(f"archive absente : {chemin}")
    try:
        with open(chemin, encoding="utf-8") as f:
            contenu = json.load(f)
    except (OSError, ValueError) as e:
        raise ArchiveInvalide(f"archive illisible : {chemin} ({e})")
    if not isinstance(contenu, dict) or contenu.get("format") != FORMAT:
        raise ArchiveInvalide(f"format d'archive inconnu : {contenu.get('format')!r}"
                              if isinstance(contenu, dict) else "archive qui n'est pas un objet")
    if contenu.get("run") != entete_run.get("run"):
        raise ArchiveInvalide(f"archive du run {contenu.get('run')!r}, "
                              f"pas de {entete_run.get('run')!r}")
    try:
        calcule = {"config": empreinte_config(contenu["config"]["contenu"]),
                   "corpus": empreinte_corpus(contenu["corpus"]["fichiers"]),
                   "prompts": empreinte_prompts(contenu["prompts"])}
    except (KeyError, TypeError, AttributeError) as e:
        raise ArchiveInvalide(f"archive incomplete : {e!r}")
    for cle, valeur in calcule.items():
        if valeur != a.get(cle):
            raise ArchiveInvalide(f"{cle} : l'archive ne correspond plus a l'en-tete du run "
                                  f"({valeur} au lieu de {a.get(cle)})")
    if contenu.get("entete") != a:
        raise ArchiveInvalide("l'en-tete recopie dans l'archive differe de celui du run")
    for cle in ("arguments", "code"):
        if not isinstance(contenu.get(cle), dict):
            raise ArchiveInvalide(f"archive incomplete : {cle} absent")
    return contenu


def extraire(contenu, dossier):
    """Ecrit la config et le corpus de l'archive dans dossier, sous leurs noms
    d'origine. Renvoie (chemin_config, chemin_corpus)."""
    for n in (contenu["config"]["nom"], contenu["corpus"]["nom"]):
        if os.path.basename(n) != n or n in ("", ".", ".."):
            raise ArchiveInvalide(f"nom refuse dans l'archive : {n!r}")
    chemin_config = os.path.join(dossier, "config", contenu["config"]["nom"])
    os.makedirs(os.path.dirname(chemin_config), exist_ok=True)
    with open(chemin_config, "w", encoding="utf-8", newline="") as f:
        f.write(contenu["config"]["contenu"])
    chemin_corpus = os.path.join(dossier, contenu["corpus"]["nom"])
    os.makedirs(chemin_corpus, exist_ok=True)
    for n, texte in contenu["corpus"]["fichiers"].items():
        if os.path.basename(n) != n or n in ("", ".", ".."):
            raise ArchiveInvalide(f"nom de fichier de corpus refuse : {n!r}")
        with open(os.path.join(chemin_corpus, n), "w", encoding="utf-8", newline="") as f:
            f.write(texte)
    return chemin_config, chemin_corpus


def code_identique(contenu, racine=RACINE):
    """Le moteur actuel est-il celui du run ? (empreintes de simuler.py et ephemere/*.py)"""
    return contenu["code"].get("moteur") == empreintes_moteur(racine)
