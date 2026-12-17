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

Mesures de H5 (PREDICTIONS_V2.md), jour par jour et par run :
  principale     inter = similarite cosinus moyenne entre les descriptions
                 d'agents DIFFERENTS le meme jour ; intra = similarite moyenne
                 entre la description d'un agent et SA description precedente
                 (son dernier jour decrit). Deux courbes a comparer : un sens
                 partage monte l'inter ; un agent qui se repete monte l'intra.
  secondaire     indice par agents distincts = part des agents du jour dont la
                 description tombe dans la grappe la plus representee ce jour-la.
  hasard         pour les deux mesures : les descriptions d'un run sont melangees
                 entre toutes ses cases (agent, jour), la structure des cases
                 restant la meme ; --permutations tirages (1000), graine fixe
                 (--graine). On rapporte la moyenne du hasard, son intervalle
                 2,5 %-97,5 % et p = (1 + nb de permutations >= observe) / (1 + N).
                 Le melange se fait a l'interieur d'un run (les runs sont
                 independants) et entre les jours : un melange limite a chaque
                 jour laisserait l'inter inchange.
  Resolution : avec peu d'agents par jour, p par jour reste grossier (5 agents :
  rarement sous 0,02). Lire les courbes sur l'ensemble des jours, pas un jour isole.
  Les embeddings ne sont calcules qu'une fois par texte distinct ; les
  permutations ne font que reindexer la matrice de similarite.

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


# Ollama 0.40.22 + bge-m3 refuse une requete d'environ 300 textes (HTTP 400, son
# tokeniseur s'arrete) ; 200 passent. Les textes partent donc par lots fixes.
LOT_EMBEDDINGS = 64


def plongeur_ollama(nom, lot=LOT_EMBEDDINGS):
    def une_requete(textes):
        corps = json.dumps({"model": nom, "input": list(textes)}).encode("utf-8")
        req = urllib.request.Request(f"{OLLAMA}/api/embed", data=corps,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as rep:
            return np.array(json.loads(rep.read().decode("utf-8"))["embeddings"], dtype=float)

    def plonger(textes):
        textes = list(textes)
        if not textes:
            return np.zeros((0, 1))
        return np.vstack([une_requete(textes[i:i + lot]) for i in range(0, len(textes), lot)])
    return plonger


# ------------------------------------------------------------ regroupement
def distances_cosinus(x):
    x = np.asarray(x, dtype=float)
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n == 0] = 1.0
    u = x / n
    return np.clip(1.0 - u @ u.T, 0.0, 2.0)


def cah_moyenne(d, kmax=None):
    """Classification ascendante hierarchique, lien moyen. Renvoie les partitions :
    partitions[k] = etiquettes (0..k-1, dans l'ordre du plus petit indice de chaque
    groupe) pour k groupes ; toutes les partitions si kmax est None, sinon celles
    de k <= kmax seulement (et k = n).

    Mise a jour de Lance-Williams : la distance moyenne entre le groupe fusionne
    (a + b) et un groupe c vaut (|a| d(a, c) + |b| d(b, c)) / (|a| + |b|), egale a
    la moyenne des distances entre leurs elements : meme algorithme que la
    moyenne recalculee bloc par bloc, en O(n^2) par fusion au lieu de O(n^3).
    Egalites : la paire (a, b), a < b, la premiere dans l'ordre lexicographique,
    comme avant ; le groupe garde l'indice a."""
    n = len(d)
    s = np.array(d, dtype=float, copy=True)
    np.fill_diagonal(s, np.inf)
    taille = np.ones(n)
    groupes = {i: [i] for i in range(n)}
    partitions = {n: list(range(n))}

    def etiquettes():
        e = [0] * n
        for k, cle in enumerate(sorted(groupes)):
            for i in groupes[cle]:
                e[i] = k
        return e

    while len(groupes) > 1:
        a, b = divmod(int(np.argmin(s)), n)
        a, b = min(a, b), max(a, b)
        nouvelle = (taille[a] * s[a] + taille[b] * s[b]) / (taille[a] + taille[b])
        s[a, :] = nouvelle
        s[:, a] = nouvelle
        s[a, a] = np.inf
        s[b, :] = np.inf
        s[:, b] = np.inf
        taille[a] += taille[b]
        groupes[a] = groupes[a] + groupes.pop(b)
        if kmax is None or len(groupes) <= kmax:
            partitions[len(groupes)] = etiquettes()
    return partitions


