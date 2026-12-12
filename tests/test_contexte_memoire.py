"""Phase 3, finalisation : constructeur de contexte memoire (contexte_memoire.py).

    python3 tests/test_contexte_memoire.py

Les onze cas exiges (mission, section 5.4), sur un journal construit puis sur
les journaux reels (lecture seule) :
   1 acces autorise            7 souvenir obsolete
   2 acces interdit            8 recuperation sans resultat
   3 fuite entre agents        9 recuperation avec plusieurs resultats
   4 fuite entre groupes      10 indisponibilite du composant memoire
   5 provenance manquante     11 rejeu et coherence des traces
   6 souvenir contradictoire
puis : statuts epistemiques (rien n'est presente comme vrai), huit fuites
plantees refusees par le second controle, association lexicale (jamais une
causalite), determinisme, sortie en creation exclusive, moteur non modifie.
"""
import glob
import hashlib
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import contexte_memoire as CM  # noqa: E402
import memoire_niveaux as mn  # noqa: E402
import rag_memoire as rm  # noqa: E402
from ephemere import rag  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


J = mn.JOUR
AGENTS = [{"id": "a", "nom": "Alice", "groupe": "g1", "profil": "suiveur", "porte": False},
          {"id": "b", "nom": "Bruno", "groupe": "g1", "profil": "suiveur", "porte": True},
          {"id": "c", "nom": "Chloe", "groupe": "g2", "profil": "ironique", "porte": False}]


def journal(cloisonne=False):
    """Evenements v1 construits : seq -> evenement."""
    e = [{"schema": "run.v1", "t_sim": 0, **({"cloisonne": True} if cloisonne else {})},
         {"schema": "population.v1", "t_sim": 0, "agents": AGENTS},
         {"schema": "decision.v1", "t_sim": J, "agent": "a", "porte": True,
          "raison": "la foule le porte, je suis le mouvement"},
         {"schema": "decision.v1", "t_sim": 2 * J, "agent": "a", "porte": False,
          "raison": "trop de monde le porte maintenant"},
         {"schema": "decision.v1", "t_sim": J, "agent": "b", "porte": True, "raison": "secret de b"},
         {"schema": "publication.v1", "t_sim": J, "agent": "c", "portee": "personne",
          "destinataire": "Alice", "texte": "franchement ce ruban devient ringard"},
         {"schema": "publication.v1", "t_sim": J, "agent": "b", "portee": "g1",
          "texte": "entre nous, le groupe garde le ruban"},
         {"schema": "publication.v1", "t_sim": J, "agent": "c", "portee": "g2",
          "texte": "message reserve au groupe deux"},
         {"schema": "publication.v1", "t_sim": J, "agent": "c", "portee": "campus",
          "texte": "tout le campus suit la foule avec ce ruban"},
         {"schema": "publication.v1", "t_sim": 9 * J, "agent": "c", "portee": "campus",
          "texte": "message du futur"},
         {"schema": "injection.v1", "t_sim": J, "nature": "rumeur",
          "details": {"texte": "La Criee annonce un atelier ruban"}},
         {"schema": "injection.v1", "t_sim": J, "nature": "rumeur", "details": {}}]
    return e


def projeter(evts, run="synth_p3"):
    p = mn.Projection(run, {})
    for seq, e in enumerate(evts):
        if e.get("t_sim") is not None:
            p.avancer(e["t_sim"])
        p.ajouter(e, seq)
    return p


def fil(proj, lecteur, t):
    """Messages nouveaux du fil, comme le rejeu : lisibles, pas les siens."""
    els = sorted((el for el in rm._elements(proj) if el["nature"] in ("message", "injection")),
                 key=rm._num)
    return [el for el in els if mn.lisible(lecteur, el, t, proj.ctx)[0] and el["auteur"] != lecteur]


BASE = rag.Base(os.path.join(RACINE, "corpus"))
PASSAGES = mn.corpus()
C0 = rm.CONFIGURATIONS["C0_journal"]


