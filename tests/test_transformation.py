"""Phase 5 : tests de transformation.py sur les scenarios synthetiques.

    python3 tests/test_transformation.py

  1. dix scenarios : chaque phenomene construit est mesure a la valeur attendue
     (fixee a la main dans tests/synthetiques_phase5.py) ;
  2. controles negatifs : phenomene absent, aucun signal ; journal vide ;
  3. coherence avec le code existant : graphes par fenetre = reseaux.graphe_agents,
     evenements de suivi = reseaux.suivre_communautes ;
  4. outils : entropie, Gini, Theil-Sen, tiers ;
  5. garde-fous : determinisme, seuils parametres, premiere decision jamais
     comptee comme un changement, sortie en creation exclusive, journal intact.
"""
import hashlib
import json
import math
import os
import sys
import tempfile
from collections import Counter

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import graphe_social as G  # noqa: E402
import reseaux as R  # noqa: E402
import synthetiques_phase5 as S5  # noqa: E402
import transformation as T  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def proche(a, b, tol=1e-9):
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(proche(x, y, tol) for x, y in zip(a, b))
    if a is None or b is None:
        return a is b
    return abs(a - b) <= tol


def analyser(fn, **kw):
    ev, att = fn()
    proj = G.projeter(ev)
    return proj, T.analyser_evenements(ev, detail=True, **kw), att


def serie(r, cle):
    return [l[cle] for l in r["structure"]["fenetres"]]


def evts_suivi(r):
    c = Counter()
    for e in r["structure"]["suivi"]:
        c.update({k: v for k, v in e["evenements"].items() if k != "continuation"})
    return dict(c)


# --------------------------------------------------------------------------
print("1. dix scenarios")

_, r, att = analyser(S5.communaute_stable)
verifier("stable : deux communautes a chaque fenetre", serie(r, "communautes") == att["communautes"])
verifier("stable : aucune fusion, scission, naissance ni disparition", evts_suivi(r) == {}, evts_suivi(r))
verifier("stable : identifiants gardes (C0, C1) partout",
         all([c["id"] for c in l["communautes_suivies"]] == ["C0", "C1"] for l in r["structure"]["fenetres"]))
verifier("stable : instabilite et mobilite nulles",
         set(serie(r, "instabilite_ari")[1:]) == {0.0} and set(serie(r, "mobilite")[1:]) == {0.0})
verifier("stable : ni declin ni baisse", (r["signaux"]["declin_structurel"], r["signaux"]["baisse_activite"])
         == (False, False), r["signaux"])

_, r, att = analyser(S5.fusion)
verifier("fusion : 2, 2, 2 puis 1 communaute", serie(r, "communautes") == att["communautes"])
f = [d for e in r["structure"]["suivi"] for d in e["detail"] if d["type"] == "fusion"]
verifier("fusion : un evenement, a la fenetre 3, parents C0 et C1, nouvel identifiant C2",
         len(f) == 1 and [e["fenetre"] for e in r["structure"]["suivi"] if e["evenements"].get("fusion")] == [3]
         and f[0]["parents"] == att["parents"] and f[0]["id"] == att["nouvel_id"], f)
verifier("fusion : pas de mobilite comptee a travers la fusion", serie(r, "mobilite")[3] is None)
verifier("fusion : n'est pas un declin", r["signaux"]["declin_structurel"] is False)

_, r, att = analyser(S5.fragmentation)
verifier("fragmentation : composantes 1 -> 2, part geante 1 -> 0,5",
         serie(r, "composantes") == att["composantes"] and proche(serie(r, "part_geante"), att["part_geante"]))
sc = [d for e in r["structure"]["suivi"] for d in e["detail"] if d["type"] == "scission"]
verifier("fragmentation : scission de C0 a la fenetre 3 en deux nouveaux identifiants",
         len(sc) == 2 and all(d["parents"] == ["C0"] for d in sc)
         and r["structure"]["suivi"][2]["evenements"] == {"scission": 1}, sc)
verifier("fragmentation : signaux fragmentation et declin structurel",
         r["signaux"]["fragmentation"] is True and r["signaux"]["declin_structurel"] is True)

_, r, att = analyser(S5.disparition_progressive)
traj = r["structure"]["trajectoires_communautes"]
verifier("disparition : une seule communaute, C0, de taille 8 -> 3",
         list(traj) == [att["id_garde"]] and [x["taille"] for x in traj["C0"]] == att["tailles"], traj)
