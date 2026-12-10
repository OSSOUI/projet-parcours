"""Phase 4.2 : metriques de reseau, a une date ou sur des fenetres de temps.

Bibliotheque standard seulement. Les normalisations suivent celles de networkx
(controle croise : tests/croisement_networkx_phase4.py) ; chaque fonction rend
None AVEC une raison quand ses hypotheses ne tiennent pas, plutot qu'un nombre
sans interpretation.

    graphe_agents(proj, types, debut, fin)  graphe agent -> agent d'une fenetre
    structure(G)        noeuds, aretes, densite, composantes, degres, centralisation
    centralites(G)      degres, intermediarite, proximite, harmonique, spectrale
    louvain(G)          communautes (Louvain deterministe), modularite
    signification_modularite(G)  modularite comparee a des graphes au hasard
                        de memes degres (la modularite d'un graphe aleatoire
                        n'est pas nulle)
    comparer_partitions(p, q)    NMI et ARI (communautes contre groupes declares)
    participation(G, partition)  coefficient de participation (agents de liaison)
    assortativite(G, attribut)   assortativite d'un attribut categoriel
    evolution(proj, ...)         une serie de fenetres : aretes nees, disparues,
                                 durees, densite, communautes et leur suivi

Un graphe garde TOUS les agents de la population, isoles compris : la densite
et les composantes en dependent.
"""
import math
import random
from collections import Counter, defaultdict, deque

JOUR = 1440


class Graphe:
    """Graphe pondere simple, oriente ou non ; les boucles sont comptees, pas gardees."""

    def __init__(self, noeuds, oriente=True):
        self.oriente = oriente
        self.noeuds = sorted(set(noeuds))
        self.succ = {n: {} for n in self.noeuds}
        self.pred = {n: {} for n in self.noeuds} if oriente else self.succ
        self.boucles = 0

    def ajouter(self, u, v, poids=1.0):
        for n in (u, v):
            if n not in self.succ:
                raise KeyError(f"noeud inconnu : {n}")
        if u == v:
            self.boucles += 1
            return
        self.succ[u][v] = self.succ[u].get(v, 0.0) + poids
        if self.oriente:
            self.pred[v][u] = self.pred[v].get(u, 0.0) + poids
        else:
            self.succ[v][u] = self.succ[v].get(u, 0.0) + poids

    def aretes(self):
        """(u, v, poids), chaque arete une fois (u < v si non oriente)."""
        return [(u, v, w) for u in self.noeuds for v, w in sorted(self.succ[u].items())
                if self.oriente or u < v]

    def non_oriente(self):
        """Version symetrique : les poids des deux sens s'ajoutent."""
        g = Graphe(self.noeuds, oriente=False)
        for u, v, w in self.aretes():
            g.ajouter(u, v, w)
        return g

    def voisins(self, n):
        """Voisins sans orientation (successeurs et predecesseurs)."""
        return set(self.succ[n]) | set(self.pred[n])

    def __len__(self):
        return len(self.noeuds)


# --------------------------------------------------------------------------
# Construction depuis la projection (graphe_social.py)

def graphe_agents(proj, types, debut=None, fin=None, oriente=True, filtre=None):
    """Graphe agent -> agent (sens de l'influence : de -> vers) sur [debut, fin).

    types : types d'aretes de la projection retenus (ex. ("A_LU", "A_ENVOYE")) ;
    le poids est le nombre d'interactions. filtre(arete) -> bool, facultatif.
    Les aretes dont un bout n'est pas un agent (injection) sont ignorees.
    """
    agents = proj.agents()
    g = Graphe(agents, oriente=oriente)
    connus = set(agents)
    for a in proj.liste_aretes():
        if a["type"] not in types or a["de"] not in connus or a["vers"] not in connus:
            continue
        t = a["t_sim"]
        if (debut is not None and t < debut) or (fin is not None and t >= fin):
            continue
        if filtre is not None and not filtre(a):
            continue
        g.ajouter(a["de"], a["vers"], 1.0)
    return g


# --------------------------------------------------------------------------
# Structure globale

