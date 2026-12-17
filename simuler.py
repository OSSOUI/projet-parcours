"""Ephemere : naissance, gloire et mort d'une mode a Tessaline.

    python3 simuler.py --agents 20 --jours 25 --tout-regles --nom baseline
    python3 simuler.py --agents 20 --jours 25 --mode synchrone  --fournisseur ollama
    python3 simuler.py --agents 20 --jours 25 --mode asynchrone --fournisseur groq

Les deux modes relevent les indicateurs sur la MEME grille de temps simule,
sinon leur comparaison (exigence C5) ne voudrait rien dire.
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ephemere import population
from ephemere.agents_llm import CONSIGNE, MASQUES, SYSTEME, DecideurLLM
from ephemere import commandes as cmd
from ephemere.rag import Base
from ephemere.contrat import VERSION_CONTRAT, VERSION_CONTRAT_V2
from ephemere.horloge import MINUTES_PAR_JOUR, Echeancier, Horloge
from ephemere.journal import Journal, JournalExistant, nom_libre
from ephemere.monde import Monde, memoriser
from ephemere.regles_v1 import Regles

RACINE = os.path.dirname(os.path.abspath(__file__))

# Empreinte du prompt de decision : deux runs qui la partagent ont pose la meme
# question au modele. Une consigne retouchee change l'empreinte (reproductibilite).
EMPREINTE_PROMPT = hashlib.sha256((SYSTEME + CONSIGNE).encode("utf-8")).hexdigest()[:12]


def empreinte_prompt(config):
    """Empreinte du prompt de decision reellement pose : V1 inchangee, V2 a part."""
    if variante_prompt(config) == "v2":
        from ephemere.agents_llm import CONSIGNE_V2, SYSTEME_V2
        return hashlib.sha256((SYSTEME_V2 + CONSIGNE_V2).encode("utf-8")).hexdigest()[:12]
    return EMPREINTE_PROMPT


def reserver_nom(nom, dossier=None):
    """Refuse un nom de run deja utilise (P2), avant tout fichier, bus, energie ou client.

    Le Journal refuse deja d'ecraser un journal, mais la telemetrie
    (<run>.direct.jsonl) et l'archive (<run>.archive.json, P3) sont ecrites avant
    lui : le controle doit venir ici.
    """
    try:
        nom_libre(dossier or os.path.join(RACINE, "runs"), nom,
                  autres=(".direct.jsonl", ".archive.json"))
    except JournalExistant as e:
        raise SystemExit(str(e))


def version_ephemere(config):
    """« v2 » pour une configuration de la V2 d'Ephemere (bloc ephemere_v2), None sinon."""
    return "v2" if config.get("ephemere_v2") else None


def jours_memoire_sens(config):
    """V2 (lot 4.2) : jours d'historique du sens montres aux agents LLM ; 0 = aucun."""
    bloc = (config.get("ephemere_v2") or {}).get("memoire_sens") or {}
    return int(bloc.get("jours", 0)) if bloc.get("actif") else 0


def variante_prompt(config):
    """« v2 » si la config active le prompt V2 (bloc ephemere_v2), « v1 » sinon."""
    return (config.get("ephemere_v2") or {}).get("prompt", "v1")


def fabriquer_regles(args, config):
    """Regles V1 (inchangees), ou regles V2 si la configuration ou une option V2
    les demande : perception V2 (ephemere_v2.perception), --lassitude-proba."""
    lassitude_suiveurs = getattr(args, "lassitude_suiveurs", False)
    proba = getattr(args, "lassitude_proba", False)
    if proba and lassitude_suiveurs:
        raise SystemExit("--lassitude-proba et --lassitude-suiveurs s'excluent : "
                         "deux lassitudes differentes pour les memes suiveurs.")
    if not proba and not (config.get("ephemere_v2") or {}).get("perception"):
        return Regles(lassitude_suiveurs=lassitude_suiveurs)
    from ephemere.regles_ephemere_v2 import ReglesEphemereV2, lire_lassitude
    return ReglesEphemereV2(args.graine, lassitude_suiveurs=lassitude_suiveurs,
                            lassitude=lire_lassitude(config) if proba else None)


def fabriquer_decideurs(agents, args, config, base=None, client=None):
    """Un moteur de decision par agent (exigences A5 et A6).

    Renvoie (decideurs, client). Les agents a regles et les agents LLM
    cohabitent dans le meme run : c'est A6. Deux tailles de modele sont
    reellement appelees : c'est A5.

    client : un client deja construit (rejeu P7 : il rend les reponses
    enregistrees). Sans lui, un ClientLLM est cree s'il y a des agents LLM.
    """
    regles = fabriquer_regles(args, config)
    if getattr(args, "tout_grand", False):
        # Reference de l'exigence E5 : meme population, meme graine, mais
        # chaque agent raisonne avec le plus grand modele.
        for a in agents:
            a["moteur"] = "llm_grand"
    if getattr(args, "meneurs_llm", False):
        # Isole l'effet des meneurs : seuls les pionniers et la figure
        # populaire raisonnent avec un LLM, la population suit des regles.
        for a in agents:
            meneur = a["profil"] in ("pionnier", "figure_populaire")
            a["moteur"] = "llm_grand" if meneur else "regles"
    if args.tout_regles:
        for a in agents:
            a["moteur"] = "regles"
        return {a["id"]: regles for a in agents}, None

    tailles = sorted({a["moteur"] for a in agents if a["moteur"] != "regles"})
    if tailles and variante_prompt(config) == "v2" and (getattr(args, "ombres", None)
                                                        or getattr(args, "conversation", 0)):
        # Les ombres et les repliques lisent la liste fermee V1 (six sens) : pas
        # adaptees a la decision V2 (sens_libre, "autre"). Refus explicite.
        raise SystemExit("--ombres et --conversation ne sont pas adaptes au prompt V2 "
                         "(sens libre, categorie autre) : non disponibles en V2.")
    moteurs = {"regles": regles}
    if not tailles:
        client = None
    if tailles:
        modeles = config.get("modeles", {}).get(args.fournisseur)
        if not modeles:
            raise SystemExit(f"Aucun modele configure pour {args.fournisseur} "
                             f"dans {os.path.basename(args.config)}.")
        if client is None:
            from ephemere.llm import ClientLLM, charger_env
            charger_env(os.path.join(RACINE, ".env"))
            client = ClientLLM(args.fournisseur, modeles, pause=args.pause,
                               attente_max=args.attente_max, graine=args.graine)
        for taille in tailles:
            moteurs[taille] = DecideurLLM(client, taille, base=base, k=args.passages,
                                          structure=getattr(args, "sortie_structuree", False),
                                          definitions=getattr(args, "definitions", "courtes"),
                                          memoire_sens=getattr(args, "memoire_sens", False),
                                          variante=variante_prompt(config))
            moteurs[taille].simultane = getattr(args, "mode", None) == "synchrone"
            moteurs[taille].jours_sens = jours_memoire_sens(config)
            moteurs[taille].sans_memoire = getattr(args, "sans_memoire", False)
            print(f"  {taille:10s} -> {modeles[taille]}")
    return {a["id"]: moteurs[a["moteur"]] for a in agents}, client


