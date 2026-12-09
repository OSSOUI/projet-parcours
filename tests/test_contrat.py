"""Contrat des evenements 1.11.0 : regimes, champs facultatifs, exigences 2.x, temps (P1).

Aucun appel au modele, aucun fichier ecrit dans runs/ : les runs de ce test sont
produits dans un dossier temporaire, avec un client LLM factice. La non-regression
du rejeu (P0) se verifie a cote : python3 rejeu_reference.py --verifier.

    python3 tests/test_contrat.py
"""
import contextlib
import copy
import glob
import hashlib
import io
import json
import os
import random
import sys
import tempfile
import types

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import simuler  # noqa: E402
from ephemere import boucle_v2, contrat, journal, population, population_v2  # noqa: E402
from ephemere import reseau as reseau_v2  # noqa: E402
from ephemere.agents_llm import DecideurLLM  # noqa: E402
from ephemere.contrat import SENS, regime, t_decision, verifier  # noqa: E402
from ephemere.horloge import MINUTES_PAR_JOUR as JOUR, Horloge  # noqa: E402
from ephemere.journal import Journal  # noqa: E402
from ephemere.monde import Monde  # noqa: E402
from ephemere.rag import Base  # noqa: E402
from ephemere.regles_v1 import Regles  # noqa: E402
from ephemere.regles_v2 import ReglesV2  # noqa: E402

RUNS = os.path.join(RACINE, "runs")
DEBUT = __import__("time").time()
echecs = []


def controler(nom, condition, detail=""):
    print(f"  {'ok  ' if condition else 'ECHEC'} {nom}")
    if not condition:
        echecs.append(nom)
        if detail != "":
            print(f"        {str(detail)[:600]}")


def conforme(evt, reg=None):
    """verifier() sur une copie : il convertit les entiers en float sur place."""
    return verifier(copy.deepcopy(evt), reg)


def accepte(evt, reg=None):
    return conforme(evt, reg) == (True, None)


def refuse(evt, reg=None, motif=""):
    ok, raison = conforme(evt, reg)
    return not ok and motif in (raison or "")


# ------------------------------------------------------------------ fabriques

T = 2 * JOUR
PARAMETRES = {"pas_min": JOUR, "releve_min": JOUR, "minutes_par_seconde": 5.0,
              "pionnieres_simultanees": False, "passages": 3}
ARCHIVE = {"fichier": "r.archive.json", "config": "sha256:" + "a" * 64,
           "corpus": "sha256:" + "b" * 64, "prompts": "sha256:" + "c" * 64,
           "git_commit": "8ee3ab3193fc4a774a424a0561f3bbd78218a082", "git_propre": True}


def env(schema, t=T, seq=1, **corps):
    return {"schema": schema, "run": "r", "seq": seq, "t_sim": t,
            "t_sim_lisible": f"J{t // JOUR + 1:02d} 00:00",
            "t_emission": "2026-12-08T10:00:00.000", "t_traitement": None, **corps}


def entete(version="2.0.0", social="v1", mode="synchrone", **plus):
    corps = {"mode": mode, "nb_agents": 20, "graine": 100, "jours": 5,
             "config": "tessaline.json", "version_contrat": version, "modele_social": social}
    if version.startswith("2.") and social in contrat.MODELES_V1:
        corps.update(parametres=copy.deepcopy(PARAMETRES), archive=copy.deepcopy(ARCHIVE))
    corps.update(plus)
    return env("run.v2", t=0, seq=0, **corps)


def sans(evt, *champs):
    return {k: v for k, v in evt.items() if k not in champs}


def decision(t=T, td=None, latence=3.953, reflexion=0, moteur="llm_grand", brut='{"porte": true}'):
    return env("decision.v1", t=t, agent="a1", porte=True, categorie="tendance",
               sens="pour moi, la mode", raison="je regarde", moteur=moteur, valide=True,
               t_decision=t if td is None else td, t_effet=t, latence_s=latence,
               reflexion_min=reflexion, reponse_brute=brut)