def _composantes(g, fortes=False):
    if not fortes or not g.oriente:
        vu, comps = set(), []
        for s in g.noeuds:
            if s in vu:
                continue
            comp, file = [], deque([s])
            vu.add(s)
            while file:
                u = file.popleft()
                comp.append(u)
                for v in g.voisins(u):
                    if v not in vu:
                        vu.add(v)
                        file.append(v)
            comps.append(sorted(comp))
        return sorted(comps, key=lambda c: (-len(c), c))
    # Kosaraju iteratif
    ordre, vu = [], set()
    for s in g.noeuds:
        if s in vu:
            continue
        pile = [(s, iter(sorted(g.succ[s])))]
        vu.add(s)
        while pile:
            u, it = pile[-1]
            for v in it:
                if v not in vu:
                    vu.add(v)
                    pile.append((v, iter(sorted(g.succ[v]))))
                    break
            else:
                pile.pop()
                ordre.append(u)
    comps, vu = [], set()
    for s in reversed(ordre):
        if s in vu:
            continue
        comp, pile = [], [s]
        vu.add(s)
        while pile:
            u = pile.pop()
            comp.append(u)
            for v in g.pred[u]:
                if v not in vu:
                    vu.add(v)
                    pile.append(v)
        comps.append(sorted(comp))
    return sorted(comps, key=lambda c: (-len(c), c))


def structure(g):
    n = len(g)
    ar = g.aretes()
    m = len(ar)
    r = {"noeuds": n, "aretes": m, "poids_total": sum(w for _, _, w in ar),
         "oriente": g.oriente, "boucles_ignorees": g.boucles}
    if n < 2:
        r.update(densite=None, raison_densite="moins de 2 noeuds")
    else:
        r["densite"] = m / (n * (n - 1)) if g.oriente else 2 * m / (n * (n - 1))
    comps = _composantes(g)
    r["composantes"] = len(comps)
    r["plus_grande_composante"] = len(comps[0]) if comps else 0
    r["isoles"] = sum(1 for u in g.noeuds if not g.voisins(u))
    if g.oriente:
        r["composantes_fortes"] = len(_composantes(g, fortes=True))
        dout = {u: len(g.succ[u]) for u in g.noeuds}
        din = {u: len(g.pred[u]) for u in g.noeuds}
        r["degre_moyen_sortant"] = m / n if n else None
        r["distribution_degre_entrant"] = dict(sorted(Counter(din.values()).items()))
        r["distribution_degre_sortant"] = dict(sorted(Counter(dout.values()).items()))
        reciproques = sum(1 for u, v, _ in ar if u in g.succ[v])
        r["reciprocite"] = reciproques / m if m else None
        # Centralisation de Freeman (degre), denominateur du graphe en etoile oriente
        if n >= 2:
            for nom, d in (("entrant", din), ("sortant", dout)):
                mx = max(d.values())
                r[f"centralisation_degre_{nom}"] = sum(mx - x for x in d.values()) / (n - 1) ** 2
    else:
        deg = {u: len(g.succ[u]) for u in g.noeuds}
        r["degre_moyen"] = 2 * m / n if n else None
        r["distribution_degre"] = dict(sorted(Counter(deg.values()).items()))
        if n >= 3:
            mx = max(deg.values())
            r["centralisation_degre"] = sum(mx - x for x in deg.values()) / ((n - 1) * (n - 2))
        else:
            r["centralisation_degre"] = None
    return r


# --------------------------------------------------------------------------
# Centralites

def _bfs(g, s, sens="succ"):
    adj = g.succ if sens == "succ" else g.pred
    dist, file = {s: 0}, deque([s])
    while file:
        u = file.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                file.append(v)
    return dist


def intermediarite(g):
    """Brandes, chemins non ponderes ; normalisation de networkx (normalized=True)."""
    cb = dict.fromkeys(g.noeuds, 0.0)
    for s in g.noeuds:
        pile, pred = [], {w: [] for w in g.noeuds}
        sigma = dict.fromkeys(g.noeuds, 0.0)
        sigma[s] = 1.0
        dist = {s: 0}
        file = deque([s])
        while file:
            v = file.popleft()
            pile.append(v)
            for w in g.succ[v]:
                if w not in dist:
                    dist[w] = dist[v] + 1
                    file.append(w)
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    pred[w].append(v)
        delta = dict.fromkeys(g.noeuds, 0.0)
        while pile:
            w = pile.pop()
            for v in pred[w]:
                delta[v] += sigma[v] / sigma[w] * (1 + delta[w])
            if w != s:
                cb[w] += delta[w]
    n = len(g)
    if n > 2:
        echelle = 1 / ((n - 1) * (n - 2))
        cb = {k: v * echelle for k, v in cb.items()}
    elif not g.oriente:
        cb = {k: v * 0.5 for k, v in cb.items()}
    return cb


