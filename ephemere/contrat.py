"""Contrat d'evenements d'Ephemere (exigence F4).

Chaque evenement porte un nom de schema versionne. Un evenement non conforme
est detecte, isole dans runs/<run>.rejets.jsonl avec la raison, et la
simulation continue : c'est precisement ce que F4 demande.

Pour faire evoluer un schema on AJOUTE une version (decision.v2) au lieu de
modifier decision.v1, sinon les runs deja enregistres deviennent illisibles
et le rejeu (E3) casse. Un champ FACULTATIF s'ajoute sous le meme nom de
schema (table FACULTATIFS) : il est verifie s'il est la, jamais exige en 1.x.

Regimes (regime(entete), contrat 1.11.0). La severite depend de l'en-tete du
run, jamais du fait que le run soit neuf : le rejeu d'un ancien run reecrit
son en-tete d'origine et doit rester lu comme avant.
  1.x            champs connus verifies, champs inconnus toleres, rien d'exige ;
  2.x, v1/v1.1   champs inconnus refuses, champs EXIGES_2 obligatoires,
                 invariants qui dependent du mode (synchrone, asynchrone) ;
  2.x, v2        comme 1.x : le moteur v2 ne recoit aucune exigence nouvelle.
La version courante reste 1.x : le passage a 2.0.0 attend que les producteurs
ecrivent les champs exiges (archive, temps, injections, reponses brutes).
"""

import difflib
import math
import re
from collections import namedtuple
from datetime import datetime

VERSION_CONTRAT = "1.11.0"   # 1.1 : perception, coherence, energie ; 1.2 : run.v2 ; 1.3 : population.v2 ; 1.4 : reseau.v1 ; 1.5 : perception.v2 ; 1.6 : decision.v2, publication.v2 ; 1.7 : replique.v1 ; 1.8 : ombre.v1 ; 1.9 : seq dans l'enveloppe ; 1.10 : narratrice.v1, narration.v1 ; 1.11 : champs facultatifs types, regimes, parametres et archive (ajouts seuls, rien d'exige)
# 1.12 : evenements V2 d'Ephemere (sens_libre, categorie autre, version_ephemere), ajouts seuls.
# Ecrite par les runs V2 seulement : un run V1 ecrit toujours 1.11.0, pour que ses
# journaux restent identiques octet pour octet (empreintes de reference, rejeu).
VERSION_CONTRAT_V2 = "1.12.0"

# En-tetes de run. run.v1 ne dit pas quel modele social a tourne : il se lit
# toujours comme "v1". run.v2 le rend obligatoire.
SCHEMAS_RUN = ("run.v1", "run.v2")
MODELES_SOCIAUX = ("v1", "v1.1", "v2")


def modele_social(entete):
    """Modele social d'un run, d'apres son en-tete run.v1 ou run.v2."""
    if entete.get("schema") == "run.v1":
        return "v1"
    return entete.get("modele_social")

# Les six sens possibles du ruban. Liste fermee : c'est ce qui rend
# l'emergence d'un sens partage mesurable (exigence B1).
#
# Chaque sens dit ce que le ruban VEUT DIRE sur le campus, pas ce que fait
# celui qui repond : un non-porteur peut tres bien penser que le ruban, c'est
# "pour s'en moquer". Formules a la premiere personne ("je le porte pour m'en
# moquer"), ces sens melangeaient lecture du signe et geste de l'agent, et des
# non-porteurs repondaient "ironie" ou "suivre la foule" pour dire leur refus.
SENS = {
    "cercle_creatif": "c'est le signe du cercle creatif de l'atelier",
    "tendance": "c'est ce qui est dans le coup en ce moment",
    "suivre_la_foule": "c'est le signe de ceux qui suivent la foule",
    "ringard": "c'est depasse",
    "ironie": "on le porte pour s'en moquer",
    "aucun_sens": "ca ne veut rien dire",
}