def valides(t=T):
    """Un evenement complet et valide (2.x, moteur v1, synchrone) par schema exigeant."""
    return {
        "decision.v1": decision(t),
        "perception.v1": env("perception.v1", t=t, agent="a1", moteur="llm_grand", messages=[],
                             souvenirs=[], documents=[], vue={}, reponse_brute="{}",
                             violations_c6=[], t_decision=t),
        "recuperation.v1": env("recuperation.v1", t=t, agent="a1", requete="ruban", resultats=[],
                               nb_resultats=0, corpus={"passages_demandes": 0}, t_decision=t),
        "publication.v1": env("publication.v1", t=t, agent="a1", texte="le ruban",
                              portee="campus", destinataire=None, t_decision=t),
        "ombre.v1": env("ombre.v1", t=t, agent="a1", masque="sans_social", t_decision=t,
                        porte=True, categorie="tendance", valide=True, incident=None,
                        reel_porte=True, reel_categorie="tendance", reel_valide=True,
                        latence_s=2.5, reponse_brute='{"porte": true}'),
        "replique.v1": env("replique.v1", t=t, conversation="c1", tour=2, agent="a2",
                           destinataire="a1", texte="moi aussi", categorie="ironie",
                           moteur="llm_petit", valide=True, latence_s=1.2,
                           reponse_brute='{"texte": "moi aussi"}'),
        "injection.v1": env("injection.v1", t=t, nature="message", details={"texte": "x"},
                            source="godot", commande_id="c-1",
                            t_reception_reel="2026-12-08T10:00:00.100", statut="appliquee"),
    }


R1 = regime(entete("1.11.0"))                  # contrat courant, 1.x
R1_ANCIEN = regime(entete("1.1.0"))            # ancien contrat 1.x
R2 = regime(entete())                          # 2.x, moteur v1, synchrone
R2_ASYNC = regime(entete(mode="asynchrone"))   # 2.x, moteur v1, asynchrone
R2_V2 = regime(entete(social="v2"))            # 2.x, moteur v2
TOLERANTS = (("1.x ancien", R1_ANCIEN), ("1.x courant", R1), ("aucun", None), ("2.x v2", R2_V2))


# ------------------------------------------------------------------ 1. historique

PROTEGES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "journaux_proteges.json"), encoding="utf-8"))


def controler_proteges(cle, presents):
    """Chaque fichier protege est present ; les fichiers apparus depuis sont acceptes
    (et controles comme les autres par la boucle qui suit)."""
    noms = {os.path.basename(f) for f in presents}
    manquants = sorted(set(PROTEGES[cle]) - noms)
    controler(f"{len(PROTEGES[cle])} {cle} proteges presents ({len(noms)} lus, "
              f"{len(noms - set(PROTEGES[cle]))} apparus depuis le releve)", not manquants, manquants[:5])


print("1. Les journaux et les narrations restent conformes (tests/journaux_proteges.json)")
mondes = [f for f in sorted(glob.glob(os.path.join(RUNS, "*.jsonl")))
          if os.path.basename(f).count(".") == 1]
narrations = sorted(glob.glob(os.path.join(RUNS, "*.narration.jsonl")))
n_evts, refus, regimes_lus, versions = 0, [], set(), set()
for f in mondes:
    evs = journal.lire(f)
    r = regime(evs[0])
    regimes_lus.add((r.majeure, r.strict))
    versions.add(evs[0].get("version_contrat"))
    for e in evs:
        n_evts += 1
        for reg in (r, None):
            ok, raison = verifier(e, reg)
            if not ok:
                refus.append((os.path.basename(f), e["seq"], raison))
controler_proteges("journaux", mondes)
controler(f"{n_evts} evenements conformes, avec et sans regime", not refus, refus[:3])
controler(f"tous en regime 1.x tolerant ({len(versions)} versions de contrat)",
          regimes_lus == {(1, False)}, regimes_lus)
refus_n = []
for f in narrations:
    with open(f, encoding="utf-8") as fl:
        for ligne in fl:
            ok, raison = verifier(json.loads(ligne))
            if not ok:
                refus_n.append((os.path.basename(f), raison))
controler_proteges("narrations", narrations)
controler(f"{len(narrations)} fichiers de narration conformes", not refus_n, refus_n[:3])


# ------------------------------------------------------------------ 2. regimes

print("\n2. Trois regimes : 1.x tolerant, 2.x v1 strict, 2.x v2 tolerant")
controler("1.1.0 et 1.11.0 : majeure 1, tolerant", (R1_ANCIEN.majeure, R1_ANCIEN.strict,
                                                    R1.majeure, R1.strict) == (1, False, 1, False))
