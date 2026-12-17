"""Mesures et tracabilite de la V2 d'Ephemere (lot 5 : 5.1 et 5.4).

5.1  resume_run : pic d'adoption, jour du pic, jour du declin, niveau final.
     Declin : premier releve apres le pic ou l'adoption est au moins
     `points` sous le pic, et y reste pendant `jours` releves consecutifs
     (defaut, config ephemere_v2.metriques : 0,20 et 3). null s'il n'y a pas
     de declin, ou si le run finit avant que la baisse ait tenu `jours` releves.
     jour = t_sim // 1440 : jour 0 = depart, jour 1 = fin du premier jour.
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
    return {"run": entete.get("run") or os.path.basename(chemin).rsplit(".jsonl", 1)[0],
            "graine": entete.get("graine"), "mode": entete.get("mode"), **r}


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


OPTIONS_HORS_CONDITION = ("graine", "nom", "kafka", "energie", "pause", "attente_max")


def options_de(args):
    """Les options de la ligne de commande, en valeurs JSON (objets internes exclus)."""
    garder = {}
    for k, v in sorted(vars(args).items()):
        if isinstance(v, (str, int, float, bool, type(None))) or (
                isinstance(v, list) and all(isinstance(x, (str, int, float)) for x in v)):
            garder[k] = v
    return garder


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
        # Le corpus par son nom de dossier : un chemin absolu separerait deux machines.
        "condition": {k: (os.path.basename(os.path.normpath(v)) if k == "corpus" and v else v)
                      for k, v in options.items() if k not in OPTIONS_HORS_CONDITION
                      and k != "config"},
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
