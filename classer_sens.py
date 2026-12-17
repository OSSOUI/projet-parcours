"""Classement a posteriori des sens libres d'un run V2 (lot 4.3).

Lit les descriptions libres (decision.v1.sens_libre) d'un ou plusieurs
journaux V2, les plonge dans un espace d'embeddings (Ollama, local), les
regroupe, fait nommer chaque groupe par un annotateur LLM a l'aveugle, et
ecrit la distribution des sens par jour et l'indice de sens partage.

Rien de ceci ne tourne pendant une simulation : la V2 fonctionne sans.

Criteres, explicites :
  regroupement   classification ascendante hierarchique, lien moyen, distance
                 cosinus ; nombre de groupes k choisi dans [2, kmax] par la
                 silhouette moyenne la plus haute. Si cette silhouette reste
                 sous --seuil-silhouette (0,25 par defaut), aucune structure
                 n'est retenue : un seul groupe, et le rapport le dit.
  annotateur     ne voit QUE les textes d'un groupe (ni agent, ni profil, ni
                 jour, ni categorie), dans un ordre melange a graine fixe.
  indice         indice de sens partage d'un jour = part de la plus grande
                 grappe parmi les descriptions du jour (la derniere de chaque
                 agent ce jour-la).

Modele d'embedding : il doit deja etre installe. Ce script ne telecharge
rien ; s'il manque, il s'arrete et donne la commande (ollama pull ...).

Usage :
  python classer_sens.py runs/<run>.jsonl [autres runs] \\
      [--modele-embedding bge-m3] [--annotateur qwen2.5:7b] [--sans-etiquettes] \\
      [--kmax 8] [--seuil-silhouette 0.25] [--sortie resultats/sens/<nom>]
"""
import argparse
import csv
import json
import os
import random
import sys
import urllib.request
from collections import Counter, defaultdict

import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
OLLAMA = os.environ.get("OLLAMA_HOTE", "http://localhost:11434")
MAX_TEXTES_ANNOTATEUR = 15

CONSIGNE_ANNOTATEUR = """Voici des phrases courtes, ecrites par differentes personnes, qui
disent chacune ce qu'un ruban porte au poignet veut dire pour elles.

{textes}

Donne a ce groupe de phrases une etiquette courte (5 mots au plus) qui dit ce
qu'elles ont en commun. Reponds uniquement par un objet JSON :
{{"etiquette": "..."}}"""


# --------------------------------------------------------------- lecture
def lire_sens(chemins):
    """[(run, jour, agent, texte)] : la derniere description de chaque agent, chaque jour."""
    derniers = {}
    for chemin in chemins:
        run = os.path.basename(chemin).rsplit(".jsonl", 1)[0]
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                e = json.loads(ligne)
                if e.get("schema") != "decision.v1" or not e.get("sens_libre") \
                        or not e.get("valide", True):
                    continue
                jour = e["t_sim"] // 1440 + 1
                derniers[(run, jour, e["agent"])] = e["sens_libre"].strip()
    return [(r, j, a, t) for (r, j, a), t in sorted(derniers.items())]


# ------------------------------------------------------------ embeddings
def modeles_installes():
    with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as rep:
        return {m["name"] for m in json.loads(rep.read().decode("utf-8"))["models"]}


def verifier_modele(nom):
    """Arrete le script si le modele d'embedding n'est pas installe (sans le telecharger)."""
    try:
        installes = modeles_installes()
    except OSError as e:
        raise SystemExit(f"Ollama ne repond pas sur {OLLAMA} : {e}")
    if nom not in installes and f"{nom}:latest" not in installes:
        raise SystemExit(
            f"Modele d'embedding absent : {nom}. Installes : {', '.join(sorted(installes))}.\n"
            f"Ce script ne telecharge rien. Pour l'installer :\n  ollama pull {nom}")


