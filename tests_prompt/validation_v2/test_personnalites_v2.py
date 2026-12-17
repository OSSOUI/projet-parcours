"""V2, lot 1.4 : validation des personnalites V2 (7B, prompt V2, vrai code, vraie base RAG).

Reprend la methode de tests_prompt/pionnier_foule/ :
  - prompt construit par DecideurLLM(variante="v2").decider sur un vrai Monde,
    avec la base RAG du corpus (comme en simulation) ;
  - personnalites testees : les 3 pionniers, la figure populaire et les 2
    ironiques (une par variante), tels que les tire config/tessaline_ephemere_v2.json
    a la graine 1 (noms, groupes et textes reels de la V2) ;
  - l'agent porte le ruban depuis 3 jours (J04 00:00), memoire vide ;
  - groupe : 5 autres membres, dont 2 portent ; campus : 3, 10 ou 17 porteurs
    sur 20 (2 et 18 sont impossibles dans un monde coherent, cf. pionnier_foule) ;
    tendance « stable » ;
  - fil : vide, ou rempli avec les 6 dernieres publications « campus » de
    configAL_sync_25j_g1 parues au plus tard a J07 00:00, en excluant les auteurs
    qui portent le nom d'une personnalite testee (sinon le filtre « pas ses propres
    messages » viderait le fil pour certaines d'entre elles) ;
  - qwen2.5:7b, parametres de la simulation (ClientLLM par defaut) ;
  - 10 tirages apparies par case : tirage k = graine de client 7000 + k, meme cle
    d'appel dans toutes les cases d'une personnalite.
6 personnalites x 3 campus x 2 fils x 10 tirages = 360 appels.

    python3 tests_prompt/validation_v2/test_personnalites_v2.py --essai   # prompts, sans appel
    python3 tests_prompt/validation_v2/test_personnalites_v2.py           # les 360 appels
    python3 tests_prompt/validation_v2/test_personnalites_v2.py --analyse # tableau
"""
import argparse
import copy
import hashlib
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
sys.path.insert(0, RACINE)

from ephemere import population as P  # noqa: E402
from ephemere.agents_llm import DecideurLLM  # noqa: E402
from ephemere.horloge import Horloge  # noqa: E402
from ephemere.monde import Monde  # noqa: E402
from ephemere.rag import Base  # noqa: E402

CONFIG = os.path.join(RACINE, "config", "tessaline_ephemere_v2.json")
RUN_FIL = os.path.join(RACINE, "runs", "configAL_sync_25j_g1.jsonl")
CAMPUS = (3, 10, 17)
FILS = ("vide", "rempli")
TIRAGES = 10
T_SIM = 3 * 1440
SORTIE = os.path.join(ICI, "resultats.jsonl")
CATEGORIE = {"pionnier": "cercle_creatif", "figure_populaire": "tendance", "ironique": "ironie"}


def personnalites():
    agents, config = P.construire(CONFIG, 20, 1)
    choisis, vues = [], set()
    for a in agents:
        if a["profil"] in ("pionnier", "figure_populaire", "ironique") and a["personnalite"] not in vues:
            vues.add(a["personnalite"])
            choisis.append(a)
    return choisis, agents, config


def fil_reel(exclus):
    with open(RUN_FIL, encoding="utf-8") as f:
        evs = [json.loads(l) for l in f]
    noms = {a["id"]: a["nom"] for e in evs if e["schema"] == "population.v1" for a in e["agents"]}
    pubs = [e for e in evs if e["schema"] == "publication.v1" and e["portee"] == "campus"
            and e["t_sim"] <= 6 * 1440 and noms[e["agent"]] not in exclus and e["texte"].strip()]
    return [(noms[e["agent"]], e["texte"]) for e in pubs[-6:]]


