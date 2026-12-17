"""Donnees de reference figees dans le depot (portabilite du rejeu, exigence E3).

Le rejeu P0 (verifier_comparabilite.rejouer_journal) lit la config et le corpus
d'un run au commit de reference (REFERENCE = "ref-phase1"), jamais dans la copie
de travail. Ce tag n'existait que sur la machine d'origine : un clone neuf ne
pouvait rien rejouer. Les fichiers de la reference sont donc archives ici, avec
un manifeste :

  references/<reference>/MANIFESTE.json
    reference   nom du tag d'origine
    commit      commit complet que le tag designe
    arbres      id git de chaque dossier archive (config, corpus...) a ce commit
    fichiers    chemin -> "sha256:<64 hex>" de chaque fichier archive

Le manifeste est verifie a chaque lecture : un fichier modifie, ajoute ou retire
rend la reference inutilisable (ReferenceAlteree), sans retour silencieux a une
autre source. Avec git et l'historique, tests/test_portabilite.py verifie en plus
que l'archive est octet pour octet celle du commit.

    python3 reference_figee.py --verifier ref-phase1
    python3 reference_figee.py --creer ref-phase1 config corpus corpus_neutre   # une fois
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile

RACINE = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.path.join(RACINE, "references")
MANIFESTE = "MANIFESTE.json"


class ReferenceAlteree(ValueError):
    """L'archive ne correspond plus a son manifeste."""


def dossier(reference, racine=None):
    return os.path.join(racine or DOSSIER, reference)


def existe(reference, racine=None):
    return os.path.isfile(os.path.join(dossier(reference, racine), MANIFESTE))


def lire_manifeste(reference, racine=None):
    with open(os.path.join(dossier(reference, racine), MANIFESTE), encoding="utf-8") as f:
        return json.load(f)


def _sha256(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 16), b""):
            h.update(bloc)
    return "sha256:" + h.hexdigest()


def _sous(chemin, prefixes):
    return any(chemin == p or chemin.startswith(p.rstrip("/") + "/") for p in prefixes)


def ecarts(reference, chemins=None, racine=None):
    """Ecarts entre l'archive et son manifeste, limites aux `chemins` (tous si None).

    Liste vide : l'archive est intacte. Les fichiers en trop comptent comme ecarts."""
    base = dossier(reference, racine)
    manifeste = lire_manifeste(reference, racine)
    attendus = {c: e for c, e in manifeste["fichiers"].items()
                if chemins is None or _sous(c, chemins)}
    if chemins is not None:
        absents = [p for p in chemins if not any(_sous(c, [p]) for c in manifeste["fichiers"])]
        if absents:
            return [f"chemin hors de la reference : {p}" for p in absents]
    trouves = set()
    for d, _, fichiers in os.walk(base):
        for nom in fichiers:
            rel = os.path.relpath(os.path.join(d, nom), base).replace(os.sep, "/")
            if rel == MANIFESTE or (chemins is not None and not _sous(rel, chemins)):
                continue
            trouves.add(rel)
    sortie = [f"fichier absent : {c}" for c in sorted(set(attendus) - trouves)]
    sortie += [f"fichier en trop : {c}" for c in sorted(trouves - set(attendus))]
    for c in sorted(set(attendus) & trouves):
        if _sha256(os.path.join(base, c)) != attendus[c]:
            sortie.append(f"empreinte differente : {c}")
    return sortie


def extraire(reference, chemins, destination, racine=None):
    """Copie `chemins` de l'archive verifiee dans `destination`. Leve ReferenceAlteree."""
    probleme = ecarts(reference, chemins, racine)
    if probleme:
        raise ReferenceAlteree(f"archive {reference} alteree : " + " ; ".join(probleme[:5]))
    base = dossier(reference, racine)
    for c in lire_manifeste(reference, racine)["fichiers"]:
        if _sous(c, chemins):
            cible = os.path.join(destination, c)
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            shutil.copyfile(os.path.join(base, c), cible)
    return destination


def _git(*args):
    p = subprocess.run(["git", "-C", RACINE, *args], capture_output=True)
    if p.returncode:
        raise SystemExit(f"git {' '.join(args)} : {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def creer(reference, chemins):
    """Archive `chemins` du commit `reference` (git requis). Refuse d'ecraser."""
    base = dossier(reference)
    if os.path.exists(base):
        raise SystemExit(f"{base} existe deja : on n'ecrase jamais une reference figee")
    commit = _git("rev-parse", f"{reference}^{{commit}}").decode().strip()
    arbres = {p: _git("rev-parse", f"{commit}:{p}").decode().strip() for p in chemins}
    with tarfile.open(fileobj=io.BytesIO(_git("archive", "--format=tar", commit, *chemins))) as t:
        t.extractall(base, filter="data")
    fichiers = {}
    for d, _, noms in os.walk(base):
        for nom in noms:
            rel = os.path.relpath(os.path.join(d, nom), base).replace(os.sep, "/")
            fichiers[rel] = _sha256(os.path.join(d, nom))
    with open(os.path.join(base, MANIFESTE), "w", encoding="utf-8") as f:
        json.dump({"reference": reference, "commit": commit, "arbres": arbres,
                   "fichiers": dict(sorted(fichiers.items()))}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return base


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--verifier", metavar="REFERENCE")
    g.add_argument("--creer", nargs="+", metavar=("REFERENCE", "CHEMIN"))
    args = p.parse_args(argv)
    if args.creer:
        if len(args.creer) < 2:
            p.error("--creer REFERENCE CHEMIN [CHEMIN ...]")
        print(f"ecrit : {os.path.relpath(creer(args.creer[0], args.creer[1:]), RACINE)}")
        return 0
    if not existe(args.verifier):
        print(f"aucune archive pour {args.verifier} dans {os.path.relpath(DOSSIER, RACINE)}/")
        return 1
    probleme = ecarts(args.verifier)
    m = lire_manifeste(args.verifier)
    print(f"{args.verifier} (commit {m['commit'][:12]}) : {len(m['fichiers'])} fichiers, "
          + ("intacte" if not probleme else f"{len(probleme)} ecart(s)"))
    for e in probleme:
        print("  " + e)
    return 1 if probleme else 0


if __name__ == "__main__":
    sys.exit(main())
