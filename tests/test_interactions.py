"""Phase 2.5 : interactions sociales derivees, et leur projection dans l'historique F5.

    python3 tests/test_interactions.py

  1. cas construits : sens de l'influence, causalite (une lecture ne se
     rattache qu'a une publication anterieure), ambiguite non devinee,
     injections D3 avec et sans texte, v2 par id (auteur et date verifies),
     observations, liens du reseau ; l'evenement source n'est jamais modifie ;
  2. donnees reelles (tous les journaux) : chaque interaction correspond a un
     element du journal, compte par compte ; rattachees + ambigues + non
     rattachees = lectures ; aucune ambiguite ; les non rattachees sont toutes
     des injections sans texte ;
  3. determinisme : deux derivations, au fil ou en bloc, ont la meme empreinte ;
  4. historique F5 : la base construite par le nouvel historique.py, dans un
     dossier temporaire, a des tables d'origine et des resultats de requetes
     IDENTIQUES a ceux d'avant 2.5 (resultats/phase2/historique_avant_2_5.json) ;
     les nouvelles tables ont les memes comptes que la derivation ;
     resultats/f5/ et runs/ ne sont pas touches.
"""
import copy
import glob
import hashlib
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import interactions_sociales as isoc  # noqa: E402
import reference_phase2 as ref  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {detail}")
    if not condition:
        echecs.append(nom)


def sha_dossier(motif):
    return {c: ref.sha256_fichier(c) for c in sorted(glob.glob(motif))}


f5_avant = sha_dossier(os.path.join(RACINE, "resultats", "f5", "*"))

# ------------------------------------------------------------------ 1. cas construits
print("1. cas construits")


def pub1(agent, t, texte, portee="campus", dest=None):
    e = {"schema": "publication.v1", "agent": agent, "t_sim": t, "texte": texte, "portee": portee}
    if dest:
        e["destinataire"] = dest
    return e


def perc1(agent, t, messages):
    return {"schema": "perception.v1", "agent": agent, "t_sim": t,
            "messages": [{"auteur": a, "t_sim": tm, "texte": x} for a, tm, x in messages]}


evts = [
    pub1("A", 10, "bonjour", "personne", "B"),                # 0 message prive A -> B
    perc1("C", 11, [("A", 12, "plus tard")]),                 # 1 lu AVANT d'etre publie
    pub1("A", 12, "plus tard"),                                # 2
    perc1("C", 13, [("A", 12, "plus tard"), ("A", 10, "bonjour")]),  # 3 deux lectures
    pub1("D", 20, "double"), pub1("D", 20, "double"),          # 4, 5 identiques
    perc1("C", 21, [("D", 20, "double")]),                     # 6 ambigue
    {"schema": "replique.v1", "agent": "B", "destinataire": "A", "t_sim": 30,
     "conversation": "c1", "tour": 2},                         # 7
    {"schema": "injection.v1", "t_sim": 40, "details": {"texte": "rumeur"}},  # 8
    {"schema": "injection.v1", "t_sim": 41, "details": {}},    # 9 sans texte
    perc1("E", 42, [("_injection", 40, "rumeur"), ("_injection", 41, "?")]),  # 10
    {"schema": "reseau.v1", "liens": [{"a": "A", "b": "B", "type": "fort", "poids": 0.8}]},  # 11
]
avant = copy.deepcopy(evts)
inter, liens, bilan = isoc.deriver(evts, "r")
par_seq = {}
for l in inter:
    par_seq.setdefault(l["seq"], []).append(l)
verifier("evenements sources intacts", evts == avant)
mp = par_seq[0][0]
verifier("message prive : auteur -> destinataire",
         (mp["type"], mp["emetteur"], mp["recepteur"], mp["ref_seq"]) == ("message_prive", "A", "B", 0), mp)
verifier("lecture d'une publication future : non rattachee (causalite)",
         par_seq[1][0]["ref_seq"] is None and par_seq[1][0]["emetteur"] == "A", par_seq[1])
verifier("lecture : auteur -> lecteur, rattachee, canal = portee",
         [(l["emetteur"], l["recepteur"], l["ref_seq"], l["canal"], l["rang"]) for l in par_seq[3]]
         == [("A", "C", 2, "campus", 0), ("A", "C", 0, "personne", 1)], par_seq[3])