def silhouette(d, etiquettes):
    """Silhouette moyenne (distance precalculee). None si moins de 2 groupes."""
    e = np.asarray(etiquettes)
    ks = np.unique(e)
    if len(ks) < 2 or len(ks) >= len(e):
        return None
    d = np.asarray(d, dtype=float)
    sommes = np.stack([d[:, e == k].sum(axis=1) for k in ks], axis=1)   # (n, K)
    effectifs = np.array([(e == k).sum() for k in ks])
    propre = np.searchsorted(ks, e)
    n = len(e)
    seul = effectifs[propre] == 1
    a = sommes[np.arange(n), propre] / np.maximum(effectifs[propre] - 1, 1)
    autres = sommes / effectifs
    autres[np.arange(n), propre] = np.inf
    b = autres.min(axis=1)
    m = np.maximum(a, b)
    s = np.where(m > 0, (b - a) / np.where(m > 0, m, 1), 0.0)
    s[seul] = 0.0
    return float(s.mean())


def regrouper(vecteurs, kmax=8, seuil=0.25):
    """(etiquettes, k, silhouettes par k, retenu). retenu=False : pas de structure."""
    n = len(vecteurs)
    if n < 3:
        return [0] * n, 1, {}, False
    d = distances_cosinus(vecteurs)
    partitions = cah_moyenne(d, kmax)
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


def _cases(entrees):
    """Par run : les cases (jour, agent) dans l'ordre, les paires d'agents differents
    le meme jour, et les paires (case precedente, case) d'un meme agent."""
    par_run = defaultdict(list)
    for run, jour, agent, texte in entrees:
        par_run[run].append((jour, agent, texte))
    structure = {}
    for run, cases in par_run.items():
        cases.sort()
        jours = np.array([j for j, _, _ in cases])
        inter = [(i, k) for i in range(len(cases)) for k in range(i + 1, len(cases))
                 if cases[i][0] == cases[k][0]]
        intra, dernier = [], {}
        for i, (_, agent, _) in enumerate(cases):
            if agent in dernier:
                intra.append((dernier[agent], i))
            dernier[agent] = i
        structure[run] = (cases, jours, inter, intra)
    return structure


def _moyennes_par_jour(sim, paires, jours_paires, jours):
    """{jour: moyenne de sim sur les paires de ce jour}, jours sans paire absents."""
    if not paires:
        return {}
    a = np.array([i for i, _ in paires])
    b = np.array([k for _, k in paires])
    v = sim[a, b]
    sortie = {}
    for j in jours:
        m = jours_paires == j
        if m.any():
            sortie[j] = v[m].mean(axis=-1) if v.ndim == 1 else v[:, m].mean(axis=1)
    return sortie


def mesures_h5(entrees, vecteur_de, grappe_de, permutations=1000, graine=0):
    """Lignes (run, jour) : inter, intra et indice par agents distincts, observes
    et sous le hasard (descriptions melangees entre cases du run)."""
    rng = np.random.default_rng(graine)
    lignes = []
    for run, (cases, jours, inter, intra) in sorted(_cases(entrees).items()):
        n = len(cases)
        x = np.array([vecteur_de[t] for _, _, t in cases], dtype=float)
        x = x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
        sim = x @ x.T
        g = np.array([grappe_de[t] for _, _, t in cases])
        j_inter = np.array([jours[i] for i, _ in inter]) if inter else np.array([])
        j_intra = np.array([jours[k] for _, k in intra]) if intra else np.array([])
        liste_jours = sorted(set(jours.tolist()))
        perms = np.array([rng.permutation(n) for _ in range(permutations)])

        def indice(etiquettes):
            # etiquettes : (P, n) ; part des agents du jour dans la grappe majoritaire
            out = {}
            for j in liste_jours:
                m = jours == j
                e = etiquettes[:, m]
                out[j] = np.array([np.bincount(r).max() for r in e]) / m.sum()
            return out

        obs = {"inter": _moyennes_par_jour(sim, inter, j_inter, liste_jours),
               "intra": _moyennes_par_jour(sim, intra, j_intra, liste_jours),
               "indice_agents": {j: v[0] for j, v in indice(g[None, :]).items()}}
        nul = {"inter": {}, "intra": {}, "indice_agents": indice(g[perms])}
        for nom, paires, jp in (("inter", inter, j_inter), ("intra", intra, j_intra)):
            if paires:
                a = np.array([i for i, _ in paires])
                b = np.array([k for _, k in paires])
                v = sim[perms[:, a], perms[:, b]]          # (P, nb paires)
                for j in liste_jours:
                    m = jp == j
                    if m.any():
                        nul[nom][j] = v[:, m].mean(axis=1)
        for j in liste_jours:
            ligne = {"run": run, "jour": j, "agents": int((jours == j).sum())}
            for nom in ("inter", "intra", "indice_agents"):
                o, h = obs[nom].get(j), nul[nom].get(j)
                if o is None or h is None:
                    ligne.update({nom: None, f"{nom}_hasard": None, f"{nom}_hasard_bas": None,
                                  f"{nom}_hasard_haut": None, f"{nom}_p": None})
                    continue
                ligne.update({nom: round(float(o), 4),
                              f"{nom}_hasard": round(float(h.mean()), 4),
                              f"{nom}_hasard_bas": round(float(np.percentile(h, 2.5)), 4),
                              f"{nom}_hasard_haut": round(float(np.percentile(h, 97.5)), 4),
                              f"{nom}_p": round(float((1 + (h >= o - 1e-12).sum())
                                                      / (1 + len(h))), 4)})
            lignes.append(ligne)
    return lignes


