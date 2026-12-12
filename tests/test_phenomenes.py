"""Phase 4.3 : phenomenes (phenomenes.py) sur les cas synthetiques controles.

    python3 tests/test_phenomenes.py

  1. diffusion en chaine et en etoile : adoptions, exposition, attribution,
     profondeur, delais, vitesse ; association exposition -> adoption ;
  2. rumeur : chaines de transmission, reprise, adoptions apres exposition,
     faux positif ecarte (adoption sans exposition), lecture != adhesion ;
  3. polarisation : divergence entre groupes, assortativite du sens, E-I ;
  4. repulsion declaree (rivalite) ; communautes et groupes ;
  5. garde-fous : decision en incident = valeur manquante, aucune adoption
     inventee sur un reseau vide, aucun vocabulaire causal dans les sorties.
"""
import copy
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import graphe_social as G  # noqa: E402
import phenomenes as P  # noqa: E402
import synthetiques_phase4 as SY  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def proche(a, b, tol=1e-9):
    return a is not None and abs(a - b) <= tol


def projeter(cas):
    evts, att = SY.CAS[cas]()
    return G.projeter(evts), att


print("1. diffusion")
p, att = projeter("chaine")
d = P.diffusion(p, att["valeur"])
verifier("chaine : 4 adoptions, toutes exposees et attribuees",
         (d["adoptions"], d["adoptions_exposees"], d["adoptions_attribuees"])
         == (att["adoptions"], att["exposees"], att["attribuees"]), d)
verifier("chaine : profondeur 4 (attribuee et par exposition)",
         d["profondeur_max_attribuee"] == d["profondeur_max_exposition"] == att["profondeur"], d)
verifier("chaine : adoptions une par jour, mi-diffusion au jour 3",
         d["adoptions_par_jour"] == att["par_jour"] and d["jour_mi_diffusion"] == att["mi_diffusion"])
verifier("chaine : delai median 0 jour (lu et adopte au meme pas)",
         d["delai_median_jours"] == att["delai_median_jours"])
verifier("chaine : chemins declares a->b->c->d->e",
         [(l["parents_declares"], l["agent"]) for l in d["lignes"]]
         == [(["a"], "b"), (["b"], "c"), (["c"], "d"), (["d"], "e")], d["lignes"])
a = P.association(p, att["valeur"], tirages=200)
verifier("chaine : P(adoption | exposee) = 1, P(adoption | non exposee) = 0",
         proche(a["p_adoption_exposees"], att["p_exposees"])
         and proche(a["p_adoption_non_exposees"], att["p_non_exposees"]), a)
verifier("chaine : l'association se dit association, pas effet",
         "pas un effet causal" in a["interpretation"])
verifier("association reproductible (meme graine)",
         P.association(p, att["valeur"], tirages=200) == a)

p, att = projeter("etoile")
d = P.diffusion(p, att["valeur"])
verifier("etoile : 6 adoptions attribuees, profondeur 1, 6 exposes",
         (d["adoptions"], d["adoptions_attribuees"], d["profondeur_max_attribuee"],
          d["agents_exposes"]) == (att["adoptions"], att["attribuees"], att["profondeur"],
                                   att["exposes"]), d)
verifier("etoile : tous les chemins partent du centre",
         all(l["parents_declares"] == ["h"] for l in d["lignes"]))

print("2. rumeur")
p, att = projeter("rumeur")
pub = next(n["cle"] for n in p.liste_noeuds() if n["genre"] == "publication")
r = P.propagation_depuis(p, pub, att["valeur"])
verifier("rumeur : 3 exposes, 2 au niveau 1, 1 au niveau 2, profondeur 2",
         (r["exposes"], r["par_niveau"], r["profondeur"])
         == (att["exposes"], att["par_niveau"], att["profondeur"]), r)
verifier("rumeur : une reprise (le message de a)", len(r["reprises"]) == att["reprises"]
         and r["reprises"][0]["auteur"] == "a", r["reprises"])
verifier("rumeur : adoptions apres exposition = a, c (b lit sans adopter)",
         r["adoptions_apres_exposition"] == att["adoptions_apres_exposition"], r)
verifier("rumeur : delais d'adoption rapportes (a : 0 jour, c : 0 jour apres sa lecture)",
         r["delais_adoption_jours"] == {"a": 0.0, "c": 0.0}, r["delais_adoption_jours"])
