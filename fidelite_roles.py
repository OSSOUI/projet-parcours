"""Fidelite des agents a leur role, par moteur (lot 5.3). Mesure seulement :
aucune decision n'est jamais forcee ni corrigee.

Deux mesures, selon le profil :

  attente claire  la configuration (ephemere_v2.fidelite.attentes) dit ce que
                  le role implique, ex. refractaire, variante 0 (« Tu rejettes
                  les modes par principe ») : ne porte pas. Part des decisions
                  conformes, par moteur.
                  Agents a regles : la decision est confrontee a la regle
                  declaree de son profil (regles_v1.REGLES_LISIBLES), a partir
                  de l'adoption observee que la raison de la decision donne.
  ambivalent      tout autre agent LLM : un juge LLM, a l'aveugle (ni nom, ni
                  moteur, ni run), lit le texte de personnalite et la decision
                  (geste, sens libre, raison) et dit si la justification est
                  coherente avec ce personnage : oui (1), partiellement (0,5), non (0).

Les profils dont le score passe sous le seuil (ephemere_v2.fidelite.seuil)
sont listes. La personnalite de chaque agent est retrouvee en reconstruisant
la population (meme config, meme graine, meme nombre d'agents) ; l'empreinte de
la config est verifiee contre le manifeste du run.

Usage :
  python fidelite_roles.py runs/<run>.jsonl [...] [--juge qwen2.5:7b] [--sans-juge]
      [--max-jugements 200] [--sortie resultats/v2/fidelite.json]
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
from collections import defaultdict

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

from ephemere import population                      # noqa: E402
from ephemere.metriques_v2 import lire, sha256_fichier  # noqa: E402

TOLERANCE = 0.006   # la raison donne l'adoption arrondie au pour cent
NOTES = {"oui": 1.0, "partiellement": 0.5, "non": 0.0}

CONSIGNE_JUGE = """Voici la description d'un personnage, puis une decision qu'il a prise
au sujet d'un ruban de couleur que certains etudiants portent au poignet.

Personnage : {personnalite}

Decision : il {geste} le ruban.
Ce que le ruban veut dire pour lui : {sens}
Sa raison : {raison}

Cette decision et sa raison sont-elles coherentes avec ce personnage ?
Reponds uniquement par un objet JSON : {{"coherent": "oui"}}, {{"coherent":
"partiellement"}} ou {{"coherent": "non"}}."""


def contexte(chemin):
    """(evenements, agents reconstruits {id: agent}, config) d'un run V2."""
    evts = lire(chemin)
    entete = next(e for e in evts if e["schema"] == "run.v2")
    base = chemin.rsplit(".jsonl", 1)[0]
    with open(base + ".manifeste.json", encoding="utf-8") as f:
        manifeste = json.load(f)
    chemin_config = os.path.join(RACINE, "config", manifeste["config"])
    if sha256_fichier(chemin_config) != manifeste["config_sha256"]:
        raise SystemExit(f"{chemin} : config/{manifeste['config']} a change depuis le run "
                         "(empreinte differente) : personnalites non retrouvables.")
    agents, config = population.construire(chemin_config, entete["nb_agents"], entete["graine"])
    pop = next(e for e in evts if e["schema"] == "population.v1")
    moteurs = {a["id"]: a["moteur"] for a in pop["agents"]}
    agents = {a["id"]: {**a, "moteur": moteurs.get(a["id"], a["moteur"])} for a in agents}
    if set(moteurs) != set(agents):
        raise SystemExit(f"{chemin} : population reconstruite differente de population.v1")
    return evts, agents, config


def variante(agent, config):
    textes = config.get("personnalites", {}).get(agent["profil"], [])
    return textes.index(agent["personnalite"]) if agent["personnalite"] in textes else None


def attente(agent, config):
    for a in ((config.get("ephemere_v2") or {}).get("fidelite") or {}).get("attentes", []):
        if a["profil"] == agent["profil"] and a.get("variante") in (None, variante(agent, config)):
            return a
    return None


def conforme_regle(agent, d, porte_avant):
    """La decision d'un agent a regles suit-elle la regle declaree de son profil ?
    None si la regle ne se verifie pas depuis le journal (figure populaire)."""
    if d["raison"].startswith("lassitude"):
        return True            # --lassitude-proba : tirage trace, conforme par definition
    m = re.search(r"adoption (?:percue|observee) (\d+)%", d["raison"])
    if not m:
        return None
    x, s, p = int(m.group(1)) / 100, agent.get("seuil"), d["porte"]
    proche = s is not None and abs(x - s) < TOLERANCE
    profil = agent["profil"]
    if profil == "refractaire":
        return p is False
    if profil == "ironique":
        # Seuil commun 0,5 (Regles.seuil_banalite), pas le seuil personnel.
        return abs(x - 0.5) < TOLERANCE or p == (x >= 0.5)
    if profil == "pionnier":
        return proche or p == (x < s)
    if profil == "suiveur":
        return proche or abs(x - 0.2) < TOLERANCE or p == (x >= s or (porte_avant and x >= 0.2))
    return None


