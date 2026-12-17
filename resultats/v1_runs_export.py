"""Lot 0 : gel des runs V1 de comparaison (les runs sont ignores par Git).

Ecrit resultats/v1_runs_resume.csv (adoption jour par jour, lue dans les
evenements indicateurs.v1) et resultats/v1_runs_empreintes.txt (sha256 de
chaque fichier de chaque run, plus une empreinte globale par run).
Lecture seule des runs ; refuse d'ecraser ses sorties.
"""
import csv, glob, hashlib, json, os
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = ["comparaison_sync_25j_g1", "comparaison_async_25j_g1", "configA_sync_25j_g3",
        "configA_sync_25j_g25", "configAL_sync_25j_g1", "configAL_sync_25j_g3", "configAL_sync_25j_g25"]

def sha(chemin):
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

csv_ = os.path.join(RACINE, "resultats", "v1_runs_resume.csv")
emp = os.path.join(RACINE, "resultats", "v1_runs_empreintes.txt")
with open(csv_, "x", newline="", encoding="utf-8") as fc, open(emp, "x", encoding="utf-8") as fe:
    w = csv.writer(fc)
    w.writerow(["run", "mode", "graine", "lassitude_suiveurs", "jour", "t_sim", "taux_adoption",
                "sens_dominant", "part_sens_dominant"])
    fe.write("# sha256 des fichiers de chaque run V1 (runs/ est ignore par Git)\n")
    for r in RUNS:
        chemin = os.path.join(RACINE, "runs", r + ".jsonl")
        with open(chemin, encoding="utf-8") as f:
            ev = [json.loads(l) for l in f]
        run = next(e for e in ev if e["schema"].startswith("run."))
        mode, graine = run.get("mode"), run.get("graine")
        lass = run.get("modele_social") == "v1.1"
        for e in ev:
            if e["schema"] == "indicateurs.v1":
                w.writerow([r, mode, graine, lass, e["t_sim"] // 1440 + 1, e["t_sim"],
                            e["taux_adoption"], e.get("sens_dominant"), e.get("part_sens_dominant")])
        fichiers = sorted(glob.glob(os.path.join(RACINE, "runs", r + ".*")))
        global_ = hashlib.sha256()
        for c in fichiers:
            h = sha(c)
            global_.update(f"{os.path.basename(c)} {h}\n".encode())
            fe.write(f"{h}  runs/{os.path.basename(c)}\n")
        fe.write(f"# {r} : {len(fichiers)} fichiers, empreinte globale {global_.hexdigest()}\n")
print("ecrit :", csv_, emp)