tard = copy.deepcopy(SY.rumeur()[0])
next(e for e in tard if e["schema"] == "decision.v2" and e["agent"] == "b"
     and e["t_sim"] == 3 * 1440)["categorie"] = "aucun_sens"
pt = G.projeter(tard)
r_tout = P.propagation_depuis(pt, pub, att["valeur"])
r_f0 = P.propagation_depuis(pt, pub, att["valeur"], fenetre_jours=0)
verifier("rumeur : b adopte 1 jour apres sa lecture -> compte sans fenetre, delai 1",
         r_tout["adoptions_apres_exposition"] == ["a", "b", "c"]
         and r_tout["delais_adoption_jours"]["b"] == 1.0, r_tout)
verifier("  et ecarte avec une fenetre de 0 jour", r_f0["adoptions_apres_exposition"] == ["a", "c"],
         r_f0)
verifier("rumeur : correction et croyance declarees non mesurables",
         "non mesurable" in r["corrections"] and "non mesurable" in r["croyance"])
d = P.diffusion(p, att["valeur"])
sans = [l["agent"] for l in d["lignes"] if not l["exposee"]]
verifier("rumeur : d adopte sans exposition, compte a part, hors cascade",
         sans == att["sans_exposition"] and d["adoptions_sans_exposition"] == 1
         and all(l["profondeur_attribuee"] == 0 for l in d["lignes"] if l["agent"] == "d"), d["lignes"])
verifier("rumeur : 3 adoptions, 2 exposees, 2 attribuees",
         (d["adoptions"], d["adoptions_exposees"], d["adoptions_attribuees"])
         == (att["adoptions"], att["adoptions_exposees"], att["adoptions_attribuees"]), d)

print("3. polarisation")
p, att = projeter("deux_communautes")
serie = {x["jour"]: x for x in P.polarisation(p)}
x = serie[att["jour_polarisation"]]
verifier("deux groupes de sens disjoints : divergence JS = 1 bit",
         proche(x["divergence_js_moyenne"], att["divergence_js"]), x)
verifier("assortativite du sens = 11/13 sur les interactions du jour",
         proche(x["assortativite_sens"], att["assortativite_sens"]), x)
verifier("E-I des groupes = -11/13 (presque tout interne)",
         proche(x["ei_groupes_interactions"], att["ei_groupes"]), x)
verifier("jour 1, un seul sens partout : divergence 0, assortativite non definie",
         proche(serie[1]["divergence_js_moyenne"], 0.0) and serie[1]["assortativite_sens"] is None,
         serie[1])
pn = P.polarisation(p, tirages=199)
nul = {x["jour"]: x for x in pn}[2]["assortativite_sens_nulle"]
verifier("assortativite au-dessus des etiquettes permutees (p < 0,05)", nul["p"] < 0.05, nul)

dn = P.divergence_nulle({"a1": "x", "a2": "x", "a3": "x", "b1": "y", "b2": "y", "b3": "y"},
                        {"a1": "A", "a2": "A", "a3": "A", "b1": "B", "b2": "B", "b3": "B"},
                        tirages=199)
verifier("groupes aux sens disjoints : divergence 1, au-dessus du hasard (2 affectations sur 20 separent parfaitement : p proche de 0,1)",
         proche(dn["observee"], 1.0) and dn["exces"] > 0 and dn["p"] <= 0.15, dn)
dm = P.divergence_nulle({"a1": "x", "a2": "y", "b1": "x", "b2": "y"},
                        {"a1": "A", "a2": "A", "b1": "B", "b2": "B"}, tirages=199)
verifier("groupes melanges : divergence 0, exces negatif (le hasard en fabrique)",
         proche(dm["observee"], 0.0) and dm["exces"] < 0 and dm["p"] == 1.0, dm)

print("4. repulsion, communautes")
p, att = projeter("repulsion")
r = P.repulsions_declarees(p)
verifier("repulsion : 2 abandons pour ringard, 1 seul vers un groupe d'affinite negative",
         r["abandons_ringard"] == att["abandons"] and r["sources_repoussoirs"] == att["repoussoirs"], r)
verifier("valence des interactions declaree non observable",
         r["valence_des_interactions"] == "non observable dans le contrat")
