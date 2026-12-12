"""Rejeu complet d'un run, sans aucun appel au modele : monde, ombres, narrations, scene.

  monde        le run est resimule dans la boucle actuelle du simulateur ; chaque
               decision recoit la reponse brute enregistree (perception.v1). Le
               monde rejoue doit etre identique au journal, evenement par evenement.
  ombres       pendant ce rejeu, chaque ombre recoit une reponse DELIBEREMENT
               differente de la decision reelle (port inverse, autre sens). Si
               une ombre touchait au monde, le rejeu divergerait : il ne doit pas.
  narrations   narratrice.py --rejeu : chaque narration est recalculee et revalidee.
  scene        l'etat du campus reconstruit depuis le fichier (ce que le pont
               envoie a la scene) est compare au dernier releve du journal.

    python3 rejeu_integration.py runs/demo_x.jsonl [--json runs/demo_x.rejeu.json]

Le monde est reconstruit depuis le journal (verifier_comparabilite.rejouer_journal) :
population et moteurs de population.v1, modele social de l'en-tete, pas et releves
lus dans les dates, injections rejouees a leur instant et dans leur ordre ; ce que
le journal n'enregistre pas vient du commit de reference, pas de la copie de travail.
La comparaison porte sur tous les champs, seq compris ; seuls t_emission,
t_traitement et le nom du run sont volatils.

Limites : les conversations privees (--conversation) et le mode asynchrone ne sont
pas rejoues ; le run est alors declare non rejouable, avec la raison.
"""
import argparse
import json
import os
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

from ephemere import narration as N  # noqa: E402
from ephemere.campus import Campus  # noqa: E402
from ephemere.contrat import SENS  # noqa: E402
from ephemere.llm import extraire_json  # noqa: E402
from narratrice import emergence_du_run  # noqa: E402
from verifier_comparabilite import (VOLATILS, VOLATILS_REJEU, NonRejouable,  # noqa: E402
                                    detail_ecart, latences_du_journal, lire, projeter,
                                    rejouer_journal)

HORS_MONDE = {"run.v1", "run.v2", "population.v1", "energie.v1", "coherence.v1", "bilan.v1", "ombre.v1"}
# Champs d'un releve que la scene doit retrouver a l'identique (indicateurs.v1).
CHAMPS_RELEVE = ("taux_adoption", "repartition_sens", "sens_dominant", "part_sens_dominant",
                 "porteurs")


class Rejeu:
    """Rend la reponse enregistree au premier appel d'une cle (la decision reelle),
    et une reponse contraire aux appels suivants de la meme cle (les ombres)."""

    graine = 0

    def __init__(self, reponses, latences=None):
        self.reponses, self.vus = reponses, {}
        self.latences = latences or {}   # latence_s enregistree (P4), sinon 0.0
        self.derniere_mesure, self.dernier_brut = {}, None
        self.ombres_perturbees = 0

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        _, agent, t = cle.split(":")
        self.derniere_mesure = {"latence_s": self.latences.get((agent, int(t)), 0.0)}
        n = self.vus[cle] = self.vus.get(cle, 0) + 1
        self.dernier_brut = self.reponses.get((agent, int(t)))
        reel = None if self.dernier_brut is None else extraire_json(self.dernier_brut)
        if n == 1 or not isinstance(reel, dict):
            return reel
        self.ombres_perturbees += 1
        autres = [s for s in SENS if s != reel.get("categorie")]
        return {**reel, "porte": not reel.get("porte"), "categorie": autres[n % len(autres)]}


def monde_de(evenements, volatils=VOLATILS):
    """Evenements du monde, sans les champs `volatils`. Par defaut seq est ecarte, pour
    comparer deux runs differents (avec ou sans ombres) ; le rejeu d'un journal par
    lui-meme passe VOLATILS_REJEU, qui garde seq."""
    return [{k: v for k, v in e.items() if k not in volatils}
            for e in evenements if e["schema"] not in HORS_MONDE]


def conversations_tenues(evs):
    """Nombre de repliques et d'incidents de conversation enregistres."""
    return sum(1 for e in evs if e["schema"] == "replique.v1"
               or (e["schema"] == "incident.v1" and "conversation" in (e.get("details") or {})))


def rejouer_monde(evs):
    tete = evs[0]
    if (tete.get("conversation") or {}).get("par_jour"):
        tenues = conversations_tenues(evs)
        # Conversations activees mais jamais tenues : rien a rendre, le run se rejoue
        # sans elles. Sinon les repliques n'ont pas de reponse brute (replique.v1) :
        # le modele ne peut pas etre remplace.
        if tenues:
            return {"rejoue": False, "raison": (
                f"conversations privees : {tenues} replique(s) ou incident(s) de conversation, "
                "sans reponse brute du modele dans replique.v1 ; non rejouables sans modele")}
    client = Rejeu({(e["agent"], e["t_sim"]): e["reponse_brute"]
                    for e in evs if e["schema"] == "perception.v1"}, latences_du_journal(evs))
    try:
        rejoue, infos = rejouer_journal(evs, client, tete.get("ombres") or [],
                                        bool(tete.get("memoire_sens")))
    except NonRejouable as e:
        return {"rejoue": False, "raison": str(e)}
    attendu = monde_de(evs, VOLATILS_REJEU)
    # Champs ajoutes par P3-P6, absents d'un run anterieur : retires (liste fermee).
    obtenu = projeter(attendu, monde_de(rejoue, VOLATILS_REJEU))
    ecart = detail_ecart(attendu, obtenu)
    cles = lambda x: sorted((e["agent"], e["t_decision"], e["masque"], e["reel_porte"],
                             e["reel_categorie"]) for e in x if e["schema"] == "ombre.v1")
    ombres_journal = [e for e in evs if e["schema"] == "ombre.v1"]
    # Une ombre n'est jamais appliquee : apres chaque ombre qui differe du reel, l'etat
    # de l'agent dans le journal est celui de la decision reelle.
    differentes = sum(1 for e in ombres_journal if e["valide"] and e["reel_valide"]
                      and (e["porte"], e["categorie"]) != (e["reel_porte"], e["reel_categorie"]))
    return {"rejoue": True, "evenements_du_monde": len(attendu),
            "monde_identique": ecart is None,
            "premier_ecart": ecart, **infos,
            "memoire_sens": bool(tete.get("memoire_sens")),
            "ombres_journal": len(ombres_journal),
            "ombres_rejouees_avec_reponse_contraire": client.ombres_perturbees,
            "ombres_memes_cles_et_reel": cles(ombres_journal) == cles(rejoue),
            "ombres_du_journal_differentes_du_reel": differentes}


