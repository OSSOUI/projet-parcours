"""Comparabilite des paires A/E : le code actuel refait-il les runs de reference gelés ?

Chaque run de reference est rejoue dans la boucle actuelle du simulateur avec un
client qui rend, pour chaque decision, la reponse brute que le modele avait
donnee (perception.v1, champ reponse_brute). Si le monde rejoue est identique
evenement par evenement au run gele, alors tout ce qui differe entre A et E vient
des reponses du modele, et non du code.

Trois rejeux par run, sans aucun appel au modele :
  1. configuration du run (ses ombres)       -> monde et perceptions identiques
  2. plus l'ombre sans_souvenirs             -> monde identique (une ombre ne touche pas au monde)
  3. variante --memoire-sens                 -> monde identique ; les prompts ne different
                                                que par la ligne du sens de la veille

    python3 verifier_comparabilite.py runs/exp_reference_llm_reference_0[1-5].jsonl

Reconstruction d'un run (P0, partagee avec rejeu_integration.py) : tout ce que le
journal enregistre fait foi. La population vient de population.v1 (identite,
profil, groupe, port initial, MOTEUR), le modele social de l'en-tete, le pas et
l'intervalle des releves des dates du journal, les injections de injection.v1.
Ce que le journal n'enregistre pas (seuils, cadences, personnalites, poids de
perception, corpus) est lu dans la reference REFERENCE, jamais dans la copie de
travail : une config modifiee sur le disque ne change pas le rejeu. La reference
est archivee dans references/ref-phase1/ (reference_figee.py), ce qui rend le
rejeu possible depuis un clone neuf, sans le tag local ni git. Toute
contradiction entre cette reconstruction et le journal rend le run NonRejouable,
avec sa cause.
"""
import argparse
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import types

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import reference_figee  # noqa: E402
import simuler  # noqa: E402
from ephemere import commandes as cmd  # noqa: E402
from ephemere import population  # noqa: E402
from ephemere.agents_llm import DecideurLLM  # noqa: E402
from ephemere.contrat import modele_social  # noqa: E402
from ephemere.horloge import Horloge  # noqa: E402
from ephemere.journal import Journal  # noqa: E402
from ephemere.llm import extraire_json  # noqa: E402
from ephemere.monde import Monde  # noqa: E402
from ephemere.rag import Base  # noqa: E402
from ephemere.regles_v1 import Regles  # noqa: E402

# Champs ecartes quand on compare deux runs DIFFERENTS (avec et sans ombres, variante) :
# seq y differe legitimement, puisque les ombres ajoutent des evenements.
VOLATILS = {"t_emission", "t_traitement", "run", "seq"}
# Champs reellement volatils quand on rejoue un journal par lui-meme : l'heure reelle
# d'ecriture et de traitement, et le nom du run rejoue. seq, lui, doit etre identique.
VOLATILS_REJEU = {"t_emission", "t_traitement", "run"}
LIGNE_SENS = re.compile(r" ; pour toi, le ruban voulait alors dire : [^\n]*")
HORS_MONDE = {"run.v1", "run.v2", "population.v1", "energie.v1", "coherence.v1", "bilan.v1",
              "ombre.v1"}
# Commit dont on lit config et corpus pour les traits que le journal n'enregistre pas.
REFERENCE = "ref-phase1"

# Champs que les producteurs ecrivent depuis P3-P6 (champs facultatifs du contrat
# 1.11.0). Un run anterieur ne les porte pas : son rejeu par le code actuel les
# ajoute, et ils sont retires de l'evenement rejoue quand l'evenement d'origine
# ne les a pas (projeter). Liste fermee : tout autre champ en plus reste un ecart.
NOUVEAUX_CHAMPS = {
    "decision.v1": {"t_decision", "t_effet", "latence_s", "reflexion_min", "reponse_brute"},
    "perception.v1": {"t_decision"},
    "recuperation.v1": {"t_decision"},
    "publication.v1": {"t_decision"},
    "incident.v1": {"t_decision"},
    "ombre.v1": {"latence_s", "reponse_brute"},
    "replique.v1": {"latence_s", "reponse_brute"},
    "injection.v1": {"commande_id", "t_reception_reel", "statut", "t_demande_reel",
                     "t_sim_scene"},
    "run.v2": {"parametres", "archive"},
}
# Textes par defaut que commandes.appliquer recopie dans les details depuis P5 : retires
# du rejeu seulement si l'injection d'origine ne les a pas ET si la valeur est ce defaut.
DETAILS_PAR_DEFAUT = {("message", "texte"): cmd.TEXTE_MESSAGE,
                      ("message", "auteur"): cmd.AUTEUR_MESSAGE,
                      ("relais_massif", "texte"): cmd.TEXTE_RELAIS,
                      ("tendance_rivale", "texte"): cmd.TEXTE_RIVALE}


