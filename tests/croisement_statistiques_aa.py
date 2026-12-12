"""Verification P4 : statistiques du calibrage A/A recalculees independamment, FACULTATIF.

    <python avec numpy et scipy> tests/croisement_statistiques_aa.py

A partir des SEULES valeurs par run deja enregistrees dans
resultats/phase4/calibrage_aa_final.json (rien n'est simule ni regenere) :

  1. valeurs manquantes : chaque n rapporte = nombre de runs ou la mesure est
     definie, jamais un zero impute ;
  2. A/A principal (graines paires contre impaires) : g de Hedges et delta de
     Cliff recalcules (numpy), p de permutation recalculee par
     scipy.stats.permutation_test (99 999 tirages) et comparee a la p enregistree
     (1 000 tirages) a la tolerance de Monte-Carlo pres ; Holm recalcule ;
  3. 200 partages : memes partages (random.Random(0), comme calibrage_aa.py),
     p recalculees par scipy (2 000 tirages), taux de faux positifs par mesure
     compare au taux enregistre ;
  4. effet minimal detectable : z de la loi normale recalcule par scipy.

numpy et scipy ne sont pas des dependances du projet : sans eux, SAUTE (code 0).
Lecture seule.
"""
import json
import math
import os
import random
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RACINE)

try:
    import numpy as np
    from scipy import stats
except ImportError:
    print("SAUTE : numpy ou scipy absent (controle facultatif)")
    sys.exit(0)

aa = json.load(open(os.path.join("resultats", "phase4", "calibrage_aa_final.json"), encoding="utf-8"))
runs, par = aa["runs"], aa["par_mesure"]
mesures = sorted(runs[0]["mesures"])
echecs, verifs = [], 0


def ok(cond, nom):
    global verifs
    verifs += 1
    if not cond:
        echecs.append(nom)


def valeurs(indices, k):
    return np.array([runs[i]["mesures"][k] for i in indices if runs[i]["mesures"][k] is not None],
                    float)


def p_perm(a, b, n, graine):
    if len(a) == 0 or len(b) == 0 or np.ptp(np.concatenate([a, b])) == 0:
        return 1.0 if len(a) and len(b) else None
    if len(a) < 2 or len(b) < 2:
        # scipy exige deux valeurs par groupe : permutation numpy directe.
        g = np.random.default_rng(graine)
        tout, na = np.concatenate([a, b]), len(a)
        obs = abs(a.mean() - b.mean())
        perm = np.array([g.permutation(tout) for _ in range(n)])
        d = np.abs(perm[:, :na].mean(axis=1) - perm[:, na:].mean(axis=1))
        return float((1 + (d >= obs - 1e-12).sum()) / (1 + n))
    # Convention du projet : |difference des moyennes|, queue superieure. Le
    # "two-sided" de scipy double la p unilaterale : sur une mesure discrete et
    # tres asymetrique (beaucoup d'ex aequo), ce n'est pas la meme p.
    r = stats.permutation_test((a, b), lambda x, y, axis: np.abs(np.mean(x, axis=axis)
                                                                - np.mean(y, axis=axis)),
                               permutation_type="independent", n_resamples=n,
                               alternative="greater", vectorized=True,
                               rng=np.random.default_rng(graine))
    return float(r.pvalue)


def hedges(a, b):
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return None
    sp = math.sqrt(((na - 1) * a.var(ddof=1) + (nb - 1) * b.var(ddof=1)) / (na + nb - 2))
    if sp == 0:
        return None
    df = na + nb - 2
    return (a.mean() - b.mean()) / sp * (1 - 3 / (4 * df - 1))


def cliff(a, b):
    if len(a) == 0 or len(b) == 0:
        return None
    d = np.sign(a[:, None] - b[None, :])
    return float(d.mean())


def holm(ps):
    idx = [i for i, p in enumerate(ps) if p is not None]
    ordre = sorted(idx, key=lambda i: ps[i])
    m, out, prec = len(ordre), [None] * len(ps), 0.0
    for r, i in enumerate(ordre):
        prec = max(prec, min(1.0, (m - r) * ps[i]))
        out[i] = prec
    return out