def proximite(g):
    """Closeness de Wasserman-Faust (comme networkx, wf_improved=True).

    Orientee : distances VERS le noeud (networkx), c'est-a-dire a quel point les
    autres l'atteignent. Valable sur un graphe non connexe grace a la correction
    WF, qui penalise les petites composantes.
    """
    n, r = len(g), {}
    for u in g.noeuds:
        d = _bfs(g, u, "pred" if g.oriente else "succ")
        tot = sum(d.values())
        if tot > 0 and n > 1:
            c = (len(d) - 1) / tot
            r[u] = c * (len(d) - 1) / (n - 1)
        else:
            r[u] = 0.0
    return r


def harmonique(g, sens="sortant"):
    """Somme des 1/d(u, v) vers les noeuds atteints, divisee par n - 1.

    sortant : portee de u (qui il atteint) ; entrant : qui l'atteint. Definie
    sur un graphe non connexe (une distance infinie compte 0).
    """
    n, r = len(g), {}
    for u in g.noeuds:
        d = _bfs(g, u, "succ" if sens == "sortant" or not g.oriente else "pred")
        r[u] = sum(1 / x for x in d.values() if x > 0) / (n - 1) if n > 1 else 0.0
    return r


def spectrale(g, iterations=100, tolerance=1e-6):
    """Centralite spectrale (vecteur propre), comme networkx.eigenvector_centrality.

    Seulement sur un graphe NON oriente, CONNEXE, avec au moins une arete : sur
    un graphe oriente ou en plusieurs morceaux, le vecteur propre dominant
    n'existe pas ou n'est pas unique, et le nombre n'aurait pas de sens.
    Rend (valeurs, None) ou (None, raison).
    """
    if g.oriente:
        return None, "graphe oriente"
    if not g.aretes():
        return None, "aucune arete"
    if len(_composantes(g)) > 1:
        return None, "graphe non connexe"
    n = len(g)
    x = {u: 1.0 / n for u in g.noeuds}
    for _ in range(iterations):
        dernier = x
        x = dict(dernier)
        for u in g.noeuds:
            for v, w in g.succ[u].items():
                x[v] += dernier[u] * w
        norme = math.sqrt(sum(v * v for v in x.values())) or 1.0
        x = {k: v / norme for k, v in x.items()}
        if sum(abs(x[k] - dernier[k]) for k in x) < n * tolerance:
            return x, None
    return None, f"pas de convergence en {iterations} iterations"


def centralites(g, premiers=5):
    """Les centralites d'un graphe, et les agents structurants (les premiers de chacune)."""
    r = {}
    if g.oriente:
        r["degre_entrant"] = {u: len(g.pred[u]) for u in g.noeuds}
        r["degre_sortant"] = {u: len(g.succ[u]) for u in g.noeuds}
    else:
        r["degre"] = {u: len(g.succ[u]) for u in g.noeuds}
    r["intermediarite"] = intermediarite(g)
    r["proximite"] = proximite(g)
    r["harmonique_sortante" if g.oriente else "harmonique"] = harmonique(g)
    sp, raison = spectrale(g)
    r["spectrale"] = sp
    if raison:
        r["spectrale_raison"] = raison
    r["structurants"] = {k: [u for u, _ in sorted(v.items(), key=lambda x: (-x[1], x[0]))[:premiers]
                             if _ > 0]
                         for k, v in r.items() if isinstance(v, dict)}
    return r


# --------------------------------------------------------------------------
# Communautes

def _poids_non_orientes(g):
    """Adjacence ponderee symetrique, boucles a part (pour Louvain)."""
    h = g if not g.oriente else g.non_oriente()
    adj = {u: dict(h.succ[u]) for u in h.noeuds}
    return adj, {u: 0.0 for u in h.noeuds}


def modularite(g, partition, resolution=1.0):
    """Modularite de Newman d'une partition (dict noeud -> communaute), non orientee.

    None si le graphe n'a aucune arete (la modularite n'est pas definie).
    """
    adj, boucles = _poids_non_orientes(g)
    return _modularite(adj, boucles, partition, resolution)


def _modularite(adj, boucles, partition, resolution=1.0):
    deg = {u: sum(adj[u].values()) + 2 * boucles[u] for u in adj}
    m = sum(deg.values()) / 2
    if m == 0:
        return None
    interne, degre_c = defaultdict(float), defaultdict(float)
    for u in adj:
        c = partition[u]
        degre_c[c] += deg[u]
        interne[c] += boucles[u]
        for v, w in adj[u].items():
            if u < v and partition[v] == c:
                interne[c] += w
    return sum(interne[c] / m - resolution * (degre_c[c] / (2 * m)) ** 2 for c in degre_c)