verifier("disparition : evenement disparition a la fenetre 6",
         [d["id"] for d in r["structure"]["suivi"][5]["detail"] if d["type"] == "disparition"] == ["C0"])
verifier("disparition : part d'isoles finale 1, hausse d'isolement, declin structurel",
         serie(r, "part_isoles")[-1] == 1.0 and r["signaux"]["hausse_isolement"] is True
         and r["signaux"]["declin_structurel"] is True)

proj, r, att = analyser(S5.rumeur_propagee)
pl = r["information"]["trajectoires"]["plus_large"]
verifier("rumeur : portee 4, profondeur 4, aucune transformation",
         (pl["portee"], pl["profondeur"], pl["transformations"]) == (4, 4, 0), pl)
verifier("rumeur : une adoption de tendance a chaque niveau",
         {k: v["categories"] for k, v in pl["niveaux"].items()} == att["categories_niveau"], pl["niveaux"])
verifier("rumeur : fidelite 1, information active (non interrompue)",
         r["information"]["transmissions"]["fidelite"] == 1.0 and pl["interrompue"] is False)
verifier("rumeur : trajectoire_information directe = resume",
         T.trajectoire_information(proj, pl["contenu"]) == pl)

_, r, att = analyser(S5.information_transformee)
tr = r["information"]["transmissions"]
pl = r["information"]["trajectoires"]["plus_large"]
verifier("transformee : fidelite 1/3, matrice tendance -> ironie et ironie -> ringard",
         proche(tr["fidelite"], att["fidelite"]) and tr["transformations"] == att["matrice"], tr)
verifier("transformee : natures 1 fidele, 2 changements (le sens percu aucun_sens ne les explique pas)",
         tr["natures"] == {"changement": 2, "fidele": 1} and proche(tr["part_changements"], 2 / 3)
         and pl["changements_hors_sens_percu"] == 2, tr)
verifier("transformee : 2 transformations le long du chemin, 3 ecarts a l'origine",
         (pl["portee"], pl["profondeur"], pl["transformations"], pl["ecarts_a_l_origine"])
         == (3, 3, 2, 3), pl)

_, r, att = analyser(S5.opinion_convergente)
s = r["sens"]["serie"]
verifier("convergence : entropie log2(5) -> 0, part dominante finale 1",
         proche(s[0]["entropie"], att["entropie_debut"]) and s[-1]["entropie"] == 0.0
         and s[-1]["part_dominante"] == 1.0)
verifier("convergence : signal convergence, pas de rupture (changement graduel)",
         r["signaux"]["convergence"] is True and r["signaux"]["rupture"] is False, r["signaux"])
verifier("convergence : 8 abandons, tous vers tendance",
         r["sens"]["episodes"]["abandons"] == 8
         and all(k.endswith("-> tendance") for k in r["sens"]["episodes"]["transitions"]))
vie = r["sens"]["vie_categories"]
verifier("convergence : les quatre autres categories ont disparu, tendance non",
         sorted(c for c, v in vie.items() if v["disparue"]) ==
         ["cercle_creatif", "ironie", "ringard", "suivre_la_foule"] and not vie["tendance"]["disparue"], vie)

_, r, att = analyser(S5.polarisation)
s = r["sens"]["serie"]
verifier("polarisation : divergence entre groupes 0 -> 1 bit, entropie globale 1, intra 0",
         s[0]["divergence_groupes"] == 0.0 and proche(s[-1]["divergence_groupes"], 1.0)
         and proche(s[-1]["entropie"], 1.0) and s[-1]["entropie_intra_groupe"] == 0.0)
verifier("polarisation : exces sur le hasard >= 0,2 au dernier jour",
         r["sens"]["divergence_nulle_dernier_jour"]["exces"] >= 0.2)
verifier("polarisation : signal polarisation, pas de convergence",
         r["signaux"]["polarisation"] is True and r["signaux"]["convergence"] is False, r["signaux"])

_, r, att = analyser(S5.agent_isole)
tf = r["detail"]["agents"]["f"]
verifier("isole : f isole a partir de la fenetre 3, hors communaute",
         [x["isole"] for x in tf] == att["isole_f"] and [x["communaute"] for x in tf] == att["communaute_f"])
verifier("isole : la communaute garde son identifiant C0",
         list(r["structure"]["trajectoires_communautes"]) == ["C0"])
verifier("isole : un agent isole sur six n'est pas un declin collectif",
         r["signaux"]["hausse_isolement"] is False and r["signaux"]["declin_structurel"] is False, r["signaux"])

