"""Tests T1 (modele) et T2 (monde). Protocole : resultats/PROTOCOLE_T1_T2.md.

    python3 test_t1_t2.py verifier     # construit les prompts, controles, AUCUN appel
    python3 test_t1_t2.py lancer       # appels Ollama, reprend la ou il s'est arrete
    python3 test_t1_t2.py analyser     # mesures de la partie 5 du protocole

Ne modifie ni le simulateur ni le protocole A/E : il importe ClientLLM, SYSTEME
et detecter_derive tels quels, et refabrique les prompts avec
documentation/comprehension/outils/reconstituer_prompt.py.
"""
import hashlib, json, math, os, sys, time, urllib.request

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "documentation", "comprehension", "outils"))
from reconstituer_prompt import reconstituer  # noqa: E402
from ephemere.agents_llm import SYSTEME, detecter_derive  # noqa: E402

B1 = os.path.join(RACINE, "runs", "explo_06_llm3b_g101.jsonl")
R04 = os.path.join(RACINE, "runs", "explo_04_llm7b_g101.jsonl")
DOSSIER = os.path.join(RACINE, "resultats", "t1_t2")
F_REP = os.path.join(DOSSIER, "reponses.jsonl")
F_ANA = os.path.join(DOSSIER, "analyse.json")

GRAINE_RUN = 101                        # graine des deux runs : la cle d'origine en derive
MODELES = {"llm_petit": "qwen2.5:3b", "llm_grand": "qwen2.5:7b"}
EMPREINTES = {"llm_petit": "357c53fb659c", "llm_grand": "845dbda0ea48"}
TEMPERATURE = 0.9
N_T1, N_T2 = 10, 20


def non_porteurs():
    ev = (json.loads(l) for l in open(R04, encoding="utf-8"))
    pop = next(e for e in ev if e["schema"] == "population.v1")["agents"]
    return [a["id"] for a in pop if not a["porte"]]


def plan():
    """La liste complete des appels, dans l'ordre : tout le 3B, puis tout le 7B."""
    prompts, appels = {}, []
    for ag in non_porteurs():
        p04, pb1 = reconstituer(R04, ag, "J02"), reconstituer(B1, ag, "J02")
        prompts[("T1", ag)] = {"consigne": p04["consigne"], "identique_b1": p04["consigne"] == pb1["consigne"],
                               "controle": [p04["controle_perception_identique"], pb1["controle_perception_identique"]]}
    for src, chemin in (("B1", B1), ("R04", R04)):
        r = reconstituer(chemin, "salma", "J03")
        prompts[("T2", src)] = {"consigne": r["consigne"], "controle": [r["controle_perception_identique"]]}
    for taille in ("llm_petit", "llm_grand"):
        for ag in non_porteurs():
            for k in range(N_T1 + 1):
                cle = f"decision:{ag}:1440" if k == 0 else f"test_t1:{ag}:1440:{k}"
                appels.append({"test": "T1", "cas": ag, "agent": ag, "t_sim": 1440, "taille": taille,
                               "k": k, "origine": k == 0, "cle": cle})
        for src in ("B1", "R04"):
            for k in range(N_T2 + 1):
                cle = "decision:salma:2880" if k == 0 else f"test_t2:salma:2880:{k}"
                appels.append({"test": "T2", "cas": src, "agent": "salma", "t_sim": 2880, "taille": taille,
                               "k": k, "origine": k == 0, "cle": cle})
    return prompts, appels


def ident(a):
    return f"{a['test']}|{a['cas']}|{a['taille']}|{a['k']}"


def etat_ollama():
    v = json.load(urllib.request.urlopen("http://localhost:11434/api/version", timeout=5))["version"]
    tags = json.load(urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5))["models"]
    dig = {m["name"]: m["digest"][:12] for m in tags}
    return v, {t: dig.get(m) for t, m in MODELES.items()}


