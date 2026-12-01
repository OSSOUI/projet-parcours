"""Test T4, dose-reponse sur la ligne campus. Protocole : resultats/PROTOCOLE_T4.md.

    python3 test_t4.py verifier     # construit les prompts, controles, AUCUN appel au modele
    python3 test_t4.py lancer       # appels Ollama, reprend la ou il s'est arrete
    python3 test_t4.py analyser     # mesures de la partie 5 du protocole

Ne modifie ni le simulateur ni les protocoles geles. Reprend de test_t1_t2.py la
reconstitution des prompts, l'etat d'Ollama et l'intervalle de Clopper-Pearson.
"""
import difflib, hashlib, json, math, os, random, sys, time

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
import test_t1_t2 as T  # noqa: E402
from ephemere.agents_llm import SYSTEME, detecter_derive  # noqa: E402

DOSSIER = os.path.join(RACINE, "resultats", "t4")
F_REP = os.path.join(DOSSIER, "reponses.jsonl")
F_ANA = os.path.join(DOSSIER, "analyse.json")

DOSES = (3, 6, 10, 14)
N_GRAINES = 6
LIGNE_ORIGINE = "- sur le campus : 3 etudiants sur 20 le portent, trop tot pour le dire"
LIGNE_DOSE = "- sur le campus : {n} etudiants sur 20 le portent, en hausse"
GROUPE_NON_NUL = ("hiba", "ayoub")      # atelier_design : 3 porteurs sur 4 pairs
PERMUTATIONS = 10000


def suiveurs():
    ev = (json.loads(l) for l in open(T.R04, encoding="utf-8"))
    pop = next(e for e in ev if e["schema"] == "population.v1")["agents"]
    return [a["id"] for a in pop if a["profil"] == "suiveur" and not a["porte"]]


def plan():
    """Prompts par (agent, dose), puis appels : 3B puis 7B ; dans chaque modele,
    graine k, puis agent, puis dose, pour que la dose ne se confonde pas avec l'ordre."""
    prompts = {}
    for ag in suiveurs():
        p04, pb1 = T.reconstituer(T.R04, ag, "J02"), T.reconstituer(T.B1, ag, "J02")
        base = p04["consigne"]
        for n in DOSES:
            prompts[(ag, n)] = {
                "consigne": base.replace(LIGNE_ORIGINE, LIGNE_DOSE.format(n=n)),
                "identique_b1": base == pb1["consigne"],
                "occurrences": base.count(LIGNE_ORIGINE),
                "controle": [p04["controle_perception_identique"], pb1["controle_perception_identique"]],
                "base": base}
    appels = []
    for taille in ("llm_petit", "llm_grand"):
        for k in range(1, N_GRAINES + 1):
            for ag in suiveurs():
                for n in DOSES:
                    appels.append({"test": "T4", "agent": ag, "dose": n, "t_sim": 1440,
                                   "taille": taille, "k": k, "cle": f"test_t4:{ag}:1440:{n}:{k}"})
    return prompts, appels


def ident(a):
    return f"T4|{a['agent']}|{a['dose']}|{a['taille']}|{a['k']}"


def verifier(_=None):
    prompts, appels = plan()
    ags = suiveurs()
    print("suiveurs non-porteurs :", len(ags), ags)
    print("prompts J02 identiques B1 / run 04 :",
          sum(prompts[(a, DOSES[0])]["identique_b1"] for a in ags), "sur", len(ags))
    print("perceptions recalculees == journal :",
          all(all(c.values()) for v in prompts.values() for c in v["controle"]))
    print("ligne campus d'origine presente exactement une fois :",
          all(v["occurrences"] == 1 for v in prompts.values()))
    seule = True
    for v in prompts.values():
        d = [l for l in difflib.ndiff(v["base"].split("\n"), v["consigne"].split("\n")) if l[:2] in ("- ", "+ ")]
        seule &= len(d) == 2 and d[0][2:] == LIGNE_ORIGINE
    print("seule la ligne campus differe du prompt d'origine :", seule)
    for a in ags:
        g = [l for l in prompts[(a, DOSES[0])]["base"].split("\n") if l.startswith("- dans ton groupe")]
        print("  ", a, "|", g[0])
    print("appels prevus :", len(appels), {t: sum(a["taille"] == t for a in appels) for t in T.MODELES})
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
            rep = client.json(SYSTEME, prompts[(a["agent"], a["dose"])]["consigne"], a["taille"], cle=a["cle"])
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


