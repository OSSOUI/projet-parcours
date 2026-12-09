"""Phase 4.1 : projection du graphe social (graphe_social.py).

    python3 tests/test_graphe_social.py

  1. reconstruction : journal fixe = journal regenere ; projection du fichier =
     projection du flux ; chaque arete garde run, seq, schema et temps ;
  2. idempotence : deux projections, un evenement ajoute deux fois ;
  3. flux degrade : doublons identiques ignores, doublon divergent refuse et
     compte, desordre sans effet, seq manquants listes et leurs effets visibles
     (lectures non rattachees, sources non vues), evenement sans seq refuse ;
  4. les 183 journaux proteges : aretes d'interaction = table interactions et
     CONNAIT = table liens (historique.indexer, base en memoire), aucune source
     citee non resolue, aucun prenom ambigu ; journaux non modifies ;
  5. ecriture : noeuds.jsonl et aretes.jsonl, jamais d'ecrasement.
"""
import collections
import hashlib
import json
import os
import random
import sqlite3
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))
os.chdir(RACINE)

import graphe_social as G  # noqa: E402
import historique as H  # noqa: E402
import synthetiques_phase4 as SY  # noqa: E402

echecs = []
DONNEES = os.path.join(RACINE, "tests", "donnees_phase4")


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def sha(chemin):
    return hashlib.sha256(open(chemin, "rb").read()).hexdigest()


print("1. reconstruction")
for nom, cas in SY.CAS.items():
    evts, _ = cas()
    chemin = SY.chemin(DONNEES, nom)
    verifier(f"{nom} : journal fixe = journal regenere",
             open(chemin, encoding="utf-8").read() == SY.texte(evts))
    pf, pe = G.projeter_journal(chemin), G.projeter(evts)
    verifier(f"{nom} : fichier et flux donnent le meme graphe", pf.empreinte() == pe.empreinte())
evts, _ = SY.deux_communautes()
p = G.projeter(evts)
aretes = p.liste_aretes()
verifier("chaque arete : run, seq, schema, temps, nature",
         all(a["run"] == "synth_deux_communautes" and isinstance(a["seq"], int) and a["schema_source"]
             and a["t_sim"] is not None and a["nature"] in ("observee", "structure", "attribuee_moteur")
             for a in aretes))
par_seq = {e["seq"]: e for e in evts}
verifier("chaque arete renvoie a un evenement du bon schema",
         all(par_seq[a["seq"]]["schema"] == a["schema_source"] for a in aretes))
verifier("aucune arete INFLUENCE, PARTAGE ou INTERAGIT_AVEC inventee",
         not {a["type"] for a in aretes} & {"INFLUENCE", "PARTAGE", "INTERAGIT_AVEC"})
c = collections.Counter(a["type"] for a in aretes)
verifier("13 messages -> 13 A_ENVOYE et 13 A_LU, 8 APPARTIENT_A", c["A_ENVOYE"] == 13
         and c["A_LU"] == 13 and c["APPARTIENT_A"] == 8, c)

print("2. idempotence")
verifier("deux projections identiques", G.projeter(evts).empreinte() == p.empreinte())
q = G.Projection("synth_deux_communautes")
for e in evts + evts:
    q.ajouter(e, e["seq"])
q.finir()
verifier("chaque evenement ajoute deux fois : meme graphe", q.empreinte() == p.empreinte())
verifier("  et les doublons sont comptes", q.controle["doublons"] == len(evts), q.controle["doublons"])

print("3. flux degrade")
rng = random.Random(4)
dup = evts + [dict(e) for e in rng.sample(evts, 5)]
pd = G.projeter(dup)
verifier("5 doublons identiques : meme graphe", pd.empreinte() == p.empreinte())
verifier("  5 doublons comptes, 0 conflit", pd.controle["doublons"] == 5
         and not pd.controle["conflits"])
melange = list(evts)
rng.shuffle(melange)
verifier("flux dans le desordre : meme graphe", G.projeter(melange).empreinte() == p.empreinte())
faux = dict(next(e for e in evts if e["schema"] == "publication.v2"))
faux["destinataire"] = "b4"
pc = G.projeter(evts + [faux])
verifier("doublon divergent : refuse, compte, graphe inchange",
         pc.controle["conflits"] == [faux["seq"]] and pc.empreinte() == p.empreinte())
ch, _ = SY.chaine()
perc = next(e for e in ch if e["schema"] == "perception.v2" and e["agent"] == "b"
            and e["t_sim"] == 2 * 1440)
pm = G.projeter([e for e in ch if e["seq"] != perc["seq"]])
verifier("perception manquante : seq liste", pm.controle["seq_manquants"] == [perc["seq"]],
         pm.controle["seq_manquants"])