# V2 d'Ephemere (contrat 1.12.0, lot 4.1) : la meme liste, plus "autre". Le sens
# premier d'une decision V2 est sa description libre (sens_libre, 15 mots au
# plus) ; la categorie devient facultative pour le modele, et "autre" dit
# qu'aucune des six ne convient (ou qu'il n'en a pas donne). La V1 garde SENS.
SENS_V2 = {**SENS, "autre": "aucune de ces lectures ne convient"}
# Champs ajoutes en 1.12 : le schema JSON publie de 1.11.0 ne les contient pas
# (schema_json.generer("1.11.0") les retire ; une version publiee ne change pas).
AJOUTS_1_12 = {"run.v2": ("version_ephemere",),
               "decision.v1": ("sens_libre", "categorie_omise"),
               "perception.v1": ("sens_libre_tronque",)}
SENS_LIBRE_MAX_MOTS = 15


def evenement_v2(evt):
    """Vrai pour un evenement V2 d'Ephemere : decision.v1 porteuse de sens_libre,
    indicateurs.v1 dont la repartition compte "autre"."""
    return "sens_libre" in evt or "autre" in (evt.get("repartition_sens") or {})


NUL = type(None)

# Les masques des ombres ; repetes ici pour que le contrat ne depende pas des agents.
MASQUES_OMBRE = ("sans_discours", "sans_social", "sans_souvenirs")

# Evenements de l'observateur externe (narratrice.py). Ils vivent dans
# runs/<run>.narration.jsonl, jamais dans le journal du monde : journal.Journal
# les refuse, et le simulateur n'ouvre jamais ce fichier.
SCHEMAS_OBSERVATEUR = ("narratrice.v1", "narration.v1")
TYPES_AFFIRMATION = ("observation", "mesure", "interpretation", "incertitude")
STATUTS_NARRATION = ("valide", "partiel", "vide", "incident")

# Enveloppe commune a TOUS les evenements.
# t_sim et t_traitement sont les deux horloges distinctes exigees par C3.
ENVELOPPE = {
    "schema": str,
    "run": str,
    "t_sim": int,            # minutes simulees depuis J1 00:00
    "t_sim_lisible": str,    # "J03 14:30"
    "t_emission": str,       # horloge reelle a la production (ISO 8601)
    "t_traitement": (str, NUL),  # horloge reelle au traitement, rempli par le consommateur
}

# Champs d'enveloppe facultatifs : verifies s'ils sont la, jamais exiges, pour
# que les runs anterieurs restent conformes.
#   seq  rang de l'evenement parmi les evenements conformes du run, a partir de
#        0 ; (run, seq) l'identifie dans le fichier, dans Kafka et au rejeu.
#        Ajoute en 1.9.0 ; pour un run plus ancien, voir journal.lire().
OPTIONNELS = {"seq": int}