def _deplacements(adj, boucles, resolution):
    """Phase 1 de Louvain : deplacements locaux, noeuds dans l'ordre trie."""
    noeuds = sorted(adj)
    deg = {u: sum(adj[u].values()) + 2 * boucles[u] for u in noeuds}
    m2 = sum(deg.values())
    comm = {u: i for i, u in enumerate(noeuds)}
    tot = {i: deg[u] for i, u in enumerate(noeuds)}
    bouge = False
    amelioration = True
    while amelioration:
        amelioration = False
        for u in noeuds:
            liens = defaultdict(float)
            for v, w in adj[u].items():
                liens[comm[v]] += w
            c0 = comm[u]
            tot[c0] -= deg[u]
            meilleure, gain_max = c0, liens.get(c0, 0.0) - resolution * tot[c0] * deg[u] / m2
            for c in sorted(liens):
                gain = liens[c] - resolution * tot[c] * deg[u] / m2
                if gain > gain_max + 1e-12:
                    meilleure, gain_max = c, gain
            tot[meilleure] += deg[u]
            if meilleure != c0:
                comm[u] = meilleure
                amelioration = bouge = True
    return comm, bouge


def louvain(g, resolution=1.0):
    """Communautes par Louvain, deterministe (ordre trie, egalites -> plus petit id).

    Rend {"partition": noeud -> numero, "communautes": [[noeuds]], "modularite": Q}
    ou {"partition": None, "raison": ...} sans arete. Orientation ignoree.
    """
    adj, boucles = _poids_non_orientes(g)
    if not any(adj[u] for u in adj):
        return {"partition": None, "communautes": None, "modularite": None,
                "raison": "aucune arete"}
    membres = {u: [u] for u in adj}
    while True:
        comm, bouge = _deplacements(adj, boucles, resolution)
        if not bouge:
            break
        # Agregation : une communaute devient un noeud
        ids = {c: i for i, c in enumerate(sorted(set(comm.values())))}
        nouv = {i: {} for i in ids.values()}
        nb = {i: 0.0 for i in ids.values()}
        nm = {i: [] for i in ids.values()}
        for u in adj:
            cu = ids[comm[u]]
            nm[cu].extend(membres[u])
            nb[cu] += boucles[u]
            for v, w in adj[u].items():
                if u < v:
                    cv = ids[comm[v]]
                    if cu == cv:
                        nb[cu] += w
                    else:
                        nouv[cu][cv] = nouv[cu].get(cv, 0.0) + w
                        nouv[cv][cu] = nouv[cv].get(cu, 0.0) + w
        adj, boucles, membres = nouv, nb, nm
    communautes = sorted((sorted(m) for m in membres.values()), key=lambda c: (-len(c), c))
    partition = {u: i for i, c in enumerate(communautes) for u in c}
    return {"partition": partition, "communautes": communautes,
            "modularite": modularite(g, partition, resolution)}


def _melanger(aretes, noeuds, rng, echanges_par_arete=10):
    """Graphe simple au hasard de memes degres (double echange d'extremites)."""
    ar = [tuple(sorted((u, v))) for u, v in aretes]
    existe = set(ar)
    for _ in range(echanges_par_arete * len(ar)):
        if len(ar) < 2:
            break
        i, j = rng.randrange(len(ar)), rng.randrange(len(ar))
        (a, b), (c, d) = ar[i], ar[j]
        if rng.random() < 0.5:
            c, d = d, c
        n1, n2 = tuple(sorted((a, d))), tuple(sorted((c, b)))
        if len({a, b, c, d}) < 4 or n1 in existe or n2 in existe:
            continue
        existe -= {ar[i], ar[j]}
        existe |= {n1, n2}
        ar[i], ar[j] = n1, n2
    g = Graphe(noeuds, oriente=False)
    for u, v in ar:
        g.ajouter(u, v)
    return g