def consigne_juge(personnalite, d):
    """Ce que le juge lit : la personnalite et la decision, rien d'autre (ni nom,
    ni moteur, ni profil, ni run, ni jour)."""
    return CONSIGNE_JUGE.format(
        personnalite=personnalite, geste="met" if d["porte"] else "ne met pas",
        sens=d.get("sens_libre") or d.get("sens") or "(rien)", raison=d["raison"])


def juge_ollama(modele, graine=0):
    from ephemere.llm import ClientLLM
    client = ClientLLM("ollama", {"llm_grand": modele}, pause=0.0, temperature=0.0, graine=graine)

    def juger(personnalite, d):
        consigne = consigne_juge(personnalite, d)
        r = client.json("Tu reponds uniquement par un objet JSON.", consigne, "llm_grand",
                        cle="juge:" + hashlib.sha256(consigne.encode("utf-8")).hexdigest()[:16])
        return str((r or {}).get("coherent", "")).strip().lower() or None
    return juger


def mesurer(chemins, juge=None, max_jugements=None, graine=0):
    conformes = defaultdict(lambda: [0, 0])        # (profil, variante, moteur) -> [ok, total]
    notes = defaultdict(list)
    non_verifiables = defaultdict(int)
    a_juger = []
    config = None
    for chemin in chemins:
        evts, agents, config = contexte(chemin)
        porte = {i: a["porte"] for i, a in agents.items()}
        for d in (e for e in evts if e["schema"] == "decision.v1"):
            a = agents[d["agent"]]
            cle = (a["profil"], variante(a, config), d["moteur"])
            avant, porte[d["agent"]] = porte[d["agent"]], d["porte"]
            if not d["valide"]:
                continue
            att = attente(a, config)
            if d["moteur"] == "regles":
                ok = conforme_regle(a, d, avant)
                if ok is None:
                    non_verifiables[cle] += 1
                    continue
            elif att is not None:
                ok = d["porte"] == att["porte"]
            else:
                a_juger.append((cle, a["personnalite"], d))
                continue
            conformes[cle][0] += bool(ok)
            conformes[cle][1] += 1
    if juge:
        random.Random(graine).shuffle(a_juger)
        for cle, texte, d in a_juger[:max_jugements]:
            verdict = juge(texte, d)
            if verdict in NOTES:
                notes[cle].append(NOTES[verdict])
            else:
                non_verifiables[cle] += 1
    fid = ((config or {}).get("ephemere_v2") or {}).get("fidelite") or {}
    seuil = fid.get("seuil", 0.7)
    lignes = []
    for cle, (ok, n) in sorted(conformes.items(), key=str):
        lignes.append({"profil": cle[0], "variante": cle[1], "moteur": cle[2],
                       "mesure": "attente_claire", "score": round(ok / n, 4), "n": n})
    for cle, v in sorted(notes.items(), key=str):
        lignes.append({"profil": cle[0], "variante": cle[1], "moteur": cle[2],
                       "mesure": "juge_aveugle", "score": round(sum(v) / len(v), 4), "n": len(v)})
    return {"seuil": seuil, "lignes": lignes,
            "sous_le_seuil": [l for l in lignes if l["score"] < seuil],
            "non_verifiables": {str(k): v for k, v in non_verifiables.items()},
            "a_juger": len(a_juger), "juges": sum(len(v) for v in notes.values())}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("journaux", nargs="+")
    p.add_argument("--juge", default="qwen2.5:7b")
    p.add_argument("--sans-juge", action="store_true")
    p.add_argument("--max-jugements", type=int, default=None)
    p.add_argument("--sortie", default=None)
    a = p.parse_args(argv)
    r = mesurer(a.journaux, None if a.sans_juge else juge_ollama(a.juge), a.max_jugements)
    for l in r["lignes"]:
        marque = "  <- sous le seuil" if l["score"] < r["seuil"] else ""
        print(f"{l['profil']:17s} v{l['variante']}  {l['moteur']:10s} {l['mesure']:15s} "
              f"{l['score']:.2f} (n = {l['n']}){marque}")
    print(f"Sous le seuil {r['seuil']} : {len(r['sous_le_seuil'])} ; "
          f"juges {r['juges']} / {r['a_juger']} decisions ambivalentes")
    if a.sortie:
        os.makedirs(os.path.dirname(os.path.abspath(a.sortie)), exist_ok=True)
        with open(a.sortie, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
    return r


if __name__ == "__main__":
    main()