def projeter(attendu, obtenu):
    """obtenu ramene, evenement par evenement, aux champs que l'original pouvait porter.

    Seuls les NOUVEAUX_CHAMPS absents de l'evenement d'origine de meme rang et de
    meme schema sont retires, et les DETAILS_PAR_DEFAUT d'une injection. Un run
    produit apres P3-P6 porte ces champs : rien n'en est retire, tout est compare."""
    sortie = []
    for i, y in enumerate(obtenu):
        x = attendu[i] if i < len(attendu) else None
        if x is None or x.get("schema") != y.get("schema"):
            sortie.append(y)
            continue
        nouveaux = NOUVEAUX_CHAMPS.get(y["schema"], ())
        y = {k: v for k, v in y.items() if k in x or k not in nouveaux}
        if y["schema"] == "injection.v1" and isinstance(y.get("details"), dict) \
                and isinstance(x.get("details"), dict):
            y["details"] = {k: v for k, v in y["details"].items()
                            if k in x["details"]
                            or DETAILS_PAR_DEFAUT.get((y.get("nature"), k), object()) != v}
        sortie.append(y)
    return sortie
CHAMPS_POPULATION = ("id", "nom", "profil", "groupe", "porte")


class NonRejouable(Exception):
    """Le journal ne permet pas de rejouer le run fidelement ; le message dit pourquoi."""


class Rejeu:
    """Client qui rend la reponse enregistree pour la cle (agent, instant).

    latences : (agent, t_decision) -> latence_s de decision.v1, pour un run qui
    l'enregistre (P4) ; 0.0 sinon, comme avant."""

    graine = 0   # une graine est presente : le decideur passe la cle de l'appel

    def __init__(self, reponses, latences=None):
        self.reponses, self.consignes = reponses, []
        self.latences = latences or {}
        self.derniere_mesure, self.dernier_brut = {}, None

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        self.consignes.append((cle, consigne))
        _, agent, t = cle.split(":")
        self.derniere_mesure = {"latence_s": self.latences.get((agent, int(t)), 0.0)}
        self.dernier_brut = self.reponses.get((agent, int(t)))
        return None if self.dernier_brut is None else extraire_json(self.dernier_brut)


def lire(chemin):
    """Les evenements d'un journal. Avant le contrat 1.9.0, seq n'etait pas ecrit : il
    vaut alors le numero de ligne (meme regle, verifiee, que journal.lire)."""
    with open(chemin, encoding="utf-8") as f:
        evs = [json.loads(l) for l in f if l.strip()]
    for i, e in enumerate(evs):
        e.setdefault("seq", i)
    return evs


def monde_de(evenements, volatils=VOLATILS):
    return [{k: v for k, v in e.items() if k not in volatils}
            for e in evenements if e["schema"] not in HORS_MONDE]


def latences_du_journal(gele):
    """(agent, t_decision) -> latence_s des decisions LLM qui l'enregistrent (P4)."""
    return {(e["agent"], e["t_decision"]): e["latence_s"] for e in gele
            if e["schema"] == "decision.v1" and e.get("latence_s") is not None
            and "t_decision" in e}


# --------------------------------------------------------------- reconstruction (P0)

def source_reference(reference=REFERENCE):
    """D'ou donnees_reference lira `reference` : l'archive figee du depot, ou git."""
    if reference_figee.existe(reference):
        return f"archive figee references/{reference} (manifeste verifie)"
    return f"git {reference}"


def donnees_reference(dossier, chemins, reference=REFERENCE):
    """Extrait `chemins` (config, corpus) de la reference `reference` dans `dossier`.

    Portabilite (E3) : l'archive figee references/<reference>/ passe en premier.
    Elle ne depend ni d'un tag local ni de l'historique git, et son manifeste est
    verifie a chaque lecture ; alteree, elle rend le run NonRejouable, sans retour a
    git (une alteration ne doit jamais etre masquee). Sans archive, le commit ou tag
    `reference` est lu dans git, comme avant."""
    if reference_figee.existe(reference):
        try:
            return reference_figee.extraire(reference, chemins, dossier)
        except reference_figee.ReferenceAlteree as e:
            raise NonRejouable(f"donnees de reference inutilisables ({e})")
    try:
        p = subprocess.run(["git", "-C", RACINE, "archive", "--format=tar", reference, *chemins],
                           capture_output=True)
    except OSError as e:   # git absent de la machine
        raise NonRejouable(f"donnees de reference introuvables ({reference} : ni archive "
                           f"figee, ni git : {e})")
    if p.returncode:
        raise NonRejouable(f"donnees de reference introuvables ({reference} : ni archive "
                           f"figee dans references/, ni dans git : "
                           f"{p.stderr.decode(errors='replace').strip()[:200]})")
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as t:
        t.extractall(dossier, filter="data")
    return dossier