controler("2.0.0 v1 et v1.1 : strict",
          R2.strict and regime(entete(social="v1.1")).strict)
controler("2.0.0 v2 : tolerant", R2_V2.majeure == 2 and not R2_V2.strict)
controler("run.v1 se lit en 1.x, modele v1",
          regime(env("run.v1", t=0, seq=0, mode="synchrone", nb_agents=20, graine=1, jours=5,
                     config="c", version_contrat="1.1.0")) == (1, "v1", "synchrone", None))
inconnu = {**valides()["decision.v1"], "humeur": "gaie"}
controler("champ inconnu refuse en 2.x v1", refuse(inconnu, R2, "champs inconnus"))
for etiquette, reg in TOLERANTS:
    controler(f"champ inconnu tolere ({etiquette})", accepte(inconnu, reg))
controler("en-tete 2.x v1 avec un champ inconnu refuse", refuse(entete(etiquetage="x"),
                                                                motif="champs inconnus"))
controler("en-tete 1.x avec un champ inconnu (etiquetage historique) accepte",
          accepte(entete("1.10.0", etiquetage="x")))
controler("en-tete 2.x v2 avec un champ inconnu accepte", accepte(entete(social="v2", x=1)))
controler("un en-tete se verifie avec son propre regime, quel que soit celui passe",
          refuse(entete(etiquetage="x"), R1) and accepte(entete("1.10.0", etiquetage="x"), R2))
v2_hist = {"cloisonne": False, "canal_public": True, "reglages": {}, "decision": {"alpha": 1}}
controler("en-tete v2 en 2.x : champs v2 declares acceptes", accepte(entete(social="v2", **v2_hist)))
controler("decision.v2.termes declare (dict ou null)",
          "termes" in contrat.FACULTATIFS["decision.v2"])


# ------------------------------------------------------------------ 3. exigences et types

print("\n3. Champs exiges absents et types incorrects")
for schema, evt in valides().items():
    controler(f"{schema} complet accepte en 2.x v1", accepte(evt, R2), conforme(evt, R2))
# La specification validee (AP3 a AP5), ecrite ici et non relue dans le contrat :
# un test qui parcourrait contrat.EXIGES_2 ne verrait pas une exigence disparaitre.
EXIGES_VALIDES = {
    "run.v2": ("parametres", "archive"),
    "decision.v1": ("t_decision", "t_effet", "latence_s", "reflexion_min", "reponse_brute"),
    "perception.v1": ("t_decision",), "recuperation.v1": ("t_decision",),
    "publication.v1": ("t_decision",),
    "ombre.v1": ("latence_s", "reponse_brute"), "replique.v1": ("latence_s", "reponse_brute"),
    "injection.v1": ("commande_id", "t_reception_reel", "statut"),
}
controler("EXIGES_2 = la specification validee", contrat.EXIGES_2 == EXIGES_VALIDES,
          contrat.EXIGES_2)
for schema, champs in EXIGES_VALIDES.items():
    base = entete() if schema == "run.v2" else valides()[schema]
    for champ in champs:
        manque = sans(base, champ)
        controler(f"{schema} sans {champ} : refuse en 2.x v1",
                  refuse(manque, R2, f"absent : {champ}"), conforme(manque, R2))
        if schema == "run.v2":
            tolere = sans(entete("1.11.0", parametres=PARAMETRES, archive=ARCHIVE), champ)
            controler(f"run.v2 sans {champ} : accepte en 1.x et en 2.x v2",
                      accepte(tolere) and accepte(sans(entete(social="v2", parametres=PARAMETRES,
                                                              archive=ARCHIVE), champ)))
        else:
            controler(f"{schema} sans {champ} : accepte en 1.x et en 2.x v2",
                      all(accepte(manque, reg) for _, reg in TOLERANTS),
                      [(e, conforme(manque, reg)) for e, reg in TOLERANTS])
controler("seq exige en 2.x v1", refuse(sans(valides()["decision.v1"], "seq"), R2, "seq"))
controler("seq toujours facultatif en 1.x", accepte(sans(valides()["decision.v1"], "seq"), R1))
FAUX = {int: ["2880", True, 1.5], str: [3, None], float: ["3.9", True], dict: [[], "x"],
        list: [{}, "x"], bool: [1, "oui"]}