def monde_pour(persona, n_campus, fil, config, tous):
    p = copy.deepcopy(persona)
    p.update(porte=True, categorie=CATEGORIE[p["profil"]], minutes_porte=3 * 1440, memoire=[],
             vu_jusqu_a=0)
    autres_noms = [a["nom"] for a in tous if a["nom"] != p["nom"]]
    autres = []
    for i, nom in enumerate(autres_noms[:19]):
        autres.append({"id": f"x_{nom.lower()}", "nom": nom, "profil": "suiveur",
                       "groupe": p["groupe"] if i < 5 else "ailleurs", "porte": False,
                       "categorie": "aucun_sens", "minutes_porte": 0, "memoire": []})
    for a in autres[:2]:
        a["porte"] = True
    for a in autres[5:5 + n_campus - 3]:
        a["porte"] = True
    monde = Monde([p] + autres, config.get("perception"))
    monde.historique = [{"t_sim": T_SIM - 1440 * j, "taux_adoption": n_campus / 20} for j in (2, 1, 0)]
    if fil == "rempli":
        par_nom = {a["nom"]: a["id"] for a in autres}
        for k, (nom, texte) in enumerate(fil_reel_cache):
            monde.fil.append({"agent": par_nom.get(nom, f"x_{nom.lower()}"), "nom_auteur": nom,
                              "texte": texte, "t_sim": T_SIM - 60 + k, "portee": "campus"})
    agent = monde.agents[p["id"]]
    porteurs, pairs = monde.porteurs_du_groupe(agent)
    assert (len(porteurs), len(pairs)) == (2, 5) and len(monde.porteurs()) == n_campus
    assert monde.tendance() == "stable"
    assert len(monde.fil_visible(agent, T_SIM, limite=6)) == (6 if fil == "rempli" else 0)
    return monde, agent


def wilson(k, n, z=1.959963984540054):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fisher(a, b, c, d):
    n1, n2, k = a + b, c + d, a + c
    def pr(x): return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n1 + n2, k)
    obs = pr(a)
    return min(1.0, sum(pr(x) for x in range(max(0, k - n2), min(k, n1) + 1) if pr(x) <= obs * (1 + 1e-9)))


def analyser():
    L = [json.loads(l) for l in open(SORTIE, encoding="utf-8")]
    lignes, verdicts = [], []
    for nom in dict.fromkeys(l["agent"] for l in L):
        cases = {}
        for fil in FILS:
            for n in CAMPUS:
                c = [l for l in L if l["agent"] == nom and l["fil"] == fil and l["campus"] == n]
                v = [l for l in c if l["valide"]]
                ab = sum(1 for l in v if l["porte"] is False)
                cases[(fil, n)] = (ab, len(v), len(c) - len(v))
        prof = next(l["profil"] for l in L if l["agent"] == nom)
        variante = next(l["variante"] for l in L if l["agent"] == nom)
        taux = {k: (a / n if n else None) for k, (a, n, _) in cases.items()}
        tous = [t for t in taux.values() if t is not None]
        degenere = all(t == 0 for t in tous) or all(t == 1 for t in tous)
        pleines = [k for k in taux if taux[k] is not None]
        kmax = max(pleines, key=lambda k: taux[k]); kmin = min(pleines, key=lambda k: taux[k])
        a1, n1, _ = cases[kmax]; a2, n2, _ = cases[kmin]
        p_ext = fisher(a1, n1 - a1, a2, n2 - a2)
        valide = (not degenere) and p_ext < 0.05
        verdicts.append((nom, prof, variante, degenere, round(p_ext, 4), valide))
        for k, (a, n, inv) in cases.items():
            ic = "[{:.0%} ; {:.0%}]".format(*wilson(a, n)) if n else "aucune reponse valide"
            lignes.append(f"| {nom} ({prof}, var. {variante}) | {k[0]} | {k[1]}/20 | {a}/{n} = "
                          f"{(a / n if n else 0):.0%} | {ic} | {inv} |")
    texte = ["| Personnalite | Fil | Campus | Abandons | IC 95 % Wilson | Invalides |",
             "|---|---|---|---|---|---|"] + lignes + ["", "| Personnalite | Profil | Variante | "
             "0 % ou 100 % partout | Fisher, case la plus haute contre la plus basse | VALIDEE |",
             "|---|---|---|---|---|---|"]
    texte += [f"| {a} | {b} | {c} | {'oui' if d else 'non'} | p = {e} | {'oui' if f else 'NON'} |"
              for a, b, c, d, e, f in verdicts]
    out = "\n".join(texte)
    with open(os.path.join(ICI, "tableau.md"), "w", encoding="utf-8") as f:
        f.write(out + "\n")
    print(out)


