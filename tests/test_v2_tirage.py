"""V2, lot 1.2 et 1.3 : tirage des personnalites sans remise, prompt V2, V1 inchangee.

    python3 tests/test_v2_tirage.py

  1. sans remise : sur 50 graines, chacune des 3 variantes de pionnier exactement
     une fois ; les autres profils parcourent leurs variantes avant d'en repeter ;
  2. meme graine, meme population ; graines differentes, populations differentes ;
  3. flux dedie : le tirage des personnalites ne decale pas les autres tirages
     (deux configs sans remise qui ne different que par les textes ont les memes
     groupes, moteurs, seuils et horaires) ;
  4. mode V1 (avec_remise) inchange : config/tessaline.json donne exactement la
     population du code de soutenance-v1 (git archive), sur 30 graines ;
  5. prompt V2 : systeme sans la phrase sur les modes, pas de « Personne ne t'a
     rien demande », aucun mot de la liste des sens dans les textes ajoutes,
     requete RAG neutre pour les pionniers ; prompt V1 strictement inchange.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import agents_llm as AL  # noqa: E402
from ephemere import population as P  # noqa: E402
from ephemere.monde import Monde  # noqa: E402

V1 = os.path.join(RACINE, "config", "tessaline.json")
V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


config_v2 = json.load(open(V2, encoding="utf-8"))
variantes = config_v2["personnalites"]

print("1. sans remise")
mauvais = []
repetitions_precoces = []
for g in range(50):
    agents, _ = P.construire(V2, 20, g)
    pion = Counter(a["personnalite"] for a in agents if a["profil"] == "pionnier")
    if sorted(pion.values()) != [1, 1, 1] or set(pion) != set(variantes["pionnier"]):
        mauvais.append((g, pion))
    for profil, textes in variantes.items():
        vus = [a["personnalite"] for a in agents if a["profil"] == profil]
        # dans chaque tranche de len(textes) agents, aucune variante repetee
        for i in range(0, len(vus), len(textes)):
            tranche = vus[i:i + len(textes)]
            if len(set(tranche)) != len(tranche):
                repetitions_precoces.append((g, profil, tranche))
verifier("50 graines : chaque variante de pionnier exactement une fois", not mauvais, mauvais[:2])
verifier("toutes les variantes parcourues avant d'en repeter une", not repetitions_precoces,
         repetitions_precoces[:2])
agents, _ = P.construire(V2, 20, 1)
verifier("V2 : tous les moteurs LLM en 7B (llm_grand)",
         {a["moteur"] for a in agents} <= {"regles", "llm_grand"}, Counter(a["moteur"] for a in agents))

print("2. reproductibilite")
verifier("meme graine, meme population", P.construire(V2, 20, 7)[0] == P.construire(V2, 20, 7)[0])
verifier("graines differentes, populations differentes",
         P.construire(V2, 20, 7)[0] != P.construire(V2, 20, 8)[0])

print("3. flux dedie")
with tempfile.TemporaryDirectory() as d:
    autre = copy.deepcopy(config_v2)
    autre["personnalites"] = {p: [t + " (variante)" for t in l] + ["en plus"]
                              for p, l in variantes.items()}
    chemin = os.path.join(d, "autre.json")
    json.dump(autre, open(chemin, "w", encoding="utf-8"))
    cles = ("id", "groupe", "moteur", "seuil", "decalage_min", "profil")
    ecarts = [g for g in range(20)
              if [{k: a[k] for k in cles} for a in P.construire(V2, 20, g)[0]]
              != [{k: a[k] for k in cles} for a in P.construire(chemin, 20, g)[0]]]
verifier("changer les textes et leur nombre ne decale aucun autre tirage (20 graines)", not ecarts, ecarts)

print("4. mode V1 inchange")
with tempfile.TemporaryDirectory() as d:
    archive = subprocess.run(["git", "-C", RACINE, "archive", "soutenance-v1", "ephemere", "config"],
                             capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", d], input=archive, check=True)
    code = ("import json,sys; sys.path.insert(0, sys.argv[1]); from ephemere import population as P;"
            "print(json.dumps([P.construire(sys.argv[2], n, g)[0] for g in range(30) for n in (12, 20, 50)]))")
    ancien = json.loads(subprocess.run([sys.executable, "-c", code, d, V1],
                                       capture_output=True, text=True, check=True).stdout)
nouveau = [P.construire(V1, n, g)[0] for g in range(30) for n in (12, 20, 50)]
verifier("config/tessaline.json : 90 populations identiques au code soutenance-v1", ancien == nouveau)
verifier("config/tessaline.json n'a pas de tirage_personnalites (V1 = avec_remise)",
         "tirage_personnalites" not in json.load(open(V1, encoding="utf-8")))

print("5. prompt V2")
verifier("SYSTEME V1 garde la phrase", "juger les modes" in AL.SYSTEME)
verifier("SYSTEME V2 sans la phrase sur les modes", "juger les modes" not in AL.SYSTEME_V2)
pionnier = next(a for a in P.construire(V2, 20, 1)[0] if a["profil"] == "pionnier")
pionnier.update(porte=True, minutes_porte=3 * 1440)
monde = Monde([pionnier], config_v2.get("perception"))
d1, d2 = AL.DecideurLLM(None, "llm_grand"), AL.DecideurLLM(None, "llm_grand", variante="v2")
c1, _ = d1._consigne(pionnier, monde, 3 * 1440, "J04 00:00")
c2, _ = d2._consigne(pionnier, monde, 3 * 1440, "J04 00:00")
verifier("V1 : « Personne ne t'a rien demande » present (inchange)", "Personne ne t'a rien demande" in c1)
verifier("V2 : « Personne ne t'a rien demande » absent", "Personne ne t'a rien demande" not in c2)
ajoutes = [d2._situation(dict(pionnier, porte=p, minutes_porte=m, profil=pr))
           for p in (True, False) for m in (0, 4320) for pr in ("pionnier", "suiveur")]
mots = ("foule", "tendance", "banal", "ringard", "ironi", "dans le coup", "depasse", "cercle creatif")
trouves = [(t, m) for t in ajoutes for m in mots if m in t.lower()]
verifier("textes ajoutes par la V2 : aucun mot de la liste des sens", not trouves, trouves)
verifier("V2 : le pionnier sait depuis combien de jours il porte", "depuis 3 jour(s)" in c2)
verifier("requete RAG V1 des pionniers inchangee",
         "devenir banal abandonner les premiers" in AL.requete_de(pionnier))
verifier("requete RAG V2 des pionniers neutre",
         not any(m in AL.requete_de(pionnier, "v2") for m in ("banal", "abandonner les premiers")))
try:
    AL.DecideurLLM(None, "llm_grand", variante="v3")
    verifier("variante inconnue refusee", False)
except ValueError:
    verifier("variante inconnue refusee", True)

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