def construire(lecteur, t, proj=None, nouveaux=None, requete="foule ruban", rec="defaut",
               passages=None, elements=None):
    proj = proj or projeter(journal())
    proj.avancer(t)
    rec = rm.Recuperateur(BASE, **C0) if rec == "defaut" else rec
    cons = CM.Constructeur(rec, PASSAGES if passages is None else passages)
    nv = fil(proj, lecteur, t) if nouveaux is None else nouveaux
    return cons.construire(lecteur, t, proj, nv, requete, elements=elements)


def ids(ctx, rubrique=None):
    return [i["id"] for i in ctx["elements"] if rubrique is None or i["rubrique"] == rubrique]


# --------------------------------------------------------------------------
print("1. acces autorise")
ctx_a, tr_a = construire("a", 3 * J)
verifier("a retrouve ses deux decisions (s#2, s#3)", ids(ctx_a, "souvenirs")[-2:] == ["synth_p3#2", "synth_p3#3"]
         or {"synth_p3#2", "synth_p3#3"} <= set(ids(ctx_a, "souvenirs")), ids(ctx_a))
verifier("a retrouve le message prive recu de c (s#5), statut rapporte, non verifie",
         any(i["id"] == "synth_p3#5" and i["statut"] == "rapporte" and not i["verifie"]
             for i in ctx_a["elements"]), ctx_a["elements"])
verifier("a lit le message de son groupe (s#6, L2, souvenir collectif) et le fil public (s#8)",
         {"synth_p3#6", "synth_p3#8"} <= set(ids(ctx_a, "fil"))
         and next(i for i in ctx_a["elements"] if i["id"] == "synth_p3#6")["statut"] == "souvenir_collectif")
verifier("injection de la scene avec texte : publique, avec provenance (s#10)",
         any(i["id"] == "synth_p3#10" and i["statut"] == "public" for i in ctx_a["elements"]))
verifier("observation directe : Bruno porte (etat initial), statut observe, verifie",
         any(i["rubrique"] == "observation" and i["porteurs"] == ["Bruno"] and i["verifie"]
             for i in ctx_a["elements"]))
verifier("chaque element est destine a a et porte sa provenance",
         all(i["destinataire"] == "a" and i["provenance"] for i in ctx_a["elements"]))

print("2. acces interdit")
l4 = mn.element("synth_p3#99", "L4", "indicateurs", J, "synth_p3#99", texte="indicateurs du campus")
ctx, tr = construire("a", 3 * J, elements=rm._elements(projeter(journal())) + [l4])
verifier("element L4 (observateur) jamais presente, filtre compte",
         "synth_p3#99" not in ids(ctx) and tr["filtres"].get("L4 : reserve a l'observateur") == 1, tr["filtres"])
verifier("message du futur (s#9) jamais presente", "synth_p3#9" not in ids(ctx_a))
ctx_t1, _ = construire("a", 2 * J)
verifier("souvenir du pas meme (decision de a a 2J) absent a t = 2J", "synth_p3#3" not in ids(ctx_t1),
         ids(ctx_t1))

print("3. fuite entre agents")
ctx_b, _ = construire("b", 3 * J)
verifier("b ne voit ni les decisions de a ni le message prive adresse a a",
         not {"synth_p3#2", "synth_p3#3", "synth_p3#5"} & set(ids(ctx_b)), ids(ctx_b))
verifier("a ne voit pas la decision de b (s#4)", "synth_p3#4" not in ids(ctx_a))
verifier("aucun L1 d'un autre proprietaire dans les trois contextes",
         all(i["proprietaire"] == x for x, c in (("a", ctx_a), ("b", ctx_b)) for i in c["elements"]
             if i["niveau"] == "L1"))