def main(argv=None):
    global fil_reel_cache
    ap = argparse.ArgumentParser()
    ap.add_argument("--essai", action="store_true")
    ap.add_argument("--analyse", action="store_true")
    args = ap.parse_args(argv)
    if args.analyse:
        return analyser()
    choisis, tous, config = personnalites()
    fil_reel_cache = fil_reel({a["nom"] for a in choisis})
    base = Base(os.path.join(RACINE, "corpus"))
    lisible = Horloge(T_SIM).lisible()
    variantes = {p: config["personnalites"][p] for p in config["personnalites"]}
    if args.essai:
        with open(os.path.join(ICI, "prompts_exemples.txt"), "x", encoding="utf-8") as f:
            f.write("Fil rempli : " + json.dumps(fil_reel_cache, ensure_ascii=False) + "\n")
            for persona in choisis:
                d = DecideurLLM(None, "llm_grand", base=base, variante="v2")
                monde, agent = monde_pour(persona, 10, "rempli", config, tous)
                _, docs = d._recuperer(agent, T_SIM)
                consigne, _ = d._consigne(agent, monde, T_SIM, lisible, docs)
                f.write(f"\n=== {persona['nom']} ({persona['profil']}), campus 10/20, fil rempli ===\n"
                        f"{d.systeme}\n---\n{consigne}\n")
        print("ecrit : prompts_exemples.txt ;", [(a["nom"], a["profil"]) for a in choisis])
        return 0
    from ephemere.llm import ClientLLM
    with open(SORTIE, "x", encoding="utf-8") as out:
        for k in range(TIRAGES):
            client = ClientLLM("ollama", config["modeles"]["ollama"], pause=0, graine=7000 + k)
            d = DecideurLLM(client, "llm_grand", base=base, variante="v2")
            d.simultane = True
            for persona in choisis:
                for fil in FILS:
                    for n in CAMPUS:
                        monde, agent = monde_pour(persona, n, fil, config, tous)
                        r = d.decider(agent, monde, T_SIM, lisible)
                        consigne, _ = d._consigne(agent, monde, T_SIM, lisible,
                                                  r["recuperation"]["resultats"])
                        out.write(json.dumps({
                            "tirage": k, "graine_client": 7000 + k, "agent": persona["nom"],
                            "profil": persona["profil"],
                            "variante": variantes[persona["profil"]].index(persona["personnalite"]) + 1,
                            "fil": fil, "campus": n, "modele": config["modeles"]["ollama"]["llm_grand"],
                            "graine_appel": client.graine_appel(f"decision:{agent['id']}:{T_SIM}"),
                            "sha_consigne": hashlib.sha256((d.systeme + consigne).encode()).hexdigest()[:12],
                            "documents": [x["id"] for x in r["recuperation"]["resultats"]],
                            "valide": r["valide"], "porte": r["porte"] if r["valide"] else None,
                            "categorie": r["categorie"] if r["valide"] else None, "raison": r["raison"],
                            "incident": r.get("incident"),
                            "reponse_brute": r["perception"].get("reponse_brute")},
                            ensure_ascii=False) + "\n")
                        out.flush()
                        print(k, persona["nom"], fil, n, "ok" if r["valide"] else "INVALIDE",
                              r["porte"], "|", r["raison"][:60], flush=True)
    return 0


fil_reel_cache = []
if __name__ == "__main__":
    sys.exit(main())
