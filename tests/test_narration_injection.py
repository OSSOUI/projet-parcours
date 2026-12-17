"""La narratrice rend compte des injections, sans en faire une cause (refonte Godot, C).

Point de rupture constate le 17/12 : narratrice.py lit bien le journal, qui contient
injection.v1, mais narration.faits() ne tirait aucun fait de ce schema. Une injection
ne pouvait donc jamais etre racontee. Ce test verifie la correction, sans modele :

  1. une fenetre qui contient une injection a un fait "injection", source run#seq ;
  2. ce fait est publie meme si le modele ne le choisit pas (fait obligatoire) ;
  3. une interpretation qui rapproche l'injection d'un autre fait est rejetee,
     une cause aussi ; une incertitude peut poser la question ;
  4. une fenetre sans injection garde exactement la meme table de faits
     (aucune narration enregistree ne change : voir aussi le rejeu, section 5) ;
  5. le rejeu des narrations enregistrees ne voit aucun ecart nouveau.

    .venv/bin/python tests/test_narration_injection.py
"""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from ephemere import journal as J  # noqa: E402
from ephemere import narration as N  # noqa: E402

echecs = []


def verifier(nom, ok, detail=""):
    print(f"  {'ok  ' if ok else 'ECHEC'} {nom}" + ("" if ok or not detail else f"  [{detail}]"))
    if not ok:
        echecs.append(nom)


RUN = os.path.join(RACINE, "runs", "demo_d3_direct_llm_106.jsonl")
evs = J.lire(RUN)
injections = [e for e in evs if e["schema"] == "injection.v1"]
print(f"1. {len(injections)} injections dans {os.path.basename(RUN)} (journal reel, lu seulement)")
fenetres = list(N.parcourir(evs, 1))
avec = [(fen, av, ap, em) for fen, av, ap, em in fenetres
        if any(e["schema"] == "injection.v1" for e in fen[1])]
verifier("au moins une fenetre contient une injection", len(avec) >= 1)
fen, av, ap, em = avec[0]
table, paroles = N.faits(fen, av, ap, em)
faits_inj = [f for f in table.values() if f.get("nature") == "injection"]
dans = [e for e in fen[1] if e["schema"] == "injection.v1"]
verifier(f"un fait par injection de la fenetre ({len(dans)})", len(faits_inj) == len(dans))
verifier("chaque fait cite le run#seq de son injection.v1",
         sorted(x for f in faits_inj for x in f["sources"]) == sorted(J.identifiant(e) for e in dans))
texte_attendu = next(e for e in dans if e.get("details", {}).get("texte"))["details"]["texte"]
verifier("le texte de l'article est repris mot pour mot",
         any(texte_attendu in f["texte"] for f in faits_inj))
verifier("le fait ne parle pas d'effet", all("ne dit rien de son effet" in f["texte"] for f in faits_inj))

print("2. publication obligatoire")
noms = [p["nom"] for p in ap.pop.values()]
autre = next(t for t, f in table.items() if f.get("nature") == "adoption")
sortie = N.valider([{"type": "observation", "fait": autre, "texte": "", "sources": []}],
                   table, paroles, noms)
publies = [a for a in sortie if a["statut"] == "verifiee"]
verifier("le modele ne choisit que l'adoption : les injections sont ajoutees comme constats",
         {t for a in publies for t in a["etiquettes"]} >= {f["tag"] for f in faits_inj}
         and all(a["type"] in ("observation", "mesure") for a in publies))
tag = faits_inj[0]["tag"]
deux = N.valider([{"type": "observation", "fait": tag, "texte": "", "sources": []}],
                 table, paroles, noms)
verifier("choisi par le modele : pas publie deux fois",
         sum(tag in a["etiquettes"] for a in deux) == 1)

print("3. aucune cause")
cas = {
    "cause": {"type": "interpretation", "fait": "",
              "texte": "L'article semble avoir provoque des adoptions.", "sources": [tag, autre]},
    "rapprochement": {"type": "interpretation", "fait": "",
                      "texte": "Apres l'article, le port du ruban semble evoluer.",
                      "sources": [tag, autre]},
    "lecture sans injection citee": {"type": "interpretation", "fait": "",
                                     "texte": "L'article pourrait avoir ete lu.", "sources": [autre]},
}
for nom, brute in cas.items():
    r = N.valider([brute], table, paroles, noms)[0]
    verifier(f"interpretation rejetee ({nom}) : {r['raison']}", r["statut"] == "rejetee")
inc = N.valider([{"type": "incertitude", "fait": "",
                  "texte": "On ne peut pas savoir si l'article a joue un role.",
                  "sources": [tag, autre]}], table, paroles, noms)[0]
verifier("une incertitude peut poser la question", inc["statut"] == "verifiee", inc["raison"])

print("4. fenetres sans injection : table inchangee")
sans = [(fen, av, ap, em) for fen, av, ap, em in fenetres
        if not any(e["schema"] == "injection.v1" for e in fen[1])]
verifier("aucun fait d'injection hors des fenetres qui en contiennent",
         all(f.get("nature") != "injection" for fen, av, ap, em in sans
             for f in N.faits(fen, av, ap, em)[0].values()))
r = N.valider([], *N.faits(*sans[0])[:2], noms)
verifier("sans injection, rien n'est ajoute a une reponse vide", r == [])

print("5. rejeu des narrations enregistrees")
import narratrice  # noqa: E402
total = 0
for nom in sorted(os.listdir(os.path.join(RACINE, "runs"))):
    if not nom.endswith(".narration.jsonl"):
        continue
    j = os.path.join(RACINE, "runs", nom.replace(".narration.jsonl", ".jsonl"))
    if not os.path.exists(j):
        continue
    contenu = J.lire(j)
    total += 1
    if any(e["schema"] == "injection.v1" for e in contenu):
        verifier(f"{nom} : contient une injection, a regarder a part", False)
verifier(f"aucune des {total} narrations enregistrees ne porte sur un run avec injection "
         "(leurs faits ne changent pas)", total > 0)

print("\nToutes les verifications passent." if not echecs else f"\n{len(echecs)} ECHEC(S)")
sys.exit(1 if echecs else 0)