p, _ = projeter("repulsion")
ig = P.attribution_intergroupe(p, valeurs=("ringard",))
verifier("intergroupe : 1 adoption attribuee sur 2 vient d'un autre groupe (a1 <- b1 ; a2 <- a3 intra)",
         (ig["attribuees"], ig["intergroupes"], ig["part"], ig["par_genre"])
         == (2, 1, 0.5, {"observation": 1}), ig)
p, _ = projeter("chaine")
ig = P.attribution_intergroupe(p, valeurs=("ironie",))
verifier("intergroupe : chaine dans un seul groupe = 0 sur 4", (ig["attribuees"], ig["part"]) == (4, 0.0), ig)
evts, _ = SY.chaine()
evts = copy.deepcopy(evts)
for e in evts:
    if e["schema"].startswith("population"):
        for a in e["agents"]:
            if a["id"] == "c":
                a["groupe"] = "g2"
ig = P.attribution_intergroupe(G.projeter(evts), valeurs=("ironie",))
verifier("intergroupe : c dans un autre groupe, b->c et c->d intergroupes (2 sur 4, par message)",
         (ig["intergroupes"], ig["part"], ig["par_genre"]) == (2, 0.5, {"message": 2}), ig)
ig = P.attribution_intergroupe(G.projeter(SY.vide()[0]))
verifier("intergroupe : aucune adoption attribuee -> part None (pas 0)",
         ig["attribuees"] == 0 and ig["part"] is None, ig)
p, _ = projeter("deux_communautes")
c = P.communautes(p, ("A_ENVOYE",))
verifier("communautes = groupes declares (NMI = ARI = 1)",
         proche(c["ensemble"]["nmi"], 1.0) and proche(c["ensemble"]["ari"], 1.0), c["ensemble"])
verifier("agents de liaison du jour 1 : aucun au seuil 0,5 (a1 et b1 : 1 lien sur 4)",
         c["fenetres"][0]["liaison"] == [], c["fenetres"][0])

print("5. garde-fous")
evts, att = SY.chaine()
inc = copy.deepcopy(evts)
cible = next(e for e in inc if e["schema"] == "decision.v2" and e["agent"] == "b"
             and e["t_sim"] == 2 * 1440)
cible["valide"] = False
d = P.diffusion(G.projeter(inc), "ironie")
verifier("decision de b en incident : pas d'adoption ce jour-la",
         all(not (l["agent"] == "b" and l["jour"] == 2) for l in d["lignes"]), d["lignes"])
verifier("  b adopte a sa decision valide suivante, toujours exposee (fenetre 3 jours)",
         any(l["agent"] == "b" and l["jour"] == 3 and l["exposee"] for l in d["lignes"]),
         d["lignes"])
sans_perc = [e for e in evts if not (e["schema"] == "perception.v2" and e["agent"] == "e")]
d = P.diffusion(G.projeter(sans_perc), "ironie")
le = [l for l in d["lignes"] if l["agent"] == "e"]
verifier("agent sans perception ecrite : exposition non mesurable (None), pas 'non exposee'",
         len(le) == 1 and le[0]["exposee"] is None and d["adoptions_non_mesurables"] == 1
         and d["adoptions_sans_exposition"] == 0, d)
a_ref = P.association(G.projeter(evts), "ironie", tirages=20)
a_sp = P.association(G.projeter(sans_perc), "ironie", tirages=20)
verifier("  et ses decisions sortent de l'association (les 4 decisions de e ou il ne tenait pas ironie)",
         a_ref["decisions"] - a_sp["decisions"] == 4 and a_sp["exposees"] == 3, (a_ref, a_sp))
p, _ = projeter("vide")
verifier("reseau vide : aucune adoption, aucune exposition",
         all(P.diffusion(p, v)["adoptions"] == 0 for v in ("ironie", "ringard", P.RUBAN)))
p, _ = projeter("chaine")
texte = json.dumps([P.diffusion(p, "ironie"), P.association(p, "ironie", tirages=50)],
                   ensure_ascii=False).lower()
verifier("aucune sortie ne dit 'cause', 'influence prouvee' ou 'demontre'",
         not any(m in texte for m in ("cause par", "influence prouvee", "demontre", "a provoque")))

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
