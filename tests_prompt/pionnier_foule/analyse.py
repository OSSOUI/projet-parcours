"""Analyse de resultats.jsonl : part d'abandons (porte = false), Wilson 95 %, Fisher exact."""
import json, math, os
ICI = os.path.dirname(os.path.abspath(__file__))

def wilson(k, n, z=1.959963984540054):
    if n == 0: return (None, None)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))

def fisher_bilateral(a, b, c, d):
    """Tableau [[a, b], [c, d]] ; p = somme des tables de proba <= celle observee."""
    n1, n2, k = a + b, c + d, a + c
    def pr(x): return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n1 + n2, k)
    obs = pr(a)
    return min(1.0, sum(pr(x) for x in range(max(0, k - n2), min(k, n1) + 1) if pr(x) <= obs * (1 + 1e-9)))

lignes = [json.loads(l) for l in open(os.path.join(ICI, "resultats.jsonl"), encoding="utf-8")]
res = {}
for m in ("llm_grand", "llm_petit"):
    for n in (3, 10, 17):
        L = [l for l in lignes if l["modele"] == m and l["campus"] == n]
        val = [l for l in L if l["valide"]]
        ab = sum(1 for l in val if l["porte"] is False)
        lo, hi = wilson(ab, len(val))
        res[(m, n)] = (ab, len(val), len(L) - len(val))
        print(f"{m:9} campus {n:>2}/20 : abandons {ab}/{len(val)} = {ab/len(val):.0%} "
              f"IC95 Wilson [{lo:.0%} ; {hi:.0%}]  invalides {len(L)-len(val)}/{len(L)}")
    a, na, _ = res[(m, 3)]; c, nc, _ = res[(m, 17)]
    print(f"   Fisher exact 3/20 vs 17/20 : p = {fisher_bilateral(a, na - a, c, nc - c):.4g}")
    # appariement : changements de decision d'un tirage a l'autre
    par = {}
    for l in lignes:
        if l["modele"] == m and l["valide"]: par.setdefault(l["tirage"], {})[l["campus"]] = l["porte"]
    disc = sum(1 for t in par.values() if 3 in t and 17 in t and t[3] != t[17])
    print(f"   tirages apparies ou la decision change entre 3 et 17 : {disc}/{sum(1 for t in par.values() if 3 in t and 17 in t)}")
