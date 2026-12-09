"""Phase 3, etape 1 : niveaux de memoire L1 a L4, regles d'acces, provenance, fuites.

    python3 tests/test_memoire_niveaux.py

  1. lisible() : chaque regle, cote accepte et cote refuse, a la minute pres ;
  2. projection : chaque element porte sa provenance run#seq, son niveau, son
     proprietaire ou son groupe ; un message prive va au destinataire seul ;
  3. temoins negatifs : des fuites PLANTEES dans des prompts construits (souvenir
     d'un autre agent, souvenir du pas meme, document futur, charte d'un autre
     groupe, message d'un autre groupe en cloisonnement, message inexistant,
     observation fausse) sont toutes detectees, avec la bonne raison ;
  4. donnees reelles (tous les runs a decisions LLM) : provenance retrouvee pour
     tout element injecte sauf les injections D3 sans texte ; aucun acces
     refuse ; observation du groupe exacte ; agregat D7 compte a part ;
     audit deterministe ;
  5. le moteur n'importe pas ce module (aucun effet sur la simulation).
"""
import glob
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import memoire_niveaux as mn  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


J = mn.JOUR
# ------------------------------------------------------------------ 1. lisible
print("1. lisible : regles d'acces")
ctx = mn.Contexte({"a": {"groupe": "g1", "nom": "A"}, "b": {"groupe": "g1", "nom": "B"},
                   "c": {"groupe": "g2", "nom": "C"}})
dec_a = mn.element("r#1", "L1", "decision", 100, "r#1", auteur="a", proprietaire="a")
ech_a = mn.element("r#2", "L1", "echange", 100, "r#2", auteur="c", proprietaire="a")
msg_c = mn.element("r#3", "L3", "message", 100, "r#3", auteur="c")
msg_g = mn.element("r#4", "L2", "message", 100, "r#4", auteur="b", groupe=["g1"])
inj = mn.element("r#5", "L3", "injection", 100, "r#5", auteur="_injection")
charte = mn.element("corpus:ch#0", "L2", "document", None, "corpus/ch.md", groupe=["g1"], jour=-600)
criee = mn.element("corpus:cr#0", "L3", "document", None, "corpus/cr.md", jour=9)
ind = mn.element("r#6", "L4", "indicateurs", 100, "r#6")
cas = [
    ("L4 jamais lisible", ("a", ind, 10 * J), False, "L4"),
    ("souvenir de soi, pas suivant", ("a", dec_a, 101), True, None),
    ("souvenir de soi, meme pas (pas encore forme)", ("a", dec_a, 100), False, "souvenir"),
    ("souvenir d'un autre agent", ("b", dec_a, 200), False, "L1 d'un autre agent"),
    ("echange recu : le destinataire seul", ("a", ech_a, 200), True, None),
    ("echange : l'auteur ne le relit pas en L1", ("c", ech_a, 200), False, "L1 d'un autre agent"),
    ("message public publie a t (regle du fil)", ("a", msg_c, 100), True, None),
    ("message public futur", ("a", msg_c, 99), False, "pas encore publie"),
    ("message de groupe : membre", ("a", msg_g, 200), True, None),
    ("message de groupe : autre groupe", ("c", msg_g, 200), False, "L2 d'un autre groupe"),
    ("charte : membre", ("b", charte, 0), True, None),
    ("charte : autre groupe", ("c", charte, 0), False, "L2 d'un autre groupe"),
    ("Criee du jour 9 : lisible le jour 9", ("c", criee, 8 * J), True, None),
    ("Criee du jour 9 : pas le jour 8", ("c", criee, 8 * J - 1), False, "pas encore paru"),
]
for nom, (lecteur, el, t), attendu, motif in cas:
    ok, raison = mn.lisible(lecteur, el, t, ctx)
    verifier(nom, ok == attendu and (motif is None or motif in (raison or "")), (ok, raison))
ctx_c = mn.Contexte(ctx.agents, cloisonne_des=50)
verifier("cloisonnement : message d'un autre groupe refuse",
         mn.lisible("a", msg_c, 200, ctx_c) == (False, "cloisonnement : message d'un autre groupe"))
verifier("cloisonnement : message de son groupe lisible",
         mn.lisible("b", mn.element("x", "L3", "message", 100, "x", auteur="a"), 200, ctx_c)[0])
