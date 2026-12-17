"""Rejeu complet d'un run archive (P7), sans aucun appel au modele.

Un run ecrit depuis P3 porte dans son en-tete ses parametres et son archive
(<run>.archive.json : arguments, config, corpus, prompts, etat du code). Le
rejeu reconstruit le run a partir de ces seules donnees, jamais de la copie de
travail de config/ ou corpus/ :

  config, corpus   extraits de l'archive, empreintes verifiees ;
  options          les arguments archives (pas, releves, minutes par seconde,
                   ombres, conversations, moteurs...) ;
  modele           chaque appel recoit la reponse brute enregistree et sa
                   latence : decision (decision.v1), ombres (ombre.v1, dans
                   l'ordre des masques), repliques (replique.v1) ; un echec
                   d'appel est rendu comme un echec, avec sa duree ;
  injections       rendues au meme instant ET au meme rang (seq) que dans le
                   journal, avec leur identifiant et leurs heures.

Le run est re-execute par simuler.executer_v1 dans un dossier temporaire, puis
compare evenement par evenement, seq compris. Ne sont pas compares, et le
rapport le dit : t_emission et t_traitement (heure reelle d'ecriture),
energie.v1 (mesure de la machine), et dans bilan.v1 la duree, les tokens et le
detail par taille (le journal n'enregistre pas les tokens appel par appel).

Statuts : identique ; diverge (premier ecart donne, et si le moteur actuel
n'est pas celui du run, on le dit) ; non_rejouable (cause donnee : archive
absente ou alteree, reponse manquante, run interrompu...) ; sans_archive (run
anterieur a P3 : rejeu_integration.py, chemin P0).

    python3 rejeu_complet.py runs/<run>.jsonl [--json sortie.json]
"""
import argparse
import collections
import contextlib
import io
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import simuler  # noqa: E402
from ephemere import archive  # noqa: E402
from ephemere.contrat import modele_social  # noqa: E402
from ephemere.llm import extraire_json  # noqa: E402
from verifier_comparabilite import NonRejouable, detail_ecart, lire  # noqa: E402

VOLATILS = {"t_emission", "t_traitement"}
# bilan.v1 : champs que le rejeu reconstruit ; les autres sont des mesures de la machine.
BILAN_COMPARE = ("appels", "interrompu", "incidents", "appels_ombres")
NON_COMPARES = ["t_emission", "t_traitement", "energie.v1 (mesure de la machine)",
                "bilan.v1 : duree_run_s, tokens_entree, tokens_sortie, par_taille"]


class ClientRejeu:
    """Rend, pour chaque appel au modele, la reponse et la latence enregistrees.

    Cles d'appel (agents_llm) : decision:<agent>:<t> pour la decision ET ses
    ombres, dans cet ordre (1er appel = decision, suivants = masques de
    l'en-tete) ; replique:<agent>:<autre>:<date lisible>:<n> pour une replique.
    Un appel sans reponse enregistree leve NonRejouable : rien n'est invente.
    """

    def __init__(self, evs, tete):
        self.graine = tete["graine"]
        self.temperature = tete.get("temperature")
        self._modeles = tete.get("modeles")
        self.masques = list(tete.get("ombres") or [])
        self.reponses = {}
        self.vus = collections.Counter()
        self.rendus = set()
        self.appels = 0
        self.derniere_mesure, self.dernier_brut = {}, None
        latences, echecs, echecs_repl = {}, {}, {}
        for e in evs:
            s = e["schema"]
            if s == "decision.v1" and e["moteur"] != "regles":
                latences[(e["agent"], e["t_decision"])] = e["latence_s"]
            elif s == "incident.v1" and "t_decision" in e:
                d = e.get("details") or {}
                if d.get("echec"):
                    echecs[(e["agent"], e["t_decision"])] = d["echec"]
                # Decision LLM sans decision.v1 : refusee par le contrat (V5), ou coupee
                # par la fin d'un run asynchrone. L'incident porte la latence de l'appel.
                if (e["nature"] == "evenement_non_conforme" and d.get("schema") == "decision.v1") \
                        or e["nature"] == "decision_apres_fin":
                    latences[(e["agent"], e["t_decision"])] = d.get("latence_s")
            elif s == "incident.v1" and "conversation" in (e.get("details") or {}):
                d = e["details"]
                if d.get("echec"):
                    echecs_repl[(d["conversation"], d.get("tour"))] = d["echec"]
        for e in evs:
            s = e["schema"]
            if s == "perception.v1":
                cle = (e["agent"], e["t_decision"])
                self.reponses[("decision", *cle, 0)] = (
                    e["reponse_brute"], latences.get(cle), echecs.get(cle))
            elif s == "ombre.v1":
                if e["masque"] not in self.masques:
                    raise NonRejouable(f"ombre {e['masque']} absente des masques de l'en-tete")
                rang = 1 + self.masques.index(e["masque"])
                self.reponses[("decision", e["agent"], e["t_decision"], rang)] = (
                    e["reponse_brute"], e["latence_s"],
                    "reponse_malformee" if e["incident"] == "reponse_malformee" else None)
            elif s == "replique.v1":
                self.reponses[("replique", e["agent"], e["destinataire"], e["t_sim_lisible"],
                               e["tour"] - 1)] = (
                    e["reponse_brute"], e["latence_s"],
                    echecs_repl.get((e["conversation"], e["tour"])))

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        if cle is None:
            raise NonRejouable("appel au modele sans cle : impossible de retrouver sa reponse")
        morceaux = cle.split(":")
        if morceaux[0] == "decision":
            rang = self.vus[cle]
            self.vus[cle] += 1
            k = ("decision", morceaux[1], int(morceaux[2]), rang)
        elif morceaux[0] == "replique":
            k = ("replique", morceaux[1], morceaux[2], ":".join(morceaux[3:-1]),
                 int(morceaux[-1]))
        else:
            raise NonRejouable(f"cle d'appel inconnue : {cle}")
        if k not in self.reponses:
            raise NonRejouable(f"aucune reponse enregistree pour l'appel {cle} (rang {k[-1]})")
        brut, latence, echec = self.reponses[k]
        self.rendus.add(k)
        self.derniere_mesure = {"taille": taille, "latence_s": latence}
        if echec:
            self.derniere_mesure["echec"] = echec
        self.dernier_brut = brut
        if brut is not None:
            self.appels += 1   # comme ClientLLM : une reponse HTTP recue compte un appel
        if echec or brut is None:
            return None
        return extraire_json(brut)

    def non_rendues(self):
        return sorted(set(self.reponses) - self.rendus, key=repr)

    def empreintes(self):
        return self._modeles

    def bilan(self):
        return {"appels": self.appels, "tokens_entree": 0, "tokens_sortie": 0,
                "temps_llm_s": 0.0, "temps_attente_s": 0.0, "erreurs": 0, "par_taille": {}}


