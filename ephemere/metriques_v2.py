"""Mesures et tracabilite de la V2 d'Ephemere (lot 5 : 5.1 et 5.4).

5.1  resume_run : pic d'adoption, jour du pic, jour du declin, niveau final.
     Declin : premier releve apres le pic ou l'adoption est au moins
     `points` sous le pic, et y reste pendant `jours` releves consecutifs
     (defaut, config ephemere_v2.metriques : 0,20 et 3). null s'il n'y a pas
     de declin, ou si le run finit avant que la baisse ait tenu `jours` releves.
     jour = t_sim // 1440 : jour 0 = depart, jour 1 = fin du premier jour.
7    suivi_influence : la figure populaire et un agent ordinaire temoin (tire
     avec la graine du run) : jours de port, et pour chaque adoption ou abandon,
     l'adoption du groupe et du campus au jour du changement et deux jours apres.
5.4  manifeste : commit Git, empreinte de la config, graines, options,
     empreintes des modeles Ollama, version du contrat. Ecrit a cote du journal.
"""
import hashlib
import json
import os
import subprocess

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECLIN_DEFAUT = {"points": 0.20, "jours": 3}


def regle_declin(config):
    m = ((config or {}).get("ephemere_v2") or {}).get("metriques") or {}
    return {"points": float(m.get("declin_points", DECLIN_DEFAUT["points"])),
            "jours": int(m.get("declin_jours", DECLIN_DEFAUT["jours"]))}