verifier("cloisonnement : injection de la scene toujours visible", mn.lisible("a", inj, 200, ctx_c)[0])
verifier("avant le cloisonnement : message d'un autre groupe lisible",
         mn.lisible("a", {**msg_c, "t_sim": 30}, 40, ctx_c) == (True, None))

# ------------------------------------------------------------------ 2. projection
print("2. projection et provenance")


def ev(schema, t, **corps):
    return {"schema": schema, "run": "s", "t_sim": t, "t_sim_lisible": "", **corps}


POP = ev("population.v1", 0, agents=[
    {"id": "a", "nom": "A", "groupe": "g1", "moteur": "llm_petit", "porte": True},
    {"id": "b", "nom": "B", "groupe": "g1", "moteur": "llm_petit", "porte": False},
    {"id": "c", "nom": "C", "groupe": "g2", "moteur": "regles", "porte": True}])
BASE = [
    ev("run.v2", 0, mode="synchrone"), POP,
    ev("decision.v1", J, agent="a", porte=True, categorie="tendance", raison="r", valide=True),
    ev("decision.v1", J, agent="b", porte=True, categorie="tendance", raison="r", valide=True),
    ev("publication.v1", J, agent="c", texte="salut", portee="campus"),
    ev("publication.v1", J, agent="c", texte="psst", portee="personne", destinataire="A"),
    ev("replique.v1", J, agent="b", destinataire="a", texte="oui", valide=True),
]
for i, e in enumerate(BASE):
    e["seq"] = i
CORPUS = {("ch", 0): charte, ("cr", 0): criee}
proj = mn.Projection("s", CORPUS)
for i, e in enumerate(BASE):
    proj.ajouter(e, i)
verifier("decision -> L1 de son auteur, provenance s#2",
         proj.decisions[("a", J)]["id"] == "s#2" and proj.decisions[("a", J)]["proprietaire"] == "a")
prive = proj.echanges[("a", J, 'C m\'a dit : "psst"')]
verifier("message prive -> L1 du destinataire seul, provenance s#5",
         [(e["id"], e["proprietaire"], e["niveau"]) for e in prive] == [("s#5", "a", "L1")], prive)
verifier("replique -> L1 du destinataire, provenance s#6",
         [e["id"] for e in proj.echanges[("a", J, 'B m\'a dit : "oui"')]] == ["s#6"])
verifier("message public -> L3, provenance s#4",
         [(e["id"], e["niveau"]) for e in proj.messages[("c", J, "salut")]] == [("s#4", "L3")])

# ------------------------------------------------------------------ 3. temoins negatifs
print("3. fuites plantees dans des prompts : toutes detectees")
T2 = 2 * J


def perception(agent, t, **rubriques):
    return ev("perception.v1", t, agent=agent, moteur="llm_petit",
              **{"messages": [], "souvenirs": [], "documents": [],
                 "vue": {"porteurs_groupe": [], "pairs_groupe": 1, "campus": "?", "porte": True,
                         "categorie": "tendance"}, **rubriques})


SAINES = [
    perception("a", T2, souvenirs=[{"genre": "decision", "t_sim": J, "fait": "x"},
                                   {"genre": "echange", "t_sim": J, "fait": 'C m\'a dit : "psst"'}],
               messages=[{"auteur": "c", "t_sim": J, "texte": "salut"}],
               documents=[{"id": "ch", "numero": 0, "jour": -600}],
               vue={"porteurs_groupe": ["B"], "pairs_groupe": 1,
                    "campus": "2 etudiants sur 3 le portent, en hausse", "porte": True,
                    "categorie": "tendance"}),
]
PLANTEES = {
    "souvenir de decision d'un AUTRE agent": (
        perception("c", T2, souvenirs=[{"genre": "decision", "t_sim": J, "fait": "x"}],
                   vue={"porteurs_groupe": []}), "sans provenance"),
    "souvenir du pas meme (synchrone)": (
        perception("a", J, souvenirs=[{"genre": "decision", "t_sim": J, "fait": "x"}],
                   vue={"porteurs_groupe": []}), "souvenir pas encore forme"),
    "echange adresse a un autre": (
        perception("b", T2, souvenirs=[{"genre": "echange", "t_sim": J,
                                        "fait": 'C m\'a dit : "psst"'}],
                   vue={"porteurs_groupe": ["A"]}), "sans provenance"),
    "document pas encore paru": (
        perception("a", 3 * J, documents=[{"id": "cr", "numero": 0, "jour": 9}],
                   vue={"porteurs_groupe": ["B"]}), "document pas encore paru"),
    "charte d'un autre groupe": (
        perception("c", T2, documents=[{"id": "ch", "numero": 0, "jour": -600}],
                   vue={"porteurs_groupe": []}), "L2 d'un autre groupe"),
    "message inexistant dans le journal": (
        perception("a", T2, messages=[{"auteur": "c", "t_sim": J, "texte": "invente"}],
                   vue={"porteurs_groupe": ["B"]}), "sans provenance"),
    "observation fausse du groupe": (
        perception("a", T2, vue={"porteurs_groupe": []}), "porteurs vus != etat du groupe"),
}