class EcouteJournal:
    """Rend chaque injection du journal a son instant et a son rang (seq).

    En asynchrone, plusieurs reveils tombent a la meme minute : l'instant ne
    suffit pas, le rang de l'evenement dans le journal dit apres quel reveil
    la commande etait arrivee."""

    def __init__(self, injections):
        self.file = sorted(injections, key=lambda e: e["seq"])
        self.journal = None
        self.rendues = 0

    def lier(self, journal):
        self.journal = journal

    def recuperer(self):
        j = self.journal
        t, rang = j.horloge.minutes, j.nb_ecrits
        if self.file and (self.file[0]["t_sim"], self.file[0]["seq"]) < (t, rang):
            e = self.file[0]
            raise NonRejouable(f"injection seq {e['seq']} (t_sim {e['t_sim']}) : le rejeu est "
                               f"deja a seq {rang}, t_sim {t} sans l'avoir rencontree")
        rendues = []
        while self.file and self.file[0]["t_sim"] == t and self.file[0]["seq"] == rang + len(rendues):
            e = self.file.pop(0)
            rendues.append({k: e[k] for k in ("nature", "details", "source", "commande_id",
                                              "t_reception_reel", "t_demande_reel",
                                              "t_sim_scene") if k in e})
        self.rendues += len(rendues)
        return rendues

    def prendre_rejets(self):
        return []


def comparable(e):
    if e["schema"] == "energie.v1":
        return {k: e[k] for k in ("schema", "seq", "t_sim", "run")}
    if e["schema"] == "bilan.v1":
        return {k: e.get(k) for k in ("schema", "seq", "t_sim", "t_sim_lisible", "run")
                + BILAN_COMPARE}
    return {k: v for k, v in e.items() if k not in VOLATILS}


def sans_seuil_ajoute(evs, rejoue):
    """population.v1 rejoue sans le seuil des agents a regles si l'original ne
    l'a pas : le producteur le publie depuis le lot 1 (D2), les runs archives
    avant non. C'est le seul champ retire ; il ne change rien au monde."""
    original = next((e for e in evs if e["schema"] == "population.v1"), None)
    if original is None or any("seuil" in a for a in original.get("agents", [])):
        return rejoue
    return [{**e, "agents": [{k: v for k, v in a.items() if k != "seuil"} for a in e["agents"]]}
            if e["schema"] == "population.v1" else e for e in rejoue]


def rejets_du_simulateur(chemin):
    """Raisons des rejets du journal, hors commandes de la scene (non rejouees)."""
    if not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8") as f:
        rejets = [json.loads(l) for l in f if l.strip()]
    return [(r.get("seq_suivant"), r["raison"]) for r in rejets if r.get("origine") != "commande"]