def _verifier_avant(journal, schema, **corps):
    """V5 : (ok, raison) de l'evenement avant son effet. Un journal sans ce
    controle (faux journal de test) laisse tout passer, comme avant P4."""
    verifier = getattr(journal, "verifier_avant", None)
    return (True, None) if verifier is None else verifier(schema, **corps)


def _non_conforme(journal, agent_id, schema, t_decision=None, raison=None, **details):
    """V5 : l'effet n'a pas eu lieu parce que son evenement a ete refuse."""
    corps = {"t_decision": t_decision} if t_decision is not None else {}
    journal.ecrire("incident.v1", agent=agent_id, nature="evenement_non_conforme",
                   details={"schema": schema,
                            "raison": raison or getattr(journal, "derniere_raison", None),
                            **details},
                   **corps)


def _traces(journal, agent, d, t_dec):
    """Recuperation (F2), perception (ce que l'agent a vu et recu) et incident du decideur."""
    rec = d.get("recuperation")
    if rec and rec.get("requete"):
        # Trace de ce qui a ete retrouve : c'est la preuve demandee par F2.
        journal.ecrire("recuperation.v1", agent=agent["id"], requete=rec["requete"],
                       resultats=[{"id": r["id"], "score": r["score"],
                                   "jour": r["jour"], "numero": r["numero"]}
                                  for r in rec["resultats"]],
                       nb_resultats=len(rec["resultats"]),
                       corpus={"passages_demandes": len(rec["resultats"])},
                       t_decision=t_dec)
    perception = d.get("perception")
    if perception:
        journal.ecrire("perception.v1", agent=agent["id"], moteur=agent["moteur"],
                       t_decision=t_dec, **perception)
        if perception["violations_c6"]:
            print(f"  [C6 : {len(perception['violations_c6'])} info(s) venue(s) du futur "
                  f"dans le contexte de {agent['nom']}]")
    if d.get("incident"):
        journal.ecrire("incident.v1", agent=agent["id"],
                       nature=d["incident"]["nature"], details=d["incident"]["details"],
                       t_decision=t_dec)


def _ombres(journal, agent, d):
    """Les ombres de la decision, avec leur latence et leur reponse brute (P6)."""
    for o in d.get("ombres", []):
        journal.ecrire("ombre.v1", agent=agent["id"], masque=o["masque"],
                       t_decision=d["t_decision"], porte=o["porte"], categorie=o["categorie"],
                       valide=o["valide"], incident=o["incident"], reel_porte=d["porte"],
                       reel_categorie=d["categorie"], reel_valide=d["valide"],
                       latence_s=(o.get("mesure") or {}).get("latence_s"),
                       reponse_brute=o.get("brut"))


def consigner_inachevees(journal, monde, en_reflexion, args):
    """Asynchrone : decisions dont l'effet tomberait apres la fin du run.

    L'appel au modele a eu lieu : sa reponse, sa latence et ses ombres sont
    tracees (rejeu P7), sans aucun effet sur le monde. Un incident
    decision_apres_fin dit pourquoi aucune decision.v1 ne suit.
    """
    for agent_id, d in en_reflexion.items():
        agent = monde.agents[agent_id]
        latence = (d.get("mesure") or {}).get("latence_s")
        journal.ecrire("incident.v1", agent=agent_id, nature="decision_apres_fin",
                       details={"latence_s": latence, "fin": args.jours * MINUTES_PAR_JOUR,
                                "t_effet_prevu": d["t_decision"]
                                + duree_reflexion(agent, d, args)},
                       t_decision=d["t_decision"])
        _traces(journal, agent, d, d["t_decision"])
        _ombres(journal, agent, d)


def enregistrer(journal, monde, agent, d, horloge, dialogue=None):
    """Ecrit la decision, l'incident eventuel et la parole de l'agent.

    Renvoie True si la decision est enregistree, et seulement alors elle peut
    etre appliquee (V5, P4) : une decision refusee par le contrat ne change pas
    l'etat de l'agent ; un incident evenement_non_conforme le dit.

    Temps (P4) : t_decision = minute ou l'agent a percu et decide ; t_effet =
    t_sim = minute de l'enregistrement ; reflexion_min = t_effet - t_decision
    (0 en synchrone). latence_s : duree complete de l'appel au modele, echec
    compris ; null pour un agent a regles. reponse_brute : texte recu, complet.
    """
    llm = agent["moteur"] != "regles"
    t_dec = d.get("t_decision", horloge.minutes)
    latence = (d.get("mesure") or {}).get("latence_s") if llm else None
    perception = d.get("perception")
    brut = (perception or {}).get("reponse_brute") if llm else None
    # V2 (lot 4.1, contrat 1.12) : sens_libre sur toute decision du run, null pour
    # un agent a regles ou une decision inexploitable ; categorie_omise si le
    # modele n'a pas donne de categorie.
    v2 = {}
    if getattr(monde, "version_ephemere", None) == "v2":
        v2 = {"sens_libre": d.get("sens_libre")}
        if "categorie_omise" in d:
            v2["categorie_omise"] = d["categorie_omise"]
    ecrit = journal.ecrire("decision.v1", agent=agent["id"], porte=d["porte"],
                           categorie=d["categorie"], sens=d["sens"], raison=d["raison"],
                           moteur=agent["moteur"], valide=d["valide"],
                           t_decision=t_dec, t_effet=horloge.minutes, latence_s=latence,
                           reflexion_min=horloge.minutes - t_dec, reponse_brute=brut, **v2)
    if ecrit is None:
        # Ce qui a ete vu et recu reste trace (perception, reponse brute), sans effet.
        _non_conforme(journal, agent["id"], "decision.v1", t_dec, latence_s=latence)
    _traces(journal, agent, d, t_dec)
    if ecrit is None:
        return False
    _ombres(journal, agent, d)
    texte = (d.get("publication") or "").strip()
    if not texte:
        return True
    ok, raison = _verifier_avant(journal, "publication.v1", agent=agent["id"], texte=texte,
                                 portee="campus", destinataire=None, t_decision=t_dec)
    if not ok:
        # La decision est appliquee ; seule la parole, refusee, n'est pas publiee.
        _non_conforme(journal, agent["id"], "publication.v1", t_dec, raison=raison)
        return True
    nom_cible = (d.get("destinataire") or "").strip()
    cible = monde.adresser(agent["id"], nom_cible, texte,
                           horloge.minutes, horloge.lisible()) if nom_cible else None
    if cible:
        journal.ecrire("publication.v1", agent=agent["id"], texte=texte,
                       portee="personne", destinataire=cible, t_decision=t_dec)
        if dialogue:
            dialogue.noter(monde, agent["id"], cible, texte, horloge.minutes)
    else:
        # Destinataire inconnu ou absent : le message part sur le reseau public.
        monde.publier(agent["id"], texte, horloge.minutes)
        journal.ecrire("publication.v1", agent=agent["id"], texte=texte,
                       portee="campus", destinataire=None, t_decision=t_dec)
    return True