nb_types = 0
for schema, table in contrat.FACULTATIFS.items():
    for champ, attendu in table.items():
        principal = attendu[0] if isinstance(attendu, tuple) else attendu
        if schema in valides():
            base = valides()[schema]
        elif schema == "run.v2":
            base = entete()
        else:
            continue
        for faux in FAUX[principal]:
            if faux is None and isinstance(attendu, tuple):
                continue
            evt = {**base, champ: faux}
            regimes = [("2.x v1", R2)] + list(TOLERANTS)
            mauvais = [e for e, reg in regimes if accepte(evt, reg)]
            nb_types += 1
            if mauvais:
                controler(f"{schema}.{champ} = {faux!r} refuse partout", False, mauvais)
controler(f"{nb_types} types incorrects refuses dans les cinq regimes",
          not any("refuse partout" in e for e in echecs))
controler("types historiques : bilan, perception, decision.v2 declares",
          contrat.FACULTATIFS["bilan.v1"] == {"appels_ombres": int}
          and "categorie_corrigee" in contrat.FACULTATIFS["perception.v1"])
controler("temperature d'en-tete : null accepte, texte refuse",
          accepte(entete(temperature=None)) and refuse(entete(temperature="0.9")))


# ------------------------------------------------------------------ 4. vrai run v2

print("\n4. Un vrai run v2 court, ecrit par le Journal en 2.0.0 : rien d'exige, rien de refuse")


def run_v2(dossier, version):
    chemin_config = os.path.join(RACINE, "config", "tessaline_v2.json")
    monde, config, graines, liens = boucle_v2.construire(chemin_config, 16, 3)
    agents = list(monde.agents.values())
    for a in agents:
        a["moteur"] = "regles"
    regles = ReglesV2(config["decision"], graines["dynamique"])
    with Journal(dossier, f"v2_{version}", Horloge(0)) as j:
        j.ecrire("run.v2", mode="synchrone", nb_agents=len(agents), graine=3, jours=3,
                 config="tessaline_v2.json", version_contrat=version, modele_social="v2",
                 cloisonne=False, canal_public=True, reglages={}, decision=config["decision"])
        j.ecrire("population.v2", resume=population.resume(agents), graines=graines,
                 agents=population_v2.decrire(agents))
        j.ecrire("reseau.v1", liens=liens, resume=reseau_v2.resume(agents, liens), cloisonne=False)
        boucle_v2.tourner(monde, config, {a["id"]: regles for a in agents}, j, j.horloge, 3)
        j.ecrire("bilan.v1", appels=0, tokens_entree=0, tokens_sortie=0, duree_run_s=0.0,
                 interrompu=False, incidents=0, par_taille={})
        return j.chemin, j.nb_rejets


with tempfile.TemporaryDirectory() as d:
    for version in ("2.0.0", contrat.VERSION_CONTRAT):
        chemin, rejets = run_v2(d, version)
        evs = journal.lire(chemin)
        reg = regime(evs[0])
        relus = [(e["seq"], verifier(e, reg)[1]) for e in evs if not verifier(e, reg)[0]]
        schemas = {e["schema"] for e in evs}
        controler(f"v2 en {version} : {len(evs)} evenements, 0 rejet a l'ecriture ni a la relecture",
                  rejets == 0 and not relus and {"decision.v2", "perception.v2"} <= schemas,
                  (rejets, relus[:3]))
        controler(f"v2 en {version} : regime tolerant", not reg.strict)


# ------------------------------------------------------------------ 5. moteur v1 actuel

print("\n5. Le moteur v1 actuel (avant P4) reste conforme en 1.11.0")


class Factice:
    """Client LLM deterministe : la reponse ne depend que de la cle de l'appel."""

    graine = 1

    def __init__(self, latence):
        self.latence, self.derniere_mesure, self.dernier_brut = latence, {}, None

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        h = int(hashlib.sha256(cle.encode()).hexdigest(), 16)
        sens = sorted(SENS)[h % len(SENS)]
        rep = {"porte": bool(h % 3), "categorie": sens, "sens": f"pour moi, {SENS[sens]}",
               "raison": "je regarde autour de moi", "destinataire": "",
               "publication": "le ruban, encore" if h % 4 == 0 else ""}
        self.derniere_mesure = {"latence_s": self.latence}
        self.dernier_brut = json.dumps(rep, ensure_ascii=False)
        return rep