def rejouer(chemin):
    """Rejoue un run archive. Renvoie un dict avec statut, cause et details."""
    nom = os.path.basename(chemin)[:-len(".jsonl")]
    evs = lire(chemin)
    tete = evs[0] if evs else {}
    r = {"run": nom, "evenements": len(evs), "non_compares": NON_COMPARES}
    if tete.get("schema") != "run.v2" or "archive" not in tete:
        return {**r, "statut": "sans_archive",
                "cause": "run anterieur a P3 : rejouer avec rejeu_integration.py (chemin P0)"}
    if modele_social(tete) not in ("v1", "v1.1"):
        return {**r, "statut": "non_rejouable",
                "cause": f"modele social {modele_social(tete)!r} : seul v1/v1.1 se rejoue ici"}
    bilan = evs[-1] if evs[-1]["schema"] == "bilan.v1" else None
    if bilan is None:
        return {**r, "statut": "non_rejouable", "cause": "journal sans bilan.v1 : run inacheve"}
    if bilan.get("interrompu"):
        return {**r, "statut": "non_rejouable",
                "cause": "run arrete a la main : l'instant de l'arret n'est pas rejouable"}
    dossier = os.path.dirname(os.path.abspath(chemin))
    try:
        contenu = archive.lire(dossier, tete)
    except archive.ArchiveInvalide as e:
        return {**r, "statut": "non_rejouable", "cause": f"archive : {e}"}
    r["code_identique"] = archive.code_identique(contenu)
    r["git_commit"] = contenu["code"].get("git_commit")
    try:
        client = ClientRejeu(evs, tete)
        ecoute = EcouteJournal([e for e in evs if e["schema"] == "injection.v1"])
        with tempfile.TemporaryDirectory() as d:
            chemin_config, chemin_corpus = archive.extraire(contenu, d)
            args = argparse.Namespace(**contenu["arguments"])
            args.config, args.corpus, args.nom = chemin_config, chemin_corpus, nom
            args.kafka, args.energie = None, "non"
            args.sorties_v2 = False   # V2 : ni manifeste ni resume pour un rejeu
            sortie = os.path.join(d, "rejeu")
            with contextlib.redirect_stdout(io.StringIO()):
                chemin_r = simuler.executer_v1(args, dossier=sortie, client=client,
                                               ecoute=ecoute, entete_archive=tete["archive"])
            rejoue = lire(chemin_r)
            rejets_r = rejets_du_simulateur(chemin_r[:-len(".jsonl")] + ".rejets.jsonl")
    except NonRejouable as e:
        return {**r, "statut": "non_rejouable", "cause": str(e)}
    if simuler.parametres_du_run(args) != tete.get("parametres"):
        return {**r, "statut": "non_rejouable",
                "cause": "les arguments archives ne redonnent pas les parametres de l'en-tete"}
    rejoue = sans_seuil_ajoute(evs, rejoue)
    ecart = detail_ecart([comparable(e) for e in evs], [comparable(e) for e in rejoue])
    rejets = rejets_du_simulateur(chemin[:-len(".jsonl")] + ".rejets.jsonl")
    reste = client.non_rendues()
    r.update(appels_rendus=len(client.rendus), reponses_non_redemandees=len(reste),
             injections_rendues=ecoute.rendues, evenements_rejoues=len(rejoue),
             rejets_identiques=rejets == rejets_r)
    if ecart is None and not reste and ecoute.file == [] and rejets == rejets_r:
        r["statut"] = "identique"
        return r
    r["statut"] = "diverge"
    r["premier_ecart"] = ecart
    if reste:
        r["premiere_reponse_non_redemandee"] = repr(reste[0])
    if ecoute.file:
        r["injections_non_rendues"] = len(ecoute.file)
    if rejets != rejets_r:
        r["rejets"] = {"journal": rejets[:5], "rejeu": rejets_r[:5]}
    if not r["code_identique"]:
        r["cause"] = ("le moteur actuel (simuler.py, ephemere/*.py) differe de celui du run "
                      f"(commit {r['git_commit']}) : la divergence peut venir du code")
    return r


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--json", help="ecrit les resultats dans ce fichier (creation exclusive)")
    args = p.parse_args()
    resultats = [rejouer(c) for c in args.runs]
    for r in resultats:
        print(f"{r['statut']:14s} {r['run']:36s} {r.get('cause', '')[:100]}")
        if r.get("premier_ecart"):
            print("    premier ecart :", json.dumps(r["premier_ecart"], ensure_ascii=False)[:600])
    if args.json:
        with open(args.json, "x", encoding="utf-8") as f:
            json.dump(resultats, f, ensure_ascii=False, indent=1)
    return 0 if all(r["statut"] == "identique" for r in resultats) else 1


if __name__ == "__main__":
    sys.exit(main())