def plongeur_ollama(nom):
    def plonger(textes):
        corps = json.dumps({"model": nom, "input": list(textes)}).encode("utf-8")
        req = urllib.request.Request(f"{OLLAMA}/api/embed", data=corps,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as rep:
            return np.array(json.loads(rep.read().decode("utf-8"))["embeddings"], dtype=float)
    return plonger


# ------------------------------------------------------------ regroupement
def distances_cosinus(x):
    x = np.asarray(x, dtype=float)
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n == 0] = 1.0
    u = x / n
    return np.clip(1.0 - u @ u.T, 0.0, 2.0)


def cah_moyenne(d):
    """Classification ascendante hierarchique, lien moyen. Renvoie la suite des
    partitions : partitions[k] = etiquettes (0..k-1) pour k groupes."""
    n = len(d)
    groupes = {i: [i] for i in range(n)}
    partitions = {n: list(range(n))}
    while len(groupes) > 1:
        cles = sorted(groupes)
        meilleur = None
        for ia, a in enumerate(cles):
            for b in cles[ia + 1:]:
                moy = d[np.ix_(groupes[a], groupes[b])].mean()
                if meilleur is None or moy < meilleur[0]:
                    meilleur = (moy, a, b)
        _, a, b = meilleur
        groupes[a] = groupes[a] + groupes.pop(b)
        etiquettes = [0] * n
        for k, cle in enumerate(sorted(groupes, key=lambda c: min(groupes[c]))):
            for i in groupes[cle]:
                etiquettes[i] = k
        partitions[len(groupes)] = etiquettes
    return partitions


def silhouette(d, etiquettes):
    """Silhouette moyenne (distance precalculee). None si moins de 2 groupes."""
    etiquettes = np.asarray(etiquettes)
    ks = np.unique(etiquettes)
    if len(ks) < 2 or len(ks) >= len(etiquettes):
        return None
    s = []
    for i in range(len(etiquettes)):
        meme = etiquettes == etiquettes[i]
        if meme.sum() == 1:
            s.append(0.0)
            continue
        a = d[i, meme].sum() / (meme.sum() - 1)
        b = min(d[i, etiquettes == k].mean() for k in ks if k != etiquettes[i])
        s.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)
    return float(np.mean(s))


def regrouper(vecteurs, kmax=8, seuil=0.25):
    """(etiquettes, k, silhouettes par k, retenu). retenu=False : pas de structure."""
    n = len(vecteurs)
    if n < 3:
        return [0] * n, 1, {}, False
    d = distances_cosinus(vecteurs)
    partitions = cah_moyenne(d)
    scores = {k: silhouette(d, partitions[k]) for k in range(2, min(kmax, n - 1) + 1)}
    scores = {k: v for k, v in scores.items() if v is not None}
    if not scores:
        return [0] * n, 1, {}, False
    k = max(scores, key=lambda c: (scores[c], -c))
    if scores[k] < seuil:
        return [0] * n, 1, scores, False
    return partitions[k], k, scores, True


# --------------------------------------------------------------- mesures
def par_jour(entrees, grappe_de):
    """{(run, jour): Counter(grappe)} ; et l'indice de sens partage par (run, jour)."""
    dist = defaultdict(Counter)
    for run, jour, _, texte in entrees:
        dist[(run, jour)][grappe_de[texte]] += 1
    indice = {cle: max(c.values()) / sum(c.values()) for cle, c in dist.items()}
    return dist, indice


def annoter(grappes, annotateur, graine=0):
    """Une etiquette par grappe, vue a l'aveugle : les textes seuls, melanges."""
    etiquettes = {}
    for g, textes in sorted(grappes.items()):
        choix = sorted(set(textes))
        random.Random(f"annotateur:{graine}:{g}").shuffle(choix)
        choix = choix[:MAX_TEXTES_ANNOTATEUR]
        etiquettes[g] = annotateur(choix)
    return etiquettes


