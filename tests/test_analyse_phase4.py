"""Phase 4.4 et 4.5 : analyse par run, comparaison de conditions, vue par jour.

    python3 tests/test_analyse_phase4.py

  1. correction de Holm (valeurs connues) ;
  2. une valeur par run (le run est l'unite) ; determinisme ; mesures non
     definies rendues None, jamais 0 ;
  3. comparaison de deux conditions de runs synthetiques : permutation exacte,
     tailles d'effet, Holm ; fichiers annexes ecartes ; --sortie n'ecrase jamais ;
  4. vue par jour : format, coherence avec la projection, journal intact.
"""
import hashlib
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import analyse_phase4 as A  # noqa: E402
import synthetiques_phase4 as SY  # noqa: E402

echecs = []
DONNEES = os.path.join(RACINE, "tests", "donnees_phase4")


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


print("1. Holm")
h = A.holm([0.01, 0.04, 0.03, None])
verifier("Holm : 0,01 x 3, puis max(0,03 x 2, 0,03), puis max(0,04, 0,06)",
         [round(x, 10) if x is not None else None for x in h] == [0.03, 0.06, 0.06, None], h)
verifier("Holm plafonne a 1", A.holm([0.9, 0.8]) == [1.0, 1.0])

print("2. mesures par run")
chaine = SY.chemin(DONNEES, "chaine")
m, d = A.mesures_run(chaine, tirages_nul=9)
verifier("une valeur scalaire (ou None) par mesure",
         all(v is None or isinstance(v, (int, float)) for v in m.values()), m)
verifier("chaine : 5 adoptions du ruban (a..e ne le portaient pas au depart), 0 de ringard",
         m["ruban_adoptions"] == 5 and m["ringard_adoptions"] == 0, m)
verifier("aucune adoption de ringard : parts non definies (None), pas 0",
         m["ringard_part_exposees"] is None and m["ringard_part_attribuees"] is None)
verifier("chaine (ironie seulement) : part intergroupe du sens non definie (None)",
         "sens_part_attribuee_intergroupe" in m and m["sens_part_attribuee_intergroupe"] is None, m)
verifier("chaine : jour de mi-diffusion du ruban defini", m["ruban_jour_mi_diffusion"] is not None, m)
verifier("determinisme", A.mesures_run(chaine, tirages_nul=9) == (m, d))
verifier("provenance : sha256 du journal", d["sha256"] == hashlib.sha256(
    open(chaine, "rb").read()).hexdigest())

print("3. comparaison de conditions")
with tempfile.TemporaryDirectory() as tmp:
    for nom in ("chaine", "etoile", "rumeur", "deux_communautes"):
        with open(os.path.join(tmp, f"{nom}.jsonl"), "w", encoding="utf-8") as f:
            f.write(open(SY.chemin(DONNEES, nom), encoding="utf-8").read())
    with open(os.path.join(tmp, "chaine.direct.jsonl"), "w", encoding="utf-8") as f:
        f.write("{}\n")
    sortie = os.path.join(tmp, "r.json")
    code = A.main(["--condition", f"x={tmp}/chaine*.jsonl", "--condition",
                   f"y={tmp}/[er][tu]*.jsonl", "--tirages-nul", "9", "--sortie", sortie])
    r = json.load(open(sortie))
    verifier("annexe .direct.jsonl ecartee", [c["fichier"] for c in r["conditions"]["x"]]
             == [os.path.join(tmp, "chaine.jsonl")], r["conditions"]["x"])
    lignes = r["comparaisons"]["x vs y"]
    ru = next(l for l in lignes if l["mesure"] == "ruban_adoptions")
    verifier("ruban : 5 contre (7, 0) -> difference 1,5 ; permutation exacte, 3 affectations, p = 1",
             ru["difference"] == 1.5 and ru["methode"] == "exacte" and ru["n"] == [1, 2]
             and ru["p"] == 1.0, ru)
    verifier("chaque mesure a sa p ajustee de Holm >= p brute",
             all(l["p_holm"] is None or l["p_holm"] >= l["p"] - 1e-12 for l in lignes))
    try:
        A.main(["--condition", f"x={tmp}/chaine*.jsonl", "--tirages-nul", "1", "--sortie", sortie])
        verifier("--sortie n'ecrase jamais", False)
    except FileExistsError:
        verifier("--sortie n'ecrase jamais", True)
    verifier("code de retour 0", code == 0)
    s2 = os.path.join(tmp, "r2.json")
    A.main(["--condition", f"x={tmp}/chaine*.jsonl", "--condition", f"y={tmp}/[er][tu]*.jsonl",
            "--tirages-nul", "9", "--sortie", s2, "--permutations", "50",
            "--primaires", "ruban_adoptions,ringard_adoptions"])
    r2 = json.load(open(s2))
    l2 = {l["mesure"]: l for l in r2["comparaisons"]["x vs y"]}
    verifier("primaires : Holm sur elles seules (2 mesures), secondaires sans p de Holm",
             l2["ruban_adoptions"]["role"] == "primaire" and l2["ruban_adoptions"]["p_holm"] is not None
             and all(l["p_holm"] is None for l in l2.values() if l["role"] == "secondaire")
             and sum(l["role"] == "primaire" for l in l2.values()) == 2, l2["ruban_adoptions"])
    verifier("parametres archives : permutations et primaires",
             r2["parametres"]["permutations"] == 50
             and r2["parametres"]["primaires"] == ["ruban_adoptions", "ringard_adoptions"])
    try:
        A.comparer("x", "y", {"x": [{"m": 1}], "y": [{"m": 2}]}, primaires=["absente"])
        verifier("primaire inconnue refusee", False)
    except ValueError:
        verifier("primaire inconnue refusee", True)

print("4. vue par jour")
fr = SY.chemin(DONNEES, "fragmentation")
avant = hashlib.sha256(open(fr, "rb").read()).hexdigest()
v = A.vue_par_jour(fr, types=("A_ENVOYE",))
jours = {j["jour"]: j for j in v["jours"]}
verifier("format vue_reseau_jours.v1, un objet par jour",
         v["format"] == "vue_reseau_jours.v1" and sorted(jours)[:4] == [1, 2, 3, 4])
verifier("jour 3 : deux communautes, 6 aretes", len({a["communaute"] for a in jours[3]["agents"]}) == 2
         and len(jours[3]["aretes"]) == 6, jours[3])
verifier("jour 1 : une communaute de 6, 15 aretes, densite 1",
         len({a["communaute"] for a in jours[1]["agents"]}) == 1 and len(jours[1]["aretes"]) == 15
         and jours[1]["indicateurs"]["densite"] == 1.0)
verifier("etat declare des agents present (categorie)",
         all(a["categorie"] == "aucun_sens" for a in jours[2]["agents"]))
verifier("journal intact", hashlib.sha256(open(fr, "rb").read()).hexdigest() == avant)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
