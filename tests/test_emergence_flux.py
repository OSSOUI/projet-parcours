"""B2 : l'indicateur transmis a la scene est celui de l'analyse validee.

    python3 tests/test_emergence_flux.py
    python3 tests/test_emergence_flux.py --etat <dossier>   # + instantanes pour Godot

  1. Sur chaque journal v1 a agents LLM de runs/ (lus, jamais modifies), le
     calcul au fil du flux redonne emergence.analyser a l'identique : agents,
     releves, incidents, persistance, et par lecture accord_max, exprimes_min,
     A0, seuil, Delta A, fenetre, verdict (ou la meme erreur).
  2. Il redonne aussi resultats/emergence_reference.json (5 runs de reference).
  3. Provisoire : apres chaque releve, Delta A = gain soutenu des releves deja
     recus contre le meme A0 ; au dernier releve, il egale le Delta A valide.
  4. Le pont transmet ces valeurs (instantane envoye a la scene), a cote de
     l'adoption et du sens le plus frequent de tout le campus, inchanges.
  5. Ce qui ne se calcule pas le dit : aucun agent LLM, modele v2, classe absente
     du point zero, point zero absent, avant le premier releve.

Aucun appel au modele. Les runs simules le sont en dossier temporaire.
"""
import contextlib
import glob
import io
import json
import os
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import emergence  # noqa: E402
import pont as P  # noqa: E402
import simuler as sim  # noqa: E402
from ephemere import emergence_flux as EF  # noqa: E402
from ephemere import indicateurs as I  # noqa: E402
from ephemere.campus import Campus  # noqa: E402

echecs = []
CLES = ("agents_llm", "releves", "incidents", "persistance", "seuil_persistance")
REFERENCE = "exp_reference_llm_reference_01"


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:500]}")
    if not condition:
        echecs.append(nom)


