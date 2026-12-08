"""C7 : decalage entre un evenement et sa prise en compte, et son evolution sous charge.

Aucun appel au modele : la charge vient de runs 100 % a regles, qui publient
aussi vite que la machine le permet. Deux series :

  kafka     chaine complete simulateur -> Kafka -> pont, modele v1 (plafonne a
            60 agents). La charge monte de deux facons : la taille du run suivi
            (20, 40, 60 agents) et des runs concurrents qui publient en meme
            temps dans le meme topic (0, 3, 6 runs de 60 agents) ; le pont les
            lit et les ecarte (filtre de run), comme en soutenance si plusieurs
            simulations partagent le broker.
  capacite  debit maximal du pont selon la taille (20 a 1000 agents, modele v2).
            ATTENTION : simuler.py ignore --kafka en v2 (executer_v2 ouvre le
            journal sans bus). Le pont recoit donc tout par rattrapage depuis le
            journal. Il applique chaque evenement par le meme chemin (diffuser),
            ce qui mesure son cout par evenement, mais PAS le delai Kafka.

Delais, mesures par le pont (runs/<run>.traitement.jsonl) :
  traitement   t_traitement - t_emission de chaque evenement ;
  indicateur   t_traitement du prochain indicateurs.v1 - t_emission de
               l'evenement : le temps pour qu'il compte dans un indicateur
               affiche (attente du prochain releve comprise).

    .venv/bin/python c7_charge.py --lancer kafka      # Kafka doit tourner
    .venv/bin/python c7_charge.py --lancer capacite
    .venv/bin/python c7_charge.py                     # analyse seule
Ecrit resultats/c7/c7_charge.json et affiche le tableau.
"""
import argparse
import datetime
import glob
import json
import os
import statistics
import subprocess
import sys
import time

PY = sys.executable
JOURS = 25
GRAINE = 100
SORTIE = "resultats/c7"
# Noms neufs a chaque serie : avec --run, le pont relit le topic depuis le debut
# pour ce nom, et des messages restes d'un essai anterieur fausseraient les delais.
SERIES = {
    "kafka": {"prefixe": "c7k_20261202", "config": "config/tessaline.json", "social": "v1",
              "plan": [(20, 0), (40, 0), (60, 0), (60, 3), (60, 6)]},
    "capacite": {"prefixe": "c7_20261202", "config": "config/tessaline_v2.json", "social": "v2",
                 "plan": [(n, 0) for n in (20, 50, 100, 200, 500, 1000)]},
}
ATTENTE_PONT_S = 8        # le consommateur Kafka doit etre abonne avant la premiere publication
LIMITE_S = 600            # au-dela, le pont est arrete : le run est note sature
# Points refaits sous un nom neuf (c7k_20261202_n60 s'est fige 958 s au demarrage).
REFAITS = [("c7k_20261202b_n60", "kafka", 0)]
# Runs LLM deja faits, en direct par Kafka et le pont : la charge reelle d'un run LLM.
LLM_EXISTANTS = ["explo_06_llm3b_g101", "explo_04_llm7b_g101", "explo_03_llm3b_g100"]


def _nom(serie, n, concurrents):
    s = SERIES[serie]
    return f"{s['prefixe']}_n{n}" + (f"_c{concurrents}" if concurrents else "")


def _simuler(serie, n, nom, sortie):
    s = SERIES[serie]
    cmd = [PY, "simuler.py", "--agents", str(n), "--jours", str(JOURS), "--tout-regles",
           "--config", s["config"], "--graine", str(GRAINE), "--kafka", "--nom", nom]
    if s["social"] == "v2":
        cmd += ["--modele-social", "v2"]
    return subprocess.Popen(cmd, stdout=open(sortie, "w"), stderr=subprocess.STDOUT)


def lancer(serie, n, concurrents, port):
    nom = _nom(serie, n, concurrents)
    for f in glob.glob(f"runs/{nom}.*") + glob.glob(f"runs/{nom}_bg*"):
        os.remove(f)
    pont = subprocess.Popen([PY, "-u", "pont.py", "--run", nom, "--sans-injections",
                             "--port", str(port)], stdout=open(f"runs/{nom}.pont.log", "w"),
                            stderr=subprocess.STDOUT)
    time.sleep(ATTENTE_PONT_S)
    debut = time.time()
    fonds = [_simuler(serie, 60, f"{nom}_bg{i}", f"runs/{nom}_bg{i}.simulateur.log")
             for i in range(concurrents)]
    principal = _simuler(serie, n, nom, f"runs/{nom}.simulateur.log")
    principal.wait()
    for f in fonds:
        f.wait()
    duree_sim = time.time() - debut
    attendus = sum(1 for _ in open(f"runs/{nom}.jsonl"))
    chemin = f"runs/{nom}.traitement.jsonl"
    limite = time.time() + LIMITE_S
    while time.time() < limite:
        if os.path.exists(chemin) and sum(1 for _ in open(chemin)) >= attendus:
            break
        time.sleep(1)
    pont.terminate()
    pont.wait(10)
    print(f"  {nom} : {attendus} evenements, simulateur(s) {duree_sim:.1f} s")


