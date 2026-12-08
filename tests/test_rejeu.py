"""Rejeu fidele aux runs existants (P0) : population, modele social, temps, injections, comparaison.

Aucun appel au modele : un client factice deterministe joue les agents LLM, puis le
rejeu rend ses reponses enregistrees. Les runs sont ecrits dans un dossier temporaire,
jamais dans runs/.

    python3 tests/test_rejeu.py
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import types

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import rejeu_integration as R  # noqa: E402
import simuler  # noqa: E402
import verifier_comparabilite as V  # noqa: E402
from ephemere import population  # noqa: E402
from ephemere.agents_llm import DecideurLLM  # noqa: E402
from ephemere.contrat import SENS, VERSION_CONTRAT  # noqa: E402
from ephemere.horloge import Horloge  # noqa: E402
from ephemere.journal import Journal  # noqa: E402
from ephemere.monde import Monde  # noqa: E402
from ephemere.rag import Base  # noqa: E402
from ephemere.regles_v1 import Regles  # noqa: E402

JOUR = simuler.MINUTES_PAR_JOUR
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  {'ok  ' if condition else 'ECHEC'} {nom}")
    if not condition:
        echecs.append(nom)
        if detail != "":
            print(f"        {str(detail)[:600]}")


def leve(fonction, *args):
    try:
        fonction(*args)
    except V.NonRejouable as e:
        return str(e)
    return None


class Factice:
    """Client LLM deterministe : la reponse ne depend que de la cle de l'appel."""

    graine = 1

    def __init__(self):
        self.derniere_mesure, self.dernier_brut = {}, None

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        h = int(hashlib.sha256(cle.encode()).hexdigest(), 16)
        sens = sorted(SENS)[h % len(SENS)]
        rep = {"porte": bool(h % 3), "categorie": sens, "sens": f"pour moi, {SENS[sens]}",
               "raison": "je regarde autour de moi", "destinataire": "",
               "publication": "le ruban, encore" if h % 4 == 0 else ""}
        self.derniere_mesure = {"latence_s": 1.0}
        self.dernier_brut = json.dumps(rep, ensure_ascii=False)
        return rep


class Ecoute:
    """Injections livrees a des instants donnes, comme le topic des commandes."""

    def __init__(self, par_instant, horloge):
        self.par_instant, self.horloge = par_instant, horloge

    def recuperer(self):
        return [dict(c) for c in self.par_instant.pop(self.horloge.minutes, [])]


def meneurs(agents):
    """Ce que fait --meneurs-llm (simuler.fabriquer_decideurs), apres la construction."""
    for a in agents:
        a["moteur"] = "llm_grand" if a["profil"] in ("pionnier", "figure_populaire") else "regles"


