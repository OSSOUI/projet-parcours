"""Additif A1 : profondeur des cascades par transmission de contenus (profondeur_contenus.py).

    python3 tests/test_profondeur_contenus.py

  1. chaine de messages : contenus = primaire (aucune observation) ;
  2. repulsion (ringard par observation seule) : primaire 1, contenus 0 ;
  3. cas mixte construit a la main : chaine de messages a -> b -> c (profondeur
     2) et chaine d'observations a -> e -> f -> g (profondeur 3) :
     primaire 3, contenus 2 ;
  4. garde-fous : secondaire <= primaire, primaire = phenomenes.diffusion (code
     gele), determinisme, premiere decision jamais comptee, journal intact.
"""
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import graphe_social as G  # noqa: E402
import phenomenes as P  # noqa: E402
import profondeur_contenus as PC  # noqa: E402
import synthetiques_phase4 as SY  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


def mixte():
    ag = list("abcefg")
    f = SY.Fabrique("synth_mixte_a1", {a: "g1" for a in ag}, porteurs=ag)
    f.tous_decident(1, {})
    f.decider(2, "a", "ringard", True, [])                 # adoption sans source : profondeur 0
    m_ab = f.message(2, "a", "b", "ringard")
    f.tous_decident(2, {})
    etat = {"a": ("ringard", True)}
    f.decider(3, "b", "ringard", True, [m_ab])             # contenu : 1
    m_bc = f.message(3, "b", "c", "ringard")
    o_ea = f.observe(3, "e", "a", porte=True)
    f.decider(3, "e", "ringard", True, [o_ea])             # observation : primaire 1, contenus 0
    etat.update({"b": ("ringard", True), "e": ("ringard", True)})
    f.tous_decident(3, etat)
    f.decider(4, "c", "ringard", True, [m_bc])             # contenu : 2
    o_fe = f.observe(4, "f", "e", porte=True)
    f.decider(4, "f", "ringard", True, [o_fe])             # primaire 2, contenus 0
    etat.update({"c": ("ringard", True), "f": ("ringard", True)})
    f.tous_decident(4, etat)
    o_gf = f.observe(5, "g", "f", porte=True)
    f.decider(5, "g", "ringard", True, [o_gf])             # primaire 3, contenus 0
    etat["g"] = ("ringard", True)
    f.tous_decident(5, etat)
    return f.evenements()


print("1. chaine de messages")
p = G.projeter(SY.chaine()[0])
r = PC.profondeur_contenus(p, valeur="ironie")
verifier("contenus = primaire = 4", r["profondeur_contenus"] == r["profondeur_attribuee"] == 4, r)

print("2. repulsion : ringard par observation seule")
r = PC.profondeur_contenus(G.projeter(SY.repulsion()[0]))
verifier("primaire 1, contenus 0, 2 adoptions sur 2 par observations seules",
         (r["profondeur_attribuee"], r["profondeur_contenus"], r["part_observations_seules"])
         == (1, 0, 1.0), r)

print("3. cas mixte")
evts = mixte()
p = G.projeter(evts)
r = PC.profondeur_contenus(p)
verifier("6 adoptions de ringard, 5 attribuees", (r["adoptions"], r["adoptions_attribuees"]) == (6, 5), r)
verifier("primaire 3 (chaine d'observations a -> e -> f -> g)", r["profondeur_attribuee"] == 3, r)
verifier("contenus 2 (chaine de messages a -> b -> c)", r["profondeur_contenus"] == 2, r)
verifier("3 adoptions attribuees sur 5 par observations seules",
         r["adoptions_attribuees_observations_seules"] == 3 and abs(r["part_observations_seules"] - 0.6) < 1e-12, r)

print("4. garde-fous")
verifier("primaire recalculee = phenomenes.diffusion (code gele)",
         r["profondeur_attribuee"] == P.diffusion(p, "ringard")["profondeur_max_attribuee"])
tous = [G.projeter(SY.CAS[c]()[0]) for c in SY.CAS]
verifier("secondaire <= primaire sur les 10 cas de la Phase 4 et le cas mixte",
         all(PC.profondeur_contenus(x)["profondeur_contenus"] <= PC.profondeur_contenus(x)["profondeur_attribuee"]
             for x in tous + [p]))
verifier("determinisme", PC.profondeur_contenus(G.projeter(mixte())) == r)
sans_tete = [e for e in evts if not (e["schema"] == "decision.v2" and e["t_sim"] == 1440)]
r2 = PC.profondeur_contenus(G.projeter(sans_tete))
verifier("premiere decision jamais comptee : sans le jour 1, l'adoption de a (sa 1re decision) disparait",
         r2["adoptions"] == 5, r2)
chemin = SY.chemin(os.path.join(RACINE, "tests", "donnees_phase4"), "chaine")
avant = open(chemin, "rb").read()
PC.mesure_run(chemin)
verifier("journal intact apres mesure_run", open(chemin, "rb").read() == avant)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
