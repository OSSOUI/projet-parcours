"""Phase 3, etape 3 : traces de decision reconstruites du journal (sans Langfuse).

    python3 tests/test_trace_decisions.py

  1. tous les runs a decisions LLM : une trace par decision LLM, chacune jointe a
     sa perception et a sa recuperation ; incidents = decisions non valides ;
     toutes les ombres rattachees ; provenance de la memoire comme l'audit L1-L4 ;
  2. la graine d'appel recalculee = ephemere.llm.ClientLLM.graine_appel ;
  3. fonctionnement sans service : bibliotheque standard et modules du projet
     seulement, aucune ecriture sans --jsonl, --jsonl n'ecrase jamais ;
  4. deterministe.
"""
import ast
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402
import trace_decisions as td  # noqa: E402
from ephemere.llm import ClientLLM  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


print("1. donnees reelles")
P = mn.corpus()
n_dec = n_tr = n_inc = n_inv = n_omb_j = n_omb_t = sans_ctx = 0
sans_prov = 0
for c in mn.runs_llm():
    t = td.traces(c, P)
    n_tr += len(t)
    for l in open(c, encoding="utf-8"):
        e = json.loads(l)
        n_dec += e["schema"] == "decision.v1" and str(e.get("moteur", "")).startswith("llm")
        n_omb_j += e["schema"] == "ombre.v1"
    n_inc += sum(x["incident"] is not None for x in t)
    n_inv += sum(not x["decision"]["valide"] for x in t)
    n_omb_t += sum(len(x["ombres"]) for x in t)
    sans_ctx += sum(x["perception_seq"] is None or x["recuperation"] is None for x in t)
    sans_prov += sum(1 for x in t for m in x["memoire"]
                     if m["id"] is None and m["rubrique"] != "agregat_campus")
verifier(f"{n_tr} traces = {n_dec} decisions LLM", n_tr == n_dec > 0)
verifier("chaque trace jointe a sa perception et a sa recuperation", sans_ctx == 0, sans_ctx)
verifier(f"incidents ({n_inc}) = decisions non valides ({n_inv})", n_inc == n_inv)
verifier(f"ombres rattachees : {n_omb_t}/{n_omb_j}", n_omb_t == n_omb_j)
verifier(f"memoire sans provenance : {sans_prov} (les 33 injections D3)", sans_prov == 33, sans_prov)

print("2. graine d'appel")
client = ClientLLM.__new__(ClientLLM)
client.graine = 123
verifier("graine_appel = ClientLLM.graine_appel",
         all(td.graine_appel(123, f"decision:a{i}:{i * 1440}") == client.graine_appel(f"decision:a{i}:{i * 1440}")
             for i in range(50)))
verifier("sans graine de run : None", td.graine_appel(None, "x") is None)

print("3. sans service externe")
arbre = ast.parse(open(os.path.join(RACINE, "trace_decisions.py"), encoding="utf-8").read())
modules = {n.names[0].name.split(".")[0] for n in ast.walk(arbre) if isinstance(n, ast.Import)}
modules |= {n.module.split(".")[0] for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom) and n.module}
autorises = set(sys.stdlib_module_names) | {"memoire_niveaux", "ephemere"}
verifier("imports : bibliotheque standard et projet seulement", modules <= autorises, modules - autorises)
un = mn.runs_llm()[0]
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "t.jsonl")
    td.main([un, "--jsonl", f])
    lignes = open(f, encoding="utf-8").read().splitlines()
    verifier("--jsonl : une trace par ligne", len(lignes) == len(td.traces(un, P)))
    try:
        td.main([un, "--jsonl", f])
        ecrase = True
    except FileExistsError:
        ecrase = False
    verifier("--jsonl n'ecrase jamais", not ecrase)

print("4. determinisme")
verifier("deux constructions identiques", td.traces(un, P) == td.traces(un, P))

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