CORPS = {
    "run.v1": {"mode": str, "nb_agents": int, "graine": int, "jours": int,
               "config": str, "version_contrat": str},
    # v2 : le modele social devient obligatoire. Un run sans lui serait
    # indiscernable d'un autre ; c'est ce que v2 interdit.
    "run.v2": {"mode": str, "nb_agents": int, "graine": int, "jours": int,
               "config": str, "version_contrat": str, "modele_social": str},
    # agents : id, nom, profil, groupe, moteur, porte ; un agent a regles porte
    # aussi seuil (float) dans les runs produits apres le lot 1 (D2). Ajout libre
    # en 1.x (les elements de la liste ne sont pas verifies), pas de version.
    "population.v1": {"agents": list, "resume": dict},
    # v2 : chaque agent porte ses traits ; graines = les cinq flux du run.
    "population.v2": {"agents": list, "resume": dict, "graines": dict},
    # Emis une fois au depart d'un run v2 : le reseau entier, pour le rejeu et Godot.
    "reseau.v1": {"liens": list, "resume": dict, "cloisonne": bool},
    "decision.v1": {"agent": str, "porte": bool, "categorie": str, "sens": str,
                    "raison": str, "moteur": str, "valide": bool},
    "publication.v1": {"agent": str, "texte": str, "portee": str,
                       "destinataire": (str, NUL)},
    # v2 : categorie = sens_perso ; sens_percu = ce que l'agent croit que le
    # campus pense ; sources = ids (o, m, p) qui ont fait changer une croyance.
    "decision.v2": {"agent": str, "porte": bool, "categorie": str, "sens": str,
                    "sens_percu": str, "confiance": float, "sources": list,
                    "raison": str, "moteur": str, "valide": bool},
    # v2 : l'id que les lecteurs citeront, et le sens transmis s'il est dit.
    "publication.v2": {"agent": str, "id": str, "texte": str, "portee": str,
                       "destinataire": (str, NUL), "categorie": (str, NUL)},
    "indicateurs.v1": {"taux_adoption": float, "repartition_sens": dict,
                       "sens_dominant": str, "part_sens_dominant": float,
                       "porteurs": list},
    "injection.v1": {"nature": str, "details": dict, "source": str},
    # Une replique d'une conversation privee entre deux agents LLM (A2). La
    # premiere replique est le message prive (publication.v1, portee
    # "personne") ; les suivantes sont ici, tour 2, 3... categorie : ce que le
    # ruban veut dire pour celui qui parle, a ce moment de l'echange.
    "replique.v1": {"conversation": str, "tour": int, "agent": str, "destinataire": str,
                    "texte": str, "categorie": (str, NUL), "moteur": str, "valide": bool},
    # Temoin asservi (ombre) d'une decision LLM : la meme decision, reposee au
    # meme instant avec une part du social masquee, jamais appliquee. Porte la
    # decision reelle pour que la paire se lise seule, meme en asynchrone ou la
    # decision n'est ecrite qu'a la fin de la reflexion.
    "ombre.v1": {"agent": str, "masque": str, "t_decision": int, "porte": (bool, NUL),
                 "categorie": (str, NUL), "valide": bool, "incident": (str, NUL),
                 "reel_porte": bool, "reel_categorie": str, "reel_valide": bool},
    # En-tete du fichier de narration : quel journal est observe, comment.
    # empreinte_source : sha256 du journal lu en post-traitement, None en suivi.
    "narratrice.v1": {"source": str, "empreinte_source": (str, NUL), "mode": str,
                      "periode": int, "taille": str, "modele": str, "temperature": float,
                      "empreinte_prompt": str, "version_contrat": str},
    # Une synthese de la narratrice sur une fenetre du run. t_sim = fin de la
    # fenetre ; t_emission = heure reelle de generation. affirmations : apres
    # validation, chacune avec type, statut et sources run#seq ;
    # affirmations_brutes : ce que le modele a rendu, pour revalider au rejeu.
    "narration.v1": {"narration": str, "fenetre": dict, "texte": str, "affirmations": list,
                     "affirmations_brutes": (list, NUL), "sources": list, "indicateurs": list,
                     "empreinte_faits": str, "modele": dict, "empreinte_prompt": str,
                     "statut": str, "incident": (str, NUL), "reponse_brute": (str, NUL),
                     "mesure": dict},
    "recuperation.v1": {"agent": str, "requete": str, "resultats": list,
                        "nb_resultats": int, "corpus": dict},
    "incident.v1": {"agent": (str, NUL), "nature": str, "details": dict},
    # Ce que l'agent LLM avait sous les yeux, et ce qu'il a repondu mot pour mot.
    # Sert a recalculer le detecteur hors ligne (A4), a remonter les echanges
    # qui precedent un basculement (B4) et a comparer deux profils (A3).
    "perception.v1": {"agent": str, "moteur": str, "messages": list, "souvenirs": list,
                      "documents": list, "vue": dict, "reponse_brute": (str, NUL),
                      "violations_c6": list},
    # v2 : les trois canaux du monde v2, chaque element avec son id
    # (o..., m..., p...), pour relier une decision a ce que l'agent avait vu.
    "perception.v2": {"agent": str, "moteur": str, "observations": list, "messages": list,
                      "publications": list, "souvenirs": list, "documents": list},
    # Controle de coherence temporelle sur tout le run (C6) : combien de
    # contextes ont ete verifies, combien contenaient une info venue du futur.
    "coherence.v1": {"controles": int, "violations": int, "details": list},
    # Energie de la machine locale pendant le run (E4). kwh vaut None quand
    # la mesure n'est pas disponible : l'absence est ecrite, pas cachee.
    "energie.v1": {"outil": (str, NUL), "kwh": (float, NUL), "co2_kg": (float, NUL),
                   "portee": str, "note": str},
    "bilan.v1": {"appels": int, "tokens_entree": int, "tokens_sortie": int,
                 "duree_run_s": float, "interrompu": bool,
                 "incidents": int, "par_taille": dict},
}

