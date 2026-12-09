"""Phase 2.0 : la reference de non-regression detecte-t-elle vraiment les ecarts ?

    python3 tests/test_reference_phase2.py

Temoins negatifs, sans toucher a runs/ ni a la reference :
  1. le comparateur, nourri de copies ALTEREES de la reference (un fichier de
     runs/ modifie ou supprime, un verdict du contrat, un statut P0, une
     empreinte de prompt, un comportement, un test qui casse, disparait ou
     apparait en echec), signale une regression a chaque fois ; la reference
     comparee a elle-meme n'en signale aucune ;
  2. les cinq runs de comportement, rejoues dans une copie du code :
     sans option, empreintes egales a la reference (reproductibilite) ;
     --lassitude-suiveurs change les trois runs v1 et pas les v2 (option v1) ;
     une autre graine change les cinq.
"""
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import reference_phase2 as ref  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {detail}")
    if not condition:
        echecs.append(nom)


reference = json.load(open(ref.SORTIE, encoding="utf-8"))

print("1. comparateur sur des copies alterees")
reg, _ = ref.comparer(reference, copy.deepcopy(reference))
verifier("reference contre elle-meme : aucune regression", not reg, reg)

un_run = sorted(reference["runs"])[0]
un_journal = sorted(reference["contrat"]["par_journal"])[0]
un_statut = sorted(reference["p0"]["statuts"])[0]
un_test_vert = next(n for n, t in sorted(reference["tests"].items()) if not t["code"])


def alterer(f):
    neuf = copy.deepcopy(reference)
    f(neuf)
    return ref.comparer(reference, neuf)[0]


ALTERATIONS = {
    "fichier de runs/ modifie": lambda n: n["runs"].__setitem__(un_run, "0" * 64),
    "fichier de runs/ supprime": lambda n: n["runs"].pop(un_run),
    "runs/ modifie pendant le releve": lambda n: n.__setitem__("runs_modifies_pendant_releve",
                                                               [un_run]),
    "verdict du contrat change": lambda n: n["contrat"]["par_journal"][un_journal]
    .__setitem__("empreinte", "x"),
    "statut P0 change": lambda n: n["p0"]["statuts"].__setitem__(un_statut, "diverge"),
    "empreinte du prompt des agents": lambda n: n["empreintes"].__setitem__("prompt_agents", "x"),
    "version du contrat": lambda n: n["empreintes"].__setitem__("version_contrat", "9.9.9"),
    "comportement v1 change": lambda n: n["comportement"]["v1_regles_g42"]
    .__setitem__("empreinte", "x"),
    "comportement v2 change": lambda n: n["comportement"]["v2_regles_g3"]
    .__setitem__("empreinte", "x"),
    "test qui passait et casse": lambda n: n["tests"][un_test_vert].update(
        code=1, echecs=["ECHEC simule"]),
    "test disparu": lambda n: n["tests"].pop(un_test_vert),
    "test nouveau en echec": lambda n: n["tests"].__setitem__(
        "test_fictif.py", {"code": 1, "ok": 0, "echecs": ["ECHEC"], "duree_s": 0}),
}
for nom, f in ALTERATIONS.items():
    verifier(f"detecte : {nom}", alterer(f))

print("2. comportement rejoue dans une copie du code")
sans_option = ref.relever_comportement()
verifier("sans option : les cinq empreintes egales a la reference",
         {n: v.get("empreinte") for n, v in sans_option.items()}
         == {n: v.get("empreinte") for n, v in reference["comportement"].items()})
lassitude = ref.relever_comportement(("--lassitude-suiveurs",))
changes = sorted(n for n in lassitude
                 if lassitude[n].get("empreinte") != reference["comportement"][n]["empreinte"])
verifier("--lassitude-suiveurs : les trois runs v1 changent, pas les v2",
         changes == sorted(n for n in lassitude if n.startswith("v1_")), changes)
graine = ref.relever_comportement(("--graine", "999"))
verifier("autre graine : les cinq runs changent",
         all(graine[n].get("empreinte") not in (None, reference["comportement"][n]["empreinte"])
             for n in graine), {n: graine[n].get("empreinte", "")[:12] for n in graine})

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