verifier("deux publications identiques : ambigue, ref_seq vide",
         par_seq[6][0]["ref_seq"] is None and par_seq[6][0]["canal"] is None)
rp = par_seq[7][0]
verifier("replique : agent -> destinataire, conversation et tour",
         (rp["emetteur"], rp["recepteur"], rp["conversation"], rp["tour"]) == ("B", "A", "c1", 2), rp)
verifier("injection avec texte rattachee, sans texte non devinee",
         [(l["ref_seq"], l["canal"]) for l in par_seq[10]] == [(8, "injection"), (None, None)],
         par_seq[10])
verifier("bilan coherent", bilan["lectures"] == 6 and bilan["rattachees"] == 3
         and bilan["ambigues"] == 1 and bilan["non_rattachees"] == 2
         and bilan["interactions"] == len(inter) == 8, bilan)
verifier("reseau : lien a part, pas une interaction",
         liens == [{"run": "r", "seq": 11, "a": "A", "b": "B", "type": "fort", "poids": 0.8}]
         and not par_seq.get(11), liens)

evts2 = [
    {"schema": "publication.v2", "id": "p1", "agent": "A", "t_sim": 5, "portee": "groupe"},
    {"schema": "publication.v2", "id": "p2", "agent": "B", "t_sim": 6, "portee": "personne",
     "destinataire": "C"},
    {"schema": "perception.v2", "agent": "C", "t_sim": 7,
     "messages": [{"id": "p2", "de": "B", "t_sim": 6, "lien": "fort"},
                  {"id": "p1", "de": "Z", "t_sim": 5, "lien": "faible"}],   # auteur faux
     "publications": [{"id": "p1", "agent": "A", "t_sim": 5, "portee": "groupe"},
                      {"id": "p9", "agent": "A", "t_sim": 5, "portee": "campus"}],  # inconnue
     "observations": [{"qui": "D", "via": "lieu", "porte": True}]},
]
inter2, _, b2 = isoc.deriver(evts2, "r2")
verifier("v2 : message prive B -> C", inter2[0]["type"] == "message_prive"
         and (inter2[0]["emetteur"], inter2[0]["recepteur"]) == ("B", "C"))
lect = [(l["emetteur"], l["recepteur"], l["ref_seq"], l["canal"], l["rang"])
        for l in inter2 if l["type"] == "lecture"]
verifier("v2 : rattachement par id, auteur verifie, inconnue non devinee",
         lect == [("B", "C", 1, "fort", 0), ("Z", "C", None, "faible", 1),
                  ("A", "C", 0, "groupe", 2), ("A", "C", None, "campus", 3)], lect)
ob = [l for l in inter2 if l["type"] == "observation"]
verifier("v2 : observation D -> C, canal = via, porte",
         [(l["emetteur"], l["recepteur"], l["canal"], l["porte"], l["rang"]) for l in ob]
         == [("D", "C", "lieu", True, 4)], ob)

# ------------------------------------------------------------------ 2. donnees reelles
print("2. donnees reelles")
choisis = ref.journaux()
totaux = {}
attendu = {"lecture": 0, "observation": 0, "message_prive": 0, "replique": 0, "liens": 0}
bilan_tot = {"lectures": 0, "rattachees": 0, "ambigues": 0, "non_rattachees": 0}
non_ratt_hors_injection = []
ecarts = []
empreintes = {}
for n in choisis:
    evts = isoc.lire(os.path.join(ref.RUNS, n))
    a = {"lecture": 0, "observation": 0, "message_prive": 0, "replique": 0, "liens": 0}
    for e in evts:
        s = e.get("schema")
        if s == "perception.v1":
            a["lecture"] += len(e.get("messages") or [])
        elif s == "perception.v2":
            a["lecture"] += len(e.get("messages") or []) + len(e.get("publications") or [])
            a["observation"] += len(e.get("observations") or [])
        elif s in ("publication.v1", "publication.v2") and e.get("portee") == "personne":
            a["message_prive"] += 1
        elif s == "replique.v1":
            a["replique"] += 1
        elif s == "reseau.v1":
            a["liens"] += len(e.get("liens") or [])
    inter, liens, bilan = isoc.deriver(evts, n[:-len(".jsonl")])
    obtenu = {t: bilan["par_type"].get(t, 0) for t in a if t != "liens"}
    obtenu["liens"] = len(liens)
    if obtenu != a:
        ecarts.append((n, a, obtenu))
    for t in a:
        attendu[t] += a[t]
        totaux[t] = totaux.get(t, 0) + obtenu[t]
    for k in bilan_tot:
        bilan_tot[k] += bilan[k]
    non_ratt_hors_injection += [(n, l["seq"]) for l in inter if l["type"] == "lecture"
                                and l["ref_seq"] is None and l["emetteur"] != "_injection"]
    # le texte source de chaque interaction : seq valide du journal
    seqs = {e.get("seq", i) for i, e in enumerate(evts)}
    if any(l["seq"] not in seqs or (l["ref_seq"] is not None and l["ref_seq"] not in seqs)
           for l in inter):
        ecarts.append((n, "seq inconnu"))
    empreintes[n] = isoc.empreinte(inter, liens)