# Champs facultatifs par schema (1.11.0). Verifies s'ils sont presents, dans tous
# les regimes ; exiges seulement par EXIGES_2. Les premiers sont ecrits depuis
# longtemps sans etre declares (types releves sur les 182 journaux de runs/) ;
# les autres sont les ajouts du contrat 2.0, que les producteurs ecriront.
#   t_decision     minute ou l'agent a percu et decide (etat du monde qu'il a vu)
#   t_effet        minute ou la decision change l'etat ; vaut t_sim
#   latence_s      duree mesuree de l'appel au modele, echec compris ; null = aucun appel
#   reflexion_min  minutes simulees de reflexion : t_effet - t_decision
#   reponse_brute  texte recu du modele, mot pour mot ; null = rien recu
FACULTATIFS = {
    "run.v2": {
        # moteur v1 (simuler.main), ecrits depuis 1.6 a 1.10
        "corpus": str, "graine_llm": bool, "sortie_structuree": bool, "definitions": (str, NUL),
        "conversation": dict, "ombres": list, "memoire_sens": bool, "temperature": (float, NUL),
        "empreinte_prompt": str, "modeles": (dict, NUL),
        # moteur v2 (simuler.executer_v2)
        "cloisonne": bool, "canal_public": bool, "reglages": dict, "decision": dict,
        # 1.11 : ce que le rejeu ne peut pas deduire, et le lien vers les contenus figes
        "parametres": dict, "archive": dict,
        # 1.12 : "v2" pour un run de la V2 d'Ephemere (config ephemere_v2)
        "version_ephemere": str,
    },
    "decision.v1": {"t_decision": int, "t_effet": int, "latence_s": (float, NUL),
                    "reflexion_min": int, "reponse_brute": (str, NUL),
                    # 1.12 (V2) : description libre, null pour un agent a regles ;
                    # categorie_omise : le modele n'a pas donne de categorie.
                    "sens_libre": (str, NUL), "categorie_omise": bool},
    "perception.v1": {"categorie_corrigee": dict, "t_decision": int,
                      # 1.12 (V2) : la description libre depassait 15 mots, coupee
                      "sens_libre_tronque": bool},
    "recuperation.v1": {"t_decision": int},
    "publication.v1": {"t_decision": int},
    # Seulement pour l'incident d'une decision, pas pour celui d'une conversation.
    "incident.v1": {"t_decision": int},
    "ombre.v1": {"latence_s": (float, NUL), "reponse_brute": (str, NUL)},
    "replique.v1": {"latence_s": (float, NUL), "reponse_brute": (str, NUL)},
    # commande_id : attribue par le pont ; t_reception_reel : lecture par le simulateur ;
    # t_demande_reel, t_sim_scene : heure reelle et heure simulee affichees par la scene.
    "injection.v1": {"commande_id": str, "t_reception_reel": str, "statut": str,
                     "t_demande_reel": (str, NUL), "t_sim_scene": (int, NUL)},
    "decision.v2": {"termes": (dict, NUL)},
    "bilan.v1": {"appels_ombres": int},
}

# Exigences du regime 2.x pour le moteur v1 (v1, v1.1), en plus de seq.
EXIGES_2 = {
    "run.v2": ("parametres", "archive"),
    "decision.v1": ("t_decision", "t_effet", "latence_s", "reflexion_min", "reponse_brute"),
    "perception.v1": ("t_decision",),
    "recuperation.v1": ("t_decision",),
    "publication.v1": ("t_decision",),
    "ombre.v1": ("latence_s", "reponse_brute"),
    "replique.v1": ("latence_s", "reponse_brute"),
    "injection.v1": ("commande_id", "t_reception_reel", "statut"),
}

MODELES_V1 = ("v1", "v1.1")
MAJEURES = (1, 2)
MODES = ("synchrone", "asynchrone")
STATUTS_INJECTION = ("appliquee", "ignoree")