def verifier(_=None):
    prompts, appels = plan()
    t1 = [v for k, v in prompts.items() if k[0] == "T1"]
    print("T1 : non-porteurs", len(t1), "| prompts J02 identiques B1 / run 04 :",
          sum(v["identique_b1"] for v in t1), "sur", len(t1))
    print("perceptions recalculees == journal :",
          all(all(c.values()) for v in prompts.values() for c in v["controle"]))
    print("T2 : prompts Salma J03 B1 et run 04 differents :",
          prompts[("T2", "B1")]["consigne"] != prompts[("T2", "R04")]["consigne"])
    print("appels prevus :", len(appels), {t: sum(a["taille"] == t for a in appels) for t in MODELES})
    h = hashlib.sha256(json.dumps({"|".join(k): v["consigne"] for k, v in sorted(prompts.items())},
                                  ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    print("empreinte de l'ensemble des prompts :", h)
    v, dig = etat_ollama()
    print("Ollama", v, "| empreintes", dig, "| conformes :", dig == EMPREINTES)
    return prompts, appels


def lancer(_=None):
    from ephemere.llm import ClientLLM
    prompts, appels = plan()
    v, dig = etat_ollama()
    if dig != EMPREINTES:
        raise SystemExit(f"empreintes non conformes : {dig}")
    os.makedirs(DOSSIER, exist_ok=True)
    faits = set()
    if os.path.exists(F_REP):
        faits = {json.loads(l)["id"] for l in open(F_REP, encoding="utf-8") if l.strip()}
    client = ClientLLM("ollama", MODELES, pause=0.0, temperature=TEMPERATURE, graine=GRAINE_RUN)
    reste = [a for a in appels if ident(a) not in faits]
    print(f"{len(reste)} appels a faire sur {len(appels)} (Ollama {v})", flush=True)
    with open(F_REP, "a", encoding="utf-8") as f:
        for i, a in enumerate(reste, 1):
            consigne = prompts[(a["test"], a["cas"] if a["test"] == "T2" else a["agent"])]["consigne"]
            rep = client.json(SYSTEME, consigne, a["taille"], cle=a["cle"])
            brut, mesure = client.dernier_brut, dict(client.derniere_mesure)
            nature, details = detecter_derive(rep)
            f.write(json.dumps({
                "id": ident(a), **a, "graine": mesure.get("graine"), "ollama": v,
                "empreinte": dig[a["taille"]], "temperature": TEMPERATURE,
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

def _beta_inv(q, a, b):
    def cdf(x):
        n = a + b - 1
        return sum(math.comb(n, j) * x ** j * (1 - x) ** (n - j) for j in range(a, n + 1))
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) < q else (lo, mid)
    return (lo + hi) / 2


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return None
    return [round(0.0 if k == 0 else _beta_inv(alpha / 2, k, n - k + 1), 4),
            round(1.0 if k == n else _beta_inv(1 - alpha / 2, k + 1, n - k), 4)]


def mesure(lignes):
    val = [l for l in lignes if l["incident"] is None]
    k = sum(l["porte"] is True for l in val)
    inc = {}
    for l in lignes:
        if l["incident"]:
            inc[l["incident"]] = inc.get(l["incident"], 0) + 1
    return {"appels": len(lignes), "valides": len(val), "porte_true": k,
            "part": round(k / len(val), 4) if val else None,
            "ic95_clopper_pearson": clopper_pearson(k, len(val)), "incidents": inc}


def regle(m_haut, m_bas):
    """Partie 5 du protocole : appuyee si les IC sont disjoints dans le sens predit."""
    a, b = m_haut["ic95_clopper_pearson"], m_bas["ic95_clopper_pearson"]
    if a is None or b is None:
        return "non evaluable"
    if a[0] > b[1]:
        return "appuyee"
    if b[0] > a[1]:
        return "contraire"
    return "non tranchee"


def reponse_run(chemin, agent, t):
    for l in open(chemin, encoding="utf-8"):
        e = json.loads(l)
        if e["schema"] == "perception.v1" and e["agent"] == agent and e["t_sim"] == t:
            return e["reponse_brute"]


def analyser(_=None):
    L = [json.loads(l) for l in open(F_REP, encoding="utf-8") if l.strip()]
    _, appels = plan()
    if {ident(a) for a in appels} - {l["id"] for l in L}:
        raise SystemExit("des appels prevus manquent : relancer `lancer`")
    tir = [l for l in L if not l["origine"]]
    res = {"ollama": sorted({l["ollama"] for l in L}), "T1": {}, "T2": {}, "reproduction": {}}
    for t in MODELES:
        res["T1"][t] = mesure([l for l in tir if l["test"] == "T1" and l["taille"] == t])
    res["T1"]["verdict"] = regle(res["T1"]["llm_petit"], res["T1"]["llm_grand"])
    par = {}
    for ag in non_porteurs():
        p = {t: mesure([l for l in tir if l["test"] == "T1" and l["agent"] == ag and l["taille"] == t])["part"]
             for t in MODELES}
        par[ag] = p
    res["T1"]["par_agent"] = par
    res["T1"]["agents_3B_sup_7B"] = sum(1 for p in par.values() if (p["llm_petit"] or 0) > (p["llm_grand"] or 0))
    res["T1"]["agents_egaux"] = sum(1 for p in par.values() if p["llm_petit"] == p["llm_grand"])
    res["T1"]["agents_7B_sup_3B"] = sum(1 for p in par.values() if (p["llm_grand"] or 0) > (p["llm_petit"] or 0))
    for t in MODELES:
        res["T2"][t] = {src: mesure([l for l in tir if l["test"] == "T2" and l["cas"] == src and l["taille"] == t])
                        for src in ("B1", "R04")}
        res["T2"][t]["verdict"] = regle(res["T2"][t]["B1"], res["T2"][t]["R04"])
    # Reproduction : graine d'origine, modele du run, prompt du run.
    attendus = [("T1", ag, "llm_petit", B1, ag, 1440) for ag in non_porteurs()] + \
               [("T1", ag, "llm_grand", R04, ag, 1440) for ag in non_porteurs()] + \
               [("T2", "B1", "llm_petit", B1, "salma", 2880), ("T2", "R04", "llm_grand", R04, "salma", 2880)]
    rep = []
    for test, cas, t, chemin, ag, ts in attendus:
        l = next(x for x in L if x["origine"] and x["test"] == test and x["cas"] == cas and x["taille"] == t)
        brut_run = reponse_run(chemin, ag, ts)
        rep.append({"test": test, "cas": cas, "taille": t, "texte_identique": l["reponse_brute"] == brut_run,
                    "porte_identique": l["porte"] == (json.loads(brut_run).get("porte") if brut_run else None)})
    res["reproduction"] = {"n": len(rep), "texte_identique": sum(r["texte_identique"] for r in rep),
                           "porte_identique": sum(r["porte_identique"] for r in rep), "detail": rep}
    res["origine_hors_run"] = [{"test": l["test"], "cas": l["cas"], "taille": l["taille"], "porte": l["porte"],
                                "incident": l["incident"]} for l in L if l["origine"]
                               and not any(l["test"] == a[0] and l["cas"] == a[1] and l["taille"] == a[2]
                                           for a in attendus)]
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    open(F_ANA, "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    {"verifier": verifier, "lancer": lancer, "analyser": analyser}[sys.argv[1]]()
