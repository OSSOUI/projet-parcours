"""Lanceur de la campagne du protocole V2 (lot 9.2).

Lance les runs par graine (A1, B1, C1, puis A2, B2, C2, puis A3, B3, C3), pour qu'un
triplet termine reste comparable si la campagne s'arrete. Chaque run est un
processus `simuler.py` separe ; sa sortie console va dans `<run>.console.log`.

Avant de lancer quoi que ce soit :
  1. PREDICTIONS_V2.md : refus si un champ de prediction est vide (ou si la
     structure du fichier est cassee). Le lanceur ne remplit jamais ce fichier.
  2. Les conditions des configurations (calculees comme dans le manifeste d'un
     run) ne different que par la variable etudiee : B = A sans lassitude_proba,
     C = A avec sans_memoire. Sinon : refus.
  3. Arbre Git propre (le manifeste date le code par son commit) ; sinon refus,
     sauf --autoriser-arbre-modifie (le choix est trace dans le journal de campagne).
Avant chaque run :
  4. Les runs valides deja faits dans la campagne ont le meme commit, la meme
     empreinte de config, de corpus et de prompts que le code actuel. Sinon le
     code a change en cours de campagne : refus (nouvelle campagne, nouveau dossier).
Apres chaque run : validation (valider_run). Un run est valide seulement si :
  - son journal finit par un bilan non interrompu ;
  - son manifeste et son resume existent, et le manifeste a la condition, la
    graine et l'empreinte de config attendues ;
  - ses releves couvrent les jours 0..J et il y a des decisions chaque jour 1..J ;
  - population, descriptions libres des agents LLM : presentes ;
  - aucun evenement rejete par le contrat ; incoherences (coherence.v1) nulles ;
  - part des decisions LLM inexploitables <= validite.part_invalides_max.
Un dossier ou un fichier present ne suffit jamais.

Reprise : relancer la meme commande. Un emplacement (configuration, graine) deja
couvert par un run valide est saute. Un run existant mais invalide ou incomplet
n'est JAMAIS ecrase : il est garde, signale, et l'emplacement est relance sous un
nouveau nom (`<nom>_r2`, `_r3`...), depuis le jour 0 et avec la meme graine
(simuler.py ne reprend pas un run au milieu). Un echec est journalise et la
campagne continue avec le run suivant.

Journal de campagne : `<dossier>/campagne.jsonl` (ajout seulement) : debut,
refus, saut, debut et fin de chaque run (statut, duree, erreur, raisons).

Usage :
  .venv/bin/python lancer_campagne_v2.py [--campagne config/campagne_v2.json]
      [--predictions PREDICTIONS_V2.md] [--kafka [hote:port]] [--verifier]
      [--graines 1 2] [--autoriser-arbre-modifie]
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import simuler                                               # noqa: E402
from ephemere import metriques_v2, predictions_v2            # noqa: E402

PYTHON = sys.executable


class Refus(SystemExit):
    pass


# ------------------------------------------------------------------ campagne
def charger(chemin):
    with open(chemin, encoding="utf-8") as f:
        c = json.load(f)
    c["_chemin"] = os.path.abspath(chemin)
    return c


def chemin_absolu(c, chemin):
    return chemin if os.path.isabs(chemin) else os.path.join(RACINE, chemin)


def dossier_de(c):
    return chemin_absolu(c, c["dossier"])


def nom_de(c, cfg, graine, reprise=1):
    nom = c["nom_run"].format(configuration=cfg, graine=graine, jours=c["commun"]["jours"])
    return nom if reprise == 1 else f"{nom}_r{reprise}"


def argv_de(c, cfg, graine, nom, kafka=None):
    co = c["commun"]
    argv = ["--config", chemin_absolu(c, c["config"]), "--agents", str(co["agents"]),
            "--jours", str(co["jours"]), "--mode", c["configurations"][cfg].get("mode", co["mode"]),
            "--graine", str(graine),
            "--fournisseur", co.get("fournisseur", "ollama"), *co.get("options", []),
            *c["configurations"][cfg]["options"], "--nom", nom, "--dossier", dossier_de(c)]
    if kafka:
        argv += ["--kafka", kafka]
    return argv


def condition_attendue(c, cfg):
    args = simuler.analyser(argv_de(c, cfg, 0, "x"))
    return metriques_v2.condition_de(metriques_v2.options_de(args))


def verifier_configurations(c):
    """Les conditions ne different que par la variable etudiee. Renvoie les conditions."""
    conds = {cfg: condition_attendue(c, cfg) for cfg in c["configurations"]}
    for cfg, d in c["configurations"].items():
        ref = d.get("reference")
        if ref is None:
            continue
        ecarts = sorted(k for k in set(conds[cfg]) | set(conds[ref])
                        if conds[cfg].get(k) != conds[ref].get(k))
        if ecarts != [d["variable"]]:
            raise Refus(f"configurations {ref} et {cfg} : elles different par {ecarts}, "
                        f"et non par la seule variable etudiee ({d['variable']}).")
    return conds


MENTION_EXPLORATOIRE = ("campagne exploratoire : aucune prediction enregistree avant les runs, "
                        "1 graine")


def mention_exploratoire(graines):
    """La mention ecrite au manifeste, dans l'analyse et sur les figures."""
    n = len(graines)
    return MENTION_EXPLORATOIRE.replace("1 graine", f"{n} graine" + ("s" if n > 1 else ""))