def lire(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def flux(evs, **kw):
    f = EF.EmergenceFlux(**kw)
    for e in evs:
        f.appliquer(e)
    return f


def journaux_llm():
    for chemin in sorted(glob.glob(os.path.join(RACINE, "runs", "*.jsonl"))):
        if os.path.basename(chemin).count(".") != 1:
            continue
        with open(chemin, encoding="utf-8") as f:
            texte = f.read()
        if '"perception.v1"' in texte and '"population.v1"' in texte:
            yield chemin, [json.loads(l) for l in texte.splitlines() if l.strip()]


dist = emergence.distributions()
print("1. Flux = emergence.analyser, journal par journal")
verifier("meme point zero que emergence.py", EF.POINT_ZERO == emergence.POINT_ZERO)
n = identiques = 0
ecarts = []
duree_max = 0.0
for chemin, evs in journaux_llm():
    n += 1
    ref = emergence.analyser(chemin, dist, 10)
    t0 = time.perf_counter()
    f = flux(evs)
    obtenu = f.final if f.final is not None else f.valider()
    duree_max = max(duree_max, time.perf_counter() - t0)
    if all(ref[k] == obtenu[k] for k in CLES):
        identiques += 1
    else:
        ecarts.append(os.path.basename(chemin))
verifier(f"{identiques}/{n} journaux identiques champ par champ", n >= 20 and identiques == n, ecarts)
verifier(f"calcul final au bilan en {duree_max:.2f} s au pire (< 5 s)", duree_max < 5.0)

print("\n2. Resultats de reference enregistres")
with open(os.path.join(RACINE, "resultats", "emergence_reference.json"), encoding="utf-8") as fh:
    enregistre = {r["run"]: r for r in json.load(fh)["runs"]}
for nom, r in enregistre.items():
    chemin = os.path.join(RACINE, "runs", f"{nom}.jsonl")
    if not os.path.exists(chemin):
        verifier(f"{nom} present", False)
        continue
    f = flux(lire(chemin))
    verifier(f"{nom} : Delta A, seuil et verdict = emergence_reference.json",
             all(f.final[k] == r[k] for k in CLES))

print("\n3. Provisoire pendant le run")
evs = lire(os.path.join(RACINE, "runs", f"{REFERENCE}.jsonl"))
final = flux(evs).final
f = EF.EmergenceFlux()
conforme, vus = True, 0
for e in evs:
    f.appliquer(e)
    if e["schema"] == "indicateurs.v1" and f.final is None:
        vus += 1
        pr = f.provisoire()
        for lecture in EF.LECTURES:
            serie = [I.accord_exprime(list(x.values()), EF.LECTURES[lecture]) for x in f.etats]
            attendu = I.gain_soutenu(serie, final["seuil_persistance"][lecture]["a0"])[0]
            ligne = pr["lectures"][lecture]
            conforme &= (ligne["delta_a"] == attendu and ligne["accord_exprime"] == serie[-1]
                         and ligne["a0"] == final["seuil_persistance"][lecture]["a0"]
                         and pr["statut"] == "provisoire")
verifier(f"{vus} releves : Delta A provisoire = gain soutenu des releves recus, meme A0", conforme)
fin = f.provisoire()
verifier("au bilan : statut valide, Delta A provisoire = Delta A valide",
         fin["statut"] == "valide" and all(
             fin["lectures"][l]["delta_a"] == final["seuil_persistance"][l]["delta_a"]
             for l in EF.LECTURES))
verifier("A0 reproduit sans changer indicateurs.py (A0 de modele_nul)",
         EF.a0(f.classes(), dist) == I.modele_nul(f.classes(), dist, 3)["a0"])

print("\n4. Le pont transmet l'indicateur valide a la scene")
milieu = None
with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(os.path.join(tmp, "runs"))
    P.RACINE = tmp
    p = P.Pont(Campus(en_direct=False))
    import asyncio

    async def go():
        global milieu
        for i, e in enumerate(evs):
            await p.diffuser(dict(e), REFERENCE)
            if e["schema"] == "indicateurs.v1" and milieu is None and e["t_sim"] >= 10 * 1440:
                milieu = json.loads(json.dumps(p.etat()))
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(go())
    P.RACINE = RACINE
    etat = json.loads(json.dumps(p.etat(), ensure_ascii=False))
ind = etat["indicateurs"]
em = ind["emergence"]
verifier("instantane : statut valide et resultat final = emergence.analyser",
         em["statut"] == "valide" and all(em["final"][k] == final[k] for k in CLES))
dernier = [e for e in evs if e["schema"] == "indicateurs.v1"][-1]
verifier("adoption et sens le plus frequent de tout le campus inchanges",
         abs(ind["taux_adoption"] - dernier["taux_adoption"]) < 1e-12
         and ind["sens_dominant"] == dernier["sens_dominant"])
serie = flux(evs).serie("six_sens")
verifier("historique : accord exprime de chaque releve (courbe de la scene)",
         [h["accord_exprime"] for h in etat["historique"]] == serie)
verifier("perimetre expose : agents LLM et agents qui expriment un sens",
         em["perimetre"]["agents_llm"] == final["agents_llm"]
         and em["perimetre"]["expriment_un_sens"] >= 0)
verifier("instantane de mi-parcours : statut provisoire", milieu is not None
         and milieu["indicateurs"]["emergence"]["statut"] == "provisoire")

print("\n5. Ce qui ne se calcule pas le dit")
with tempfile.TemporaryDirectory() as tmp:
    with contextlib.redirect_stdout(io.StringIO()):
        regles = lire(sim.executer_v1(sim.analyser(
            ["--tout-regles", "--agents", "10", "--jours", "4", "--graine", "3", "--nom", "b2_regles",
             "--energie", "non"]), dossier=tmp))
        sim.executer_v2(sim.analyser(
            ["--modele-social", "v2", "--tout-regles", "--agents", "10", "--jours", "4",
             "--graine", "3", "--nom", "b2_v2", "--energie", "non"]), dossier=tmp)
        v2 = lire(os.path.join(tmp, "b2_v2.jsonl"))
pr = flux(regles).provisoire()
verifier("run tout a regles : non calculable, aucun agent LLM",
         pr["statut"] == "non_calculable" and "aucun agent LLM" in pr["raison"]
         and pr["lectures"]["six_sens"]["accord_exprime"] is None, pr.get("raison"))
c = Campus(en_direct=False)
for e in v2:
    c.appliquer(dict(e), "b2_v2")
pr = c.indicateurs()["emergence"]
verifier("modele v2 : non calculable, dit pour le moteur v1",
         pr["statut"] == "non_calculable" and "v2" in pr["raison"], pr.get("raison"))
verifier("avant tout releve : en attente", EF.EmergenceFlux().provisoire()["statut"] in
         ("en_attente", "non_calculable"))
absent = flux(evs, chemin_point_zero=os.path.join(RACINE, "nexiste_pas.json")).provisoire()
verifier("point zero absent : non calculable, rien d'invente",
         absent["statut"] == "non_calculable" and "illisible" in absent["raison"]
         and absent["final"]["seuil_persistance"]["six_sens"].get("erreur")
         and "delta_a" not in absent["lectures"]["six_sens"], absent.get("raison"))
erreurs = {os.path.basename(c_): (e_, emergence.analyser(c_, dist, 10)["seuil_persistance"]["six_sens"])
           for c_, e_ in journaux_llm()}
erreurs = {k: v for k, v in erreurs.items() if "erreur" in v[1]}
for famille in ("classe absente", "moins que la fenetre"):
    cas = [(k, v) for k, v in erreurs.items() if v[1]["erreur"].startswith(famille)
           or famille in v[1]["erreur"]]
    if not cas:
        print(f"  ---- aucun journal ici pour le cas « {famille} »")
        continue
    bons = all(flux(e_).provisoire()["statut"] == "non_calculable"
               and flux(e_).provisoire()["final"]["seuil_persistance"]["six_sens"]["erreur"]
               == ref["erreur"] for _, (e_, ref) in cas)
    verifier(f"{famille} ({len(cas)} journal(aux)) : non calculable, meme erreur que emergence.py",
             bons, [k for k, _ in cas])

if "--etat" in sys.argv:
    dossier = sys.argv[sys.argv.index("--etat") + 1]
    os.makedirs(dossier, exist_ok=True)
    for nom, x in (("etat_milieu.json", milieu), ("etat_fin.json", etat)):
        with open(os.path.join(dossier, nom), "w", encoding="utf-8") as fh:
            json.dump({**x, "type": "etat"}, fh, ensure_ascii=False)
    print(f"\n  instantanes ecrits dans {dossier}")

print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec.")
    sys.exit(1)
print("Toutes les verifications passent.")