def rejouer_narrations(chemin_run):
    chemin_n = chemin_run[:-len(".jsonl")] + ".narration.jsonl"
    if not os.path.exists(chemin_n):
        return {"rejoue": False, "raison": "pas de fichier de narration"}
    entete, _ = N.lire_narrations(chemin_n)
    # Comme narratrice.py --rejeu : une narration faite apres le run cite l'indicateur
    # d'emergence du run, recalcule ici sans modele.
    em = emergence_du_run(chemin_run) if entete["mode"] == "post" else None
    entete, narrations, ecarts = N.rejouer(chemin_n, chemin_run, em)
    aff = [a for n in narrations for a in n["affirmations"]]
    compte = lambda t, s: sum(1 for a in aff if a["type"] in t and a["statut"] == s)
    return {"rejoue": True, "narrations": len(narrations),
            "identiques": len(narrations) - len({e[0] for e in ecarts}), "ecarts": ecarts[:20],
            "statuts": {s: sum(1 for n in narrations if n["statut"] == s)
                        for s in ("valide", "partiel", "vide", "incident")},
            "constats_verifies": compte(("observation", "mesure"), "verifiee"),
            "hypotheses_verifiees": compte(("interpretation",), "verifiee"),
            "incertitudes_verifiees": compte(("incertitude",), "verifiee"),
            "affirmations_rejetees": sum(1 for a in aff if a["statut"] == "rejetee")}


def indicateurs_scene(c):
    """Ce que la scene affiche, dans les champs d'indicateurs.v1."""
    i = c.indicateurs()
    i["porteurs"] = [a for a, x in c.agents.items() if x["porte"]]
    return i


def rejouer_scene(evs):
    """L'etat que le pont construit et envoie a la scene, depuis le seul fichier.

    A CHAQUE releve, tous les champs d'indicateurs.v1 sont compares a l'etat de la
    scene a cet instant (meme ordre des porteurs : celui de la population)."""
    c = Campus(en_direct=False)
    releves = identiques = 0
    ecart = None
    for e in evs:
        c.appliquer(dict(e), evs[0]["run"])
        if e["schema"] != "indicateurs.v1":
            continue
        releves += 1
        i = indicateurs_scene(c)
        champs = {k: {"attendu": e.get(k), "obtenu": i.get(k)}
                  for k in CHAMPS_RELEVE if e.get(k) != i.get(k)}
        if champs:
            if ecart is None:
                ecart = {"seq": e.get("seq"), "t_sim": e["t_sim"], "champs": champs}
        else:
            identiques += 1
    dernier = [e for e in evs if e["schema"] == "indicateurs.v1"][-1]
    i = indicateurs_scene(c)
    return {"evenements_appliques": c.vus, "evenements_du_journal": len(evs),
            "manquants": c.trous, "doublons": c.doublons,
            # F4 : le pont valide chaque evenement ; un rejet du journal lui-meme
            # serait un desaccord entre producteur et consommateur.
            "rejetes": c.rejets, "rejets_par_raison": dict(c.rejets_par_raison),
            "adoption_scene": i["taux_adoption"], "adoption_journal": dernier["taux_adoption"],
            "releves_compares": releves, "releves_identiques": identiques,
            "premier_releve_different": ecart,
            "identique_au_dernier_releve": all(dernier.get(k) == i.get(k) for k in CHAMPS_RELEVE),
            "identique_a_chaque_releve": releves > 0 and identiques == releves}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run")
    p.add_argument("--json")
    args = p.parse_args()
    evs = lire(args.run)
    r = {"run": os.path.basename(args.run)[:-6], "monde": rejouer_monde(evs),
         "narrations": rejouer_narrations(args.run), "scene": rejouer_scene(evs)}
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    return 0 if identique(r) else 1


def identique(r):
    """Monde, ombres, scene a chaque releve et narrations : tout doit etre identique."""
    return bool(r["monde"].get("monde_identique", False)
                and r["monde"].get("ombres_memes_cles_et_reel")
                and r["scene"]["identique_a_chaque_releve"] and r["scene"]["manquants"] == 0
                and r["scene"].get("rejetes", 0) == 0
                and (not r["narrations"]["rejoue"] or not r["narrations"]["ecarts"]))


if __name__ == "__main__":
    sys.exit(main())
