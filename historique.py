"""F5 : l'historique des runs, interrogeable par des requetes reproductibles.

Bibliotheque standard seulement (sqlite3), comme le moteur. Aucun appel au modele.

    python3 historique.py --construire          # runs/*.jsonl -> resultats/f5/historique.sqlite
    python3 historique.py --liste               # requetes disponibles (requetes/*.sql)
    python3 historique.py socle_contre_temoin   # execute requetes/socle_contre_temoin.sql
    python3 historique.py --toutes              # toutes, chacune en resultats/f5/<nom>.csv

Reproductibilite :
  - la base est reconstruite entierement a partir des journaux, qui font foi ;
    elle n'est jamais modifiee a la main et peut etre supprimee sans perte ;
  - la table runs garde l'empreinte SHA-256 de chaque journal : un resultat
    cite dans le rapport se rattache a des fichiers precis ;
  - les requetes sont des fichiers versionnes dans requetes/, une par resultat.

Seuls les journaux principaux sont indexes (runs/<run>.jsonl). Les fichiers
annexes (.direct, .traitement, .rejets, .narration, .scene_temoin) ne le sont pas.
"""
import csv
import glob
import hashlib
import json
import os
import re
import sqlite3
import sys

BASE = "resultats/f5/historique.sqlite"
REQUETES = "requetes"
ANNEXES = (".direct.jsonl", ".traitement.jsonl", ".rejets.jsonl", ".narration.jsonl",
           ".scene_temoin.jsonl")
JOUR = 1440

SCHEMA = """
CREATE TABLE runs (
  run TEXT PRIMARY KEY, serie TEXT, repetition INTEGER, fichier TEXT, sha256 TEXT,
  version_contrat TEXT, mode TEXT, nb_agents INTEGER, jours INTEGER, graine INTEGER,
  config TEXT, modele_social TEXT, cloisonne INTEGER, corpus TEXT, ombres TEXT,
  agents_llm INTEGER, agents_regles INTEGER,
  appels INTEGER, tokens_entree INTEGER, tokens_sortie INTEGER, duree_run_s REAL,
  interrompu INTEGER, incidents INTEGER, kwh REAL, co2_kg REAL,
  c6_controles INTEGER, c6_violations INTEGER, evenements INTEGER);
CREATE TABLE agents (run TEXT, agent TEXT, profil TEXT, groupe TEXT, moteur TEXT);
CREATE TABLE indicateurs (run TEXT, releve INTEGER, jour INTEGER, t_sim INTEGER,
  taux_adoption REAL, part_sens_dominant REAL, sens_dominant TEXT, repartition TEXT);
CREATE TABLE decisions (run TEXT, seq INTEGER, t_sim INTEGER, jour INTEGER, agent TEXT,
  moteur TEXT, porte INTEGER, categorie TEXT, valide INTEGER, raison TEXT);
CREATE TABLE incidents (run TEXT, t_sim INTEGER, agent TEXT, nature TEXT);
CREATE TABLE ombres (run TEXT, t_decision INTEGER, agent TEXT, masque TEXT,
  porte INTEGER, categorie TEXT, valide INTEGER, reel_porte INTEGER,
  reel_categorie TEXT, reel_valide INTEGER);
CREATE INDEX i_ind ON indicateurs(run);
CREATE INDEX i_dec ON decisions(run, agent);
CREATE INDEX i_ag ON agents(run);
"""


def _serie(run):
    m = re.match(r"^(.*)_(\d+)$", run)
    return (m.group(1), int(m.group(2))) if m else (run, None)


