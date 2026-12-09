"""Phase 3, etape 2 : mesure du RAG actuel et recuperateur candidat (hors ligne).

    python3 tests/test_rag_memoire.py

  1. cas construits : controle d'acces (rien d'un autre agent, d'un autre groupe,
     du futur), cas sans resultat, continuite (derniere decision gardee),
     souvenirs remplaces et documents anciens marques, provenance de chaque retenu ;
  2. donnees reelles, mesure de l'existant : une recherche par prompt, trace
     recuperation.v1 = documents du prompt ;
  3. validite du rejeu hors ligne : C0_journal redonne le prompt reel (souvenirs
     100 %, documents sauf le run "essai" dont le corpus n'est pas trace) ;
  4. un facteur a la fois : C1 ne change que les documents, C2 que le choix des
     souvenirs (meme nombre), C3 n'ajoute que des messages deja lus ;
  5. aucune configuration ne retient un element illisible ; determinisme ;
  6. echantillon a juger : ecrit en aveugle, jamais ecrase, jugements vides.
"""
import csv
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402
import rag_memoire as rm  # noqa: E402
from ephemere import rag  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


J = mn.JOUR
# ------------------------------------------------------------------ 1. cas construits
print("1. cas construits")
ctx = mn.Contexte({"a": {"groupe": "g1", "nom": "A", "profil": "suiveur"},
                   "b": {"groupe": "g1", "nom": "B", "profil": "suiveur"},
                   "c": {"groupe": "g2", "nom": "C", "profil": "suiveur"}})


def dec(seq, agent, t, porte, raison="foule tendance"):
    el = mn.element(f"r#{seq}", "L1", "decision", t, f"r#{seq}", auteur=agent, proprietaire=agent,
                    texte=f"j'ai decide de {'porter' if porte else 'ne pas porter'} le ruban")
    el["raison"] = raison
    return el


elements = [
    dec(1, "a", J, True), dec(2, "a", 2 * J, False, "trop de monde le porte"),
    dec(3, "b", J, True, "foule tendance ruban"),                      # L1 d'un autre agent
    mn.element("r#4", "L2", "message", J, "r#4", auteur="c", groupe=["g2"], texte="ruban tendance foule"),
    mn.element("r#5", "L3", "message", J, "r#5", auteur="c", texte="le ruban suit la foule"),
    mn.element("r#6", "L3", "message", 9 * J, "r#6", auteur="c", texte="ruban foule futur"),
]
for config in rm.CONFIGURATIONS:
    if config == "C0_journal":
        continue
    rec = rm.Recuperateur(None, **rm.CONFIGURATIONS[config])
    q = rec.requete({"profil": "suiveur"}, False, [], [])
    retenus, trace = rec.recuperer("a", "g1", 3 * J, elements, ctx, q + " ruban foule")
    ids = [r["id"] for r in retenus]
    verifier(f"{config} : ni L1 d'autrui, ni L2 d'un autre groupe, ni futur",
             not {"r#3", "r#4", "r#6"} & set(ids), ids)
    verifier(f"{config} : la derniere decision est retenue, non marquee",
             any(r["id"] == "r#2" and r["marque"] is None for r in retenus), retenus)
    verifier(f"{config} : la decision contraire anterieure est marquee 'remplace'",
             all(r["marque"] == "remplace" for r in retenus if r["id"] == "r#1"), retenus)
    verifier(f"{config} : chaque retenu porte provenance, niveau et rubrique",
             all(r["id"] and r["niveau"] in mn.NIVEAUX and r["rubrique"] for r in retenus))
rec = rm.Recuperateur(None, souvenirs="pertinence", public_deja_lu=2)
retenus, trace = rec.recuperer("a", "g1", 3 * J, elements, ctx, "ruban foule")
verifier("memoire publique : seul le message public lisible et deja paru (r#5)",
         [r["id"] for r in retenus if r["rubrique"] == "public_deja_lu"] == ["r#5"], retenus)
verifier("trace : les filtres sont comptes par raison",
         trace["filtres"].get("L1 d'un autre agent") == 1 and trace["filtres"].get("L2 d'un autre groupe") == 1
         and trace["filtres"].get("message pas encore publie") == 1, trace)
vide, trace_vide = rm.Recuperateur(rag.Base("/inexistant"), souvenirs="pertinence",
                                   public_deja_lu=2).recuperer("a", "g1", 3 * J, [], ctx, "ruban")
verifier("sans memoire ni corpus : aucun resultat, sans erreur", vide == [] and trace_vide["retenus"] == 0)
vide2, _ = rm.Recuperateur(rag.Base(os.path.join(RACINE, "corpus"))).recuperer(
    "a", "g1", 3 * J, [], ctx, "zzz qqq")