def produire_run(dossier, ref, n, graine, jours, social, moteurs=None, injections=None):
    """Un run synchrone ecrit par la vraie boucle du simulateur, agents LLM factices."""
    agents, config = population.construire(os.path.join(ref, "config", "tessaline.json"), n, graine)
    if moteurs:
        moteurs(agents)
    base = Base(os.path.join(ref, "corpus"))
    client = Factice()
    llm = {t: DecideurLLM(client, t, base=base) for t in ("llm_grand", "llm_petit")}
    regles = Regles(lassitude_suiveurs=social == "v1.1")
    decideurs = {a["id"]: llm.get(a["moteur"], regles) for a in agents}
    nom = f"test_rejeu_{n}_{social}"
    with Journal(dossier, nom, Horloge(0)) as j:
        j.ecrire("run.v2", mode="synchrone", nb_agents=n, graine=graine, jours=jours,
                 config="tessaline.json", version_contrat=VERSION_CONTRAT, modele_social=social,
                 corpus="corpus", conversation={"par_jour": 0, "repliques": 3}, ombres=[])
        j.ecrire("population.v1", resume=population.resume(agents), agents=[
            {k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")}
            for a in agents])
        args = types.SimpleNamespace(jours=jours, pas_min=JOUR, releve_min=JOUR, ombres=[],
                                     telemetrie=None, dialogue=None, pionnieres_simultanees=False)
        ecoute = Ecoute(copy.deepcopy(injections or {}), j.horloge)
        with contextlib.redirect_stdout(io.StringIO()):
            simuler.tourner_synchrone(Monde(agents, config.get("perception")), decideurs, j,
                                      j.horloge, args, ecoute)
        chemin = j.chemin
    return chemin, agents


def ecrire(evs, dossier, nom):
    chemin = os.path.join(dossier, f"{nom}.jsonl")
    with open(chemin, "w", encoding="utf-8") as f:
        for e in evs:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return chemin


with tempfile.TemporaryDirectory() as ref, tempfile.TemporaryDirectory() as d:
    V.donnees_reference(ref, ["config", "corpus"])
    config_ref = os.path.join(ref, "config", "tessaline.json")

    print("1. Population reconstruite depuis population.v1 (moteurs compris)")
    agents, _ = population.construire(config_ref, 20, 100)
    for etiquette, transformer, attendu in (
            ("--tout-grand", lambda ags: [a.update(moteur="llm_grand") for a in ags],
             lambda a: "llm_grand"),
            ("--meneurs-llm", meneurs,
             lambda a: "llm_grand" if a["profil"] in ("pionnier", "figure_populaire") else "regles"),
            ("--tout-regles", lambda ags: [a.update(moteur="regles") for a in ags],
             lambda a: "regles")):
        modifies = copy.deepcopy(agents)
        transformer(modifies)
        gele = [{"schema": "run.v2", "nb_agents": 20, "graine": 100},
                {"schema": "population.v1", "agents": [
                    {k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")}
                    for a in modifies]}]
        reconstruits, _ = V.population_du_journal(gele, config_ref)
        verifier(f"{etiquette} : chaque agent reprend le moteur du journal",
                 all(a["moteur"] == attendu(a) for a in reconstruits))
    defaut, _ = population.construire(config_ref, 20, 100)
    verifier("la population par defaut a bien des moteurs differents de --tout-grand "
             "(le test ci-dessus n'est pas trivial)",
             any(a["moteur"] != "llm_grand" for a in defaut))
    pop = [{k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")} for a in agents]
    autre_groupe = copy.deepcopy(pop)
    autre_groupe[3]["groupe"] = "groupe_inexistant"
    raison = leve(V.population_du_journal, [{"schema": "run.v2", "nb_agents": 20, "graine": 100},
                                            {"schema": "population.v1", "agents": autre_groupe}],
                  config_ref)
    verifier("un groupe contredit par le journal rend le run non rejouable, avec la cause",
             raison is not None and "groupe" in raison, raison)
    raison = leve(V.population_du_journal, [{"schema": "run.v2", "nb_agents": 20, "graine": 101},
                                            {"schema": "population.v1", "agents": pop}], config_ref)
    verifier("une autre graine (autre population) est refusee", raison is not None, raison)
    raison = leve(V.population_du_journal, [{"schema": "run.v2", "nb_agents": 20, "graine": 100}],
                  config_ref)
    verifier("sans population.v1, le run est refuse", raison is not None, raison)

    print("\n2. Modele social de l'en-tete")
    verifier("run.v1 : v1, sans lassitude",
             V.regles_du_journal({"schema": "run.v1"}).lassitude_suiveurs is False)
    verifier("run.v2 modele_social v1 : sans lassitude",
             V.regles_du_journal({"schema": "run.v2", "modele_social": "v1"}).lassitude_suiveurs
             is False)
    verifier("run.v2 modele_social v1.1 : lassitude des suiveurs",
             V.regles_du_journal({"schema": "run.v2", "modele_social": "v1.1"}).lassitude_suiveurs
             is True)
    verifier("modele v2 : refuse par ce rejeu",
             leve(V.regles_du_journal, {"schema": "run.v2", "modele_social": "v2"}) is not None)

    print("\n3. Pas de temps et releves lus dans le journal")
    def journal_temps(releves, decisions):
        return ([{"schema": "indicateurs.v1", "t_sim": t} for t in releves]
                + [{"schema": "decision.v1", "t_sim": t} for t in decisions])
    verifier("releves et decisions quotidiens : pas 1440, releve 1440, 3 jours",
             V.temps_du_journal(journal_temps([0, JOUR, 2 * JOUR, 3 * JOUR],
                                              [JOUR, 2 * JOUR, 3 * JOUR])) == (JOUR, JOUR, 3))
    verifier("decisions toutes les 12 h, releves quotidiens : pas 720",
             V.temps_du_journal(journal_temps([0, JOUR, 2 * JOUR],
                                              [720, JOUR, 2160, 2 * JOUR])) == (720, JOUR, 2))
    verifier("releves irreguliers : refuse",
             leve(V.temps_du_journal, journal_temps([0, JOUR, 3 * JOUR], [JOUR])) is not None)
    verifier("pas incompatible avec les releves : refuse",
             leve(V.temps_du_journal, journal_temps([0, JOUR, 2 * JOUR], [1000, 2000])) is not None)

    print("\n4. Injections rendues a leur instant, dans leur ordre")
    h = Horloge(0)
    injections = [{"schema": "injection.v1", "seq": 10, "t_sim": JOUR, "nature": "message",
                   "details": {"texte": "a"}, "source": "scene_godot"},
                  {"schema": "injection.v1", "seq": 11, "t_sim": JOUR, "nature": "tendance_rivale",
                   "details": {}, "source": "scene_godot"},
                  {"schema": "injection.v1", "seq": 30, "t_sim": 3 * JOUR, "nature": "cloisonnement",
                   "details": {"perception": "groupe seul"}, "source": "scene_godot"}]
    e = V.EcouteRejouee(injections, h)
    rendus = []
    for t in (JOUR, 2 * JOUR, 3 * JOUR):
        h.aller_a(t)
        rendus.append([c["nature"] for c in e.recuperer()])
    verifier("J02 : message puis tendance_rivale ; J03 : rien ; J04 : cloisonnement",
             rendus == [["message", "tendance_rivale"], [], ["cloisonnement"]], rendus)
    verifier("details repris tels quels, sans texte invente",
             injections[1]["details"] == {} and e.rendues == 3)
    e = V.EcouteRejouee(injections, Horloge(0))
    e.horloge.aller_a(2 * JOUR)
    verifier("une injection a un instant que le rejeu ne visite pas est refusee",
             leve(e.recuperer) is not None)
    e = V.EcouteRejouee(injections, Horloge(0))
    verifier("une injection jamais atteinte est signalee a la fin", leve(e.verifier_fin) is not None)

    print("\n5. Runs produits par la vraie boucle puis rejoues, sans modele")
    commandes = {2 * JOUR: [{"nature": "message", "details": {"texte": "le ruban, c'est fini"},
                             "source": "test"},
                            {"nature": "tendance_rivale", "details": {}, "source": "test"}],
                 3 * JOUR: [{"nature": "relais_massif", "details": {}, "source": "test"},
                            {"nature": "cloisonnement", "details": {}, "source": "test"}]}
    produits = {}
    for n, social, moteurs in ((12, "v1.1", meneurs), (30, "v1", None)):
        chemin, agents = produire_run(d, ref, n, 7, 5, social, moteurs, commandes)
        evs = R.lire(chemin)
        produits[n] = evs
        m = R.rejouer_monde(evs)
        s = R.rejouer_scene(evs)
        etiquette = f"{n} agents, {social}, {'meneurs-llm' if moteurs else 'moteurs de la config'}"
        verifier(f"{etiquette} : {len([x for x in evs if x['schema'] == 'injection.v1'])} "
                 f"injections dans le journal", sum(x["schema"] == "injection.v1" for x in evs) == 4)
        verifier(f"{etiquette} : monde rejoue identique, seq compris "
                 f"({m.get('evenements_du_monde')} evenements)", m.get("monde_identique"), m)
        verifier(f"{etiquette} : 4 injections rejouees, lassitude {social == 'v1.1'}",
                 m.get("injections_rejouees") == 4
                 and m.get("lassitude_suiveurs") is (social == "v1.1"), m)
        verifier(f"{etiquette} : moteurs restitues ({m.get('moteurs')})",
                 m.get("moteurs") == {k: sum(a["moteur"] == k for a in agents)
                                      for k in sorted({a["moteur"] for a in agents})})
        verifier(f"{etiquette} : scene identique a chaque releve "
                 f"({s['releves_identiques']}/{s['releves_compares']})",
                 s["identique_a_chaque_releve"], s)

    print("\n6. La comparaison detecte ce qu'elle doit detecter")
    evs = produits[12]
    # (a) un texte d'injection altere : l'evenement altere est rejoue tel quel, mais les
    # agents LLM ont lu l'original ; leurs perceptions divergent.
    altere = copy.deepcopy(evs)
    i = next(k for k, x in enumerate(altere) if x["schema"] == "injection.v1"
             and x["nature"] == "message")
    altere[i]["details"]["texte"] = "texte altere"
    m = R.rejouer_monde(R.lire(ecrire(altere, d, "altere_injection")))
    verifier("texte d'injection altere : divergence detectee",
             m.get("rejoue") and not m["monde_identique"], m.get("premier_ecart"))
    verifier("le premier ecart est sur une perception, champ messages",
             (m.get("premier_ecart") or {}).get("schema") == "perception.v1"
             and "messages" in (m.get("premier_ecart") or {}).get("champs", {}),
             m.get("premier_ecart"))
    # (b) une decision a regles alteree : ecart sur cette decision, avec les deux valeurs.
    altere = copy.deepcopy(evs)
    i = next(k for k, x in enumerate(altere) if x["schema"] == "decision.v1"
             and x["moteur"] == "regles" and x["t_sim"] == 2 * JOUR)
    origine = altere[i]["porte"]
    altere[i]["porte"] = not origine
    m = R.rejouer_monde(R.lire(ecrire(altere, d, "altere_decision")))
    ecart = m.get("premier_ecart") or {}
    verifier("decision alteree : premier ecart sur ce seq, attendu et obtenu donnes",
             ecart.get("seq") == altere[i]["seq"]
             and ecart.get("champs", {}).get("porte") == {"attendu": not origine,
                                                          "obtenu": origine}, ecart)
    # (c) seq compare : un seq decale est une divergence.
    altere = copy.deepcopy(evs)
    i = next(k for k, x in enumerate(altere) if x["schema"] == "decision.v1")
    altere[i]["seq"] += 1000
    m = R.rejouer_monde(R.lire(ecrire(altere, d, "altere_seq")))
    verifier("seq altere : divergence detectee (seq n'est plus volatil au rejeu)",
             not m.get("monde_identique") and "seq" in (m.get("premier_ecart") or {}).get("champs", {}),
             m.get("premier_ecart"))
    # (d) l'en-tete dit v1 au lieu de v1.1 : le run de 12 agents est rejoue sans
    # lassitude ; il est identique seulement si la lassitude n'a jamais joue. On verifie
    # seulement que le rejeu suit bien l'en-tete.
    altere = copy.deepcopy(evs)
    altere[0]["modele_social"] = "v1"
    m = R.rejouer_monde(R.lire(ecrire(altere, d, "altere_social")))
    verifier("en-tete v1 : le rejeu se fait sans lassitude", m.get("lassitude_suiveurs") is False, m)
    # (e) la scene : un releve altere est signale, champ par champ.
    altere = copy.deepcopy(evs)
    i = [k for k, x in enumerate(altere) if x["schema"] == "indicateurs.v1"][2]
    altere[i]["part_sens_dominant"] = 0.123
    s = R.rejouer_scene(altere)
    verifier("releve altere : la scene le signale, avec la valeur attendue et l'obtenue",
             not s["identique_a_chaque_releve"]
             and s["premier_releve_different"]["seq"] == altere[i]["seq"]
             and s["premier_releve_different"]["champs"]["part_sens_dominant"]["attendu"] == 0.123,
             s["premier_releve_different"])
    # (f) une injection deplacee hors d'un pas de temps : non rejouable, avec la cause.
    altere = copy.deepcopy(evs)
    i = next(k for k, x in enumerate(altere) if x["schema"] == "injection.v1")
    altere[i]["t_sim"] += 1
    m = R.rejouer_monde(R.lire(ecrire(altere, d, "altere_instant")))
    verifier("injection hors d'un pas de temps : run non rejouable, cause donnee",
             m.get("rejoue") is False and "injection" in m.get("raison", ""), m)

    print("\n7. Independance vis-a-vis de la copie de travail")
    lus = []
    construire = population.construire

    def espion(chemin, *a, **k):
        lus.append(os.path.realpath(chemin))
        return construire(chemin, *a, **k)

    population.construire = espion
    try:
        m = R.rejouer_monde(produits[30])
    finally:
        population.construire = construire
    copie_de_travail = os.path.realpath(os.path.join(RACINE, "config"))
    verifier("pendant un rejeu, la config n'est jamais lue dans la copie de travail",
             m.get("monde_identique") and lus
             and not any(c.startswith(copie_de_travail) for c in lus), lus)
    verifier("une reference absente rend le rejeu impossible, avec la cause",
             leve(V.donnees_reference, tempfile.mkdtemp(), ["config"], "reference_absente")
             is not None)

print("\n8. Runs reels enregistres (lus, jamais modifies)")
# Le run synthetique de la section 5 ne declenche pas la lassitude (verifie : le meme
# run rejoue sans elle reste identique). La preuve vient d'un run reel ou elle joue.
REELS = {"exp_meneurs_llm_synchrone_01": "modele v1.1 (lassitude des suiveurs)",
         "explo_04_llm7b_g101": "--tout-grand (20 agents llm_grand)",
         "exp_meneurs_llm_meneurs_01": "--meneurs-llm",
         "demo_d3_direct_llm_106": "6 injections depuis la scene"}
for nom, quoi in REELS.items():
    chemin = os.path.join(RACINE, "runs", f"{nom}.jsonl")
    if not os.path.exists(chemin):
        verifier(f"runs/{nom}.jsonl present", False)
        continue
    evs = R.lire(chemin)
    m = R.rejouer_monde(evs)
    verifier(f"{nom}, {quoi} : monde identique, seq compris", m.get("monde_identique"),
             m.get("premier_ecart") or m.get("raison"))
    if nom == "exp_meneurs_llm_synchrone_01":
        sans = copy.deepcopy(evs)
        sans[0]["modele_social"] = "v1"
        ecart = R.rejouer_monde(sans).get("premier_ecart") or {}
        verifier("le meme run rejoue SANS lassitude diverge (la lassitude joue reellement)",
                 bool(ecart) and ecart.get("schema") == "decision.v1", ecart)
    if nom == "demo_d3_direct_llm_106":
        verifier("ses 6 injections sont rejouees, 3 avec le texte par defaut du code",
                 m.get("injections_rejouees") == 6 and m.get("injections_texte_du_code") == 3, m)

print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec.")
    sys.exit(1)
print("Toutes les verifications passent.")