print("4. fuite entre groupes")
ctx_c, _ = construire("c", 3 * J)
verifier("c (g2) ne voit pas le message du groupe g1 (s#6)", "synth_p3#6" not in ids(ctx_c))
verifier("a (g1) ne voit pas le message du groupe g2 (s#7)", "synth_p3#7" not in ids(ctx_a))
tous = sorted((el for el in rm._elements(projeter(journal())) if el["nature"] in ("message", "injection")),
              key=rm._num)
ctx_f, tr_f = construire("a", 3 * J, nouveaux=tous)
verifier("meme si l'appelant passe TOUT le fil, le second controle refuse g2 et le futur",
         not {"synth_p3#7", "synth_p3#9"} & set(ids(ctx_f))
         and tr_f["filtres"].get("refuse au second controle : L2 d'un autre groupe") == 1
         and tr_f["filtres"].get("refuse au second controle : message pas encore publie") == 1, tr_f["filtres"])
pc = projeter(journal(cloisonne=True))
ctx_cl, _ = construire("a", 3 * J, proj=pc, nouveaux=sorted(
    (el for el in rm._elements(pc) if el["nature"] in ("message", "injection")), key=rm._num))
verifier("cloisonnement : message public de c (autre groupe) refuse, injection gardee",
         "synth_p3#8" not in ids(ctx_cl) and "synth_p3#10" in ids(ctx_cl), ids(ctx_cl))

print("5. provenance manquante")
sans = mn.element("x", "L1", "echange", J, None, auteur="c", proprietaire="a", texte="on dit que")
sans["id"] = None
ctx, tr = construire("a", 3 * J, elements=rm._elements(projeter(journal())) + [sans])
verifier("element sans provenance jamais presente, compte dans la trace",
         tr["filtres"].get("sans provenance") == 1 and all(i["provenance"] for i in ctx["elements"]), tr["filtres"])
verifier("statut d'un element absent ou sans source : inconnu",
         CM.statut(None) == "inconnu" and CM.statut(sans) == "inconnu")
verifier("injection SANS texte : aucun element cree (rien a presenter, rien a inventer)",
         not any(el["source"] == "synth_p3#11" for el in rm._elements(projeter(journal()))))

print("6. souvenir contradictoire")
r1 = next(i for i in ctx_a["elements"] if i["id"] == "synth_p3#2")
verifier("ancienne decision contraire marquee 'remplace', contredite par s#3",
         r1["marque"] == "remplace" and r1["contredit_par"] == "synth_p3#3", r1)
verifier("derniere decision non marquee", next(i for i in ctx_a["elements"]
                                                if i["id"] == "synth_p3#3")["marque"] is None)
verifier("le texte le dit : 'tu as change d'avis depuis'",
         "tu as change d'avis depuis" in CM.texte(ctx_a))

print("7. souvenir obsolete")
ctx_o, _ = construire("c", 2 * J, requete="lacets mode ancienne")
anciens = [i for i in ctx_o["elements"] if i["marque"] == "ancien"]
verifier("document de plus d'un an marque 'ancien', garde avec sa date",
         anciens and all(i["nature"] == "document" and i["jour_document"] is not None for i in anciens),
         ctx_o["elements"])
verifier("le texte le dit : 'document ancien'", "document ancien" in CM.texte(ctx_o))

print("8. recuperation sans resultat")
p0 = projeter(journal()[:2])
ctx_v, tr_v = construire("a", 0, proj=p0, requete="zzz qqq")
verifier("aucun souvenir, aucun document : seule l'observation, sans erreur",
         [i["rubrique"] for i in ctx_v["elements"]] == ["observation"], ctx_v["elements"])
verifier("le texte ne cree rien : pas de rubrique 'Tes souvenirs'", "Tes souvenirs" not in CM.texte(ctx_v))