def population_du_journal(gele, chemin_config):
    """Agents du run : traits tires de la config de reference avec la graine du run,
    puis identite, profil, groupe, port initial et moteur verifies ou repris de
    population.v1. --tout-grand, --meneurs-llm et --tout-regles ne changent que le
    moteur, apres la construction (simuler.fabriquer_decideurs) : le journal le dit."""
    tete = gele[0]
    pop = next((e for e in gele if e["schema"] == "population.v1"), None)
    if pop is None:
        raise NonRejouable("population : aucun evenement population.v1 dans le journal")
    agents, config = population.construire(chemin_config, tete["nb_agents"], tete["graine"])
    journal = pop["agents"]
    if [a["id"] for a in agents] != [a["id"] for a in journal]:
        raise NonRejouable("population : les agents de la config de reference (graine "
                           f"{tete['graine']}) ne sont pas ceux du journal")
    for a, j in zip(agents, journal):
        for k in CHAMPS_POPULATION:
            if a[k] != j[k]:
                raise NonRejouable(f"population : {a['id']}.{k} vaut {j[k]!r} dans le journal "
                                   f"et {a[k]!r} avec la config de reference")
        a["moteur"] = j["moteur"]
    return agents, config


def regles_du_journal(tete):
    """Moteur a regles du run : v1.1 = v1 avec la lassitude des suiveurs (simuler.py)."""
    social = modele_social(tete)
    if social not in ("v1", "v1.1"):
        raise NonRejouable(f"modele social {social!r} : ce rejeu ne couvre que v1 et v1.1")
    return Regles(lassitude_suiveurs=social == "v1.1")


def temps_du_journal(gele):
    """(pas_min, releve_min, jours) d'un run synchrone, lus dans les dates du journal.

    L'en-tete ne les enregistre pas. Les releves sont reguliers ; les decisions tombent
    sur les pas de temps (tous les agents sauf les pionnieres decident a chaque pas),
    dont le pas est le PGCD. Un journal qui ne se laisse pas lire ainsi est refuse."""
    releves = sorted({e["t_sim"] for e in gele if e["schema"] == "indicateurs.v1"})
    if len(releves) < 2 or releves[0] != 0:
        raise NonRejouable("temps : moins de deux releves, ou pas de releve initial a t=0")
    ecarts = {b - a for a, b in zip(releves, releves[1:])}
    if len(ecarts) != 1:
        raise NonRejouable(f"temps : intervalles de releve irreguliers {sorted(ecarts)}")
    releve = ecarts.pop()
    decisions = {e["t_sim"] for e in gele if e["schema"] == "decision.v1"}
    pas = math.gcd(*decisions) if decisions else releve
    if not pas or releve % pas:
        raise NonRejouable(f"temps : pas {pas} et releves tous les {releve} min incompatibles")
    if releves[-1] % simuler.MINUTES_PAR_JOUR:
        raise NonRejouable(f"temps : dernier releve a {releves[-1]} min, hors d'une fin de jour")
    return pas, releve, releves[-1] // simuler.MINUTES_PAR_JOUR


class EcouteRejouee:
    """Rend les injections du journal au pas ou elles avaient ete lues, dans leur ordre.

    Le simulateur interroge l'ecoute au debut de chaque pas (traiter_injections) : une
    injection datee T est rendue a T et nulle part ailleurs. Les details sont ceux du
    journal ; un texte absent reste absent, et commandes.appliquer y met le texte par
    defaut du code de reference, comme lors du run (les perceptions comparees le
    verifient pour tout agent LLM qui l'a lu)."""

    def __init__(self, injections, horloge):
        self.file, self.horloge, self.rendues = list(injections), horloge, 0

    def recuperer(self):
        t = self.horloge.minutes
        if self.file and self.file[0]["t_sim"] < t:
            e = self.file[0]
            raise NonRejouable(f"injection seq {e['seq']} datee {e['t_sim']} : aucun pas de "
                               "temps du rejeu ne tombe a cet instant")
        rendues = []
        while self.file and self.file[0]["t_sim"] == t:
            e = self.file.pop(0)
            # Champs de la commande enregistres depuis P5 : rendus tels quels, pour
            # que l'injection rejouee porte le meme identifiant et les memes heures.
            rendues.append({"nature": e["nature"], "details": dict(e["details"]),
                            "source": e["source"],
                            **{k: e[k] for k in ("commande_id", "t_reception_reel",
                                                 "t_demande_reel", "t_sim_scene") if k in e}})
        self.rendues += len(rendues)
        return rendues

    def verifier_fin(self):
        if self.file:
            e = self.file[0]
            raise NonRejouable(f"{len(self.file)} injection(s) jamais rejouee(s), la premiere "
                               f"seq {e['seq']} a t_sim {e['t_sim']}")