def _sha(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def est_un_journal(chemin):
    """Un journal de run commence par un evenement run.*."""
    try:
        with open(chemin, encoding="utf-8") as f:
            e = json.loads(f.readline())
        return isinstance(e, dict) and str(e.get("schema", "")).startswith("run.")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return False


def indexer(con, chemin):
    run = os.path.basename(chemin)[:-len(".jsonl")]
    serie, rep = _serie(run)
    r = {"run": run, "serie": serie, "repetition": rep, "fichier": chemin, "sha256": _sha(chemin)}
    n = releve = 0
    with open(chemin, encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            try:
                e = json.loads(ligne)
            except json.JSONDecodeError:
                continue
            n += 1
            if not isinstance(e, dict):
                continue
            s = e.get("schema") or ""
            if s.startswith("run."):
                r.update(version_contrat=e.get("version_contrat"), mode=e.get("mode"),
                         nb_agents=e.get("nb_agents"), jours=e.get("jours"),
                         graine=e.get("graine"), config=e.get("config"),
                         modele_social=e.get("modele_social", "v1"),
                         cloisonne=int(bool(e.get("cloisonne"))), corpus=e.get("corpus"),
                         ombres=",".join(e.get("ombres") or []))
            elif s.startswith("population."):
                par = e.get("resume", {}).get("par_moteur", {})
                r["agents_llm"] = par.get("llm_grand", 0) + par.get("llm_petit", 0)
                r["agents_regles"] = par.get("regles", 0)
                con.executemany("INSERT INTO agents VALUES (?,?,?,?,?)",
                                [(run, a["id"], a.get("profil"), a.get("groupe"), a.get("moteur"))
                                 for a in e.get("agents", [])])
            elif s == "indicateurs.v1" and "t_sim" in e:
                con.execute("INSERT INTO indicateurs VALUES (?,?,?,?,?,?,?,?)",
                            (run, releve, e["t_sim"] // JOUR, e["t_sim"], e.get("taux_adoption"),
                             e.get("part_sens_dominant"), e.get("sens_dominant"),
                             json.dumps(e.get("repartition_sens"), ensure_ascii=False)))
                releve += 1
            elif s.startswith("decision."):
                con.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (run, e.get("seq", i), e["t_sim"], e["t_sim"] // JOUR, e.get("agent"),
                             e.get("moteur"), int(bool(e.get("porte"))), e.get("categorie"),
                             int(bool(e.get("valide", True))), e.get("raison")))
            elif s == "incident.v1":
                con.execute("INSERT INTO incidents VALUES (?,?,?,?)",
                            (run, e["t_sim"], e.get("agent"), e.get("nature")))
            elif s == "ombre.v1":
                con.execute("INSERT INTO ombres VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (run, e.get("t_decision"), e.get("agent"), e.get("masque"),
                             e.get("porte"), e.get("categorie"), int(bool(e.get("valide"))),
                             e.get("reel_porte"), e.get("reel_categorie"),
                             int(bool(e.get("reel_valide")))))
            elif s == "bilan.v1":
                r.update(appels=e.get("appels"), tokens_entree=e.get("tokens_entree"),
                         tokens_sortie=e.get("tokens_sortie"), duree_run_s=e.get("duree_run_s"),
                         interrompu=int(bool(e.get("interrompu"))), incidents=e.get("incidents"))
            elif s == "energie.v1":
                r.update(kwh=e.get("kwh"), co2_kg=e.get("co2_kg"))
            elif s == "coherence.v1":
                r.update(c6_controles=e.get("controles"), c6_violations=e.get("violations"))
    r["evenements"] = n
    colonnes = [c.split()[0] for c in SCHEMA.split("CREATE TABLE runs (")[1].split(");")[0]
                .replace("\n", " ").split(",")]
    colonnes = [c.strip() for c in colonnes if c.strip()]
    con.execute(f"INSERT INTO runs ({','.join(colonnes)}) VALUES ({','.join('?' * len(colonnes))})",
                [r.get(c) for c in colonnes])


def construire():
    os.makedirs(os.path.dirname(BASE), exist_ok=True)
    if os.path.exists(BASE):
        os.remove(BASE)
    con = sqlite3.connect(BASE)
    con.executescript(SCHEMA)
    candidats = sorted(c for c in glob.glob("runs/*.jsonl") if not c.endswith(ANNEXES))
    chemins = [c for c in candidats if est_un_journal(c)]
    for c in chemins:
        indexer(con, c)
    # population.* donne la repartition CONFIGUREE ; --tout-regles la remplace.
    # Les comptes d'agents viennent donc des decisions reellement prises.
    con.execute("""UPDATE runs SET
        agents_llm = (SELECT COUNT(DISTINCT agent) FROM decisions d
                      WHERE d.run = runs.run AND d.moteur LIKE 'llm%'),
        agents_regles = (SELECT COUNT(DISTINCT agent) FROM decisions d
                         WHERE d.run = runs.run AND d.moteur = 'regles')""")
    con.commit()
    ecartes = [os.path.basename(c) for c in candidats if c not in chemins]
    print(f"{len(chemins)} runs indexes dans {BASE} ; {len(ecartes)} fichier(s) sans en-tete "
          f"run.* ecarte(s) : {', '.join(ecartes[:8])}{' ...' if len(ecartes) > 8 else ''}")
    for t in ("runs", "agents", "indicateurs", "decisions", "incidents", "ombres"):
        print(f"  {t:12} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>8}")


def executer(nom, ecrire=True):
    sql = open(os.path.join(REQUETES, f"{nom}.sql"), encoding="utf-8").read()
    con = sqlite3.connect(BASE)
    cur = con.execute(sql)
    entetes = [d[0] for d in cur.description]
    lignes = cur.fetchall()
    if ecrire:
        with open(os.path.join(os.path.dirname(BASE), f"{nom}.csv"), "w", encoding="utf-8",
                  newline="") as f:
            w = csv.writer(f)
            w.writerow(entetes)
            w.writerows(lignes)
    largeurs = [max(len(str(x)) for x in [h] + [l[i] for l in lignes]) for i, h in enumerate(entetes)]
    print(f"\n== {nom} ({len(lignes)} lignes)")
    print("  ".join(h.ljust(w) for h, w in zip(entetes, largeurs)))
    for l in lignes[:40]:
        print("  ".join(str(x).ljust(w) for x, w in zip(l, largeurs)))


def main():
    a = sys.argv[1:]
    if not a or "--aide" in a:
        print(__doc__)
    elif "--construire" in a:
        construire()
    elif "--liste" in a:
        for f in sorted(glob.glob(os.path.join(REQUETES, "*.sql"))):
            premiere = open(f, encoding="utf-8").readline().strip("- \n")
            print(f"{os.path.basename(f)[:-4]:32} {premiere}")
    elif "--toutes" in a:
        for f in sorted(glob.glob(os.path.join(REQUETES, "*.sql"))):
            executer(os.path.basename(f)[:-4])
    else:
        for nom in a:
            executer(nom)


if __name__ == "__main__":
    main()