def lire(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def serie(evenements):
    """[(jour, taux)] des releves, dans l'ordre, un par t_sim (le dernier s'il y en a deux)."""
    par_t = {}
    for e in evenements:
        if e.get("schema") == "indicateurs.v1":
            par_t[e["t_sim"]] = e["taux_adoption"]
    return [(t // 1440, par_t[t]) for t in sorted(par_t)]


def resume_serie(points, regle=None):
    regle = regle or DECLIN_DEFAUT
    if not points:
        return {"pic": None, "jour_pic": None, "jour_declin": None, "niveau_final": None,
                "regle_declin": regle, "releves": 0}
    taux = [t for _, t in points]
    pic = max(taux)
    i_pic = taux.index(pic)
    jour_declin = None
    for i in range(i_pic + 1, len(taux) - regle["jours"] + 1):
        if all(pic - t >= regle["points"] - 1e-9 for t in taux[i:i + regle["jours"]]):
            jour_declin = points[i][0]
            break
    return {"pic": round(pic, 4), "jour_pic": points[i_pic][0], "jour_declin": jour_declin,
            "niveau_final": round(taux[-1], 4), "regle_declin": regle, "releves": len(points)}


def resume_run(chemin, regle=None):
    evts = lire(chemin)
    r = resume_serie(serie(evts), regle)
    entete = next((e for e in evts if e.get("schema") in ("run.v1", "run.v2")), {})
    sortie = {"run": entete.get("run") or os.path.basename(chemin).rsplit(".jsonl", 1)[0],
              "graine": entete.get("graine"), "mode": entete.get("mode"), **r}
    if entete.get("version_ephemere") == "v2":
        sortie["influence"] = suivi_influence(evts, entete.get("graine"))
    return sortie


# ------------------------------------------------------------------ lot 7
SUIVI_JOURS = 2
PROFILS_NON_ORDINAIRES = ("pionnier", "figure_populaire")


def porteurs_par_jour(evenements):
    """{jour: set(porteurs)} depuis les releves (indicateurs.v1) ; jour = t_sim // 1440,
    le dernier releve d'un instant s'il y en a deux."""
    par_t = {}
    for e in evenements:
        if e.get("schema") == "indicateurs.v1":
            par_t[e["t_sim"]] = set(e.get("porteurs") or [])
    return {t // 1440: p for t, p in sorted(par_t.items())}


def tirer_temoin(agents, graine):
    """L'agent ordinaire temoin : tire avec la graine du run, dans un flux dedie
    (« temoin:<graine> »), parmi les agents qui ne sont ni pionnier ni figure.
    Ce tirage a lieu apres coup, sur le journal : il ne touche aucun autre flux."""
    import random
    ordinaires = sorted(a["id"] for a in agents if a["profil"] not in PROFILS_NON_ORDINAIRES)
    return random.Random(f"temoin:{graine}").choice(ordinaires) if ordinaires else None


def _taux(porteurs, ids):
    return round(len(porteurs & ids) / len(ids), 4) if ids else None


def suivre_agent(agent, agents, porteurs, suivi=SUIVI_JOURS):
    """Jours de port d'un agent, et pour chaque adoption ou abandon (changement entre
    deux releves quotidiens consecutifs, jour j-1 -> j), l'adoption de son groupe et
    du campus au jour j (valeur initiale) et au jour j + suivi (valeur finale).

    L'agent lui-meme est exclu des deux taux : son propre geste ne doit pas compter
    comme une variation chez les autres. Jour j : le releve qui suit sa decision ; en
    synchrone, les autres ont decide au meme pas sans la voir, donc l'effet possible
    commence a j + 1. Si le run s'arrete avant j + suivi : mesure incomplete, aucune
    valeur finale ni variation."""
    aid = agent["id"]
    groupe = {a["id"] for a in agents if a["groupe"] == agent["groupe"] and a["id"] != aid}
    campus = {a["id"] for a in agents if a["id"] != aid}
    jours = sorted(porteurs)
    dernier = jours[-1] if jours else None
    evenements = []
    for prec, j in zip(jours, jours[1:]):
        avant, apres = aid in porteurs[prec], aid in porteurs[j]
        if avant == apres:
            continue
        e = {"type": "adoption" if apres else "abandon", "jour": j,
             "jour_final": j + suivi}
        complet = j + suivi in porteurs
        for nom, ids in (("groupe", groupe), ("campus", campus)):
            ini = _taux(porteurs[j], ids)
            fin = _taux(porteurs[j + suivi], ids) if complet else None
            e[nom] = {"initial": ini, "final": fin,
                      "variation": (round(fin - ini, 4)
                                    if complet and ini is not None and fin is not None else None)}
        e["complet"] = complet
        if not complet:
            e["note"] = (f"mesure incomplete : le run s'arrete au jour {dernier}, "
                         f"{dernier - j} jour(s) de suivi sur {suivi}")
        evenements.append(e)
    return {"agent": aid, "nom": agent.get("nom"), "profil": agent["profil"],
            "moteur": agent.get("moteur"), "groupe": agent["groupe"],
            "taille_groupe_hors_agent": len(groupe), "campus_hors_agent": len(campus),
            "jours_porte": [j for j in jours if aid in porteurs[j]],
            "evenements": evenements}


def suivi_influence(evenements, graine, suivi=SUIVI_JOURS):
    """Lot 7 : la figure populaire et un agent ordinaire temoin, memes mesures."""
    pop = next((e for e in evenements if e.get("schema") == "population.v1"), None)
    if pop is None:
        return None
    agents = pop["agents"]
    porteurs = porteurs_par_jour(evenements)
    figures = [a for a in agents if a["profil"] == "figure_populaire"]
    temoin = tirer_temoin(agents, graine)
    return {"suivi_jours": suivi,
            "definition": "taux d'adoption hors de l'agent suivi, releves quotidiens ; "
                          "initial = jour du changement, final = jour + suivi",
            "tirage_temoin": f"random.Random('temoin:{graine}'), parmi les profils hors "
                             f"pionnier et figure_populaire",
            "figures": [suivre_agent(a, agents, porteurs, suivi) for a in figures],
            "temoin": (suivre_agent(next(a for a in agents if a["id"] == temoin), agents,
                                    porteurs, suivi) if temoin else None)}


# ------------------------------------------------------------------ 5.4
def _git(*args):
    try:
        return subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def sha256_fichier(chemin):
    with open(chemin, "rb") as f:
        return "sha256:" + hashlib.sha256(f.read()).hexdigest()


OPTIONS_HORS_CONDITION = ("graine", "nom", "kafka", "energie", "pause", "attente_max", "dossier")


def options_de(args):
    """Les options de la ligne de commande, en valeurs JSON (objets internes exclus)."""
    garder = {}
    for k, v in sorted(vars(args).items()):
        if isinstance(v, (str, int, float, bool, type(None))) or (
                isinstance(v, list) and all(isinstance(x, (str, int, float)) for x in v)):
            garder[k] = v
    return garder


def condition_de(options):
    """La condition d'un run : ses options, hors graine, nom, sorties et config (dont
    l'empreinte est comparee a part). Le corpus par son nom de dossier : un chemin
    absolu separerait deux machines."""
    # "injection" n'entre dans la condition que si le run en programme une : les runs
    # anterieurs a l'option (manifestes sans cette cle) restent comparables.
    return {k: (os.path.basename(os.path.normpath(v)) if k == "corpus" and v else v)
            for k, v in options.items() if k not in OPTIONS_HORS_CONDITION and k != "config"
            and not (k == "injection" and not v)}


def manifeste(args, entete, chemin_config):
    """Le manifeste d'un run (5.4), depuis ses arguments et son en-tete run.v2."""
    options = options_de(args)
    archive = entete.get("archive") or {}
    return {
        "run": entete.get("run"),
        "git_commit": archive.get("git_commit") or _git("rev-parse", "HEAD"),
        "git_propre": archive.get("git_propre"),
        "branche": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "config": os.path.basename(chemin_config),
        "config_sha256": sha256_fichier(chemin_config),
        "corpus_sha256": archive.get("corpus"),
        "prompts_sha256": archive.get("prompts"),
        "empreinte_prompt": entete.get("empreinte_prompt"),
        "graines": {"run": args.graine,
                    "llm": "sha256(f'{graine}:{cle}')[:8] par appel" if entete.get("graine_llm")
                    else None,
                    "flux_dedies": ["personnalites:<graine>", "contacts:<graine>:<agent>:<jour>",
                                    "bruit:<graine>:<agent>:<t_sim>",
                                    "lassitude:<graine>:<agent>:<t_sim>"]},
        "options": options,
        "condition": condition_de(options),
        "modeles": entete.get("modeles"),
        "temperature": entete.get("temperature"),
        "version_contrat": entete.get("version_contrat"),
        "version_ephemere": entete.get("version_ephemere"),
        "modele_social": entete.get("modele_social"),
    }


def ecrire_sorties_v2(chemin_journal, args, chemin_config, config):
    """Ecrit <run>.manifeste.json et <run>.resume.json a cote du journal d'un run V2."""
    evts = lire(chemin_journal)
    entete = next(e for e in evts if e.get("schema") == "run.v2")
    base = chemin_journal.rsplit(".jsonl", 1)[0]
    m = manifeste(args, entete, chemin_config)
    r = {**resume_run(chemin_journal, regle_declin(config)), "condition": m["condition"],
         "config_sha256": m["config_sha256"]}
    for suffixe, contenu in ((".manifeste.json", m), (".resume.json", r)):
        with open(base + suffixe, "x", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False, indent=2)
    return base + ".manifeste.json", base + ".resume.json"