verifier("requete sans aucun mot du corpus : aucun document", vide2 == [], vide2)
passages = mn.corpus()
docs, _ = rm.Recuperateur(rag.Base(os.path.join(RACINE, "corpus"))).recuperer(
    "c", "g2", 2 * J, [], ctx, "lacets mode ancienne", passages=passages)
verifier("document de plus d'un an marque 'ancien'",
         any(r["marque"] == "ancien" for r in docs if r["nature"] == "document"), docs)
verifier("charte d'un autre groupe jamais retenue (rag.Base filtre par groupe)",
         all(not r["id"].startswith("corpus:charte_atelier") for r in docs), docs)

# ------------------------------------------------------------------ 2. mesure de l'existant
print("2. mesure du RAG actuel")
chemins = mn.runs_llm()
m = rm.mesurer_actuel(chemins)
verifier(f"{m['recherches']} recherches = {m['prompts']} prompts", m["recherches"] == m["prompts"] > 0)
verifier("recuperation.v1 = documents montres dans chaque prompt",
         m["perception_differente_de_recuperation"] == 0)
verifier(f"requetes figees par profil et etat : {m['requetes_distinctes']} requetes distinctes",
         m["requetes_distinctes"] < 50)

# ------------------------------------------------------------------ 3-5. configurations
print("3-5. configurations hors ligne")
res = {c: rm.evaluer(chemins, c) for c in ("C0_journal", "C0_actuel", "C1_requete", "C2_souvenirs",
                                           "C3_public")}
paires = []
rm.evaluer(chemins, "C0_journal", echantillon=paires)
ecarts_docs = {x["run"] for x in paires
               if [i for i in x["reel"] if i.startswith("corpus")]
               != [i for i in x["candidat"] if i.startswith("corpus")]}
c0 = res["C0_journal"]["identique_au_prompt_reel"]
verifier("C0_journal : souvenirs identiques au prompt reel dans 100 % des prompts", c0["souvenirs"] == 1.0, c0)
verifier(f"C0_journal : documents identiques ({c0['documents']}), ecarts seulement dans 'essai' "
         "(corpus non trace)", ecarts_docs <= {"essai"}, ecarts_docs)
ref = res["C0_actuel"]
verifier("C1 : ne change que les documents (souvenirs identiques)",
         res["C1_requete"]["identique_au_prompt_reel"]["souvenirs"] == 1.0
         and res["C1_requete"]["identique_au_prompt_reel"]["documents"] < ref["identique_au_prompt_reel"]["documents"])
verifier("C2 : ne change que le choix des souvenirs, pas leur nombre ni les documents",
         res["C2_souvenirs"]["identique_au_prompt_reel"]["documents"] == ref["identique_au_prompt_reel"]["documents"]
         and res["C2_souvenirs"]["par_prompt"]["candidat"]["souvenirs"] == ref["par_prompt"]["candidat"]["souvenirs"]
         and res["C2_souvenirs"]["identique_au_prompt_reel"]["souvenirs"] < 1.0)
verifier("C3 : n'ajoute que des messages deja lus",
         res["C3_public"]["identique_au_prompt_reel"] == ref["identique_au_prompt_reel"]
         and res["C3_public"]["par_prompt"]["candidat"].get("public_deja_lu", 0) > 0)
verifier("aucune configuration ne retient un element illisible",
         all(v["retenus_illisibles"] == 0 for v in res.values()),
         {c: v["retenus_illisibles"] for c, v in res.items()})
verifier("deterministe", rm.evaluer(chemins[:6], "C2_souvenirs") == rm.evaluer(chemins[:6], "C2_souvenirs"))

# ------------------------------------------------------------------ 6. echantillon
print("6. echantillon a juger en aveugle")
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "a_juger.csv")
    r = rm.ecrire_echantillon([{"run": "r", "jour": 1, "agent": "a", "profil": "p", "reel": ["x"],
                                "candidat": ["y"], "requete": "q"}] * 10, f, n=10)
    lignes = list(csv.DictReader(open(f, encoding="utf-8")))
    cle = json.load(open(f + ".cle.json"))
    verifier("ecrit, colonne de jugement vide, cle a part",
             r["paires"] == 10 and all(not l["plus utile (A / B / egal)"] for l in lignes)
             and len(cle["cle"]) == 10 and {c["A"] for c in cle["cle"]} <= {"C0_actuel", "C4_complet"})
    try:
        rm.ecrire_echantillon([], f)
        ecrase = True
    except FileExistsError:
        ecrase = False
    verifier("jamais ecrase", not ecrase)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
