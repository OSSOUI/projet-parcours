"""Test T5, dose-reponse sur la ligne du groupe. Protocole : resultats/PROTOCOLE_T5.md.

    python3 test_t5.py verifier     # construit les prompts, controles, AUCUN appel au modele
    python3 test_t5.py lancer       # appels Ollama, reprend la ou il s'est arrete
    python3 test_t5.py analyser     # mesures de la partie 5 du protocole

Reprend de test_t1_t2.py la reconstitution des prompts, l'etat d'Ollama et
Clopper-Pearson, et de test_t4.py le test de tendance et la permutation par agent.
"""
import difflib, hashlib, json, os, sys, time

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
import test_t1_t2 as T  # noqa: E402
import test_t4 as T4  # noqa: E402
from ephemere import population  # noqa: E402
from ephemere.agents_llm import SYSTEME, detecter_derive  # noqa: E402

DOSSIER = os.path.join(RACINE, "resultats", "t5")
F_REP = os.path.join(DOSSIER, "reponses.jsonl")
F_ANA = os.path.join(DOSSIER, "analyse.json")

AGENTS = ("lina", "zakaria", "aya", "omar")
# niveau -> (fonction nombre de porteurs parmi les pairs, campus affiche)
NIVEAUX = {0: (lambda n: 0, 3), 1: (lambda n: (n + 1) // 2, 10), 2: (lambda n: n, 14)}
N_GRAINES = 6
LIGNE_CAMPUS = "- sur le campus : {n} etudiants sur 20 le portent, en hausse"
CAMPUS_ORIGINE = "- sur le campus : 3 etudiants sur 20 le portent, trop tot pour le dire"


def pairs_de(ag):
    h = json.loads(open(T.R04, encoding="utf-8").readline())
    agents, _ = population.construire(os.path.join(RACINE, "config", h["config"]), h["nb_agents"], h["graine"])
    a = next(x for x in agents if x["id"] == ag)
    return a["groupe"], [p["nom"] for p in agents if p["groupe"] == a["groupe"] and p["id"] != ag]


def ligne_groupe(groupe, pairs, k):
    noms = pairs[:k]
    return (f"- dans ton groupe ({groupe}) : {k} personne(s) sur {len(pairs)} le portent"
            + (" : " + ", ".join(noms) if noms else ""))


def plan():
    prompts, appels = {}, []
    for ag in AGENTS:
        p04, pb1 = T.reconstituer(T.R04, ag, "J02"), T.reconstituer(T.B1, ag, "J02")
        base = p04["consigne"]
        groupe, pairs = pairs_de(ag)
        g0 = ligne_groupe(groupe, pairs, 0)
        for niv, (f, campus) in NIVEAUX.items():
            k = f(len(pairs))
            c = base.replace(g0, ligne_groupe(groupe, pairs, k)).replace(
                CAMPUS_ORIGINE, LIGNE_CAMPUS.format(n=campus))
            prompts[(ag, niv)] = {"consigne": c, "base": base, "k": k, "pairs": len(pairs), "campus": campus,
                                  "identique_b1": base == pb1["consigne"],
                                  "occurrences": (base.count(g0), base.count(CAMPUS_ORIGINE)),
                                  "controle": [p04["controle_perception_identique"],
                                               pb1["controle_perception_identique"]]}
    for taille in ("llm_petit", "llm_grand"):
        for k in range(1, N_GRAINES + 1):
            for ag in AGENTS:
                for niv in NIVEAUX:
                    appels.append({"test": "T5", "agent": ag, "niveau": niv, "t_sim": 1440, "taille": taille,
                                   "k": k, "origine": False, "cle": f"test_t5:{ag}:1440:{niv}:{k}"})
    # Controle de reproduction : les 10 suiveurs de T4, prompt et graine d'origine, modele du run.
    for taille, chemin in (("llm_petit", T.B1), ("llm_grand", T.R04)):
        for ag in T4.suiveurs():
            appels.append({"test": "R", "agent": ag, "niveau": None, "t_sim": 1440, "taille": taille,
                           "k": 0, "origine": True, "cle": f"decision:{ag}:1440",
                           "run": os.path.basename(chemin)})
    return prompts, appels


def ident(a):
    return f"{a['test']}|{a['agent']}|{a['niveau']}|{a['taille']}|{a['k']}"


def consigne_de(a, prompts):
    if a["origine"]:
        chemin = T.B1 if a["taille"] == "llm_petit" else T.R04
        return T.reconstituer(chemin, a["agent"], "J02")["consigne"]
    return prompts[(a["agent"], a["niveau"])]["consigne"]


def verifier(_=None):
    prompts, appels = plan()
    print("prompts J02 identiques B1 / run 04 :",
          sum(prompts[(a, 0)]["identique_b1"] for a in AGENTS), "sur", len(AGENTS))
    print("perceptions recalculees == journal :",
          all(all(c.values()) for v in prompts.values() for c in v["controle"]))
    print("lignes groupe et campus d'origine presentes une fois :",
          all(v["occurrences"] == (1, 1) for v in prompts.values()))
    ok_diff, ok_coh = True, True
    for (ag, niv), v in sorted(prompts.items()):
        d = [l for l in difflib.ndiff(v["base"].split("\n"), v["consigne"].split("\n")) if l[:2] in ("- ", "+ ")]
        ok_diff &= len(d) == (2 if niv == 0 else 4)
        # coherence : porteurs du campus >= porteurs du groupe ; non-porteurs >= agent + pairs sans ruban
        ok_coh &= v["k"] <= v["campus"] <= 20 - 1 - (v["pairs"] - v["k"])
        lignes = [l for l in v["consigne"].split("\n") if l.startswith("- dans ton groupe") or l.startswith("- sur le campus")]
        print(f"   {ag:8s} niveau {niv} | {lignes[0]} | {lignes[1]}")
    print("seules les lignes groupe et campus different :", ok_diff)
    print("campus coherent avec le groupe :", ok_coh)
    t4 = T4.plan()[0]
    print("niveau 0 identique au prompt T4 N = 3 :",
          all(prompts[(a, 0)]["consigne"] == t4[(a, 3)]["consigne"] for a in AGENTS))
    print("appels prevus :", len(appels), "dont controle de reproduction :", sum(a["origine"] for a in appels),
          {t: sum(a["taille"] == t for a in appels) for t in T.MODELES})
    h = hashlib.sha256(json.dumps({f"{a}|{n}": v["consigne"] for (a, n), v in sorted(prompts.items())},
                                  ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    print("empreinte de l'ensemble des prompts :", h)
    v, dig = T.etat_ollama()
    print("Ollama", v, "| empreintes", dig, "| conformes :", dig == T.EMPREINTES)


def lancer(_=None):
    from ephemere.llm import ClientLLM
    prompts, appels = plan()
    v, dig = T.etat_ollama()
    if dig != T.EMPREINTES:
        raise SystemExit(f"empreintes non conformes : {dig}")
    os.makedirs(DOSSIER, exist_ok=True)
    faits = set()
    if os.path.exists(F_REP):
        faits = {json.loads(l)["id"] for l in open(F_REP, encoding="utf-8") if l.strip()}
    client = ClientLLM("ollama", T.MODELES, pause=0.0, temperature=T.TEMPERATURE, graine=T.GRAINE_RUN)
    reste = [a for a in appels if ident(a) not in faits]
    print(f"{len(reste)} appels a faire sur {len(appels)} (Ollama {v})", flush=True)
    with open(F_REP, "a", encoding="utf-8") as f:
        for i, a in enumerate(reste, 1):
            rep = client.json(SYSTEME, consigne_de(a, prompts), a["taille"], cle=a["cle"])
            brut, mesure = client.dernier_brut, dict(client.derniere_mesure)
            nature, details = detecter_derive(rep)
            f.write(json.dumps({
                "id": ident(a), **a, "graine": mesure.get("graine"), "ollama": v,
                "empreinte": dig[a["taille"]], "temperature": T.TEMPERATURE,
                "reponse_brute": brut, "porte": rep.get("porte") if isinstance(rep, dict) else None,
                "categorie": rep.get("categorie") if isinstance(rep, dict) else None,
                "incident": nature, "details": details,
                "tokens_entree": mesure.get("tokens_entree"), "latence_s": mesure.get("latence_s"),
                "t_reel": time.strftime("%Y-%m-%dT%H:%M:%S")}, ensure_ascii=False) + "\n")
            f.flush()
            if i % 20 == 0:
                print(f"  {i}/{len(reste)}", flush=True)
    print("termine", flush=True)


def analyser(_=None):
    L = [json.loads(l) for l in open(F_REP, encoding="utf-8") if l.strip()]
    _, appels = plan()
    if {ident(a) for a in appels} - {l["id"] for l in L}:
        raise SystemExit("des appels prevus manquent : relancer `lancer`")
    res = {"ollama": sorted({l["ollama"] for l in L})}
    tirages = [dict(l, dose=l["niveau"]) for l in L if not l["origine"]]   # dose = niveau 0, 1, 2
    for t in T.MODELES:
        lt = [l for l in tirages if l["taille"] == t]
        val = [l for l in lt if l["incident"] is None]
        r = {"par_niveau": {n: T.mesure([l for l in lt if l["niveau"] == n]) for n in NIVEAUX},
             "tendance": T4.cochran_armitage(val),
             "secondaire_permutation_par_agent_p": T4.permutation_par_agent(val) if val else None,
             "par_agent": {ag: {n: T.mesure([l for l in lt if l["agent"] == ag and l["niveau"] == n])["part"]
                                for n in NIVEAUX} for ag in AGENTS}}
        res[t] = r
    p7 = res["llm_grand"]["tendance"]["p_unilateral"]
    res["H-c (7B augmente avec le groupe)"] = "appuyee" if p7 is not None and p7 < 0.05 else "non appuyee"
    rep = []
    for l in L:
        if l["origine"]:
            chemin = T.B1 if l["taille"] == "llm_petit" else T.R04
            brut_run = T.reponse_run(chemin, l["agent"], 1440)
            rep.append({"agent": l["agent"], "taille": l["taille"],
                        "texte_identique": l["reponse_brute"] == brut_run,
                        "porte_identique": l["porte"] == (json.loads(brut_run).get("porte") if brut_run else None)})
    res["reproduction"] = {"n": len(rep), "texte_identique": sum(r["texte_identique"] for r in rep),
                           "porte_identique": sum(r["porte_identique"] for r in rep), "detail": rep}
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    open(F_ANA, "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    {"verifier": verifier, "lancer": lancer, "analyser": analyser}[sys.argv[1]]()