print("1. valeurs manquantes et A/A principal")
pairs = [i for i, r in enumerate(runs) if r["graine"] % 2 == 0]
impairs = [i for i, r in enumerate(runs) if r["graine"] % 2 == 1]
lignes = {l["mesure"]: l for l in aa["principal_pairs_contre_impairs"]["lignes"]}
ecarts_z = []
for k in mesures:
    a, b = valeurs(pairs, k), valeurs(impairs, k)
    l = lignes[k]
    ok(l["n"] == [len(a), len(b)], f"{k} : n {l['n']} != {[len(a), len(b)]}")
    ok(par[k]["runs_definis"] == len(a) + len(b), f"{k} : runs definis")
    g = hedges(a, b)
    ok((g is None and l["hedges_g"] is None) or (g is not None and l["hedges_g"] is not None
       and abs(g - l["hedges_g"]) < 1e-9), f"{k} : hedges_g {g} {l['hedges_g']}")
    c = cliff(a, b)
    ok((c is None and l["cliff_delta"] is None) or abs(c - l["cliff_delta"]) < 1e-12, f"{k} : cliff")
    if l["p"] is not None and len(a) and len(b):
        p = p_perm(a, b, 99999, 1)
        se = math.sqrt(max(p * (1 - p), 1e-6) / 1000)
        ecarts_z.append((l["p"] - p) / se)
        ok(abs(l["p"] - p) <= 4.5 * se + 2e-3, f"{k} : p {l['p']} contre {p:.4f}")
h = holm([lignes[k]["p"] for k in mesures])
ok(all((x is None and lignes[k]["p_holm"] is None) or abs(x - lignes[k]["p_holm"]) < 1e-12
       for x, k in zip(h, mesures)), "Holm recalcule")
z = np.array(ecarts_z)
print(f"   p enregistrees contre scipy : ecart normalise moyen {z.mean():+.2f}, ecart-type {z.std(ddof=1):.2f}")

print("2. 200 partages : memes partages, p recalculees")
rng = random.Random(aa["parametres"]["graine"])
fp = {k: [0, 0] for k in mesures}
for s in range(aa["parametres"]["partages"]):
    idx = list(range(len(runs)))
    rng.shuffle(idx)
    h2 = len(idx) // 2
    for k in mesures:
        a, b = valeurs(idx[:h2], k), valeurs(idx[h2:], k)
        if len(a) and len(b):
            p = p_perm(a, b, 1999, 1000 + s)
            fp[k][0] += 1
            fp[k][1] += p <= 0.05
diffs = []
for k in mesures:
    enr = par[k]["taux_faux_positifs"]
    if fp[k][0] == 0:
        ok(enr is None, f"{k} : taux non defini")
        continue
    t = fp[k][1] / fp[k][0]
    diffs.append(abs(t - enr))
    ok(abs(t - enr) <= 0.03, f"{k} : faux positifs {enr} contre {t:.3f}")
print(f"   faux positifs : ecart absolu moyen {np.mean(diffs):.4f}, max {np.max(diffs):.4f}")

print("3. effet minimal detectable")
z3 = stats.norm.ppf(1 - 0.05 / 3 / 2) + stats.norm.ppf(0.8)
ok(abs(z3 - (2.394 + 0.8416)) < 1e-3, f"z pour 3 primaires : {z3}")
z2 = stats.norm.ppf(1 - 0.05 / 2 / 2) + stats.norm.ppf(0.8)
ok(abs(z2 - (2.2414 + 0.8416)) < 1e-3, f"z pour 2 primaires : {z2}")
for k in ("divergence_js_exces_finale", "ringard_jour_mi_diffusion"):
    n1 = par[k]["runs_definis"] // 2
    ok(abs(par[k]["effet_minimal_detectable_g"] - z3 * math.sqrt(2 / n1)) < 1e-3, f"{k} : MDE g")

print(f"\n{verifs} verifications, {len(echecs)} ecart(s)")
for e in echecs[:20]:
    print("  ECART", e)
sys.exit(1 if echecs else 0)