def signification_modularite(g, tirages=99, graine=0):
    """Modularite de Louvain du graphe BINAIRE, contre des graphes de memes degres.

    Rend la modularite observee, la moyenne et l'ecart-type au hasard, z et la
    p empirique (1 + nb >= obs) / (1 + tirages). Le graphe est rendu binaire
    (non oriente, sans poids) : c'est sur lui que le modele nul est defini.
    """
    h = g.non_oriente()
    b = Graphe(h.noeuds, oriente=False)
    for u, v, _ in h.aretes():
        b.ajouter(u, v)
    obs = louvain(b)["modularite"]
    if obs is None:
        return {"observee": None, "raison": "aucune arete"}
    if tirages < 1:
        return {"observee": obs, "z": None, "p": None, "raison": "aucun tirage demande",
                "tirages": tirages, "graine": graine}
    rng = random.Random(graine)
    nuls = []
    for _ in range(tirages):
        q = louvain(_melanger([(u, v) for u, v, _ in b.aretes()], b.noeuds, rng))["modularite"]
        nuls.append(q if q is not None else 0.0)
    moy = sum(nuls) / len(nuls)
    et = math.sqrt(sum((q - moy) ** 2 for q in nuls) / (len(nuls) - 1)) if len(nuls) > 1 else 0.0
    return {"observee": obs, "hasard_moyenne": moy, "hasard_ecart_type": et,
            "z": (obs - moy) / et if et > 0 else None,
            "p": (1 + sum(q >= obs - 1e-12 for q in nuls)) / (1 + len(nuls)),
            "tirages": tirages, "graine": graine}


def comparer_partitions(p, q):
    """NMI (moyenne arithmetique) et ARI de deux partitions sur leurs noeuds communs."""
    communs = sorted(set(p) & set(q))
    n = len(communs)
    if n == 0:
        return {"noeuds": 0, "nmi": None, "ari": None}
    table = Counter((p[u], q[u]) for u in communs)
    a, b = Counter(p[u] for u in communs), Counter(q[u] for u in communs)

    def h(c):
        return -sum(x / n * math.log(x / n) for x in c.values())

    mi = sum(x / n * math.log(x * n / (a[i] * b[j])) for (i, j), x in table.items())
    ha, hb = h(a), h(b)
    nmi = 1.0 if ha == hb == 0 else (2 * mi / (ha + hb) if ha + hb > 0 else 0.0)

    def c2(x):
        return x * (x - 1) / 2

    s_ij = sum(c2(x) for x in table.values())
    s_a, s_b = sum(c2(x) for x in a.values()), sum(c2(x) for x in b.values())
    attendu = s_a * s_b / c2(n) if n > 1 else 0.0
    maxi = (s_a + s_b) / 2
    ari = 1.0 if maxi == attendu else (s_ij - attendu) / (maxi - attendu)
    return {"noeuds": n, "nmi": nmi, "ari": ari}


def participation(g, partition):
    """Coefficient de participation (Guimera-Amaral) : 0 = liens dans sa seule
    communaute, proche de 1 = liens repartis entre plusieurs (agent de liaison).
    None pour un noeud isole."""
    h = g if not g.oriente else g.non_oriente()
    r = {}
    for u in h.noeuds:
        k = sum(h.succ[u].values())
        if k == 0:
            r[u] = None
            continue
        par = defaultdict(float)
        for v, w in h.succ[u].items():
            par[partition[v]] += w
        r[u] = 1 - sum((x / k) ** 2 for x in par.values())
    return r


def assortativite(g, attribut):
    """Assortativite categorielle de Newman (comme networkx, sans poids).

    attribut : noeud -> categorie ; noeuds sans categorie ignores. None si
    aucune arete utilisable, ou si une seule categorie est presente (indefinie).
    """
    paires = []
    for u, v, _ in g.aretes():
        if attribut.get(u) is None or attribut.get(v) is None:
            continue
        paires.append((attribut[u], attribut[v]))
        if not g.oriente:
            paires.append((attribut[v], attribut[u]))
    if not paires:
        return None
    total = len(paires)
    e = Counter(paires)
    a = Counter(x for x, _ in paires)
    b = Counter(y for _, y in paires)
    trace = sum(e[(c, c)] for c in set(a) | set(b)) / total
    s = sum(a[c] * b[c] for c in set(a) | set(b)) / total ** 2
    if abs(1 - s) < 1e-12:
        return None
    return (trace - s) / (1 - s)


# --------------------------------------------------------------------------
# Temporalite

def bornes(proj):
    """(premier jour, dernier jour) des interactions observees, en jours entiers."""
    ts = [a["t_sim"] for a in proj.aretes.values() if a["nature"] == "observee"
          and a["t_sim"] is not None]
    if not ts:
        return None
    return min(ts) // JOUR, max(ts) // JOUR