def appliquer(agent, d, monde, horloge):
    """Ecrit la decision dans l'etat de l'agent.

    Le temps de port s'accumule depuis la decision PRECEDENTE de l'agent, et
    non depuis sa derniere lecture du fil : le relais massif remet la lecture
    a zero sans gonfler le temps de port (et sans lasser la figure populaire).
    """
    ecoule = horloge.minutes - agent.get("derniere_decision", 0)
    if d["porte"]:
        agent["minutes_porte"] += max(0, ecoule)
    agent["porte"] = d["porte"]
    agent["categorie"] = d["categorie"]
    agent["sens"] = d["sens"]
    if d.get("sens_libre"):
        # V2 (lot 4.2) : historique quotidien du sens, la derniere description du jour.
        agent["sens_libre"] = d["sens_libre"]
        jour = horloge.minutes // MINUTES_PAR_JOUR + 1
        h = [x for x in agent.get("historique_sens", []) if x["jour"] != jour]
        agent["historique_sens"] = h + [{"jour": jour, "sens_libre": d["sens_libre"],
                                         "categorie": d["categorie"]}]
    agent["derniere_decision"] = horloge.minutes
    agent["memoire"] = memoriser(agent["memoire"], {
        "genre": "decision",
        "t_sim": horloge.minutes,
        "t_sim_lisible": horloge.lisible(),
        "fait": f"j'ai decide de {'porter' if d['porte'] else 'ne pas porter'} le ruban",
        "raison": d.get("raison", ""),
        # Sens du ruban pour l'agent a cette decision. Garde en memoire, affiche
        # seulement avec --memoire-sens (variante) : le prompt de reference ne change pas.
        "categorie": d.get("categorie"),
    })


def tracer(horloge, agent, d):
    lat = (d.get("mesure") or {}).get("latence_s")
    chrono = f"{lat:5.1f}s" if lat is not None else "     "
    marque = "RUBAN" if d["porte"] else "     "
    alerte = " !" if not d["valide"] else "  "
    print(f"{horloge.lisible()} {agent['nom']:10s} {marque} {d['categorie']:16s} "
          f"{chrono}{alerte}{(d.get('publication') or '')[:48]}")


def traiter_injections(ecoute, monde, journal, horloge):
    """Applique les injections venues de la scene, s'il y en a (exigence D3).

    P5 : injection.v1 porte l'identifiant de la commande (ou local-<seq> si elle
    n'en a pas), ses heures reelles de demande et de reception, la minute que la
    scene affichait, et son statut. V5 : l'evenement est verifie AVANT l'effet ;
    refuse, il n'est pas applique et la commande est isolee dans les rejets
    (origine "commande"), comme les commandes illisibles ou invalides.
    """
    if ecoute is None:
        return
    commandes = ecoute.recuperer()
    for r in getattr(ecoute, "prendre_rejets", lambda: [])():
        journal.isoler(r["commande"], r["raison"], "commande")
        print(f"{horloge.lisible()}  >> COMMANDE REFUSEE {r['raison']}")
    for commande in commandes:
        nature = commande.get("nature", "inconnue")
        source = commande.get("source", "inconnue")
        details = commande.get("details")
        champs = {"commande_id": (commande.get("commande_id")
                                  or f"local-{getattr(journal, 'nb_ecrits', 0)}"),
                  "t_reception_reel": commande.get("t_reception_reel") or cmd.heure_reelle(),
                  "t_demande_reel": commande.get("t_demande_reel"),
                  "t_sim_scene": commande.get("t_sim_scene")}
        statut = "appliquee" if nature in cmd.NATURES else "ignoree"
        ok, raison = _verifier_avant(
            journal, "injection.v1", nature=nature,
            details=(dict(details) if isinstance(details, dict) else details)
            if statut == "appliquee" else {"ignoree": True},
            source=source, statut=statut, **champs)
        if not ok:
            journal.isoler(commande, f"injection non conforme, non appliquee : {raison}",
                           "commande")
            print(f"{horloge.lisible()}  >> INJECTION REFUSEE {nature} : {raison}")
            continue
        nature, details = cmd.appliquer(commande, monde, horloge)
        statut = "ignoree" if details.get("ignoree") else "appliquee"
        journal.ecrire("injection.v1", nature=nature, details=details, source=source,
                       statut=statut, **champs)
        print(f"{horloge.lisible()}  >> INJECTION {nature} {details}")


def relever(monde, journal, horloge):
    ind = monde.indicateurs()
    monde.noter(horloge.minutes, ind)
    journal.ecrire("indicateurs.v1", **ind)
    print(f"{horloge.lisible()}  >> adoption {ind['taux_adoption']:5.0%}   "
          f"sens dominant {ind['sens_dominant']:16s} {ind['part_sens_dominant']:4.0%}")
    return ind