_, r, att = analyser(S5.cascade_interrompue)
pl = r["information"]["trajectoires"]["plus_large"]
verifier("interrompue : portee 2, profondeur 2, derniere reprise au jour 3",
         (pl["portee"], pl["profondeur"], pl["dernier_jour"]) == (2, 2, 3), pl)
verifier("interrompue : marquee interrompue (7 jours sans reprise > fenetre de 3)",
         pl["interrompue"] is True and r["information"]["trajectoires"]["part_interrompues"] == 1.0)

# --------------------------------------------------------------------------
print("2. controles negatifs")

_, r, att = analyser(S5.n1_bruit_sans_rupture)
verifier("N1 bruit : deux communautes stables malgre 20 % d'observations manquantes",
         set(serie(r, "communautes")) == {2} and evts_suivi(r) == {}, evts_suivi(r))
verifier("N1 bruit : aucun signal de declin, baisse, rupture ou convergence",
         [r["signaux"][k] for k in ("declin_structurel", "baisse_activite", "rupture", "convergence")]
         == [False] * 4, r["signaux"])

_, r, att = analyser(S5.n2_baisse_activite_seule)
verifier("N2 : baisse d'activite (72 -> 24) detectee",
         serie(r, "activite") == [72.0] * 3 + [24.0] * 3 and r["signaux"]["baisse_activite"] is True)
verifier("N2 : structure inchangee : pas de declin structurel, baisse_activite_seule",
         r["signaux"]["declin_structurel"] is False and r["signaux"]["baisse_activite_seule"] is True
         and evts_suivi(r) == {}, r["signaux"])

_, r, att = analyser(S5.n3_aucune_transformation)
tr = r["information"]["transmissions"]
pl = r["information"]["trajectoires"]["plus_large"]
verifier("N3 : 5 transmissions fideles, aucune transformation",
         (tr["transmissions"], tr["fidelite"], tr["transformations"]) == (5, 1.0, {}), tr)
verifier("N3 : portee 5, profondeur 1, aucun ecart a l'origine",
         (pl["portee"], pl["profondeur"], pl["ecarts_a_l_origine"]) == (5, 1, 0), pl)

_, r, att = analyser(S5.n4_opinions_stables)
s = r["sens"]["serie"]
verifier("N4 : taux de changement et JS nuls chaque jour",
         all(l["taux_changement"] == 0.0 and l["js_veille"] == 0.0 for l in s[1:]))
verifier("N4 : aucun signal de sens (convergence, divergence, rupture, polarisation)",
         [r["signaux"][k] for k in ("convergence", "divergence_sens", "rupture", "polarisation")]
         == [False] * 4 and r["sens"]["episodes"]["abandons"] == 0, r["signaux"])
verifier("N4 : sans aucune interaction, baisse d'activite non definie (pas un faux positif)",
         r["signaux"]["baisse_activite"] is None and r["signaux"]["fragmentation"] is None)

_, r, att = analyser(S5.n5_journal_vide)
verifier("N5 journal sans decision : aucun jour, series vides, signaux non definis",
         r["jours"] is None and r["sens"]["serie"] == [] and r["structure"]["fenetres"] == []
         and all(v is None for k, v in r["signaux"].items() if k != "jours_rupture"))
vraiment_vide = T.analyser_projection(G.projeter([]))
verifier("N5 flux sans aucun evenement : pas d'erreur, 0 agent", vraiment_vide["agents"] == 0)

_, r, att = analyser(S5.n6_rupture_brutale)
verifier("N6 (controle positif) : rupture au jour 4 seulement",
         r["signaux"]["rupture"] is True and r["signaux"]["jours_rupture"] == att["jours_rupture"])

proj, r, att = analyser(S5.n7_contenu_anterieur)
pub = [s_ for s_, c in T.contenus(proj).items() if c["auteur"] == "r"][0]
ti = T.trajectoire_information(proj, pub)
verifier("N7 : un contenu emis avant que son auteur soit atteint ne prolonge pas la cascade",
         (ti["portee"], ti["profondeur"]) == (att["portee"], att["profondeur"]), ti)

proj, r, att = analyser(S5.n8_appui_sens_percu)
tr = r["information"]["transmissions"]
verifier("N8 : une source du sens percu est un appui, pas un changement",
         tr["natures"] == att["natures"] and tr["part_changements"] == 0.0
         and tr["transformations"] == att["transformations"], tr)
r0 = T.analyser_projection(proj)
verifier("N8 : projection seule (sens percu inconnu) : nature inconnue, part de changements non definie",
         r0["information"]["transmissions"]["natures"] == {"fidele": 1, "inconnue": 1}
         and r0["information"]["transmissions"]["part_changements"] is None)