def agents_par_grappe(entrees, grappe_de):
    """Nombre d'agents distincts passes par chaque grappe (diagnostic : une grappe
    d'un seul agent est sa maniere de parler, pas un sens partage)."""
    qui = defaultdict(set)
    for run, _, agent, t in entrees:
        qui[grappe_de[t]].add((run, agent))
    return {g: len(v) for g, v in sorted(qui.items())}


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
def classer(entrees, plonger, annotateur=None, kmax=8, seuil=0.25, graine=0,
            permutations=1000):
    textes = sorted({t for *_, t in entrees})
    vecteurs = plonger(textes) if textes else np.zeros((0, 1))
    etiquettes, k, scores, retenu = regrouper(vecteurs, kmax, seuil)
    grappe_de = dict(zip(textes, etiquettes))
    grappes = defaultdict(list)
    for *_, t in entrees:
        grappes[grappe_de[t]].append(t)
    noms = annoter(grappes, annotateur, graine) if annotateur else {}
    dist, indice = par_jour(entrees, grappe_de)
    vecteur_de = dict(zip(textes, vecteurs))
    h5 = mesures_h5(entrees, vecteur_de, grappe_de, permutations, graine) if textes else []
    par_agents = agents_par_grappe(entrees, grappe_de)
    return {"textes_distincts": len(textes), "descriptions": len(entrees), "k": k,
            "permutations": permutations, "graine": graine, "h5": h5,
            "structure_retenue": retenu, "silhouettes": scores, "seuil_silhouette": seuil,
            "grappes": {g: {"etiquette": noms.get(g), "effectif": len(v),
                            "agents_distincts": par_agents[g],
                            "exemples": Counter(v).most_common(5)}
                        for g, v in sorted(grappes.items())},
            "par_jour": dist, "indice": indice}


def ecrire(resultat, sortie):
    os.makedirs(sortie, exist_ok=True)
    resume = {k: v for k, v in resultat.items() if k not in ("par_jour", "indice", "h5")}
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
    if resultat.get("h5"):
        with open(os.path.join(sortie, "h5_similarites.csv"), "w", newline="",
                  encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(resultat["h5"][0]))
            w.writeheader()
            w.writerows(resultat["h5"])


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
    p.add_argument("--permutations", type=int, default=1000,
                   help="melanges des descriptions pour la reference de hasard (H5)")
    p.add_argument("--sortie", default=None)
    a = p.parse_args(argv)
    entrees = lire_sens(a.runs)
    if not entrees:
        raise SystemExit("Aucune description libre (sens_libre) dans ces journaux : "
                         "ce ne sont pas des runs V2 avec agents LLM.")
    verifier_modele(a.modele_embedding)
    annot = None if a.sans_etiquettes else annotateur_ollama(a.annotateur, a.graine)
    r = classer(entrees, plongeur_ollama(a.modele_embedding), annot, a.kmax,
                a.seuil_silhouette, a.graine, a.permutations)
    nom = "_".join(os.path.basename(c).rsplit(".jsonl", 1)[0] for c in a.runs)[:80]
    sortie = a.sortie or os.path.join(RACINE, "resultats", "sens", nom)
    ecrire(r, sortie)
    print(f"{r['descriptions']} descriptions, {r['textes_distincts']} textes distincts, "
          f"k = {r['k']} ({'structure retenue' if r['structure_retenue'] else 'aucune structure'}"
          f" au seuil {a.seuil_silhouette})")
    print(f"Ecrit dans {sortie}")


if __name__ == "__main__":
    main()