class Telemetrie:
    """Mesures en direct, appel par appel, dans runs/<run>.direct.jsonl.

    Le journal du run reste la reference (rejeu, contrat). Ce fichier-ci sert au
    suivi en direct (direct.py) : en synchrone, les decisions d'un pas ne
    partent dans le journal qu'apres que les 20 agents ont repondu, alors qu'ici
    chaque appel est note a l'instant ou il se termine, avec sa latence. Il ne
    modifie rien a la simulation, et une erreur d'ecriture ne l'arrete jamais.
    """

    def __init__(self, chemin):
        self.chemin = chemin
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        self._f = open(chemin, "w", encoding="utf-8")

    def _ecrire(self, **corps):
        try:
            corps["t_reel"] = datetime.now().isoformat(timespec="milliseconds")
            self._f.write(json.dumps(corps, ensure_ascii=False) + "\n")
            self._f.flush()
        except (OSError, TypeError, ValueError):
            pass

    def debut_pas(self, horloge, ordre):
        self._ecrire(type="debut_pas", t_sim=horloge.minutes, ordre=ordre)

    def appel(self, horloge, agent, d, duree_s):
        m = d.get("mesure") or {}
        inc = d.get("incident") or {}
        rec = (d.get("recuperation") or {}).get("resultats")
        self._ecrire(type="appel", t_sim=horloge.minutes, agent=agent["id"],
                     moteur=agent["moteur"], modele=m.get("modele"),
                     duree_s=round(duree_s, 3), latence_s=m.get("latence_s"),
                     attente_s=m.get("attente_s"), essais=m.get("essais"),
                     tokens_entree=m.get("tokens_entree"), tokens_sortie=m.get("tokens_sortie"),
                     echec=m.get("echec"), valide=d["valide"], incident=inc.get("nature"),
                     porte=d["porte"], categorie=d["categorie"],
                     passages=None if rec is None else len(rec),
                     publie=bool((d.get("publication") or "").strip()))

    def fermer(self):
        try:
            self._f.close()
        except OSError:
            pass


def _decider(decideurs, agent, monde, horloge, t_sim, args):
    """Appelle le moteur de l'agent et note la mesure en direct, si demandee.

    Avec --ombres, la decision d'un agent LLM est reposee juste apres, au meme
    instant et dans le meme etat, une fois par masque (temoin asservi de
    l'indicateur d'emergence). Les ombres partent dans le journal et ne
    touchent pas au monde ; leur latence n'entre pas dans le temps simule.
    """
    decideur = decideurs[agent["id"]]
    t0 = time.perf_counter()
    d = decideur.decider(agent, monde, t_sim, horloge.lisible())
    # Minute de la perception et de la decision, gardee pendant la reflexion
    # (asynchrone) : enregistrer() en tire t_decision et reflexion_min (P4).
    d["t_decision"] = t_sim
    tele = getattr(args, "telemetrie", None)
    if tele:
        tele.appel(horloge, agent, d, time.perf_counter() - t0)
    masques = getattr(args, "ombres", None) or []
    if masques and isinstance(decideur, DecideurLLM):
        documents = (d.get("recuperation") or {}).get("resultats") or []
        d["ombres"] = [decideur.ombre(agent, monde, t_sim, horloge.lisible(), m, documents)
                       for m in masques]
        args.appels_ombres = getattr(args, "appels_ombres", 0) + len(masques)
    return d


def tourner_synchrone(monde, decideurs, journal, horloge, args, ecoute=None):
    """Tous les agents decident au meme pas de temps, sur l'etat precedent.

    Sauf les pionnieres, qui se relaient : une sur deux reevalue a chaque pas.
    Toutes ensemble, elles voyaient le meme etat, abandonnaient le meme jour
    puis revenaient le meme jour, et l'adoption oscillait avec une periode de
    deux pas (13 runs sur 30 en baseline, 24 sur 30 dans le temoin). Ce n'etait
    pas un phenomene du campus mais un artefact de la simultaneite.
    --pionnieres-simultanees retablit l'ancien comportement pour le montrer.
    """
    fin = args.jours * MINUTES_PAR_JOUR
    pionnieres = [a["id"] for a in monde.agents.values() if a["profil"] == "pionnier"]
    phase = {aid: i % 2 for i, aid in enumerate(pionnieres)}
    if getattr(args, "pionnieres_simultanees", False):
        phase = {}
    relever(monde, journal, horloge)
    while horloge.minutes < fin:
        horloge.aller_a(horloge.minutes + args.pas_min)
        traiter_injections(ecoute, monde, journal, horloge)
        pas = horloge.minutes // args.pas_min
        decisions = []
        if getattr(args, "telemetrie", None):
            args.telemetrie.debut_pas(horloge, [
                a["id"] for a in monde.agents.values()
                if not (a["id"] in phase and (pas + phase[a["id"]]) % 2)])
        for agent in monde.agents.values():
            if agent["id"] in phase and (pas + phase[agent["id"]]) % 2:
                continue
            d = _decider(decideurs, agent, monde, horloge, horloge.minutes, args)
            monde.marquer_lu(agent, horloge.minutes)
            decisions.append((agent, d))
            tracer(horloge, agent, d)
        # Simultaneite : on n'applique qu'apres avoir interroge tout le monde.
        dialogue = getattr(args, "dialogue", None)
        for agent, d in decisions:
            if enregistrer(journal, monde, agent, d, horloge, dialogue):
                appliquer(agent, d, monde, horloge)
        if dialogue:
            # Apres les decisions du pas : chacun parle depuis son choix du jour.
            dialogue.mener(journal, monde, horloge)
        if horloge.minutes % args.releve_min == 0:
            relever(monde, journal, horloge)


def lire_temps_decision(config, agents):
    """V2 (lot 3) : duree simulee de chaque decision, fixee par la configuration
    (ephemere_v2.temps_decision), en minutes. None = V1 : la duree vient de la
    latence reelle du modele (--minutes-par-seconde).

      {"constante": 45}                                  meme duree pour tous
      {"par_moteur": {"llm_grand": 60, "regles": 0}}     une duree par moteur
    Un moteur present dans la population mais absent de par_moteur arrete le run.
    """
    bloc = (config.get("ephemere_v2") or {}).get("temps_decision")
    if not bloc:
        return None
    if "constante" in bloc:
        duree = int(bloc["constante"])
        durees = {a["moteur"]: duree for a in agents}
    else:
        par_moteur = bloc.get("par_moteur") or {}
        manquants = sorted({a["moteur"] for a in agents} - set(par_moteur))
        if manquants:
            raise SystemExit("ephemere_v2.temps_decision.par_moteur : moteur(s) sans duree : "
                             + ", ".join(manquants))
        durees = {m: int(v) for m, v in par_moteur.items()}
    if any(v < 0 for v in durees.values()):
        raise SystemExit(f"ephemere_v2.temps_decision : duree negative {durees}")
    return durees