print("9. recuperation avec plusieurs resultats")
ctx_m, _ = construire("a", 3 * J, requete="mode ruban groupe porter imiter")
docs = [i for i in ctx_m["elements"] if i["rubrique"] == "documents"]
verifier("plusieurs documents, au plus k = 3, rangs 0..n-1, scores decroissants, un id chacun",
         1 < len(docs) <= 3 and [d["rang"] for d in docs] == list(range(len(docs)))
         and all(docs[k]["score"] >= docs[k + 1]["score"] for k in range(len(docs) - 1))
         and len({d["id"] for d in docs}) == len(docs), docs)
sv = [i for i in ctx_m["elements"] if i["rubrique"] == "souvenirs"]
verifier("plusieurs souvenirs, ordre chronologique, chacun sa provenance",
         len(sv) >= 2 and [i["t_sim"] for i in sv] == sorted(i["t_sim"] for i in sv)
         and all(i["provenance"] for i in sv), sv)

print("10. indisponibilite du composant memoire")
ctx_i, tr_i = construire("a", 3 * J, rec=None)
verifier("recuperateur absent : souvenirs et documents 'indisponible', fil et observation gardes",
         ctx_i["composants"]["souvenirs"] == "indisponible" and ids(ctx_i, "fil")
         and not ids(ctx_i, "souvenirs") and ids(ctx_i, "observation"), ctx_i["composants"])
verifier("le texte le dit au lieu d'inventer", "ne te revient pas" in CM.texte(ctx_i))


class EnPanne(rm.Recuperateur):
    def recuperer(self, *a, **k):
        raise RuntimeError("index illisible")


ctx_p, _ = construire("a", 3 * J, rec=EnPanne(BASE, **C0))
verifier("recuperateur qui leve une erreur : contexte degrade, sans exception",
         ctx_p["composants"]["souvenirs"] == "indisponible (RuntimeError)" and ids(ctx_p, "fil"))
ctx_sc, _ = construire("a", 3 * J, passages={"vide": None} and {})
verifier("corpus absent : documents 'corpus indisponible', aucun document invente",
         ctx_sc["composants"]["documents"] == "corpus indisponible" and not ids(ctx_sc, "documents"))
ctx_nb, _ = construire("a", 3 * J, rec=rm.Recuperateur(None, **C0))
verifier("base documentaire absente : documents 'indisponible', souvenirs gardes",
         ctx_nb["composants"]["documents"] == "indisponible" and ids(ctx_nb, "souvenirs"))

print("statuts epistemiques et second controle")
verifier("verifie = vrai seulement pour l'observe et ses propres decisions",
         all(i["verifie"] == (i["statut"] in ("observe", "souvenir_individuel"))
             for c in (ctx_a, ctx_b, ctx_c, ctx_m) for i in c["elements"]))
verifier("avertissement en tete : rien n'est presente comme vrai",
         CM.texte(ctx_a).startswith(CM.AVERTISSEMENT))
verifier("un message rapporte nomme son auteur", "par Chloe" in CM.texte(ctx_a, {"c": "Chloe"}))
plantees = [
    mn.element("p#1", "L1", "decision", J, "p#1", auteur="b", proprietaire="b", texte="secret"),
    mn.element("p#2", "L1", "decision", 3 * J, "p#2", auteur="a", proprietaire="a", texte="pas meme"),
    mn.element("p#3", "L1", "echange", J, "p#3", auteur="c", proprietaire="b", texte="a b"),
    mn.element("p#4", "L2", "message", J, "p#4", auteur="c", groupe=["g2"], texte="g2"),
    mn.element("p#5", "L3", "message", 5 * J, "p#5", auteur="c", texte="futur"),
    mn.element("p#6", "L4", "ombre", J, "p#6", texte="ombre"),
    mn.element("p#7", "L2", "document", None, "corpus/x.md", groupe=["g2"], texte="charte", jour=1),
    mn.element("p#8", "L3", "document", None, "corpus/y.md", texte="article futur", jour=30),
]
ctx_pl, tr_pl = construire("a", 3 * J, nouveaux=plantees)
verifier("huit fuites plantees passees directement au second controle : toutes refusees",
         not {f"p#{k}" for k in range(1, 9)} & set(ids(ctx_pl))
         and sum(v for k, v in tr_pl["filtres"].items() if k.startswith("refuse au second")) == 8,
         tr_pl["filtres"])