# run.v2.parametres : dictionnaire ferme, toutes les cles exigees des qu'il est la.
# minutes_par_seconde est fige meme en synchrone (D3). La lassitude n'y est pas :
# modele_social la porte deja.
PARAMETRES = {"pas_min": int, "releve_min": int, "minutes_par_seconde": float,
              "pionnieres_simultanees": bool, "passages": int}
# run.v2.archive : dictionnaire ferme. git_commit peut etre null si git_propre est faux.
ARCHIVE = {"fichier": str, "config": str, "corpus": str, "prompts": str,
           "git_commit": (str, NUL), "git_propre": bool}
EMPREINTE = re.compile(r"^sha256:[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")

# Evenements rattaches a une decision d'agent : ceux dont t_decision a un sens.
SCHEMAS_DECISION = ("decision.v1", "decision.v2", "perception.v1", "perception.v2",
                    "recuperation.v1", "publication.v1", "publication.v2", "ombre.v1",
                    "incident.v1")


class Regime(namedtuple("Regime", "majeure modele_social mode parametres")):
    """Regle de lecture d'un run, tiree de son en-tete (voir regime())."""

    @property
    def strict(self):
        """Champs inconnus refuses, EXIGES_2 obligatoires : 2.x et moteur v1 seulement."""
        return self.majeure >= 2 and self.modele_social in MODELES_V1


def _regime(entete):
    if not isinstance(entete, dict) or entete.get("schema") not in SCHEMAS_RUN:
        raise ValueError("pas d'en-tete de run : regime inconnu")
    version = entete.get("version_contrat")
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version) if isinstance(version, str) else None
    if not m:
        raise ValueError(f"version_contrat illisible : {version!r}")
    majeure = int(m.group(1))
    if majeure not in MAJEURES:
        raise ValueError(f"version majeure inconnue : {version}")
    return Regime(majeure, modele_social(entete), entete.get("mode"), entete.get("parametres"))


def regime(entete):
    """Regime d'un run d'apres son en-tete run.v1 ou run.v2. ValueError si illisible."""
    return _regime(entete)


def t_decision(evt, entete):
    """Minute de la decision a laquelle se rattache evt, anciens runs compris.

    Le champ s'il est la. Sinon, en synchrone seulement, t_sim : c'est la
    semantique reelle de tous les runs anterieurs (verifie sur les 182 journaux :
    chaque trace suit sa decision au meme t_sim). En asynchrone, l'effet arrive
    apres la decision et rien ne permet de la dater : ValueError.
    """
    if "t_decision" in evt:
        return evt["t_decision"]
    nom = evt.get("schema")
    if nom not in SCHEMAS_DECISION:
        raise ValueError(f"{nom} : evenement sans decision, pas de t_decision")
    if nom == "incident.v1" and (evt.get("agent") is None
                                 or "conversation" in (evt.get("details") or {})):
        raise ValueError("incident.v1 sans decision (conversation ou monde) : pas de t_decision")
    r = _regime(entete)
    if r.strict and "t_decision" in EXIGES_2.get(nom, ()):
        raise ValueError(f"{nom} sans t_decision en {entete.get('version_contrat')} : non conforme")
    if entete.get("mode") != "synchrone":
        raise ValueError(f"{nom} sans t_decision en mode {entete.get('mode')!r} : non deductible")
    return evt["t_sim"]


def normaliser_categorie(brut):
    """Ramene une categorie a la liste fermee malgre les variantes de forme.

    Le modele renvoie parfois "Tendance", "suivre la foule" ou "cercle creatif".
    Ce sont des ecarts de forme, pas des inventions : on les ramene. Une vraie
    invention ("licorne") reste refusee et compte comme une sortie de role.
    """
    if not isinstance(brut, str):
        return brut
    t = brut.strip().lower().replace(" ", "_").replace("-", "_")
    for ancien, nouveau in (("é", "e"), ("è", "e"), ("ê", "e"), ("à", "a"), ("ç", "c")):
        t = t.replace(ancien, nouveau)
    if t in SENS:
        return t
    # Faute de frappe ("suivre_la_folle") : ramenee si elle est tres proche
    # d'une valeur de la liste. L'original reste dans la reponse brute, et la
    # correction est notee dans perception.v1 pour etre comptee (A5).
    proches = difflib.get_close_matches(t, list(SENS), n=1, cutoff=0.85)
    return proches[0] if proches else brut