def duree_reflexion(agent, d, args):
    """Minutes simulees entre la perception et l'effet d'une decision (asynchrone).

    V1 : latence reelle de l'appel * --minutes-par-seconde (inchange).
    V2 : duree fixee par la configuration, independante de la latence reelle ;
    la latence reelle reste journalisee (decision.v1.latence_s) a cote du temps
    simule (decision.v1.reflexion_min)."""
    durees = getattr(args, "temps_decision_v2", None)
    if durees is not None:
        # Le contrat (decision.v1) impose reflexion_min = 0 a un agent a regles :
        # sa duree est consommee AVANT la decision (attente_avant_decision).
        return 0 if agent["moteur"] == "regles" else durees[agent["moteur"]]
    latence = (d.get("mesure") or {}).get("latence_s") or 0
    return int(latence * args.minutes_par_seconde)


def attente_avant_decision(agent, args):
    """V2, asynchrone : un agent a regles attend sa duree configuree avant de decider
    (puis decide avec reflexion_min = 0, comme l'exige le contrat), la ou un agent
    LLM decide puis voit sa decision prendre effet apres la meme duree. Les deux ont
    donc la meme cadence ; difference : l'agent a regles percoit le monde a la fin
    de l'attente, l'agent LLM au debut. V1 et regles a 0 : aucune attente."""
    durees = getattr(args, "temps_decision_v2", None)
    if durees is None or agent["moteur"] != "regles":
        return 0
    return durees.get("regles", 0)


def tourner_asynchrone(monde, decideurs, journal, horloge, args, rng, ecoute=None):
    """Chacun decide a sa cadence. Le monde change entre deux agents.

    Le temps que met le modele a repondre est converti en temps simule
    (--minutes-par-seconde) : un gros modele lent reflechit donc plus
    longtemps dans le monde, et son avis arrive apres celui des autres. La
    latence est celle de l'appel complet, echec compris (P4) : un appel qui
    echoue a pris du temps, il en consomme aussi dans le monde.

    Releves (P4) : le releve de la minute R est fait apres tous les effets dates
    R, et les releves continuent jusqu'a la fin du run, meme si plus aucun agent
    ne se reveille avant.
    """
    fin = args.jours * MINUTES_PAR_JOUR
    echeancier = Echeancier()
    for agent in monde.agents.values():
        echeancier.planifier(agent["heure_reveil"] + agent["decalage_min"], agent["id"])
    # Decisions prises mais pas encore effectives : l'agent reflechit encore.
    # Elles reviennent par l'echeancier a t + reflexion, si bien que l'horloge
    # n'a jamais a reculer quand un autre agent se reveille entre-temps.
    en_reflexion = {}
    en_attente = set()      # agents a regles qui attendent leur duree avant de decider
    prochaine_releve = 0
    relever(monde, journal, horloge)

    while len(echeancier):
        t_sim, agent_id = echeancier.prochain()
        if t_sim > fin:
            break
        while prochaine_releve + args.releve_min < t_sim:
            prochaine_releve += args.releve_min
            horloge.aller_a(prochaine_releve)
            relever(monde, journal, horloge)
        horloge.aller_a(t_sim)
        traiter_injections(ecoute, monde, journal, horloge)
        agent = monde.agents[agent_id]

        if agent_id in en_reflexion:
            d = en_reflexion.pop(agent_id)
        else:
            attente = attente_avant_decision(agent, args)
            if attente and agent_id not in en_attente:
                en_attente.add(agent_id)
                echeancier.planifier(t_sim + attente, agent_id)
                continue
            en_attente.discard(agent_id)
            d = _decider(decideurs, agent, monde, horloge, t_sim, args)
            monde.marquer_lu(agent, t_sim)
            reflexion = duree_reflexion(agent, d, args)
            if reflexion:
                en_reflexion[agent_id] = d
                echeancier.planifier(t_sim + reflexion, agent_id)
                continue
        tracer(horloge, agent, d)
        dialogue = getattr(args, "dialogue", None)
        if enregistrer(journal, monde, agent, d, horloge, dialogue):
            appliquer(agent, d, monde, horloge)
        if dialogue:
            dialogue.mener(journal, monde, horloge)
        echeancier.planifier(horloge.minutes + agent["cadence_min"]
                             + rng.randint(-120, 120), agent_id)
    # Releves restants jusqu'a la fin du run, effets de la derniere minute compris.
    while prochaine_releve + args.releve_min <= fin:
        prochaine_releve += args.releve_min
        horloge.aller_a(prochaine_releve)
        relever(monde, journal, horloge)
    consigner_inachevees(journal, monde, en_reflexion, args)