def auditer_journal(evts, cloisonne=False):
    with tempfile.TemporaryDirectory() as d:
        chemin = os.path.join(d, "s.jsonl")
        with open(chemin, "w", encoding="utf-8") as f:
            for i, e in enumerate(evts):
                e = {**e, "seq": i}
                if cloisonne and e["schema"].startswith("run."):
                    e["cloisonne"] = True
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        return mn.auditer(chemin, CORPUS)


b = auditer_journal(BASE + SAINES)
verifier("prompt sain : 0 acces refuse, 0 sans provenance, D7 compte a part",
         b["acces_refuses"] == 0 and b["sans_provenance"] == 0 and b["agregat_campus_d7"] == 1
         and b["par_rubrique"]["souvenir_echange"]["lisibles"] == 1, b)
for nom, (p, motif) in PLANTEES.items():
    b = auditer_journal(BASE + [p])
    raisons = [x["raison"] for x in b["exemples_anomalies"]]
    verifier(f"detecte : {nom}", (b["acces_refuses"] + b["sans_provenance"]) >= 1
             and any(motif in (r or "") for r in raisons), raisons)
b = auditer_journal(BASE + [perception("a", T2, messages=[{"auteur": "c", "t_sim": J, "texte": "salut"}],
                                       vue={"porteurs_groupe": ["B"]})], cloisonne=True)
verifier("detecte : message d'un autre groupe en cloisonnement",
         b["acces_refuses"] == 1 and "cloisonnement" in b["exemples_anomalies"][0]["raison"], b)

# ------------------------------------------------------------------ 4. donnees reelles
print("4. donnees reelles")
chemins = mn.runs_llm()
passages = mn.corpus()
bilans = [mn.auditer(c, passages, details=10 ** 6) for c in chemins]
prompts = sum(b["prompts"] for b in bilans)
refus = sum(b["acces_refuses"] for b in bilans)
sans = [(b["run"], x) for b in bilans for x in b["exemples_anomalies"] if x["type"] == "sans_provenance"]
n_sans = sum(b["sans_provenance"] for b in bilans)
obs = sum(b["par_rubrique"].get("observation_groupe", {}).get("lisibles", 0) for b in bilans)
verifier(f"{len(chemins)} runs, {prompts} prompts : aucun acces refuse", refus == 0, refus)
verifier(f"sans provenance : {n_sans}, tous des injections D3 sans texte",
         all(x["detail"].get("auteur") == "_injection" for _, x in sans)
         and n_sans == len(sans) and {r for r, _ in sans} <= {"demo_d3_direct_llm_106"}, sans[:2])
verifier("observation du groupe exacte dans chaque prompt", obs == prompts, (obs, prompts))
d7 = sum(b["agregat_campus_d7"] for b in bilans)
verifier(f"agregat du campus (D7) compte a part : {d7} prompts", 0 < d7 <= prompts)
verifier("audit deterministe",
         [mn.auditer(c, passages, details=10 ** 6) for c in chemins[:5]] == bilans[:5])

# ------------------------------------------------------------------ 5. moteur intact
print("5. moteur")
importe = [f for f in glob.glob(os.path.join(RACINE, "ephemere", "*.py"))
           + [os.path.join(RACINE, "simuler.py")]
           if "memoire_niveaux" in open(f, encoding="utf-8").read()]
verifier("aucun fichier du moteur n'importe memoire_niveaux", not importe, importe)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