def marquer_manifeste(dossier, nom, mention):
    """--exploratoire : ajoute la mention au manifeste du run (cle campagne_exploratoire),
    apres le run ; le reste du manifeste est inchange."""
    chemin = os.path.join(dossier, nom + ".manifeste.json")
    if not os.path.exists(chemin):
        return False
    with open(chemin, encoding="utf-8") as f:
        m = json.load(f)
    m["campagne_exploratoire"] = mention
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
    return True


def verifier_predictions(chemin):
    try:
        p = predictions_v2.lire(chemin)
    except (OSError, predictions_v2.StructureInvalide) as e:
        raise Refus(f"{chemin} : illisible ou structure invalide ({e}). Campagne refusee.")
    manquants = predictions_v2.vides(p)
    if manquants:
        raise Refus(f"{chemin} : {len(manquants)} champ(s) de prediction vide(s), dont "
                    + ", ".join(f"{cfg}/{champ}" for cfg, champ in manquants[:5])
                    + ". Les predictions se remplissent et se commitent AVANT la campagne. "
                      "Campagne refusee.")
    return p


def etat_git():
    def g(*a):
        try:
            return subprocess.run(["git", *a], cwd=RACINE, capture_output=True, text=True,
                                  check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    statut = g("status", "--porcelain", "--untracked-files=no")
    return {"commit": g("rev-parse", "HEAD"), "propre": statut == ""}


# ------------------------------------------------------------------ validite
def fichiers_de(dossier, nom):
    return [os.path.join(dossier, nom + s) for s in
            (".jsonl", ".archive.json", ".direct.jsonl", ".rejets.jsonl", ".manifeste.json",
             ".resume.json", ".console.log")]


def existe(dossier, nom):
    return any(os.path.exists(f) for f in fichiers_de(dossier, nom))


def valider_run(c, dossier, nom, cfg, graine, condition):
    """(valide, raisons, infos). Lit seulement ; ne modifie aucun fichier."""
    raisons = []
    base = os.path.join(dossier, nom)
    if not os.path.exists(base + ".jsonl"):
        return False, ["journal absent"], {}
    try:
        evts = metriques_v2.lire(base + ".jsonl")
    except (OSError, ValueError) as e:
        return False, [f"journal illisible ({e})"], {}
    jours = c["commun"]["jours"]
    entete = next((e for e in evts if e.get("schema") == "run.v2"), None)
    bilan = next((e for e in reversed(evts) if e.get("schema") == "bilan.v1"), None)
    if bilan is None:
        raisons.append("pas de bilan.v1 : run non termine")
    elif bilan.get("interrompu"):
        raisons.append("run interrompu (bilan.v1.interrompu)")
    if entete is None or entete.get("version_ephemere") != "v2":
        raisons.append("en-tete run.v2 absent ou pas un run de la V2")
    elif entete.get("graine") != graine:
        raisons.append(f"graine {entete.get('graine')} au lieu de {graine}")
    for suffixe in (".manifeste.json", ".resume.json"):
        if not os.path.exists(base + suffixe):
            raisons.append(f"{nom}{suffixe} absent")
    if os.path.exists(base + ".manifeste.json"):
        with open(base + ".manifeste.json", encoding="utf-8") as f:
            m = json.load(f)
        if m.get("condition") != condition:
            ecarts = sorted(k for k in set(m.get("condition") or {}) | set(condition)
                            if (m.get("condition") or {}).get(k) != condition.get(k))
            raisons.append(f"manifeste : condition differente de la configuration {cfg} {ecarts}")
        cfg_sha = metriques_v2.sha256_fichier(chemin_absolu(c, c["config"]))
        if m.get("config_sha256") != cfg_sha:
            raisons.append("manifeste : empreinte de config differente de la config actuelle")
        if (m.get("options") or {}).get("graine") != graine:
            raisons.append("manifeste : graine differente")
    releves = sorted({e["t_sim"] // 1440 for e in evts if e.get("schema") == "indicateurs.v1"})
    manquants = sorted(set(range(jours + 1)) - set(releves))
    if manquants:
        raisons.append(f"releves absents pour les jours {manquants[:10]}")
    dec = [e for e in evts if e.get("schema") == "decision.v1"]
    jours_dec = {-(-e["t_sim"] // 1440) for e in dec}
    sans = sorted(set(range(1, jours + 1)) - jours_dec)
    if sans:
        raisons.append(f"aucune decision les jours {sans[:10]}")
    if not any(e.get("schema") == "population.v1" for e in evts):
        raisons.append("population.v1 absente")
    llm = [e for e in dec if e.get("moteur") != "regles"]
    invalides = sum(not e.get("valide", True) for e in llm)
    part = invalides / len(llm) if llm else 0.0
    if llm and not any(e.get("sens_libre") for e in llm):
        raisons.append("aucune description libre (sens_libre) des agents LLM")
    if part > c.get("validite", {}).get("part_invalides_max", 0.10):
        raisons.append(f"decisions LLM inexploitables : {part:.1%}")
    if os.path.exists(base + ".rejets.jsonl") and os.path.getsize(base + ".rejets.jsonl") > 0:
        raisons.append("evenements rejetes par le contrat (.rejets.jsonl non vide)")
    coh = next((e for e in reversed(evts) if e.get("schema") == "coherence.v1"), None)
    if coh is not None and coh.get("violations"):
        raisons.append(f"coherence.v1 : {coh['violations']} violation(s)")
    infos = {"decisions_llm": len(llm), "invalides_llm": invalides,
             "duree_run_s": (bilan or {}).get("duree_run_s")}
    return not raisons, raisons, infos


def runs_existants(c, dossier, cfg, graine):
    """Les runs deja presents pour cet emplacement, dans l'ordre des reprises."""
    sortie, k = [], 1
    while existe(dossier, nom_de(c, cfg, graine, k)):
        sortie.append(nom_de(c, cfg, graine, k))
        k += 1
    return sortie


def verifier_meme_code(dossier, valides, git):
    """Les runs valides de la campagne et le code actuel : meme commit, meme config,
    meme corpus, memes prompts. Renvoie la liste des ecarts."""
    ecarts = []
    for nom in valides:
        with open(os.path.join(dossier, nom + ".manifeste.json"), encoding="utf-8") as f:
            m = json.load(f)
        if git["commit"] and m.get("git_commit") != git["commit"]:
            ecarts.append(f"{nom} : commit {str(m.get('git_commit'))[:8]} != actuel {git['commit'][:8]}")
    empreintes = set()
    for nom in valides:
        with open(os.path.join(dossier, nom + ".manifeste.json"), encoding="utf-8") as f:
            m = json.load(f)
        empreintes.add((m.get("config_sha256"), m.get("corpus_sha256"), m.get("prompts_sha256")))
    if len(empreintes) > 1:
        ecarts.append(f"empreintes config/corpus/prompts differentes entre runs : {len(empreintes)}")
    return ecarts


# ------------------------------------------------------------------ execution
def journaliser(dossier, **evt):
    os.makedirs(dossier, exist_ok=True)
    evt = {"t": datetime.now().isoformat(timespec="seconds"), **evt}
    with open(os.path.join(dossier, "campagne.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(evt, ensure_ascii=False) + "\n")
    print(f"[campagne] {evt['evenement']}" + "".join(
        f" {k}={v}" for k, v in evt.items() if k not in ("t", "evenement", "raisons")))
    for r in evt.get("raisons", []) or []:
        print(f"           - {r}")


def executer_processus(argv, journal_console):
    """Un run dans un processus simuler.py separe. Renvoie le code de sortie."""
    with open(journal_console, "x", encoding="utf-8") as f:
        p = subprocess.run([PYTHON, os.path.join(RACINE, "simuler.py"), *argv], cwd=RACINE,
                           stdout=f, stderr=subprocess.STDOUT)
    return p.returncode


def plan(c, graines=None):
    return [(cfg, g) for g in (graines or c["graines"]) for cfg in c["configurations"]]


def lancer(c, chemin_predictions, kafka=None, graines=None, autoriser_arbre_modifie=False,
           verifier_seulement=False, executer=executer_processus, exploratoire=False,
           pas_apres=None, maintenant=datetime.now, accepter_code_different=False):
    """La campagne. Renvoie {(cfg, graine): nom du run valide ou None}.

    exploratoire : PREDICTIONS_V2.md peut etre vide (il n'est ni lu pour refuser ni
    rempli) ; la mention exploratoire va au journal de campagne et au manifeste de
    chaque run. pas_apres (datetime.time) : un run qui n'a pas demarre a cette heure
    n'est pas lance (journalise « non_lance »)."""
    dossier = dossier_de(c)
    mention = mention_exploratoire(graines or c["graines"]) if exploratoire else None
    if not exploratoire:
        verifier_predictions(chemin_predictions)
    conds = verifier_configurations(c)
    git = etat_git()
    if not git["propre"] and not autoriser_arbre_modifie:
        raise Refus("arbre Git modifie (fichiers suivis) : le commit du manifeste ne "
                    "decrirait pas le code. Commitez, ou --autoriser-arbre-modifie.")
    if verifier_seulement:
        print("Verifications passees : " + ("campagne exploratoire, predictions non exigees"
              if exploratoire else "predictions remplies") + ", configurations comparables.")
        for cfg, g in plan(c, graines):
            noms = runs_existants(c, dossier, cfg, g)
            etats = [(n, valider_run(c, dossier, n, cfg, g, conds[cfg])[0]) for n in noms]
            print(f"  {cfg}{g} : " + (", ".join(f"{n} {'valide' if v else 'INVALIDE'}"
                                                for n, v in etats) or "a lancer"))
        return {}
    journaliser(dossier, evenement="debut_campagne", campagne=c["_chemin"],
                commit=git["commit"], arbre_propre=git["propre"],
                autoriser_arbre_modifie=autoriser_arbre_modifie, kafka=kafka,
                graines=graines or c["graines"], exploratoire=mention,
                pas_apres=pas_apres.strftime("%H:%M") if pas_apres else None)
    resultat = {}
    for cfg, g in plan(c, graines):
        noms = runs_existants(c, dossier, cfg, g)
        valide = None
        for n in noms:
            ok, raisons, _ = valider_run(c, dossier, n, cfg, g, conds[cfg])
            if ok:
                valide = n
                break
            journaliser(dossier, evenement="run_invalide_conserve", configuration=cfg,
                        graine=g, run=n, raisons=raisons)
        if valide:
            if mention:
                with open(os.path.join(dossier, valide + ".manifeste.json"), encoding="utf-8") as f:
                    if "campagne_exploratoire" not in json.load(f):
                        marquer_manifeste(dossier, valide, mention)
            journaliser(dossier, evenement="saut", configuration=cfg, graine=g, run=valide,
                        cause="deja termine et valide")
            resultat[(cfg, g)] = valide
            continue
        deja = [v for v in resultat.values() if v]
        ecarts = verifier_meme_code(dossier, deja, git)
        if ecarts and accepter_code_different:
            journaliser(dossier, evenement="code_different_accepte", configuration=cfg,
                        graine=g, commit=git["commit"], raisons=ecarts)
            ecarts = []
        if ecarts:
            journaliser(dossier, evenement="refus", cause="code ou config change en cours "
                        "de campagne", raisons=ecarts)
            raise Refus("Le code ou la config a change depuis les runs valides de la campagne : "
                        + "; ".join(ecarts) + ". Nouvelle campagne dans un nouveau dossier.")
        if pas_apres and maintenant().time() > pas_apres:
            journaliser(dossier, evenement="non_lance", configuration=cfg, graine=g,
                        cause=f"pas demarre a {pas_apres.strftime('%H:%M')}")
            resultat[(cfg, g)] = None
            continue
        nom = nom_de(c, cfg, g, len(noms) + 1)
        argv = argv_de(c, cfg, g, nom, kafka)
        journaliser(dossier, evenement="debut_run", configuration=cfg, graine=g, run=nom,
                    reprise=len(noms) + 1, commande="simuler.py " + " ".join(argv))
        t0 = time.time()
        erreur = None
        try:
            code = executer(argv, os.path.join(dossier, nom + ".console.log"))
        except KeyboardInterrupt:
            journaliser(dossier, evenement="interruption", configuration=cfg, graine=g,
                        run=nom, duree_s=round(time.time() - t0, 1))
            raise
        except Exception as e:          # noqa: BLE001 : un echec ne doit pas arreter la campagne
            code, erreur = None, f"{type(e).__name__}: {e}"
        duree = round(time.time() - t0, 1)
        if mention:
            marquer_manifeste(dossier, nom, mention)
        ok, raisons, infos = valider_run(c, dossier, nom, cfg, g, conds[cfg])
        if code not in (0, None) and erreur is None:
            erreur = f"code de sortie {code} (voir {nom}.console.log)"
        statut = "valide" if ok and erreur is None else ("echec" if erreur else "invalide")
        journaliser(dossier, evenement="fin_run", configuration=cfg, graine=g, run=nom,
                    statut=statut, duree_s=duree, erreur=erreur, raisons=raisons, **infos)
        resultat[(cfg, g)] = nom if statut == "valide" else None
    faits = sum(1 for v in resultat.values() if v)
    journaliser(dossier, evenement="fin_campagne", runs_valides=faits, emplacements=len(resultat))
    return resultat


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--campagne", default=os.path.join(RACINE, "config", "campagne_v2.json"))
    p.add_argument("--predictions", default=os.path.join(RACINE, "PREDICTIONS_V2.md"))
    p.add_argument("--kafka", nargs="?", const="localhost:9092", default=None,
                   help="publie chaque run sur Kafka (suivi dans Godot), comme simuler.py --kafka")
    p.add_argument("--graines", nargs="+", type=int, default=None,
                   help="sous-ensemble des graines de la campagne (defaut : toutes)")
    p.add_argument("--verifier", action="store_true",
                   help="verifie predictions, configurations et runs existants, sans rien lancer")
    p.add_argument("--autoriser-arbre-modifie", action="store_true")
    p.add_argument("--exploratoire", action="store_true",
                   help="campagne exploratoire : demarre avec PREDICTIONS_V2.md vide (sans le "
                        "remplir) ; la mention va au manifeste, a l'analyse et aux figures")
    p.add_argument("--accepter-code-different", action="store_true",
                   help="lance quand meme si le code a change depuis les runs valides de la "
                        "campagne ; l'ecart est journalise (code_different_accepte)")
    p.add_argument("--pas-apres", default=None, metavar="HH:MM",
                   help="ne demarre aucun run apres cette heure (les suivants sont journalises "
                        "non_lance)")
    a = p.parse_args(argv)
    c = charger(a.campagne)
    if a.graines and not set(a.graines) <= set(c["graines"]):
        raise Refus(f"graines {a.graines} hors de la campagne {c['graines']}")
    pas_apres = datetime.strptime(a.pas_apres, "%H:%M").time() if a.pas_apres else None
    r = lancer(c, a.predictions, a.kafka, a.graines, a.autoriser_arbre_modifie, a.verifier,
               exploratoire=a.exploratoire, pas_apres=pas_apres,
               accepter_code_different=a.accepter_code_different)
    if r:
        print("\nRuns valides : " + ", ".join(f"{cfg}{g}={n}" for (cfg, g), n in r.items() if n))
        manquants = [f"{cfg}{g}" for (cfg, g), n in r.items() if not n]
        if manquants:
            print("Emplacements sans run valide : " + ", ".join(manquants)
                  + " (relancer la meme commande pour reprendre)")


if __name__ == "__main__":
    main()