def analyser(argv=None):
    """Arguments de la ligne de commande (argv : None = sys.argv)."""
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agents", type=int, default=12, help="nombre d'agents (C2)")
    p.add_argument("--jours", type=int, default=30, help="duree simulee, en jours")
    p.add_argument("--mode", choices=["synchrone", "asynchrone"], default="synchrone")
    p.add_argument("--graine", type=int, default=42)
    p.add_argument("--config", default=os.path.join(RACINE, "config", "tessaline.json"))
    p.add_argument("--fournisseur", default="ollama", help="ollama, colibri, groq ou openrouter")
    p.add_argument("--injection", action="append", default=None, metavar="NATURE@JOUR",
                   help="injection programmee avant le run, au debut du jour JOUR (J1 = "
                        "minute 0), ex. tendance_rivale@12 ; repetable")
    p.add_argument("--pause", type=float, default=0.0,
                   help="secondes entre deux appels LLM, pour rester sous le quota")
    p.add_argument("--attente-max", type=float, default=90,
                   help="abandonne l'appel si le quota demande d'attendre plus (s)")
    p.add_argument("--minutes-par-seconde", type=float, default=5.0,
                   help="minutes simulees par seconde de reflexion du modele (mode asynchrone)")
    p.add_argument("--pas-min", type=int, default=MINUTES_PAR_JOUR,
                   help="pas de temps du mode synchrone, en minutes simulees")
    p.add_argument("--pionnieres-simultanees", action="store_true",
                   help="mode synchrone : toutes les pionnieres reevaluent au meme pas "
                        "(artefact d'oscillation, garde pour comparaison)")
    p.add_argument("--releve-min", type=int, default=MINUTES_PAR_JOUR,
                   help="intervalle entre deux releves d'indicateurs")
    p.add_argument("--tout-regles", action="store_true",
                   help="aucun agent LLM : c'est la baseline de l'exigence E1")
    p.add_argument("--tout-grand", action="store_true",
                   help="tous les agents sur le grand modele : reference de l'exigence E5")
    p.add_argument("--meneurs-llm", action="store_true",
                   help="seuls pionniers et figure populaire en LLM, le reste en regles")
    p.add_argument("--modele-social", choices=["v1", "v2"], default="v1",
                   help="v1 : modele a profils, reference des runs du 21 octobre ; "
                        "v2 : modele a traits, reseau et croyances (regles seules pour l'instant)")
    p.add_argument("--cloisonne", action="store_true",
                   help="v2 : reseau sans ponts, rien ne passe d'un groupe a l'autre")
    p.add_argument("--canal-public-coupe", action="store_true",
                   help="v2 : personne ne publie ni ne lit sur le reseau interne")
    p.add_argument("--reglage", action="append", default=[], metavar="CLE=VALEUR",
                   help="v2 : surcharge de config['decision'], ex. distinction=false, "
                        "lassitude.actif=false, alpha=0 (valeur lue en JSON)")
    p.add_argument("--lassitude-suiveurs", action="store_true",
                   help="v1.1 : les suiveurs a regles quittent quand plus aucun meneur ne porte")
    p.add_argument("--lassitude-proba", action="store_true",
                   help="V2 : un agent a regles qui porte peut se lasser, avec une "
                        "probabilite qui croit avec ses jours de port et quand il ne voit "
                        "aucun meneur (parametres dans ephemere_v2.lassitude_proba)")
    p.add_argument("--sortie-structuree", action="store_true",
                   help="schema JSON impose au modele (Ollama le respecte a la generation) "
                        "puis verifie : moins de reponses inexploitables (A4)")
    p.add_argument("--definitions", choices=["courtes", "nettes"], default="courtes",
                   help="definitions des six sens dans le prompt et le schema ; nettes = "
                        "celles testees le 30 octobre et non retenues (sens_a_priori.py)")
    p.add_argument("--ombres", nargs="+", choices=MASQUES, default=[], metavar="MASQUE",
                   help="temoin asservi : chaque decision LLM est reposee avec ce masque "
                        f"({', '.join(MASQUES)}), sans etre appliquee ; un appel de plus "
                        "par masque et par decision")
    p.add_argument("--memoire-sens", action="store_true",
                   help="variante experimentale (jamais dans la reference) : chaque souvenir de "
                        "decision rappelle a l'agent LLM ce que le ruban voulait dire pour lui")
    p.add_argument("--sans-memoire", action="store_true",
                   help="V2 (lot 6) : le prompt des agents LLM ne montre ni souvenirs de "
                        "decisions, ni souvenirs d'echanges, ni historique du sens ; le reste "
                        "du prompt est identique et le sens libre reste demande")
    p.add_argument("--conversation", type=int, default=0, metavar="N",
                   help="A2 : au plus N conversations privees par jour entre agents LLM ; "
                        "chaque conversation coute --repliques - 1 appels de plus")
    p.add_argument("--repliques", type=int, default=3,
                   help="repliques par conversation, message d'ouverture compris")
    p.add_argument("--energie", choices=["auto", "non"], default="auto",
                   help="mesure l'energie avec CodeCarbon s'il est installe (E4)")
    p.add_argument("--corpus", default=os.path.join(RACINE, "corpus"),
                   help="dossier de la base de connaissances (exigence F1)")
    p.add_argument("--passages", type=int, default=3,
                   help="nombre de passages retrouves par decision")
    p.add_argument("--kafka", nargs="?", const="localhost:9092", default=None,
                   metavar="SERVEUR",
                   help="publie aussi les evenements dans Kafka (defaut localhost:9092)")
    p.add_argument("--nom", default=None)
    p.add_argument("--dossier", default=None,
                   help="dossier ou ecrire le run (defaut : runs/) ; lot 9 : un dossier par "
                        "campagne, un autre pour le run de validation")
    return p.parse_args(argv)


def main(argv=None):
    args = analyser(argv)
    if args.modele_social == "v2":
        return executer_v2(args)
    return executer_v1(args, dossier=getattr(args, "dossier", None))


def parametres_du_run(args):
    """run.v2.parametres (contrat 1.11.0) : ce que le rejeu ne peut pas deduire du
    journal. minutes_par_seconde est fige meme en synchrone (D3)."""
    return {"pas_min": args.pas_min, "releve_min": args.releve_min,
            "minutes_par_seconde": float(args.minutes_par_seconde),
            "pionnieres_simultanees": bool(args.pionnieres_simultanees),
            "passages": args.passages}


