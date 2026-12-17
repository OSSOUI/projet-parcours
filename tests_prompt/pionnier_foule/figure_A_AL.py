"""Partie 3 : adoption jour par jour, A contre AL, graines 1, 3, 25 (lecture seule des runs).

    python3 tests_prompt/pionnier_foule/figure_A_AL.py   # ecrit figure_A_AL.png dans ce dossier
"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
PAIRES = {1: ("comparaison_sync_25j_g1", "configAL_sync_25j_g1"),
          3: ("configA_sync_25j_g3", "configAL_sync_25j_g3"),
          25: ("configA_sync_25j_g25", "configAL_sync_25j_g25")}

def lire(run):
    with open(os.path.join(RACINE, "runs", run + ".jsonl"), encoding="utf-8") as f:
        return [json.loads(l) for l in f]

def courbe(ev):
    pts = [(e["t_sim"] / 1440 + 1, e["taux_adoption"] * 100) for e in ev if e["schema"] == "indicateurs.v1"]
    return [p[0] for p in pts], [p[1] for p in pts]

def dernier_meneur(ev):
    pop = next(e for e in ev if e["schema"] == "population.v1")
    porte = {a["id"]: a["porte"] for a in pop["agents"] if a["profil"] in ("pionnier", "figure_populaire")}
    jour = None
    for e in ev:
        if e["schema"] == "decision.v1" and e["agent"] in porte and e.get("valide", True):
            porte[e["agent"]] = e["porte"]
            jour = None if any(porte.values()) else (jour or e["t_sim"] / 1440 + 1)
    return jour

fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
for ax, (g, (a, al)) in zip(axes, PAIRES.items()):
    eva, eval_ = lire(a), lire(al)
    ax.plot(*courbe(eva), color="#4C78A8", lw=2, label="A (sans lassitude)")
    ax.plot(*courbe(eval_), color="#E45756", lw=2, label="AL (--lassitude-suiveurs)")
    j = dernier_meneur(eval_)
    if j: ax.axvline(j, color="0.4", ls="--", lw=1); ax.text(j + 0.3, 92, f"dernier meneur\nenlève (J{j:g})", fontsize=8, color="0.3")
    ax.set_title(f"Graine {g}"); ax.set_xlabel("jour simulé"); ax.set_ylim(0, 100); ax.grid(alpha=.3)
axes[0].set_ylabel("adoption du ruban (%)"); axes[0].legend(fontsize=8, loc="lower left")
fig.tight_layout()
sortie = os.path.join(ICI, "figure_A_AL.png")
if os.path.exists(sortie): raise SystemExit(f"{sortie} existe deja")
fig.savefig(sortie, dpi=150); print("ecrit :", sortie)