# --- analyse --------------------------------------------------------------------

def _phi_sup(z):
    """P(Z > z) pour une loi normale centree reduite."""
    return 0.5 * math.erfc(z / math.sqrt(2))


def cochran_armitage(val):
    """Test de tendance de Cochran-Armitage, scores = N, unilateral (hausse)."""
    xs, ys = [l["dose"] for l in val], [1 if l["porte"] is True else 0 for l in val]
    n = len(ys)
    if n == 0:
        return {"z": None, "p_unilateral": None, "note": "aucune reponse valide"}
    p = sum(ys) / n
    if p in (0, 1):
        return {"z": None, "p_unilateral": None, "note": "aucune variation de porte : test non defini"}
    mx = sum(xs) / n
    z = sum((x - mx) * y for x, y in zip(xs, ys)) / math.sqrt(p * (1 - p) * sum((x - mx) ** 2 for x in xs))
    return {"z": round(z, 4), "p_unilateral": round(_phi_sup(z), 4)}


def permutation_par_agent(val, graine=0):
    """Secondaire : statistique sum(N * porte), doses permutees a l'interieur de chaque agent."""
    par = {}
    for l in val:
        par.setdefault(l["agent"], []).append(l)
    obs = sum(l["dose"] * (l["porte"] is True) for l in val)
    rng, plus = random.Random(graine), 0
    for _ in range(PERMUTATIONS):
        s = 0
        for ls in par.values():
            doses = [l["dose"] for l in ls]
            rng.shuffle(doses)
            s += sum(d * (l["porte"] is True) for d, l in zip(doses, ls))
        plus += s >= obs
    return round((plus + 1) / (PERMUTATIONS + 1), 4)


def analyser(_=None):
    L = [json.loads(l) for l in open(F_REP, encoding="utf-8") if l.strip()]
    _, appels = plan()
    if {ident(a) for a in appels} - {l["id"] for l in L}:
        raise SystemExit("des appels prevus manquent : relancer `lancer`")
    res = {"ollama": sorted({l["ollama"] for l in L})}
    for t in T.MODELES:
        lt = [l for l in L if l["taille"] == t]
        val = [l for l in lt if l["incident"] is None]
        r = {"par_dose": {n: T.mesure([l for l in lt if l["dose"] == n]) for n in DOSES},
             "tendance": cochran_armitage(val),
             "secondaire_permutation_par_agent_p": permutation_par_agent(val) if val else None}
        sans = [l for l in val if l["agent"] not in GROUPE_NON_NUL]
        r["secondaire_sans_hiba_ayoub"] = {"tendance": cochran_armitage(sans),
                                           "par_dose": {n: T.mesure([l for l in lt if l["dose"] == n and
                                                                     l["agent"] not in GROUPE_NON_NUL])["part"]
                                                        for n in DOSES}}
        par_agent = {}
        for ag in suiveurs():
            par_agent[ag] = {n: T.mesure([l for l in lt if l["agent"] == ag and l["dose"] == n])["part"]
                             for n in DOSES}
        r["par_agent"] = par_agent
        r["agents_haut_sup_bas"] = sum(1 for p in par_agent.values()
                                       if None not in (p[DOSES[0]], p[DOSES[-1]]) and p[DOSES[-1]] > p[DOSES[0]])
        r["agents_haut_inf_bas"] = sum(1 for p in par_agent.values()
                                       if None not in (p[DOSES[0]], p[DOSES[-1]]) and p[DOSES[-1]] < p[DOSES[0]])
        res[t] = r
    pa, pb = res["llm_petit"]["tendance"]["p_unilateral"], res["llm_grand"]["tendance"]["p_unilateral"]
    res["H-a (3B n'augmente pas)"] = ("contredite" if pa is not None and pa < 0.05 else "non contredite")
    res["H-b (7B augmente)"] = ("appuyee" if pb is not None and pb < 0.05 else "non appuyee")
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    open(F_ANA, "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    {"verifier": verifier, "lancer": lancer, "analyser": analyser}[sys.argv[1]]()