def suivre_communautes(partitions, seuil=0.3, taille_min=2):
    """Suivi des communautes d'une fenetre a la suivante, par recouvrement (Jaccard).

    partitions : liste de dict noeud -> communaute (ou None pour une fenetre
    sans arete). Une communaute de t+1 succede a celles de t qu'elle recouvre
    a Jaccard >= seuil. Evenements : continuation (1 -> 1), scission (1 -> 2+),
    fusion (2+ -> 1), naissance (0 -> 1), disparition (1 -> 0). Les communautes
    de moins de taille_min noeuds (isoles) sont ignorees.
    """
    def groupes(p):
        if p is None:
            return []
        par = defaultdict(set)
        for u, c in p.items():
            par[c].add(u)
        return sorted((frozenset(s) for s in par.values() if len(s) >= taille_min),
                      key=lambda s: (-len(s), sorted(s)))

    etapes = []
    for i in range(1, len(partitions)):
        avant, apres = groupes(partitions[i - 1]), groupes(partitions[i])
        lien = [(a, b) for a, A in enumerate(avant) for b, B in enumerate(apres)
                if len(A & B) / len(A | B) >= seuil]
        succ, pred = defaultdict(list), defaultdict(list)
        for a, b in lien:
            succ[a].append(b)
            pred[b].append(a)
        ev = Counter()
        for a in range(len(avant)):
            k = len(succ[a])
            ev["disparition" if k == 0 else "scission" if k > 1 else "continuation_candidate"] += 1
        for b in range(len(apres)):
            k = len(pred[b])
            if k == 0:
                ev["naissance"] += 1
            elif k > 1:
                ev["fusion"] += 1
        # continuation : 1 -> 1 dans les deux sens
        ev["continuation"] = sum(1 for a in range(len(avant)) if len(succ[a]) == 1
                                 and len(pred[succ[a][0]]) == 1)
        del ev["continuation_candidate"]
        stab = None
        if partitions[i - 1] is not None and partitions[i] is not None:
            stab = comparer_partitions(partitions[i - 1], partitions[i])["ari"]
        etapes.append({"fenetre": i, "evenements": dict(ev), "stabilite_ari": stab})
    return etapes


def evolution(proj, types, largeur_jours=1, oriente=False, avec_communautes=True,
              filtre=None, jours=None):
    """Serie de fenetres [j, j + largeur) : structure, renouvellement des aretes,
    communautes et leur suivi, durees des relations.

    Une relation est une paire d'agents qui interagit dans la fenetre (non
    orientee par defaut). Sa duree est le nombre de fenetres consecutives ou
    elle est presente.
    """
    b = bornes(proj)
    if b is None:
        return {"fenetres": [], "raison": "aucune interaction observee"}
    j0, j1 = jours if jours else b
    fen, precedentes, partitions = [], None, []
    presence = defaultdict(list)
    for k, j in enumerate(range(j0, j1 + 1, largeur_jours)):
        g = graphe_agents(proj, types, j * JOUR, (j + largeur_jours) * JOUR, oriente, filtre)
        s = structure(g)
        paires = {(u, v) for u, v, _ in g.aretes()}
        for p in paires:
            presence[p].append(k)
        ligne = {"jour": j, "largeur": largeur_jours, "noeuds": s["noeuds"], "aretes": s["aretes"],
                 "densite": s["densite"], "composantes": s["composantes"],
                 "plus_grande_composante": s["plus_grande_composante"], "isoles": s["isoles"]}
        if precedentes is not None:
            nouv, disp = paires - precedentes, precedentes - paires
            union = paires | precedentes
            ligne.update(nouvelles=len(nouv), disparues=len(disp),
                         jaccard=len(paires & precedentes) / len(union) if union else None)
        if avec_communautes:
            lv = louvain(g)
            ligne["modularite"] = lv["modularite"]
            ligne["communautes"] = (sum(1 for c in lv["communautes"] if len(c) >= 2)
                                    if lv["communautes"] else 0)
            partitions.append(lv["partition"])
        fen.append(ligne)
        precedentes = paires
    durees = []
    for ks in presence.values():
        long = 1
        for a, b2 in zip(ks, ks[1:]):
            if b2 == a + 1:
                long += 1
            else:
                durees.append(long)
                long = 1
        durees.append(long)
    r = {"fenetres": fen, "durees_relations": dict(sorted(Counter(durees).items())),
         "paires_distinctes": len(presence)}
    if avec_communautes:
        r["suivi_communautes"] = suivre_communautes(partitions)
    return r
