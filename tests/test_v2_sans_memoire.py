"""Lot 6 de la V2 : option --sans-memoire.

Test obligatoire : sur un meme etat du monde, le prompt avec memoire et le prompt
sans memoire ne different que par les blocs de memoire (souvenirs de decisions,
souvenirs d'echanges, historique du sens).

Methode : deux runs V2 de 8 agents et 6 jours, meme graine, LLM simule. Le client
simule repond selon (graine, cle d'appel) seulement, jamais selon le prompt : les
deux runs suivent donc exactement la meme trajectoire (verifie decision par
decision), et chaque appel est fait sur le meme etat du monde dans les deux runs.
On compare alors les prompts appel par appel.

Lancer : .venv/bin/python tests/test_v2_sans_memoire.py
Option : --diff FICHIER ecrit le diff exact d'un prompt representatif.
"""
import difflib
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import simuler                                               # noqa: E402
from client_simule import ClientSimule                       # noqa: E402

CONFIG_V2 = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
DEBUT_MEMOIRE = "Ce dont tu te souviens :\n"
FIN_MEMOIRE = "\n\nCe que tu as lu ou entendu dire sur le campus :"
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok   ' if condition else 'ECHEC'} {nom}" + ("" if condition else f" {detail}"))
    if not condition:
        echecs.append(nom)


def lancer(options):
    client = ClientSimule(graine=4, adresser=True)
    with tempfile.TemporaryDirectory() as d:
        a = simuler.analyser(["--agents", "8", "--jours", "6", "--graine", "4",
                              "--config", CONFIG_V2, "--energie", "non", "--nom", "m"]
                             + options)
        ch = simuler.executer_v1(a, dossier=d, client=client)
        with open(ch, encoding="utf-8") as f:
            evts = [json.loads(l) for l in f]
    return client, evts


def bloc_memoire(consigne):
    i = consigne.index(DEBUT_MEMOIRE) + len(DEBUT_MEMOIRE)
    return consigne[:i], consigne[i:consigne.index(FIN_MEMOIRE)], consigne[consigne.index(FIN_MEMOIRE):]


avec, ev_avec = lancer([])
sans, ev_sans = lancer(["--sans-memoire"])

print("1. Meme trajectoire, donc meme etat du monde a chaque appel")
dec = lambda evts: [(e["t_sim"], e["agent"], e["porte"], e["sens_libre"], e["valide"])
                    for e in evts if e["schema"] == "decision.v1"]
verifier("memes decisions, dans le meme ordre", dec(ev_avec) == dec(ev_sans))
pub = lambda evts: [(e["t_sim"], e["agent"], e["texte"], e["destinataire"])
                    for e in evts if e["schema"] == "publication.v1"]
verifier("memes publications (fil identique)", pub(ev_avec) == pub(ev_sans))
verifier("memes cles d'appel", [c for c, _, _ in avec.consignes]
         == [c for c, _, _ in sans.consignes])
verifier("meme systeme", all(s1 == s2 for (_, s1, _), (_, s2, _)
                              in zip(avec.consignes, sans.consignes)))

print("2. Les prompts ne different que par le bloc de memoire")
paires = list(zip(avec.consignes, sans.consignes))
hors_memoire_identique = True
sans_vide = True
differents = 0
for (_, _, c1), (_, _, c2) in paires:
    a1, m1, z1 = bloc_memoire(c1)
    a2, m2, z2 = bloc_memoire(c2)
    hors_memoire_identique &= (a1 == a2 and z1 == z2)
    sans_vide &= m2 == "- (rien pour l'instant)"
    differents += m1 != m2
verifier("avant et apres le bloc : identiques sur tous les appels", hors_memoire_identique,
         f"{len(paires)} appels")
verifier("sans memoire : le bloc vaut '- (rien pour l'instant)' a chaque appel", sans_vide)
verifier("avec memoire : le bloc differe sur une partie des appels", differents > 0)
avec_texte = [c for _, _, c in avec.consignes]
verifier("avec memoire : souvenirs de decisions presents",
         any("j'ai decide de" in bloc_memoire(c)[1] for c in avec_texte))
verifier("avec memoire : historique du sens present",
         any("jour apres jour" in bloc_memoire(c)[1] for c in avec_texte))
verifier("avec memoire : souvenir d'echange present",
         any("m'a dit" in bloc_memoire(c)[1] for c in avec_texte))
sans_texte = [c for _, _, c in sans.consignes]
verifier("sans memoire : aucun souvenir ni historique nulle part dans le prompt",
         not any("j'ai decide de" in c or "jour apres jour" in c or "m'a dit" in c
                 for c in sans_texte))
verifier("sans memoire : le sens libre est toujours demande",
         all('"sens_libre"' in c for c in sans_texte))

print("3. Journaux : sens libre enregistre, perception identique hors memoire")
llm = [e for e in ev_sans if e["schema"] == "decision.v1" and e["moteur"] != "regles"]
verifier("sans memoire : sens_libre ecrit pour chaque decision LLM valide",
         llm and all(e["sens_libre"] for e in llm if e["valide"]))
verifier("sans memoire : sens libre demande aussi aux non-porteurs",
         any(e["sens_libre"] and not e["porte"] for e in llm))


def perceptions(evts):
    out = []
    for e in evts:
        if e["schema"] == "perception.v1":
            vue = {k: v for k, v in e["vue"].items() if k != "historique_sens"}
            out.append((e["t_sim"], e["agent"], json.dumps(e["messages"]),
                        json.dumps(e["documents"]), json.dumps(vue, sort_keys=True)))
    return out


verifier("fil, documents (RAG) et observations identiques dans perception.v1",
         perceptions(ev_avec) == perceptions(ev_sans))
verifier("sans memoire : perception.v1.souvenirs vide et pas d'historique_sens",
         all(not e["souvenirs"] and "historique_sens" not in e["vue"]
             for e in ev_sans if e["schema"] == "perception.v1"))
verifier("en-tete : memoire_sens faux sans memoire, vrai avec",
         ev_sans[0]["memoire_sens"] is False and ev_avec[0]["memoire_sens"] is True)
verifier("sans l'option : prompt avec memoire inchange (historique present)",
         any("jour apres jour" in c for c in avec_texte))

# Le diff exact, pour le bilan : l'appel dont le bloc de memoire est le plus riche,
# parmi ceux qui montrent les trois sortes de memoire.
complets = [k for k, ((_, _, c), _) in enumerate(paires)
            if all(x in bloc_memoire(c)[1] for x in ("m'a dit", "j'ai decide de", "jour apres jour"))]
i = max(complets or range(len(paires)), key=lambda k: len(bloc_memoire(paires[k][0][2])[1]))
(cle, _, c1), (_, _, c2) = paires[i]
diff = "".join(difflib.unified_diff(c1.splitlines(True), c2.splitlines(True),
                                    "prompt_avec_memoire", "prompt_sans_memoire", n=2))
verifier("le diff ne touche que les lignes du bloc de memoire",
         all(l[1:].rstrip("\n") in bloc_memoire(c1)[1].splitlines()
             + bloc_memoire(c2)[1].splitlines()
             for l in diff.splitlines()[2:] if l[:1] in "+-"))
if "--diff" in sys.argv:
    with open(sys.argv[sys.argv.index("--diff") + 1], "w", encoding="utf-8") as f:
        f.write(f"# appel {cle}, {len(paires)} appels compares\n" + diff)

print(f"\n{'OK' if not echecs else 'ECHEC'} ({len(echecs)} echec(s))")
sys.exit(1 if echecs else 0)