def _type(champ, valeur, attendu):
    """(raison, valeur) : raison None si valeur a le type attendu.

    bool est une sous-classe de int en Python : on ne les confond pas. Un entier
    vaut un float quand float est attendu seul (valeur convertie, renvoyee).
    """
    types = attendu if isinstance(attendu, tuple) else (attendu,)
    if isinstance(valeur, bool) and int in types and bool not in types:
        return f"{champ} : booleen la ou un entier est attendu", valeur
    if attendu is float and isinstance(valeur, int) and not isinstance(valeur, bool):
        valeur = float(valeur)
    if not isinstance(valeur, attendu):
        return f"{champ} : {type(valeur).__name__} au lieu de {attendu}", valeur
    return None, valeur


def _dictionnaire_ferme(nom, valeur, table):
    """Raison du refus d'un dictionnaire a cles fixes (parametres, archive), ou None."""
    manquants = sorted(set(table) - set(valeur))
    if manquants:
        return f"{nom} : cles absentes {manquants}"
    inconnues = sorted(set(valeur) - set(table))
    if inconnues:
        return f"{nom} : cles inconnues {inconnues}"
    for cle, attendu in table.items():
        raison, _ = _type(f"{nom}.{cle}", valeur[cle], attendu)
        if raison:
            return raison
    return None


def _parametres(p):
    raison = _dictionnaire_ferme("parametres", p, PARAMETRES)
    if raison:
        return raison
    for cle in ("pas_min", "releve_min"):
        if p[cle] <= 0:
            return f"parametres.{cle} doit etre positif : {p[cle]}"
    if not math.isfinite(p["minutes_par_seconde"]) or p["minutes_par_seconde"] <= 0:
        return f"parametres.minutes_par_seconde doit etre positif : {p['minutes_par_seconde']}"
    if p["passages"] < 0:
        return f"parametres.passages negatif : {p['passages']}"
    return None


def _archive(a):
    raison = _dictionnaire_ferme("archive", a, ARCHIVE)
    if raison:
        return raison
    if not a["fichier"].strip() or "/" in a["fichier"] or "\\" in a["fichier"]:
        return f"archive.fichier doit etre un nom de fichier : {a['fichier']!r}"
    for cle in ("config", "corpus", "prompts"):
        if not EMPREINTE.match(a[cle]):
            return f"archive.{cle} n'est pas une empreinte sha256:<64 hex> : {a[cle]!r}"[:200]
    if a["git_commit"] is not None and not COMMIT.match(a["git_commit"]):
        return f"archive.git_commit illisible : {a['git_commit']!r}"[:200]
    if a["git_propre"] and a["git_commit"] is None:
        return "archive : git_commit null alors que git_propre est vrai"
    return None


def _heure_reelle(champ, valeur):
    try:
        datetime.fromisoformat(valeur)
    except ValueError:
        return f"{champ} n'est pas une heure ISO 8601 : {valeur!r}"[:200]
    return None


