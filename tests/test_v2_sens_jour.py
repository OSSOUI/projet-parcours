"""Lot 8 de la V2 : adoption et sens suivis separement, classement commun.

Journaux synthetiques aux valeurs calculees a la main, plongeur simule (trois
directions de sens), plus l'equivalence de la CAH rapide avec l'ancienne.
Aucun appel au modele.

Lancer : .venv/bin/python tests/test_v2_sens_jour.py
"""
import os
import subprocess
import sys
import types

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import classer_sens                                          # noqa: E402
from ephemere import sens_v2                                 # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


AXES = {"cercle": 0, "blague": 1, "rien": 2}


def plonger(textes):
    v = np.zeros((len(textes), 4))
    for i, t in enumerate(textes):
        v[i, AXES[t.split()[0]]] = 1.0
        v[i, 3] = (sum(map(ord, t)) % 7) / 50       # petite variation par texte
    return v


AGENTS = [{"id": "l1", "profil": "suiveur", "groupe": "g", "moteur": "llm_grand"},
          {"id": "l2", "profil": "ironique", "groupe": "g", "moteur": "llm_grand"},
          {"id": "l3", "profil": "figure_populaire", "groupe": "h", "moteur": "llm_grand"},
          {"id": "p1", "profil": "pionnier", "groupe": "h", "moteur": "llm_grand"},
          {"id": "r1", "profil": "suiveur", "groupe": "g", "moteur": "regles"}]


def dec(agent, jour, porte, sens, valide=True, moteur="llm_grand"):
    return {"schema": "decision.v1", "agent": agent, "t_sim": jour * 1440, "porte": porte,
            "valide": valide, "sens_libre": sens, "moteur": moteur}


def journal(run, decisions, porteurs):
    evts = [{"schema": "run.v2", "run": run}, {"schema": "population.v1", "agents": AGENTS}]
    for j, p in enumerate(porteurs):
        evts.append({"schema": "indicateurs.v1", "t_sim": j * 1440, "porteurs": sorted(p),
                     "taux_adoption": len(p) / len(AGENTS)})
    return evts + decisions


# Run 1 : jours 1..4. p1 decide les jours 1 et 3 (alternance). l2 invalide au jour 2.
# l1 porte jours 1-2, abandonne au jour 3. r1 a regles.
D1 = [dec("l1", 1, True, "cercle a"), dec("l2", 1, False, "blague a"),
      dec("l3", 1, False, "rien a"), dec("p1", 1, True, "cercle b"),
      dec("r1", 1, False, None, moteur="regles"),
      dec("l1", 2, True, "cercle a"), dec("l2", 2, False, None, valide=False),
      dec("l3", 2, False, "cercle c"), dec("r1", 2, True, None, moteur="regles"),
      dec("l1", 3, False, "cercle d"), dec("l2", 3, False, "blague b"),
      dec("l3", 3, False, "cercle c"), dec("p1", 3, True, "cercle b"),
      dec("r1", 3, True, None, moteur="regles"),
      dec("l1", 4, False, "rien b"), dec("l2", 4, False, "blague b"),
      dec("l3", 4, False, "rien a"), dec("r1", 4, False, None, moteur="regles")]
P1 = [{"p1"}, {"p1", "l1"}, {"p1", "l1", "r1"}, {"p1", "r1"}, {"p1"}]
# Run 2 (autre configuration) : memes textes en partie.
D2 = [dec(a, j, False, t) for j in (1, 2) for a, t in (("l1", "cercle a"), ("l2", "rien b"),
                                                       ("l3", "blague a"), ("p1", "cercle b"))]
P2 = [{"p1"}, {"p1"}, {"p1"}]

r1 = sens_v2.lire_run(journal("A_g1", D1, P1))
r2 = sens_v2.lire_run(journal("C_g1", D2, P2))