def executer_v1(args, dossier=None, client=None, ecoute=None, entete_archive=None):
    """Un run du modele social v1 (ou v1.1). Renvoie le chemin du journal.

    Par defaut tout vient des arguments et le run est ecrit dans runs/, avec son
    archive (P3). Le rejeu (P7) passe :
      dossier         ou ecrire (un dossier temporaire, jamais runs/) ;
      client          le client qui rend les reponses enregistrees ;
      ecoute          les injections du journal ; lier(journal) est appele s'il existe ;
      entete_archive  le champ archive de l'en-tete d'origine : aucune archive
                      n'est ecrite, l'en-tete la reprend telle quelle.
    """
    dossier = dossier or os.path.join(RACINE, "runs")
    nom = args.nom or f"{args.mode}_{datetime.now():%Y%m%d_%H%M%S}"
    reserver_nom(nom, dossier)

    rng = random.Random(args.graine)
    agents, config = population.construire(args.config, args.agents, args.graine)
    resume = population.resume(agents)
    print(f"Tessaline, {resume['total']} agents")
    print(f"  profils : {resume['par_profil']}")
    print(f"  moteurs : {resume['par_moteur']}")

    base = Base(args.corpus)
    print(f"  corpus  : {base.resume()}")
    decideurs, client = fabriquer_decideurs(agents, args, config, base=base, client=client)
    if args.conversation and client:
        from ephemere.dialogue import Dialogue
        args.dialogue = Dialogue(decideurs, args.conversation, args.repliques)
        print(f"  conversations : {args.conversation} par jour au plus, "
              f"{args.repliques} repliques chacune")
    if args.sortie_structuree and client:
        print("  sortie structuree : schema JSON impose et verifie")
    print()
    monde = Monde(agents, config.get("perception"))
    # V2 (lot 2) : perception imparfaite, seulement si la configuration la demande.
    from ephemere.perception_v2 import PerceptionV2
    monde.perception_v2 = PerceptionV2.depuis_config(config, args.graine)
    monde.version_ephemere = version_ephemere(config)
    # V2 (lot 3) : duree simulee des decisions fixee par la configuration.
    args.temps_decision_v2 = lire_temps_decision(config, agents)
    horloge = Horloge(0)

    bus = None
    if args.kafka:
        from ephemere.bus import Bus
        bus = Bus(args.kafka, nom_run=nom)   # echoue vite, avant tout appel LLM
        if ecoute is None:
            # Injections venues de la scene (D3), adressees a ce run seulement (P5).
            ecoute = cmd.Ecoute(args.kafka, run=nom)
    # Injections programmees (--injection NATURE@JOUR) : fixees avant le run,
    # appliquees au debut du jour dit, reproductibles (pas de clic).
    programme = cmd.lire_programme(getattr(args, "injection", None), args.jours)
    if programme:
        ecoute = cmd.InjectionsProgrammees(programme, horloge, ecoute)

    if sum([args.tout_regles, args.tout_grand, args.meneurs_llm]) > 1:
        raise SystemExit("--tout-regles, --tout-grand et --meneurs-llm s'excluent.")
    parametres = parametres_du_run(args)
    if min(args.pas_min, args.releve_min) <= 0 or not args.minutes_par_seconde > 0 \
            or args.passages < 0:
        # Refuses par le contrat (run.v2.parametres) : arret avant tout fichier.
        raise SystemExit(f"parametres invalides : {parametres}")
    if entete_archive is None:
        # P3 : config, corpus, prompts, arguments et etat du code, figes avant le run.
        from ephemere import archive
        entete_archive = archive.creer(dossier, nom, args, args.config, args.corpus)
    mesureur = Energie(args.energie == "auto", nom)
    args.telemetrie = Telemetrie(os.path.join(dossier, f"{nom}.direct.jsonl"))
    t0 = time.perf_counter()
    interrompu = False
    with Journal(dossier, nom, horloge, bus=bus) as journal:
        if hasattr(ecoute, "lier"):
            ecoute.lier(journal)
        journal.ecrire("run.v2", mode=args.mode, nb_agents=len(agents),
                       graine=args.graine, jours=args.jours,
                       config=os.path.basename(args.config),
                       version_contrat=(VERSION_CONTRAT_V2 if version_ephemere(config)
                                        else VERSION_CONTRAT),
                       modele_social="v1.1" if args.lassitude_suiveurs else "v1",
                       corpus=os.path.basename(os.path.normpath(args.corpus)),
                       graine_llm=bool(client),
                       sortie_structuree=bool(args.sortie_structuree and client),
                       definitions=args.definitions if client else None,
                       conversation={"par_jour": args.conversation if client else 0,
                                     "repliques": args.repliques},
                       ombres=list(args.ombres) if client else [],
                       memoire_sens=bool((args.memoire_sens or jours_memoire_sens(config))
                                         and client
                                         and not getattr(args, "sans_memoire", False)),
                       **({"version_ephemere": version_ephemere(config)}
                          if version_ephemere(config) else {}),
                       temperature=client.temperature if client else None,
                       empreinte_prompt=empreinte_prompt(config),
                       modeles=client.empreintes() if client else None,
                       parametres=parametres, archive=entete_archive)
        # Qui habite ce monde. Publie dans le flux pour que tout consommateur
        # puisse afficher des noms et des groupes sans fichier annexe.
        # seuil (D2) : le seuil personnel d'un agent a regles, pour que
        # l'inspection montre la regle reellement appliquee. Les elements de la
        # liste sont libres en contrat 1.x : ajout sans changement de version.
        journal.ecrire("population.v1", resume=resume, agents=[
            {**{k: a[k] for k in ("id", "nom", "profil", "groupe", "moteur", "porte")},
             **({"seuil": a["seuil"]} if a["moteur"] == "regles" and "seuil" in a else {})}
            for a in agents])
        mesureur.demarrer()
        try:
            if args.mode == "synchrone":
                tourner_synchrone(monde, decideurs, journal, horloge, args, ecoute)
            else:
                tourner_asynchrone(monde, decideurs, journal, horloge, args, rng, ecoute)
        except KeyboardInterrupt:
            interrompu = True
            print("\n!! Run arrete a la main. Les evenements deja ecrits restent valides.")

        journal.ecrire("energie.v1", **mesureur.arreter())
        journal.ecrire("coherence.v1", **_controler_coherence(journal.chemin))
        bilan = client.bilan() if client else {
            "appels": 0, "tokens_entree": 0, "tokens_sortie": 0,
            "temps_llm_s": 0.0, "temps_attente_s": 0.0, "erreurs": 0, "par_taille": {}}
        incidents = _compter_incidents(journal.chemin)
        journal.ecrire("bilan.v1", appels=bilan["appels"],
                       tokens_entree=bilan["tokens_entree"],
                       tokens_sortie=bilan["tokens_sortie"],
                       duree_run_s=round(time.perf_counter() - t0, 2),
                       interrompu=interrompu, incidents=incidents,
                       par_taille=bilan["par_taille"],
                       # Comprises dans appels : a retrancher pour le cout du phenomene (E4).
                       appels_ombres=getattr(args, "appels_ombres", 0))
        ecrits, rejets, chemin = journal.nb_ecrits, journal.nb_rejets, journal.chemin
    args.telemetrie.fermer()
    if version_ephemere(config) and entete_archive is not None and not interrompu \
            and getattr(args, "sorties_v2", True):
        # V2 (lot 5.1, 5.4) : manifeste et resume, a cote du journal. Le rejeu
        # (sorties_v2=False) ne les ecrit pas.
        from ephemere.metriques_v2 import ecrire_sorties_v2
        for f in ecrire_sorties_v2(chemin, args, args.config, config):
            print(f"Ecrit {f}")

    print(f"\n{ecrits} evenements conformes, {rejets} rejetes, {incidents} incidents d'agent")
    if bilan["appels"]:
        print(f"Appels LLM : {bilan['appels']}, "
              f"{bilan['tokens_entree']} tokens entree, "
              f"{bilan['tokens_sortie']} tokens sortie")
        for taille, c in sorted(bilan["par_taille"].items()):
            print(f"  {taille:10s} {c['modele']:38s} {c['appels']:4d} appels, "
                  f"latence moyenne {c['latence_moy_s']}s")
        print(f"Temps : LLM {bilan['temps_llm_s']}s, attente {bilan['temps_attente_s']}s")
    print(f"Run enregistre dans {chemin}")
    return chemin