def _temps(evt, nom, reg):
    """Invariants temporels d'un evenement, ou None.

    Par evenement, dans tous les regimes, sur les champs presents :
      I1  0 <= t_decision <= t_sim
      I2  decision.v1 : t_effet = t_sim ; reflexion_min = t_effet - t_decision >= 0
      I3  latence_s null ou >= 0 ; latence_s null => reflexion_min = 0 ;
          agent a regles => latence_s, reponse_brute null et reflexion_min = 0
    Regime strict seulement (2.x, moteur v1), avec le mode et les parametres de l'en-tete :
      I4  synchrone : t_decision = t_sim ; decisions et injections sur la grille pas_min
      I5  asynchrone : reflexion_min = int(latence_s x minutes_par_seconde)
      I6  releves (indicateurs.v1) sur la grille releve_min
    L'ordre entre evenements (t_sim monotone, seq) n'est pas du ressort d'un
    evenement isole : journal.lire le controle, et le Journal le fera a l'ecriture.
    """
    t = evt["t_sim"]
    td = evt.get("t_decision")
    if td is not None:
        if td < 0:
            return f"t_decision negatif : {td}"
        if td > t:
            return f"t_decision {td} posterieur a t_sim {t}"
    if "latence_s" in evt and evt["latence_s"] is not None:
        if not math.isfinite(evt["latence_s"]) or evt["latence_s"] < 0:
            return f"latence_s invalide : {evt['latence_s']}"
    if nom == "decision.v1":
        if "t_effet" in evt and evt["t_effet"] != t:
            return f"t_effet {evt['t_effet']} different de t_sim {t}"
        r = evt.get("reflexion_min")
        if r is not None:
            if r < 0:
                return f"reflexion_min negatif : {r}"
            if td is not None and r != t - td:
                return f"reflexion_min {r} different de t_effet - t_decision ({t - td})"
            if "latence_s" in evt and evt["latence_s"] is None and r != 0:
                return f"reflexion_min {r} sans latence mesuree"
    if nom in ("decision.v1", "replique.v1") and evt["moteur"] == "regles":
        for champ in ("latence_s", "reponse_brute"):
            if evt.get(champ) is not None:
                return f"agent a regles : {champ} doit etre null"
        if evt.get("reflexion_min", 0) != 0:
            return "agent a regles : reflexion_min doit valoir 0"
    if reg is None or not reg.strict:
        return None
    # Un appel au modele a eu lieu (decision LLM, ombre, replique) : sa duree est
    # mesuree, meme en cas d'echec. Un echec n'est pas une absence d'appel.
    if nom in ("ombre.v1", "replique.v1") or (nom == "decision.v1" and evt["moteur"] != "regles"):
        if evt.get("latence_s") is None:
            return f"{nom} : appel au modele sans latence mesuree (un echec reste un appel)"
    p = reg.parametres
    if not isinstance(p, dict) or _parametres(p):
        return "regime strict sans parametres valides dans l'en-tete"
    if reg.mode == "synchrone":
        if td is not None and td != t:
            return f"synchrone : t_decision {td} different de t_sim {t}"
        if nom in ("decision.v1", "injection.v1") and t % p["pas_min"]:
            return f"synchrone : {nom} a t_sim {t}, hors de la grille de {p['pas_min']} min"
    elif reg.mode == "asynchrone" and nom == "decision.v1":
        attendu = int((evt.get("latence_s") or 0) * p["minutes_par_seconde"])
        if evt.get("reflexion_min") != attendu:
            return (f"asynchrone : reflexion_min {evt.get('reflexion_min')} au lieu de "
                    f"int(latence_s x minutes_par_seconde) = {attendu}")
    if nom == "indicateurs.v1" and t % p["releve_min"]:
        return f"releve a t_sim {t}, hors de la grille de {p['releve_min']} min"
    return None