print("1. Cases : chaque agent chaque jour, manquants explicites")
c = r1["cases"]
verifier("toutes les cases (5 agents x 4 jours)", len(c) == 20)
verifier("agent a regles : non applicable, jamais une grappe",
         all(c[("r1", j)]["statut"] == "agent_a_regles" and c[("r1", j)]["texte"] is None
             for j in range(1, 5)))
verifier("decision invalide : statut invalide", c[("l2", 2)]["statut"] == "invalide")
verifier("pionniere sans decision : sans_decision", c[("p1", 2)]["statut"] == "sans_decision"
         and c[("p1", 4)]["statut"] == "sans_decision")
verifier("sens mesure pour un non-porteur (l3 n'a jamais porte)",
         c[("l3", 2)]["statut"] == "valide" and c[("l3", 2)]["statut_port"] == "jamais_porte")
verifier("sens mesure apres abandon (l1, jour 3) : statut_port a_abandonne",
         c[("l1", 3)]["statut"] == "valide" and c[("l1", 3)]["statut_port"] == "a_abandonne")
_, exclus = sens_v2.textes_valides([r1])
verifier("exclusions comptees par raison",
         exclus == {"agent_a_regles": 4, "invalide": 1, "sans_decision": 2}, exclus)

ra = sens_v2.lire_run(journal("as", [dec("l1", 2, True, "cercle a") | {"t_sim": 2 * 1440 + 717},
                                    dec("l2", 1, False, "rien a") | {"t_sim": 1440}], P1))
verifier("asynchrone : une decision de J03 11:57 compte pour le releve du jour 3",
         ra["cases"][("l1", 3)]["statut"] == "valide" and ra["cases"][("l1", 2)]["statut"]
         == "sans_decision" and ra["cases"][("l2", 1)]["statut"] == "valide")

print("2. Classement commun aux runs (jamais par run)")
grappe_de, vecteur_de, trace = sens_v2.classement_commun([r1, r2], plonger,
                                                         {"nom": "simule"}, kmax=4, seuil=0.25)
verifier("trois grappes retrouvees (cercle, blague, rien)", trace["nombre_de_groupes"] == 3,
         trace["nombre_de_groupes"])
verifier("meme texte, meme grappe dans les deux runs",
         {a["grappe"] for a in trace["affectations"] if a["texte"] == "cercle a"}
         == {grappe_de["cercle a"]})
verifier("trace : modele, algorithme, parametres, critere, comptes, affectations",
         all(k in trace for k in ("modele_embeddings", "algorithme", "parametres",
                                  "critere_nombre_de_groupes", "nombre_de_groupes",
                                  "descriptions_traitees", "cases_exclues", "affectations")))
verifier("descriptions traitees = cases valides des deux runs",
         trace["descriptions_traitees"] == 13 + 8, trace["descriptions_traitees"])
verifier("aucune grappe pour un manquant", None not in grappe_de
         and len(trace["affectations"]) == 21)
gc, gb, gr = grappe_de["cercle a"], grappe_de["blague a"], grappe_de["rien a"]

print("3. Mesures du jour (valeurs a la main)")
L = {l["jour"]: l for l in sens_v2.mesures_jour(r1, grappe_de)}
# jour 1 : l1 cercle, l2 blague, l3 rien, p1 cercle -> 4 valides, majorite 2/4
verifier("jour 1 : 4 valides, indice 0,5", L[1]["n_valides"] == 4
         and L[1]["indice_sens_partage"] == 0.5)
verifier("jour 1 : diversite = entropie (2,1,1)/4 = 1,5 bit", L[1]["diversite_bits"] == 1.5)
verifier("jour 1 : adoption lue au releve", L[1]["adoption"] == 2 / 5)
# jour 2 : l1 cercle, l3 cercle ; l2 invalide, p1 sans decision, r1 regles
verifier("jour 2 : 2 valides, indice 1, comptes des manquants",
         L[2]["n_valides"] == 2 and L[2]["indice_sens_partage"] == 1.0
         and L[2]["n_invalide"] == 1 and L[2]["n_sans_decision"] == 1
         and L[2]["n_agent_a_regles"] == 1)