verifier(f"{len(choisis)} journaux : comptes par type egaux aux elements sources",
         not ecarts and totaux == attendu, ecarts[:3])
print(f"       {totaux}")
verifier("rattachees + ambigues + non rattachees = lectures",
         bilan_tot["rattachees"] + bilan_tot["ambigues"] + bilan_tot["non_rattachees"]
         == bilan_tot["lectures"], bilan_tot)
verifier("aucune lecture ambigue", bilan_tot["ambigues"] == 0, bilan_tot)
verifier("toute lecture non rattachee est une injection D3 sans texte",
         not non_ratt_hors_injection, non_ratt_hors_injection[:5])
print(f"       lectures rattachees {bilan_tot['rattachees']}/{bilan_tot['lectures']}, "
      f"non rattachees {bilan_tot['non_rattachees']}")

# ------------------------------------------------------------------ 3. determinisme
print("3. determinisme")
diff = []
for n in choisis:
    d = isoc.Derivation(n[:-len(".jsonl")])
    inter = []
    with open(os.path.join(ref.RUNS, n), encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            if ligne.strip():
                e = json.loads(ligne)
                inter.extend(d.ajouter(e, e.get("seq", i)))
    if isoc.empreinte(inter, d.liens) != empreintes[n]:
        diff.append(n)
verifier("au fil (ligne par ligne) = en bloc, sur tous les journaux", not diff, diff[:3])

# ------------------------------------------------------------------ 4. historique F5
print("4. historique F5")
avant_25 = json.load(open(ref.SORTIE_HISTORIQUE, encoding="utf-8"))
verifier("journaux inchanges depuis le releve d'avant 2.5",
         avant_25["journaux"] == {n: ref.sha256_fichier(os.path.join(ref.RUNS, n)) for n in choisis})
with tempfile.TemporaryDirectory(prefix="ephemere_f5_") as tmp:
    base = ref.construire_historique(os.path.join(RACINE, "historique.py"), choisis, tmp)
    neuf = ref.empreintes_historique(base)
    import sqlite3
    con = sqlite3.connect(base)
    comptes = dict(con.execute("SELECT type, COUNT(*) FROM interactions GROUP BY type").fetchall())
    nb_liens = con.execute("SELECT COUNT(*) FROM liens").fetchone()[0]
    ratt = con.execute("SELECT COUNT(*) FROM interactions WHERE type='lecture' "
                       "AND ref_seq IS NOT NULL").fetchone()[0]
    con.close()
verifier("tables d'origine identiques (contenu)", neuf["tables"] == avant_25["tables"],
         [t for t in neuf["tables"] if neuf["tables"][t] != avant_25["tables"].get(t)])
verifier("comptes d'origine identiques", neuf["comptes"] == avant_25["comptes"], neuf["comptes"])
verifier(f"{len(neuf['requetes'])} requetes : resultats identiques",
         neuf["requetes"] == avant_25["requetes"],
         [r for r in neuf["requetes"] if neuf["requetes"][r] != avant_25["requetes"].get(r)])
verifier("table interactions = derivation",
         comptes == {t: totaux[t] for t in totaux if t != "liens" and totaux[t]}
         and ratt == bilan_tot["rattachees"], comptes)
verifier("table liens = derivation", nb_liens == totaux["liens"], nb_liens)
verifier("resultats/f5/ non touche (base et CSV)",
         sha_dossier(os.path.join(RACINE, "resultats", "f5", "*")) == f5_avant)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