def verifier(evt, regime=None):
    """Renvoie (True, None) si l'evenement respecte son schema, sinon (False, raison).

    regime : celui du run (contrat.regime(entete)). None = regles 1.x, comme
    avant 1.11.0. Un en-tete de run se verifie toujours avec son propre regime.
    """
    if not isinstance(evt, dict):
        return False, "l'evenement n'est pas un objet"
    nom = evt.get("schema")
    # isinstance d'abord : une liste ou un objet n'est pas hashable, et `in CORPS`
    # leverait TypeError au lieu de refuser l'evenement.
    if not isinstance(nom, str) or nom not in CORPS:
        return False, f"schema inconnu : {nom!r}"
    for champ, attendu in {**ENVELOPPE, **CORPS[nom]}.items():
        if champ not in evt:
            return False, f"champ absent : {champ}"
        raison, valeur = _type(champ, evt[champ], attendu)
        if raison:
            return False, raison
        evt[champ] = valeur
    if nom in SCHEMAS_RUN:
        try:
            regime = _regime(evt)
        except ValueError as e:
            return False, str(e)
        if nom == "run.v1" and regime.majeure >= 2:
            return False, "run.v1 est reserve aux contrats 1.x"
    for champ, attendu in FACULTATIFS.get(nom, {}).items():
        if champ in evt:
            raison, valeur = _type(champ, evt[champ], attendu)
            if raison:
                return False, raison
            evt[champ] = valeur
    for champ, attendu in OPTIONNELS.items():
        if champ in evt and (isinstance(evt[champ], bool) or not isinstance(evt[champ], attendu)):
            return False, f"{champ} : {type(evt[champ]).__name__} au lieu de {attendu}"
    if regime is not None and regime.strict:
        connus = set(ENVELOPPE) | set(OPTIONNELS) | set(CORPS[nom]) | set(FACULTATIFS.get(nom, ()))
        inconnus = sorted(set(evt) - connus)
        if inconnus:
            return False, f"champs inconnus en contrat {regime.majeure}.x : {inconnus}"[:200]
        for champ in ("seq",) + EXIGES_2.get(nom, ()):
            if champ not in evt:
                return False, f"champ exige en contrat {regime.majeure}.x absent : {champ}"
        if nom in SCHEMAS_RUN and evt["mode"] not in MODES:
            return False, f"mode inconnu : {evt['mode']!r}"
    if "seq" in evt and evt["seq"] < 0:
        return False, "seq negatif"
    if "parametres" in evt:
        raison = _parametres(evt["parametres"])
        if raison:
            return False, raison
    if "archive" in evt:
        raison = _archive(evt["archive"])
        if raison:
            return False, raison
    if nom == "injection.v1":
        if "statut" in evt and evt["statut"] not in STATUTS_INJECTION:
            return False, f"statut d'injection inconnu : {evt['statut']!r}"
        if evt.get("statut") == "appliquee" and evt["details"].get("ignoree"):
            return False, "injection appliquee alors que ses details la disent ignoree"
        if "commande_id" in evt and not evt["commande_id"].strip():
            return False, "commande_id vide"
        for champ in ("t_reception_reel", "t_demande_reel"):
            if evt.get(champ) is not None:
                raison = _heure_reelle(champ, evt[champ])
                if raison:
                    return False, raison
        ts = evt.get("t_sim_scene")
        if ts is not None and not 0 <= ts <= evt["t_sim"]:
            return False, f"t_sim_scene {ts} hors de [0, t_sim = {evt['t_sim']}]"
    raison = _temps(evt, nom, regime)
    if raison:
        return False, raison
    if nom == "run.v2" and evt["modele_social"] not in MODELES_SOCIAUX:
        return False, f"modele_social inconnu : {evt['modele_social']!r}"
    if nom == "decision.v2" and evt["sens_percu"] not in SENS:
        return False, f"sens_percu hors liste fermee : {evt['sens_percu']!r}"
    if nom in ("decision.v1", "decision.v2") and evt["categorie"] not in (
            SENS_V2 if nom == "decision.v1" and evenement_v2(evt) else SENS):
        return False, f"categorie hors liste fermee : {evt['categorie']!r}"
    if nom == "decision.v1" and isinstance(evt.get("sens_libre"), str) \
            and len(evt["sens_libre"].split()) > SENS_LIBRE_MAX_MOTS:
        return False, f"sens_libre de plus de {SENS_LIBRE_MAX_MOTS} mots"
    if nom == "replique.v1" and evt["categorie"] is not None and evt["categorie"] not in SENS:
        return False, f"categorie hors liste fermee : {evt['categorie']!r}"
    if nom == "ombre.v1":
        if evt["masque"] not in MASQUES_OMBRE:
            return False, f"masque inconnu : {evt['masque']!r}"
        for champ in ("categorie", "reel_categorie"):
            if evt[champ] is not None and evt[champ] not in SENS:
                return False, f"{champ} hors liste fermee : {evt[champ]!r}"
    if nom == "narration.v1":
        if evt["statut"] not in STATUTS_NARRATION:
            return False, f"statut de narration inconnu : {evt['statut']!r}"
        for a in evt["affirmations"]:
            if not isinstance(a, dict) or a.get("type") not in TYPES_AFFIRMATION:
                return False, f"affirmation sans type valide : {a!r}"[:200]
    if nom == "indicateurs.v1" and evt["sens_dominant"] not in (
            SENS_V2 if evenement_v2(evt) else SENS):
        return False, f"sens_dominant hors liste fermee : {evt['sens_dominant']!r}"
    return True, None