def rejouer_journal(gele, client, ombres, memoire_sens, reference=REFERENCE):
    """Resimule un run synchrone v1 enregistre, sans modele. Renvoie (evenements, infos).

    client rend les reponses enregistrees ; ombres et memoire_sens sont passes a part
    pour que verifier_run puisse rejouer des variantes. Leve NonRejouable."""
    tete = gele[0]
    if tete.get("mode") != "synchrone":
        raise NonRejouable(f"mode {tete.get('mode')!r} : seul le mode synchrone se rejoue")
    corpus = tete.get("corpus", "corpus")
    with tempfile.TemporaryDirectory() as ref:
        donnees_reference(ref, ["config", corpus], reference)
        agents, config = population_du_journal(gele, os.path.join(ref, "config", tete["config"]))
        base = Base(os.path.join(ref, corpus))
    regles = regles_du_journal(tete)
    pas, releve, jours = temps_du_journal(gele)
    moteurs = {t: DecideurLLM(client, t, base=base, memoire_sens=memoire_sens,
                              structure=bool(tete.get("sortie_structuree")),
                              definitions=tete.get("definitions") or "courtes")
               for t in {a["moteur"] for a in agents} - {"regles"}}
    for m in moteurs.values():
        m.simultane = True   # mode synchrone : C6 strict, comme simuler.fabriquer_decideurs
    decideurs = {a["id"]: moteurs.get(a["moteur"], regles) for a in agents}
    args = types.SimpleNamespace(jours=jours, pas_min=pas, releve_min=releve,
                                 ombres=list(ombres), telemetrie=None, dialogue=None,
                                 pionnieres_simultanees=False)
    injections = [e for e in gele if e["schema"] == "injection.v1"]
    with tempfile.TemporaryDirectory() as d:
        with Journal(d, "rejeu", Horloge(0)) as j:
            # Meme schema d'en-tete que le run (run.v1 ou run.v2) : un run.v2 recopie
            # d'un run.v1 serait rejete et decalerait tous les seq.
            j.ecrire(tete["schema"], **{k: v for k, v in tete.items()
                                        if k not in VOLATILS | {"schema", "t_sim", "t_sim_lisible"}})
            j.ecrire("population.v1", resume=population.resume(agents), agents=[
                {k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")}
                for a in agents])
            ecoute = EcouteRejouee(injections, j.horloge)
            with contextlib.redirect_stdout(io.StringIO()):   # le simulateur affiche chaque pas
                simuler.tourner_synchrone(Monde(agents, config.get("perception")), decideurs, j,
                                          j.horloge, args, ecoute)
            ecoute.verifier_fin()
            chemin, rejets = j.chemin, j.nb_rejets
        evenements = lire(chemin)
    if rejets:
        raise NonRejouable(f"{rejets} evenement(s) du rejeu refuses par le contrat")
    infos = {"pas_min": pas, "releve_min": releve, "jours": jours,
             "lassitude_suiveurs": regles.lassitude_suiveurs,
             "moteurs": {m: sum(a["moteur"] == m for a in agents)
                         for m in sorted({a["moteur"] for a in agents})},
             "injections_rejouees": ecoute.rendues,
             "injections_texte_du_code": sum(
                 1 for e in injections if e["nature"] in ("relais_massif", "tendance_rivale")
                 and "texte" not in e["details"])}
    return evenements, infos


def detail_ecart(attendu, obtenu):
    """Premier evenement qui differe : rang, seq, schema, t_sim et, champ par champ, les
    valeurs attendues et obtenues. None si les deux suites sont identiques."""
    for i, (x, y) in enumerate(zip(attendu, obtenu)):
        if x != y:
            return {"rang": i, "seq": x.get("seq"), "schema": x.get("schema"),
                    "t_sim": x.get("t_sim"), "agent": x.get("agent"),
                    "champs": {k: {"attendu": x.get(k), "obtenu": y.get(k)}
                               for k in sorted(set(x) | set(y)) if x.get(k) != y.get(k)}}
    if len(attendu) != len(obtenu):
        n = min(len(attendu), len(obtenu))
        reste = (attendu if len(attendu) > n else obtenu)[n]
        return {"rang": n, "longueur": {"attendu": len(attendu), "obtenu": len(obtenu)},
                "premier_en_trop": {k: reste.get(k) for k in ("seq", "schema", "t_sim", "agent")},
                "du_cote": "attendu" if len(attendu) > n else "obtenu"}
    return None


def rejouer(gele, ombres, memoire_sens):
    tete = gele[0]
    reponses = {(e["agent"], e["t_sim"]): e["reponse_brute"]
                for e in gele if e["schema"] == "perception.v1"}
    client = Rejeu(reponses, latences_du_journal(gele))
    evenements, _ = rejouer_journal(gele, client, ombres, memoire_sens)
    return evenements, client


def premier_ecart(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i, x, y
    return (min(len(a), len(b)), None, None) if len(a) != len(b) else None


def sans_sens_affiche(evenements):
    out = []
    for e in evenements:
        if e["schema"] == "perception.v1":
            e = dict(e, souvenirs=[{k: v for k, v in s.items() if k != "sens_affiche"}
                                   for s in e["souvenirs"]])
        out.append(e)
    return out


def verifier_run(chemin):
    gele = lire(chemin)
    tete = gele[0]
    attendu = monde_de(gele)
    ombres = tete.get("ombres") or []
    res = {"run": os.path.basename(chemin), "graine": tete["graine"],
           "evenements_du_monde": len(attendu),
           "decisions_llm": sum(e["schema"] == "perception.v1" for e in gele)}

    # Meme configuration que le run : seq compris, seuls les champs reellement volatils
    # sont ecartes. Les deux rejeux suivants ajoutent ou retirent des ombres, donc des
    # evenements : seq y differe legitimement (VOLATILS).
    obtenu, c_ref = rejouer(gele, ombres, False)
    a_rejeu = monde_de(gele, VOLATILS_REJEU)
    ecart = detail_ecart(a_rejeu, projeter(a_rejeu, monde_de(obtenu, VOLATILS_REJEU)))
    res["identique_configuration_du_run"] = ecart is None
    if ecart:
        res["ecart"] = ecart

    obtenu, _ = rejouer(gele, list(ombres) + ["sans_souvenirs"], False)
    res["identique_avec_sans_souvenirs"] = premier_ecart(
        attendu, projeter(attendu, monde_de(obtenu))) is None

    obtenu, c_var = rejouer(gele, [], True)
    m = projeter(attendu, monde_de(obtenu))
    res["monde_identique_variante"] = (premier_ecart(attendu, sans_sens_affiche(m)) is None)
    # Prompts reels (decisions, pas les ombres) : la variante n'ajoute que la ligne du sens.
    reels_ref = [c for k, c in c_ref.consignes][::1 + len(ombres)]
    reels_var = [c for k, c in c_var.consignes]
    nettoyes = [LIGNE_SENS.sub("", c) for c in reels_var]
    res["prompts_variante_moins_ligne_sens_identiques"] = nettoyes == reels_ref
    res["prompts_variante_avec_sens"] = sum(1 for c in reels_var if LIGNE_SENS.search(c))
    res["prompts"] = len(reels_var)
    return res


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--json", help="ecrit le bilan dans ce fichier")
    args = p.parse_args()
    bilan = []
    for chemin in args.runs:
        r = verifier_run(chemin)
        bilan.append(r)
        ok = all(r[k] for k in ("identique_configuration_du_run", "identique_avec_sans_souvenirs",
                                "monde_identique_variante",
                                "prompts_variante_moins_ligne_sens_identiques"))
        print(f"{'ok  ' if ok else 'ECHEC'} {r['run']} (graine {r['graine']}) : "
              f"{r['evenements_du_monde']} evenements du monde, {r['decisions_llm']} decisions LLM, "
              f"sens affiche dans {r['prompts_variante_avec_sens']}/{r['prompts']} prompts de la "
              f"variante")
        if not ok:
            print("      ", {k: v for k, v in r.items() if isinstance(v, bool)}, r.get("ecart", ""))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)
    sys.exit(0 if all(all(v for v in r.values() if isinstance(v, bool)) for r in bilan) else 1)


if __name__ == "__main__":
    main()