def annotateur_ollama(modele, graine=0):
    sys.path.insert(0, RACINE)
    from ephemere.llm import ClientLLM
    client = ClientLLM("ollama", {"llm_grand": modele}, pause=0.0, temperature=0.0,
                       graine=graine)

    def nommer(textes):
        consigne = CONSIGNE_ANNOTATEUR.format(textes="\n".join(f"- {t}" for t in textes))
        r = client.json("Tu reponds uniquement par un objet JSON.", consigne, "llm_grand",
                        cle="annotation:" + "|".join(textes))
        return str((r or {}).get("etiquette", "")).strip()[:60] or None
    return nommer


# ---------------------------------------------------------------- execution
def classer(entrees, plonger, annotateur=None, kmax=8, seuil=0.25, graine=0):
    textes = sorted({t for *_, t in entrees})
    vecteurs = plonger(textes) if textes else np.zeros((0, 1))
    etiquettes, k, scores, retenu = regrouper(vecteurs, kmax, seuil)
    grappe_de = dict(zip(textes, etiquettes))
    grappes = defaultdict(list)
    for *_, t in entrees:
        grappes[grappe_de[t]].append(t)
    noms = annoter(grappes, annotateur, graine) if annotateur else {}
    dist, indice = par_jour(entrees, grappe_de)
    return {"textes_distincts": len(textes), "descriptions": len(entrees), "k": k,
            "structure_retenue": retenu, "silhouettes": scores, "seuil_silhouette": seuil,
            "grappes": {g: {"etiquette": noms.get(g), "effectif": len(v),
                            "exemples": Counter(v).most_common(5)}
                        for g, v in sorted(grappes.items())},
            "par_jour": dist, "indice": indice}


def ecrire(resultat, sortie):
    os.makedirs(sortie, exist_ok=True)
    resume = {k: v for k, v in resultat.items() if k not in ("par_jour", "indice")}
    resume["silhouettes"] = {str(k): round(v, 4) for k, v in resume["silhouettes"].items()}
    with open(os.path.join(sortie, "grappes.json"), "w", encoding="utf-8") as f:
        json.dump(resume, f, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(sortie, "sens_par_jour.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "jour", "grappe", "etiquette", "effectif", "part"])
        for (run, jour), c in sorted(resultat["par_jour"].items()):
            total = sum(c.values())
            for g, n in sorted(c.items()):
                w.writerow([run, jour, g, resultat["grappes"][g]["etiquette"] or "", n,
                            round(n / total, 4)])
    with open(os.path.join(sortie, "indice_sens_partage.csv"), "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "jour", "descriptions", "indice_sens_partage"])
        for (run, jour), v in sorted(resultat["indice"].items()):
            w.writerow([run, jour, sum(resultat["par_jour"][(run, jour)].values()), round(v, 4)])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--modele-embedding", default="bge-m3")
    p.add_argument("--annotateur", default="qwen2.5:7b")
    p.add_argument("--sans-etiquettes", action="store_true")
    p.add_argument("--kmax", type=int, default=8)
    p.add_argument("--seuil-silhouette", type=float, default=0.25)
    p.add_argument("--graine", type=int, default=0)
    p.add_argument("--sortie", default=None)
    a = p.parse_args(argv)
    entrees = lire_sens(a.runs)
    if not entrees:
        raise SystemExit("Aucune description libre (sens_libre) dans ces journaux : "
                         "ce ne sont pas des runs V2 avec agents LLM.")
    verifier_modele(a.modele_embedding)
    annot = None if a.sans_etiquettes else annotateur_ollama(a.annotateur, a.graine)
    r = classer(entrees, plongeur_ollama(a.modele_embedding), annot, a.kmax,
                a.seuil_silhouette, a.graine)
    nom = "_".join(os.path.basename(c).rsplit(".jsonl", 1)[0] for c in a.runs)[:80]
    sortie = a.sortie or os.path.join(RACINE, "resultats", "sens", nom)
    ecrire(r, sortie)
    print(f"{r['descriptions']} descriptions, {r['textes_distincts']} textes distincts, "
          f"k = {r['k']} ({'structure retenue' if r['structure_retenue'] else 'aucune structure'}"
          f" au seuil {a.seuil_silhouette})")
    print(f"Ecrit dans {sortie}")


if __name__ == "__main__":
    main()