def _t(s):
    return datetime.datetime.fromisoformat(s)


def _centile(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


def analyser(nom, serie=None, concurrents=0):
    chemin = f"runs/{nom}.traitement.jsonl"
    if not os.path.exists(chemin):
        return None
    lignes = [json.loads(l) for l in open(chemin, encoding="utf-8")]
    lignes = [l for l in lignes if l.get("t_emission") and l.get("t_traitement")]
    if not lignes:
        return None
    d = [l["delai_ms"] for l in lignes]
    emis = [_t(l["t_emission"]) for l in lignes]
    traites = [_t(l["t_traitement"]) for l in lignes]
    duree = (max(emis) - min(emis)).total_seconds() or 1e-9
    duree_traitement = (max(traites) - min(traites)).total_seconds() or 1e-9
    vers_ind, prochain = [], None
    for l in reversed(lignes):
        if l["schema"] == "indicateurs.v1":
            prochain = l
            continue
        if prochain is not None:
            vers_ind.append((_t(prochain["t_traitement"]) - _t(l["t_emission"]))
                            .total_seconds() * 1000)
    journal = f"runs/{nom}.jsonl"
    agents = attendus = None
    if os.path.exists(journal):
        with open(journal, encoding="utf-8") as f:
            agents = json.loads(f.readline()).get("nb_agents")
        attendus = sum(1 for _ in open(journal, encoding="utf-8"))
    bilan_pont = {}
    if os.path.exists(f"runs/{nom}.pont.json"):
        bilan_pont = json.load(open(f"runs/{nom}.pont.json", encoding="utf-8"))
    return {"run": nom, "serie": serie or "llm_existant", "agents": agents,
            "concurrents": concurrents, "evenements": len(lignes), "dans_le_journal": attendus,
            "complet": attendus is not None and len(lignes) >= attendus,
            "via_kafka": bilan_pont.get("messages_kafka"),
            "rattrapes_du_journal": bilan_pont.get("rattrapes_du_journal"),
            "debit_emission_evt_s": round(len(lignes) / duree, 1),
            "debit_pont_evt_s": round(len(lignes) / duree_traitement, 1),
            "traitement_ms": {"mediane": round(statistics.median(d), 1),
                              "p95": round(_centile(d, 0.95), 1),
                              "p99": round(_centile(d, 0.99), 1), "max": round(max(d), 1)},
            "vers_indicateur_ms": vers_ind and {
                "mediane": round(statistics.median(vers_ind), 1),
                "p95": round(_centile(vers_ind, 0.95), 1), "max": round(max(vers_ind), 1)}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lancer", choices=sorted(SERIES), nargs="*", default=None)
    p.add_argument("--port", type=int, default=8799, help="port WebSocket du pont de mesure")
    a = p.parse_args()
    for serie in a.lancer or []:
        for n, c in SERIES[serie]["plan"]:
            lancer(serie, n, c, a.port)
    lignes = []
    for serie, s in SERIES.items():
        lignes += [r for r in (analyser(_nom(serie, n, c), serie, c) for n, c in s["plan"]) if r]
    lignes += [r for r in (analyser(*x) for x in REFAITS) if r]
    lignes += [r for r in (analyser(n) for n in LLM_EXISTANTS) if r]
    os.makedirs(SORTIE, exist_ok=True)
    with open(os.path.join(SORTIE, "c7_charge.json"), "w", encoding="utf-8") as f:
        json.dump(lignes, f, ensure_ascii=False, indent=1)
    print(f"{'run':26} {'N':>5} {'conc':>4} {'evt':>6} {'complet':>7} {'kafka':>6} "
          f"{'emis/s':>8} {'pont/s':>7} | trait. ms med   p95    max | vers ind. ms med   p95")
    for r in lignes:
        t, v = r["traitement_ms"], r["vers_indicateur_ms"] or {}
        print(f"{r['run']:26} {r['agents'] or '':>5} {r['concurrents']:>4} {r['evenements']:>6} "
              f"{str(r['complet']):>7} {str(r['via_kafka']):>6} {r['debit_emission_evt_s']:>8} "
              f"{r['debit_pont_evt_s']:>7} | {t['mediane']:>9} {t['p95']:>8} {t['max']:>9} | "
              f"{v.get('mediane', ''):>9} {v.get('p95', ''):>8}")


if __name__ == "__main__":
    main()