def run_v1(dossier, mode, latence=6.0):
    agents, config = population.construire(os.path.join(RACINE, "config", "tessaline.json"), 12, 7)
    for a in agents:
        a["moteur"] = "llm_grand" if a["profil"] in ("pionnier", "figure_populaire") else "regles"
    llm = DecideurLLM(Factice(latence), "llm_grand", base=Base(os.path.join(RACINE, "corpus")))
    regles = Regles()
    decideurs = {a["id"]: llm if a["moteur"] == "llm_grand" else regles for a in agents}
    with Journal(dossier, f"v1_{mode}", Horloge(0)) as j:
        j.ecrire("run.v2", mode=mode, nb_agents=len(agents), graine=7, jours=3,
                 config="tessaline.json", version_contrat=contrat.VERSION_CONTRAT,
                 modele_social="v1", corpus="corpus", conversation={"par_jour": 0, "repliques": 3},
                 ombres=[], empreinte_prompt=simuler.EMPREINTE_PROMPT)
        j.ecrire("population.v1", resume=population.resume(agents), agents=[
            {k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")} for a in agents])
        args = types.SimpleNamespace(jours=3, pas_min=JOUR, releve_min=JOUR, ombres=[],
                                     telemetrie=None, dialogue=None, pionnieres_simultanees=False,
                                     minutes_par_seconde=5.0)
        monde = Monde(agents, config.get("perception"))
        with contextlib.redirect_stdout(io.StringIO()):
            if mode == "synchrone":
                simuler.tourner_synchrone(monde, decideurs, j, j.horloge, args)
            else:
                simuler.tourner_asynchrone(monde, decideurs, j, j.horloge, args, random.Random(7))
        return j.chemin, j.nb_rejets


with tempfile.TemporaryDirectory() as d:
    for mode in ("synchrone", "asynchrone"):
        chemin, rejets = run_v1(d, mode)
        evs = journal.lire(chemin)
        reg = regime(evs[0])
        relus = [(e["seq"], verifier(e, reg)[1]) for e in evs if not verifier(e, reg)[0]]
        n_dec = sum(e["schema"] == "decision.v1" for e in evs)
        controler(f"v1 {mode} en {contrat.VERSION_CONTRAT} : {n_dec} decisions, 0 rejet",
                  rejets == 0 and not relus and n_dec > 0 and reg.majeure == 1, (rejets, relus[:3]))


# ------------------------------------------------------------------ 6. temps : cas invalides

print("\n6. Invariants temporels : cas refuses")
d0 = valides()["decision.v1"]
tous = (("1.x", R1), ("2.x v1", R2), ("2.x async", R2_ASYNC))
cas = [
    ("t_decision posterieur a t_sim", decision(td=T + 10, reflexion=0), "posterieur"),
    ("t_decision negatif", {**valides()["perception.v1"], "t_decision": -1}, "negatif"),
    ("t_effet different de t_sim", {**d0, "t_effet": T + 1}, "t_effet"),
    ("reflexion_min different de t_effet - t_decision", decision(td=T - 30, reflexion=20),
     "reflexion_min"),
    ("reflexion_min negatif", {**d0, "reflexion_min": -5}, "negatif"),
    ("latence null mais reflexion > 0", decision(td=T - 30, latence=None, reflexion=30),
     "sans latence"),
    ("latence negative", {**d0, "latence_s": -0.1}, "latence_s"),
    ("latence infinie", {**d0, "latence_s": float("inf")}, "latence_s"),
    ("agent a regles avec une latence", decision(moteur="regles", brut=None), "regles"),
    ("agent a regles avec une reponse brute", decision(moteur="regles", latence=None), "regles"),
    ("agent a regles avec une reflexion", decision(td=T - 5, moteur="regles", latence=None,
                                                   brut=None, reflexion=5), "reflexion_min"),
    ("t_decision booleen", {**valides()["publication.v1"], "t_decision": True}, "booleen"),
]
for nom, evt, motif in cas:
    controler(f"{nom} : refuse en 1.x et 2.x", all(refuse(evt, reg, motif) for _, reg in tous),
              [(e, conforme(evt, reg)) for e, reg in tous])
stricts = [
    ("decision LLM en echec sans latence", R2, decision(latence=None, brut=None), "echec"),
    ("ombre sans latence", R2, {**valides()["ombre.v1"], "latence_s": None}, "echec"),
    ("replique sans latence", R2, {**valides()["replique.v1"], "latence_s": None}, "echec"),
    ("synchrone : trace avec t_decision < t_sim", R2,
     {**valides()["perception.v1"], "t_decision": T - JOUR}, "synchrone"),
    ("synchrone : decision avec reflexion", R2, decision(td=T - 19, latence=3.9, reflexion=19),
     "synchrone"),
    ("synchrone : decision hors grille", R2, decision(t=T + 60), "grille"),
    ("synchrone : injection hors grille", R2, valides(T + 60)["injection.v1"], "grille"),
    ("asynchrone : reflexion != int(latence x facteur)", R2_ASYNC,
     decision(t=3471, td=3432, latence=7.671, reflexion=39), "int(latence"),
    ("asynchrone : echec mesure mais reflexion nulle", R2_ASYNC,
     decision(t=3432, td=3432, latence=0.8, reflexion=0, brut=None), "int(latence"),
    ("synchrone : releve hors grille", R2, env("indicateurs.v1", t=T + 1, taux_adoption=0.5,
                                              repartition_sens={}, sens_dominant="tendance",
                                              part_sens_dominant=0.5, porteurs=[]), "grille"),
    ("asynchrone : releve hors grille", R2_ASYNC,
     env("indicateurs.v1", t=T + 1, taux_adoption=0.5, repartition_sens={},
         sens_dominant="tendance", part_sens_dominant=0.5, porteurs=[]), "grille"),
]
for nom, reg, evt, motif in stricts:
    controler(f"{nom} : refuse en 2.x v1", refuse(evt, reg, motif), conforme(evt, reg))
controler("les memes, hors 2.x v1, ne sont pas refuses pour le mode (1.x ignore le mode)",
          accepte({**valides()["perception.v1"], "t_decision": T - JOUR}, R1)
          and accepte(decision(t=T + 60), R1) and accepte(decision(latence=None, brut=None), R1))


# ------------------------------------------------------------------ 7. temps : cas valides

print("\n7. Invariants temporels : cas acceptes")
controler("synchrone : t_decision = t_effet = T, reflexion 0", accepte(decision(), R2))
controler("synchrone : agent a regles, latence et reponse null",
          accepte(decision(moteur="regles", latence=None, brut=None), R2))
controler("synchrone : appel echoue, latence mesuree, reponse null",
          accepte(decision(latence=0.8, brut=None), R2))
lent = decision(t=3470, td=3432, latence=7.671, reflexion=38)
controler("asynchrone : 7,671 s x 5 = 38 min (t_decision 3432, t_effet 3470)",
          accepte(lent, R2_ASYNC), conforme(lent, R2_ASYNC))
controler("asynchrone : trace datee t_effet, t_decision anterieur",
          accepte({**valides(3470)["perception.v1"], "t_decision": 3432}, R2_ASYNC))
controler("asynchrone : appel echoue de 0,8 s = 4 min de reflexion",
          accepte(decision(t=3436, td=3432, latence=0.8, reflexion=4, brut=None), R2_ASYNC))
controler("asynchrone : agent a regles, effet immediat hors grille de pas",
          accepte(decision(t=3432, moteur="regles", latence=None, brut=None), R2_ASYNC))
controler("asynchrone : injection hors grille de pas", accepte(valides(3432)["injection.v1"],
                                                                R2_ASYNC))
controler("ombre : t_decision = t_sim en synchrone", accepte(valides()["ombre.v1"], R2))
controler("reponse brute null (rien recu) acceptee pour ombre et replique",
          accepte({**valides()["ombre.v1"], "reponse_brute": None}, R2)
          and accepte({**valides()["replique.v1"], "reponse_brute": None}, R2))


# ------------------------------------------------------------------ 8. en-tetes et injections

print("\n8. En-tetes (parametres, archive, version) et injections")
p, a = PARAMETRES, ARCHIVE
mauvais = [
    ("parametres sans passages", {"parametres": sans(p, "passages")}, "absentes"),
    ("parametres avec une cle inconnue", {"parametres": {**p, "vitesse": 2}}, "inconnues"),
    ("parametres.pas_min en texte", {"parametres": {**p, "pas_min": "1440"}}, "pas_min"),
    ("parametres.pas_min booleen", {"parametres": {**p, "pas_min": True}}, "booleen"),
    ("parametres.pas_min nul", {"parametres": {**p, "pas_min": 0}}, "positif"),
    ("parametres.releve_min negatif", {"parametres": {**p, "releve_min": -1}}, "positif"),
    ("parametres.minutes_par_seconde nul", {"parametres": {**p, "minutes_par_seconde": 0}},
     "positif"),
    ("parametres.minutes_par_seconde NaN",
     {"parametres": {**p, "minutes_par_seconde": float("nan")}}, "positif"),
    ("parametres.passages negatif", {"parametres": {**p, "passages": -1}}, "negatif"),
    ("parametres.pionnieres_simultanees entier",
     {"parametres": {**p, "pionnieres_simultanees": 0}}, "pionnieres"),
    ("archive sans prompts", {"archive": sans(a, "prompts")}, "absentes"),
    ("archive avec une cle inconnue", {"archive": {**a, "diff": "x"}}, "inconnues"),
    ("archive.config sans prefixe sha256", {"archive": {**a, "config": "a" * 64}}, "sha256"),
    ("archive.corpus trop court", {"archive": {**a, "corpus": "sha256:abc"}}, "sha256"),
    ("archive.fichier avec un dossier", {"archive": {**a, "fichier": "runs/r.json"}}, "fichier"),
    ("archive.git_commit illisible", {"archive": {**a, "git_commit": "HEAD"}}, "git_commit"),
    ("archive propre sans commit", {"archive": {**a, "git_commit": None}}, "git_propre"),
    ("mode inconnu en 2.x v1", {"mode": "turbo"}, "mode"),
]
for nom, plus, motif in mauvais:
    controler(f"{nom} : refuse", refuse(entete(**plus), motif=motif), conforme(entete(**plus)))
controler("parametres invalides refuses aussi en 1.x (type verifie s'il est la)",
          refuse(entete("1.11.0", parametres={**p, "pas_min": 0}), motif="positif"))
controler("archive non propre sans commit : acceptee",
          accepte(entete(archive={**a, "git_commit": None, "git_propre": False})))
controler("minutes_par_seconde entier accepte", accepte(entete(parametres={**p,
                                                                           "minutes_par_seconde": 5})))
controler("version majeure 3 refusee", refuse(entete("3.0.0"), motif="majeure inconnue"))
controler("version illisible refusee", refuse(entete("2.0"), motif="illisible"))
controler("run.v1 en 2.x refuse",
          refuse(env("run.v1", t=0, seq=0, mode="synchrone", nb_agents=20, graine=1, jours=5,
                     config="c", version_contrat="2.0.0"), motif="reserve"))
try:
    regime(valides()["decision.v1"])
    controler("regime() leve sur un non-en-tete", False)
except ValueError:
    controler("regime() leve sur un non-en-tete", True)
inj = valides()["injection.v1"]
for nom, evt, motif in (
        ("statut inconnu", {**inj, "statut": "faite"}, "statut"),
        ("appliquee mais details ignoree", {**inj, "details": {"ignoree": True}}, "ignoree"),
        ("commande_id vide", {**inj, "commande_id": "  "}, "commande_id"),
        ("t_reception_reel illisible", {**inj, "t_reception_reel": "hier"}, "ISO"),
        ("t_demande_reel illisible", {**inj, "t_demande_reel": "hier"}, "ISO"),
        ("t_sim_scene posterieur a t_sim", {**inj, "t_sim_scene": T + 1}, "t_sim_scene")):
    controler(f"injection : {nom} : refuse en 1.x et 2.x",
              refuse(evt, R1, motif) and refuse(evt, R2, motif), conforme(evt, R2))
controler("injection ignoree, demande et heure de scene fournies : acceptee",
          accepte({**inj, "statut": "ignoree", "details": {"ignoree": True},
                   "t_demande_reel": "2026-12-08T09:59:59.000", "t_sim_scene": T - 30}, R2))
controler("injection historique sans les nouveaux champs : acceptee en 1.x",
          accepte(sans(inj, "commande_id", "t_reception_reel", "statut"), R1_ANCIEN))


# ------------------------------------------------------------------ 9. helper t_decision

print("\n9. t_decision(evt, entete)")
ref = os.path.join(RUNS, "exp_reference_llm_reference_01.jsonl")
evs = journal.lire(ref)
tete = evs[0]
traces = [e for e in evs if e["schema"] in ("decision.v1", "perception.v1", "recuperation.v1",
                                             "publication.v1")]
controler(f"ancien run synchrone : t_decision = t_sim sur {len(traces)} decisions et traces",
          traces and all(t_decision(e, tete) == e["t_sim"] for e in traces))
controler("champ present : sa valeur, meme differente de t_sim",
          t_decision(decision(t=3470, td=3432, reflexion=38), entete(mode="asynchrone")) == 3432)
for nom, evt, tete_ in (
        ("asynchrone sans le champ", sans(decision(), "t_decision"), entete("1.11.0", mode="asynchrone")),
        ("releve (pas une decision)", env("indicateurs.v1"), tete),
        ("incident de conversation", env("incident.v1", agent="a1", nature="x",
                                         details={"conversation": "c1"}), tete),
        ("2.x v1 synchrone sans le champ exige", sans(decision(), "t_decision"), entete())):
    try:
        t_decision(evt, tete_)
        controler(f"{nom} : ValueError", False)
    except ValueError:
        controler(f"{nom} : ValueError", True)
controler("incident d'une decision, ancien run synchrone : t_sim",
          t_decision(env("incident.v1", agent="a1", nature="x", details={}), tete) == T)
controler("decision.v2 d'un run v2 synchrone : t_sim",
          t_decision(env("decision.v2"), entete(social="v2")) == T)


# ------------------------------------------------------------------ 10. non-regression

print("\n10. Non-regression")
controler("EMPREINTE_PROMPT inchangee (ceb1fc47a4f9)", simuler.EMPREINTE_PROMPT == "ceb1fc47a4f9")
controler("VERSION_CONTRAT = 1.11.0, pas de passage a 2.0.0",
          contrat.VERSION_CONTRAT == "1.11.0" and regime(entete(contrat.VERSION_CONTRAT)).majeure == 1)
HISTORIQUES = {"run.v1", "run.v2", "population.v1", "population.v2", "reseau.v1", "decision.v1",
               "publication.v1", "decision.v2", "publication.v2", "indicateurs.v1",
               "injection.v1", "replique.v1", "ombre.v1", "narratrice.v1", "narration.v1",
               "recuperation.v1", "incident.v1", "perception.v1", "perception.v2",
               "coherence.v1", "energie.v1", "bilan.v1"}
controler("noms de schemas inchanges, aucun ajout", set(contrat.CORPS) == HISTORIQUES,
          set(contrat.CORPS) ^ HISTORIQUES)
controler("aucun champ du corps historique redeclare facultatif",
          all(not set(contrat.FACULTATIFS.get(s, {})) & set(c) for s, c in contrat.CORPS.items()))
controler("ombre.v1.t_decision reste obligatoire (corps), pas facultatif",
          contrat.CORPS["ombre.v1"]["t_decision"] is int)

print("\n11. Un champ schema de type quelconque est refuse, jamais une exception")
# Defaut releve par la Phase 2.3 : une liste ou un objet en guise de schema
# levait TypeError (cle de dictionnaire non hashable) au lieu d'un refus.
for valeur in (["decision.v1"], {"nom": "decision.v1"}, 5, 1.5, None, True, "", "licorne.v1"):
    evt = env("decision.v1", t=60, seq=0)
    evt["schema"] = valeur
    for reg in (None, R1, R2):
        try:
            verdict = verifier(copy.deepcopy(evt), reg)
        except Exception as e:  # noqa: BLE001
            verdict = ("exception", repr(e)[:80])
        controler(f"schema={valeur!r}, regime {'aucun' if reg is None else reg.majeure} : refuse",
                  verdict == (False, f"schema inconnu : {valeur!r}"), verdict)
touches = [f for f in glob.glob(os.path.join(RUNS, "*")) if os.path.getmtime(f) >= DEBUT]
controler("aucun fichier de runs/ ecrit ou modifie par ce test", not touches, touches[:5])

print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("Toutes les verifications passent.")