print("influence : association lexicale seulement")
inf = CM.influence(ctx_a, "la foule et le ruban, tout le campus suit")
verifier("la raison reprend le message public s#8 : association relevee",
         any(e["id"] == "synth_p3#8" for e in inf["elements"]), inf)
verifier("niveau de preuve explicite : pas une causalite", "pas une causalite" in inf["niveau_de_preuve"])
verifier("raison vide : aucune association", CM.influence(ctx_a, "")["elements"] == [])

print("11. rejeu et coherence des traces (journaux reels, lecture seule)")
verifier("determinisme : meme contexte, meme empreinte",
         construire("a", 3 * J)[1]["empreinte"] == tr_a["empreinte"])
chemins = mn.runs_llm()
if not chemins:
    print("  (journaux LLM absents : rejeu reel non teste)")
else:
    avant = {c: hashlib.sha256(open(c, "rb").read()).hexdigest() for c in chemins}
    tot = {}
    for c in chemins:
        r = CM.rejouer(c, passages=PASSAGES, base=BASE)
        for k, v in r.items():
            if isinstance(v, int):
                tot.setdefault(k, {})[r["run"]] = v
    som = {k: sum(v.values()) for k, v in tot.items()}
    hors_essai = {k: sum(x for run, x in v.items() if run != "essai") for k, v in tot.items()}
    verifier(f"{len(chemins)} runs, {som['prompts']} prompts : souvenirs identiques au prompt reel (100 %)",
             som["souvenirs_identiques"] == som["prompts"], som)
    verifier("documents identiques hors du run 'essai' (corpus non trace)",
             hors_essai["documents_identiques"] == hors_essai["prompts"], hors_essai)
    verifier("observation identique dans chaque prompt", som["observation_identique"] == som["prompts"])
    verifier("aucun element pour un autre agent, aucun L1 d'autrui, aucun L2 d'un autre groupe",
             som["autre_destinataire"] == som["l1_d_autrui"] == som["l2_d_un_autre_groupe"] == 0, som)
    verifier("aucun refus au second controle sur les donnees reelles", som["refus_second_controle"] == 0)
    verifier(f"constat historique : {som['reel_sans_provenance']} elements sans provenance (injections D3), "
             "toujours 33, aucun nouveau", som["reel_sans_provenance"] == 33, som["reel_sans_provenance"])
    un = chemins[0]
    t1, t2 = [], []
    CM.rejouer(un, passages=PASSAGES, base=BASE, traces=t1)
    CM.rejouer(un, passages=PASSAGES, base=BASE, traces=t2)
    verifier("traces de rejeu deterministes (empreintes identiques)",
             [t["empreinte"] for t in t1] == [t["empreinte"] for t in t2] and t1)
    with tempfile.TemporaryDirectory() as d:
        sortie = os.path.join(d, "traces.jsonl")
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            CM.main([un, "--rejeu", "--jsonl", sortie])
        lignes = open(sortie, encoding="utf-8").read().splitlines()
        verifier("--jsonl : une trace par perception", len(lignes) == len(t1))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                CM.main([un, "--rejeu", "--jsonl", sortie])
            verifier("--jsonl n'ecrase jamais", False)
        except FileExistsError:
            verifier("--jsonl n'ecrase jamais", True)
    verifier("journaux intacts apres rejeu",
             avant == {c: hashlib.sha256(open(c, "rb").read()).hexdigest() for c in chemins})

print("moteur")
importe = [f for f in glob.glob(os.path.join(RACINE, "ephemere", "*.py")) + [os.path.join(RACINE, "simuler.py")]
           if "contexte_memoire" in open(f, encoding="utf-8").read()]
verifier("aucun fichier du moteur n'importe contexte_memoire", not importe, importe)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
