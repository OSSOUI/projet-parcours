"""F5 : l'historique des runs, interrogeable par des requetes reproductibles.

Bibliotheque standard seulement (sqlite3), comme le moteur. Aucun appel au modele.

    python3 historique.py --construire          # runs/*.jsonl -> resultats/f5/historique.sqlite
    python3 historique.py --liste               # requetes disponibles (requetes/*.sql)
    python3 historique.py socle_contre_temoin   # execute requetes/socle_contre_temoin.sql
    python3 historique.py --toutes              # toutes, chacune en resultats/f5/<nom>.csv
    python3 historique.py --base B --construire # autre emplacement (essais, tests)

Reproductibilite :
  - la base est reconstruite entierement a partir des journaux, qui font foi ;
    elle n'est jamais modifiee a la main et peut etre supprimee sans perte ;
  - la table runs garde l'empreinte SHA-256 de chaque journal : un resultat
    cite dans le rapport se rattache a des fichiers precis ;
  - les requetes sont des fichiers versionnes dans requetes/, une par resultat.

Seuls les journaux principaux sont indexes (runs/<run>.jsonl). Les fichiers
annexes (.direct, .traitement, .rejets, .narration, .scene_temoin) ne le sont pas.

Phase 2.5 : deux tables DERIVEES s'ajoutent, sans toucher aux autres :
  interactions  qui a agi sur qui, evenement par evenement (interactions_sociales.py) ;
  liens         les relations du reseau (reseau.v1).
Elles se reconstruisent du journal comme le reste ; le simulateur n'ecrit rien de neuf.
"""
import csv
import glob
import hashlib
import json
import os
import re
import sqlite3
import sys

from interactions_sociales import COLONNES, COLONNES_LIENS, Derivation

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
CREATE TABLE interactions (run TEXT, seq INTEGER, rang INTEGER, schema_source TEXT,
  t_sim INTEGER, type TEXT, emetteur TEXT, recepteur TEXT, canal TEXT, ref_seq INTEGER,
  conversation TEXT, tour INTEGER, porte INTEGER);
CREATE TABLE liens (run TEXT, seq INTEGER, a TEXT, b TEXT, type TEXT, poids REAL);
CREATE INDEX i_int ON interactions(run, type);
CREATE INDEX i_int_em ON interactions(run, emetteur);
CREATE INDEX i_int_rec ON interactions(run, recepteur);
CREATE INDEX i_liens ON liens(run);
"""
INSERT_INTERACTION = (f"INSERT INTO interactions ({','.join(COLONNES)}) "
                      f"VALUES ({','.join('?' * len(COLONNES))})")
INSERT_LIEN = (f"INSERT INTO liens ({','.join(COLONNES_LIENS)}) "
               f"VALUES ({','.join('?' * len(COLONNES_LIENS))})")


def _sql(v):
    return int(v) if isinstance(v, bool) else v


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
    derivation = Derivation(run)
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
            lignes = derivation.ajouter(e, e.get("seq", i))
            if lignes:
                con.executemany(INSERT_INTERACTION,
                                [[_sql(l[c]) for c in COLONNES] for l in lignes])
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
    con.executemany(INSERT_LIEN, [[l[c] for c in COLONNES_LIENS] for l in derivation.liens])
    colonnes = [c.split()[0] for c in SCHEMA.split("CREATE TABLE runs (")[1].split(");")[0]
                .replace("\n", " ").split(",")]
    colonnes = [c.strip() for c in colonnes if c.strip()]
    con.execute(f"INSERT INTO runs ({','.join(colonnes)}) VALUES ({','.join('?' * len(colonnes))})",
                [r.get(c) for c in colonnes])


def construire(base=None):
    base = base or BASE
    os.makedirs(os.path.dirname(base) or ".", exist_ok=True)
    if os.path.exists(base):
        os.remove(base)
    con = sqlite3.connect(base)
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
    print(f"{len(chemins)} runs indexes dans {base} ; {len(ecartes)} fichier(s) sans en-tete "
          f"run.* ecarte(s) : {', '.join(ecartes[:8])}{' ...' if len(ecartes) > 8 else ''}")
    for t in ("runs", "agents", "indicateurs", "decisions", "incidents", "ombres",
              "interactions", "liens"):
        print(f"  {t:12} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>8}")


def executer(nom, ecrire=True, base=None):
    base = base or BASE
    sql = open(os.path.join(REQUETES, f"{nom}.sql"), encoding="utf-8").read()
    con = sqlite3.connect(base)
    cur = con.execute(sql)
    entetes = [d[0] for d in cur.description]
    lignes = cur.fetchall()
    if ecrire:
        with open(os.path.join(os.path.dirname(base) or ".", f"{nom}.csv"), "w", encoding="utf-8",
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
    base = None
    if "--base" in a:
        i = a.index("--base")
        if i + 1 >= len(a):
            sys.exit("--base attend un chemin de base SQLite")
        base = a[i + 1]
        del a[i:i + 2]
    if not a or "--aide" in a:
        print(__doc__)
    elif "--construire" in a:
        construire(base)
    elif "--liste" in a:
        for f in sorted(glob.glob(os.path.join(REQUETES, "*.sql"))):
            premiere = open(f, encoding="utf-8").readline().strip("- \n")
            print(f"{os.path.basename(f)[:-4]:32} {premiere}")
    elif "--toutes" in a:
        for f in sorted(glob.glob(os.path.join(REQUETES, "*.sql"))):
            executer(os.path.basename(f)[:-4], base=base)
    else:
        for nom in a:
            executer(nom, base=base)


if __name__ == "__main__":
    main()