verifier("  sa source citee devient resolue NON vue (pas inventee comme vue)",
         pm.controle["sources"]["resolues_non_vues"] == 1
         and pm.controle["sources"]["resolues_vues"] == 3, pm.controle["sources"])
pub = next(e for e in ch if e["schema"] == "publication.v2" and e["agent"] == "a")
pp = G.projeter([e for e in ch if e["seq"] != pub["seq"]])
verifier("publication manquante : sa lecture n'est pas rattachee",
         pp.controle["lectures"]["non_rattachees"] == 1)
perc_b = perc
src_b = [a for a in pp.aretes.values() if a["type"] == "SOURCE_DECLAREE" and a["vers"] == "b"]
verifier("  sa source reste attestee par la perception qui l'a recue (ref = cette perception)",
         len(src_b) == 1 and src_b[0]["ref_seq"] == perc_b["seq"] and src_b[0]["attributs"]["vue"],
         src_b)
pp2 = G.projeter([e for e in ch if e["seq"] not in (pub["seq"], perc_b["seq"])])
verifier("publication ET perception manquantes : source non resolue, jamais devinee",
         pp2.controle["sources"]["non_resolues"] == 1, pp2.controle["sources"])
try:
    G.projeter([{k: v for k, v in e.items() if k != "seq"} for e in evts[:3]])
    verifier("flux sans seq refuse", False)
except ValueError:
    verifier("flux sans seq refuse", True)

print("4. les 183 journaux proteges")
proteges = json.load(open(os.path.join(RACINE, "tests", "journaux_proteges.json")))["journaux"]
TYPE = {"A_ENVOYE": "message_prive", "A_REPONDU": "replique", "A_OBSERVE": "observation",
        "A_LU": "lecture"}
avant = {n: sha(os.path.join("runs", n)) for n in proteges}
ecarts, totaux, ctrl = [], collections.Counter(), collections.Counter()
for n in proteges:
    c = os.path.join("runs", n)
    con = sqlite3.connect(":memory:")
    con.executescript(H.SCHEMA)
    H.indexer(con, c)
    sq = collections.Counter(con.execute(
        "SELECT seq, rang, type, emetteur, recepteur, ref_seq FROM interactions"))
    sl = collections.Counter(con.execute("SELECT seq, a, b, type, poids FROM liens"))
    pj = G.projeter_journal(c)
    pr, pl = collections.Counter(), collections.Counter()
    for a in pj.aretes.values():
        if a["type"] in TYPE:
            de = a["de"] if a["de"] is not None else a["attributs"].get("auteur")
            pr[(a["seq"], a["rang"], TYPE[a["type"]], de, a["vers"], a["ref_seq"])] += 1
        elif a["type"] == "CONNAIT":
            pl[(a["seq"], a["de"], a["vers"], a["attributs"]["lien"], a["attributs"]["poids"])] += 1
    if sq != pr or sl != pl:
        ecarts.append(n)
    totaux.update(a["type"] for a in pj.aretes.values())
    for k in ("doublons", "cibles_inconnues", "prenoms_non_resolus", "boucles"):
        ctrl[k] += pj.controle[k]
    ctrl["conflits"] += len(pj.controle["conflits"])
    ctrl["seq_manquants"] += len(pj.controle["seq_manquants"])
    for k, v in pj.controle["sources"].items():
        ctrl["sources_" + k] += v
verifier(f"{len(proteges)} journaux : interactions et liens = tables SQLite", not ecarts, ecarts[:5])
verifier("aucun doublon, conflit, trou, cible inconnue ni boucle",
         all(ctrl[k] == 0 for k in ("doublons", "conflits", "seq_manquants", "cibles_inconnues",
                                    "boucles")), dict(ctrl))
verifier("toutes les sources citees resolues et vues par le decideur",
         ctrl["sources_citees"] == ctrl["sources_resolues_vues"] > 0, dict(ctrl))
verifier("aucun prenom de porteur ambigu ou inconnu", ctrl["prenoms_non_resolus"] == 0)
verifier("journaux non modifies", all(sha(os.path.join("runs", n)) == h for n, h in avant.items()))
print(f"       ({dict(sorted(totaux.items()))})")

print("5. ecriture")
with tempfile.TemporaryDirectory() as d:
    G.ecrire(p, d)
    lignes = open(os.path.join(d, "aretes.jsonl"), encoding="utf-8").read().splitlines()
    verifier("aretes.jsonl : une ligne par arete", len(lignes) == len(p.aretes))
    try:
        G.ecrire(p, d)
        verifier("jamais d'ecrasement", False)
    except FileExistsError:
        verifier("jamais d'ecrasement", True)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