class Energie:
    """Energie de la machine locale pendant le run, via CodeCarbon (E4).

    Avec Ollama, c'est l'energie de l'inference elle-meme. Avec une API, la
    mesure ne couvre que la machine locale : le cout du serveur distant s'estime
    a part (EcoLogits, par exemple), et la note le dit.
    """

    def __init__(self, active, nom_run):
        self.suivi = None
        self.note = ""
        if not active:
            self.note = "mesure desactivee (--energie non)"
            return
        try:
            from codecarbon import OfflineEmissionsTracker
        except ImportError:
            self.note = "CodeCarbon absent : pip install codecarbon"
            return
        self.suivi = OfflineEmissionsTracker(
            project_name=nom_run, country_iso_code="MAR", log_level="error",
            save_to_file=False)

    def demarrer(self):
        if self.suivi:
            self.suivi.start()

    def arreter(self):
        if not self.suivi:
            return {"outil": None, "kwh": None, "co2_kg": None,
                    "portee": "machine locale", "note": self.note}
        co2 = self.suivi.stop()
        donnees = getattr(self.suivi, "final_emissions_data", None)
        kwh = getattr(donnees, "energy_consumed", None)
        return {"outil": "codecarbon", "kwh": None if kwh is None else float(kwh),
                "co2_kg": None if co2 is None else float(co2),
                "portee": "machine locale",
                "note": "inference locale comprise si le fournisseur est ollama"}


def executer_v2(args, dossier=None):
    """Un run du modele social v2. La graine est la repetition r (ephemere/graines.py).

    dossier : ou ecrire (defaut runs/), comme executer_v1 ; les tests passent un
    dossier temporaire. Avec --kafka, les evenements sont publies apres leur
    ecriture dans le journal, comme en v1 (Phase 2.1) : le bus ne lit rien et ne
    change rien au run. Le v2 ne lit pas encore les commandes de la scene.
    """
    if getattr(args, "injection", None):
        raise SystemExit("--injection : non prise en charge par le modele social v2 (traits) ; "
                         "seulement par le simulateur de la fiche (V1 et V2 d'Ephemere).")
    from ephemere import boucle_v2, population_v2, reseau as reseau_v2
    from ephemere.regles_v2 import ReglesV2

    if not args.tout_regles:
        raise SystemExit("v2 : seuls les agents a regles existent pour l'instant (--tout-regles). "
                         "Les agents LLM v2 arrivent a l'etape 8.")
    if args.mode != "synchrone":
        raise SystemExit("v2 : seul le mode synchrone existe pour l'instant.")
    dossier = dossier or os.path.join(RACINE, "runs")
    nom = args.nom or f"v2_{datetime.now():%Y%m%d_%H%M%S}"
    reserver_nom(nom, dossier)
    if args.config == os.path.join(RACINE, "config", "tessaline.json"):
        args.config = os.path.join(RACINE, "config", "tessaline_v2.json")
    reglages = {}
    for r in args.reglage:
        cle, _, valeur = r.partition("=")
        reglages[cle] = json.loads(valeur)
    monde, config, graines, liens = boucle_v2.construire(
        args.config, args.agents, args.graine, cloisonne=args.cloisonne,
        canal_public=not args.canal_public_coupe, reglages=reglages)
    agents = list(monde.agents.values())
    for a in agents:
        a["moteur"] = "regles"
    regles = ReglesV2(config["decision"], graines["dynamique"])
    decideurs = {a["id"]: regles for a in agents}
    resume = population.resume(agents)
    print(f"Tessaline v2, {resume['total']} agents, repetition r = {args.graine}")
    print(f"  profils : {resume['par_profil']}")
    print(f"  reseau  : {reseau_v2.resume(agents, liens)}")
    if reglages:
        print(f"  reglages: {reglages}")
    print()

    horloge = Horloge(0)
    bus = None
    if args.kafka:
        from ephemere.bus import Bus
        bus = Bus(args.kafka, nom_run=nom)   # echoue vite, avant le premier evenement
    mesureur = Energie(args.energie == "auto", nom)
    t0 = time.perf_counter()
    interrompu = False
    with Journal(dossier, nom, horloge, bus=bus) as journal:
        journal.ecrire("run.v2", mode=args.mode, nb_agents=len(agents), graine=args.graine,
                       jours=args.jours, config=os.path.basename(args.config),
                       version_contrat=VERSION_CONTRAT, modele_social="v2",
                       cloisonne=args.cloisonne, canal_public=not args.canal_public_coupe,
                       reglages=reglages, decision=config["decision"])
        journal.ecrire("population.v2", resume=resume, graines=graines,
                       agents=population_v2.decrire(agents))
        journal.ecrire("reseau.v1", liens=liens, resume=reseau_v2.resume(agents, liens),
                       cloisonne=args.cloisonne)
        mesureur.demarrer()

        def afficher(h, ind):
            print(f"{h.lisible()}  >> adoption {ind['taux_adoption']:5.0%}   "
                  f"sens dominant {ind['sens_dominant']:16s} {ind['part_sens_dominant']:4.0%}")
        try:
            boucle_v2.tourner(monde, config, decideurs, journal, horloge, args.jours, afficher)
        except KeyboardInterrupt:
            interrompu = True
            print("\n!! Run arrete a la main. Les evenements deja ecrits restent valides.")
        journal.ecrire("energie.v1", **mesureur.arreter())
        journal.ecrire("coherence.v1", **_controler_coherence(journal.chemin))
        journal.ecrire("bilan.v1", appels=0, tokens_entree=0, tokens_sortie=0,
                       duree_run_s=round(time.perf_counter() - t0, 2), interrompu=interrompu,
                       incidents=_compter_incidents(journal.chemin), par_taille={})
        ecrits, rejets, chemin = journal.nb_ecrits, journal.nb_rejets, journal.chemin
    print(f"\n{ecrits} evenements conformes, {rejets} rejetes")
    print(f"Run enregistre dans {chemin}")


def _controler_coherence(chemin):
    """Total des controles C6 du run, relus dans le journal comme les incidents."""
    controles, details = 0, []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if '"perception.v1"' not in ligne:
                continue
            e = json.loads(ligne)
            controles += 1
            for v in e["violations_c6"]:
                details.append({"agent": e["agent"], "t_sim": e["t_sim"], **v})
    return {"controles": controles, "violations": len(details), "details": details[:50]}


def _compter_incidents(chemin):
    """Nombre d'evenements incident.v1 du run (taux de sortie de role, A4).

    Sans decision_apres_fin (asynchrone, P4) : une decision coupee par la fin du
    run n'est pas une anomalie de l'agent."""
    n = 0
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if '"incident.v1"' in ligne and '"decision_apres_fin"' not in ligne:
                n += 1
    return n


if __name__ == "__main__":
    main()