# stabilite jour 2 : comparables = l1 (cercle->cercle), l3 (rien->cercle) ; 4 LLM -> 2 non comparables
verifier("jour 2 : stabilite 1/2 sur 2 comparables, 2 non comparables",
         L[2]["stabilite_individuelle"] == 0.5 and L[2]["n_comparables"] == 2
         and L[2]["n_non_comparables"] == 2, L[2])
# jour 3 : comparables l1 (cercle->cercle), l3 (cercle->cercle) ; l2 et p1 manquaient au jour 2
verifier("jour 3 : stabilite 1 sur 2 comparables", L[3]["stabilite_individuelle"] == 1.0
         and L[3]["n_comparables"] == 2)
verifier("jour 1 : pas de veille, stabilite non definie",
         L[1]["stabilite_individuelle"] is None)
verifier("stabilite individuelle != indice partage (jour 3 : 1,0 contre 0,75)",
         L[3]["indice_sens_partage"] == 0.75)

print("4. Sens apres abandon")
ab = sens_v2.apres_abandon(r1, grappe_de, vecteur_de, suivi=2)
l1 = [a for a in ab if a["agent"] == "l1"]
verifier("abandon de l1 au jour 3, reference = jour 2 (dernier jour porte)",
         len(l1) == 1 and l1[0]["jour_abandon"] == 3 and l1[0]["reference"]["jour"] == 2)
s = {x["k"]: x for x in l1[0]["suivi"]}
verifier("k = 0 : meme grappe (cercle d), k = 1 : autre grappe (rien b), k = 2 : fin du run",
         s[0]["etat"] == "meme_grappe" and s[1]["etat"] == "autre_grappe"
         and s[2]["etat"] == "fin_du_run", s)
verifier("similarite a la reference baisse quand le sens change",
         s[0]["similarite"] > s[1]["similarite"])
verifier("agent a regles jamais suivi (pas de sens)", all(a["agent"] != "r1" for a in ab))
res = {x["k"]: x for x in sens_v2.resumer_abandons(ab, suivi=2)}
verifier("resume par k : part meme grappe 1 puis 0", res[0]["part_meme_grappe"] == 1.0
         and res[1]["part_meme_grappe"] == 0.0)

print("5. CAH rapide = ancienne CAH (avant le lot 8)")
ancien = subprocess.run(["git", "show", "e332f01:classer_sens.py"], cwd=RACINE,
                        capture_output=True, text=True, check=True).stdout
naif = types.ModuleType("naif")
naif.__file__ = os.path.join(RACINE, "classer_sens.py")
exec(compile(ancien, "naif", "exec"), naif.__dict__)
rng = np.random.default_rng(0)
egal = True
for t in range(25):
    x = rng.normal(size=(int(rng.integers(5, 40)), 6))
    if t % 3 == 0:
        x = np.vstack([x[:5] + rng.normal(scale=.01, size=(5, 6)) for _ in range(3)])
    d = classer_sens.distances_cosinus(x)
    p1, p2 = naif.cah_moyenne(d), classer_sens.cah_moyenne(d)
    egal &= p1 == p2
    for k in p1:
        s1, s2 = naif.silhouette(d, p1[k]), classer_sens.silhouette(d, p1[k])
        egal &= (s1 is None and s2 is None) or abs(s1 - s2) < 1e-9
    egal &= naif.regrouper(x, 8, 0.1)[:2] == classer_sens.regrouper(x, 8, 0.1)[:2]
verifier("memes partitions, memes silhouettes, meme k sur 25 jeux aleatoires", egal)
verifier("kmax : seules les partitions k <= kmax (et n) sont gardees",
         set(classer_sens.cah_moyenne(d, 4)) == {len(d), 1, 2, 3, 4})

print(f"\n{'OK' if not echecs else 'ECHEC'} ({len(echecs)} echec(s))")
sys.exit(1 if echecs else 0)