# --------------------------------------------------------------------------
print("3. coherence avec le code existant (gele, lu seulement)")

tous = {**S5.SCENARIOS, **S5.CONTROLES}
egaux, compte_ok = True, True
for nom, fn in tous.items():
    proj = G.projeter(fn()[0])
    st = T.structures(proj)
    for i, l in enumerate(st["fenetres"]):
        ref = R.graphe_agents(proj, T.TYPES, l["debut"] * T.JOUR, l["fin"] * T.JOUR, oriente=True)
        egaux &= ref.aretes() == st["graphes"][i].aretes()
    parts = [{u: k for k, c in enumerate(sorted(T._communautes(g.non_oriente())[0],
                                                 key=lambda c: sorted(c))) for u in c} or None
             for g in st["graphes"]]
    ref = R.suivre_communautes(parts)
    for a, b in zip(ref, st["suivi"]):
        ra = {k: v for k, v in a["evenements"].items() if v}
        compte_ok &= ra == b["evenements"]
verifier("graphes par fenetre identiques a reseaux.graphe_agents (18 cas)", egaux)
verifier("comptes d'evenements identiques a reseaux.suivre_communautes (18 cas)", compte_ok)

# --------------------------------------------------------------------------
print("4. outils")
verifier("entropie : 2 categories egales = 1 bit ; une seule = 0",
         T._entropie(Counter(a=3, b=3)) == 1.0 and T._entropie(Counter(a=4)) == 0.0)
verifier("entropie maximale des six categories = log2 6",
         proche(T._entropie(Counter({c: 1 for c in "abcdef"})), math.log2(6)))
verifier("Gini : egalite 0, tout chez un seul (n=4) 0,75, vide None",
         T._gini([1, 1, 1, 1]) == 0.0 and proche(T._gini([0, 0, 0, 4]), 0.75) and T._gini([0, 0]) is None)
verifier("Theil-Sen : pente 2 malgre une valeur aberrante, None ignores",
         T.theil_sen([0, 2, 4, 100, 8, None, 12]) == 2.0)
t3 = T.tiers([1, 1, 1, 5, 5, 5])
verifier("tiers : debut 1, fin 5 ; moins de 3 points -> None",
         (t3["debut"], t3["fin"], t3["difference"]) == (1, 5, 4) and T.tiers([1, None, 2])["difference"] is None)
cp = T.comparer_periodes(r["sens"]["serie"], "entropie", (0, 3), (3, 6))
verifier("comparer_periodes : descriptif seulement, sans p", cp["statut"] == "descriptif" and "p" not in cp)

# --------------------------------------------------------------------------
print("5. garde-fous")
_, r1, _ = analyser(S5.polarisation)
_, r2, _ = analyser(S5.polarisation)
verifier("determinisme : deux analyses identiques a l'octet",
         json.dumps(r1, sort_keys=True, default=str) == json.dumps(r2, sort_keys=True, default=str))
_, r, _ = analyser(S5.agent_isole, seuils={**T.SEUILS, "hausse_isolement": 0.1})
verifier("seuils parametres : hausse_isolement a 0,1 signale l'agent isole sur six",
         r["signaux"]["hausse_isolement"] is True and T.SEUILS["hausse_isolement"] == 0.2)
_, r, _ = analyser(S5.opinion_convergente)
verifier("premiere decision : pas de taux de changement au premier jour, pas d'abandon compte",
         r["sens"]["serie"][0]["taux_changement"] is None
         and sum(e["suivante"] is not None for e in r["detail"]["episodes"]) == 8)

with tempfile.TemporaryDirectory() as d:
    journal = os.path.join(d, "p5_fusion.jsonl")
    with open(journal, "w", encoding="utf-8") as fh:
        fh.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in S5.fusion()[0]))
    avant = hashlib.sha256(open(journal, "rb").read()).hexdigest()
    sortie = os.path.join(d, "p5.json")
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        T.main([journal, "--sortie", sortie, "--tirages", "19"])
    verifier("CLI : sortie JSON ecrite et relisible", json.load(open(sortie))["run"] == "p5_fusion")
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            T.main([journal, "--sortie", sortie])
        verifier("CLI : une sortie existante n'est jamais ecrasee", False)
    except FileExistsError:
        verifier("CLI : une sortie existante n'est jamais ecrasee", True)
    verifier("journal intact apres analyse",
             hashlib.sha256(open(journal, "rb").read()).hexdigest() == avant)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
