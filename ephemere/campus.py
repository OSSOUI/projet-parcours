"""Reconstruction de l'etat du campus a partir du flux d'evenements.

Le pont ne garde aucun etat de la simulation : il le RECONSTRUIT en lisant les
evenements, exactement comme le fera n'importe quel consommateur du topic. C'est
ce qui rend le rejeu d'un fichier (E3) strictement equivalent a une lecture en
direct de Kafka.

C'est aussi ici qu'est pose t_traitement (exigences C3 et C7) : le producteur
dit QUAND l'evenement s'est produit dans le monde, le consommateur dit QUAND il
l'a traite. L'ecart entre les deux est la latence du systeme, et elle se mesure.

Modele social v2 : le pont garde en plus le reseau (reseau.v1), les croyances
et les termes du score (decision.v2), et resout les sources citees par une
decision (ids o, m et p) en phrases lisibles. La scene peut ainsi dire
POURQUOI un agent a change de sens sans rien recalculer (exigence D2).

Inspection fidele (D2, moteur v1) : pour un agent LLM, la memoire affichee est
celle que son dernier prompt a reellement recue. perception.v1 dit quels
souvenirs ont ete choisis ; les lignes sont remises en forme par la fonction
meme du prompt (agents_llm.souvenirs), avec la raison de chaque decision lue
dans son decision.v1. Pour un agent a regles, la regle et son seuil personnel
(population.v1) sont exposes. L'ancienne memoire reconstruite reste a cote.

Indicateur d'emergence (B2) : EmergenceFlux applique au flux la definition
d'emergence.py (accord exprime des agents LLM, Delta A provisoire, puis valide
au bilan.v1). Il est expose a part : taux_adoption et part_sens_dominant
restent ceux de tout le campus, sous leur propre nom.

Robustesse (F4) : chaque evenement est verifie contre le contrat AVANT de
toucher a l'etat, avec le regime de l'en-tete du run en cours. Un evenement mal
forme, d'un schema inconnu ou d'une version inconnue est rejete : l'etat reste
celui d'avant, le rejet est compte par raison et garde (les derniers), et les
evenements suivants sont traites normalement. Rien n'est ecarte en silence.
"""
import copy
from collections import Counter, OrderedDict
from datetime import datetime

from . import contrat
from .agents_llm import souvenirs as mettre_en_forme_souvenirs
from .contrat import SCHEMAS_RUN, SENS, SENS_V2, modele_social
from .emergence_flux import EmergenceFlux
from .horloge import Horloge
from .regles_v1 import regle_lisible

# Contre-tendance (affichage, pas indicateur de l'etude) : au moins 15 % du
# campus, et au moins 2 agents, qui le meme jour se mettent a porter le ruban
# par ironie, ou l'enlevent.
PART_ENSEMBLE = 0.15

# Ids d'observation, de message et de publication gardes pour resoudre les
# sources : la fenetre de perception est de 3 jours, 20 agents en voient
# environ 5 par jour chacun, la marge est large.
IDS_GARDES = 5000

# Rejets gardes en detail (le compte, lui, est complet).
REJETS_GARDES = 50

# Champs que le consommateur ajoute lui-meme : ils ne viennent pas du producteur
# et ne se verifient pas (en contrat 2.x strict, un champ inconnu est refuse).
CHAMPS_DU_CONSOMMATEUR = ("delai_ms",)
# Signature des articles injectes, telle que commandes.appliquer la pose dans le
# fil du monde (le message anonyme porte la sienne dans details.auteur).
AUTEURS_INJECTION = {"relais_massif": "Le journal etudiant",
                     "tendance_rivale": "Atelier serigraphie"}


def _entier(x):
    return isinstance(x, int) and not isinstance(x, bool)


class Campus:
    def __init__(self, agents=None, en_direct=True, valider=True):
        self.profils = {a["id"]: a for a in (agents or [])}
        # En rejeu, t_emission date du run d'origine : l'ecart avec
        # t_traitement ne mesurerait que l'anciennete du fichier.
        self.en_direct = en_direct
        # valider=False : evenements partiels construits a la main par certains
        # tests d'affichage. Le pont et les rejeux valident toujours.
        self.valider = valider
        # Rejets cumules sur toute la vie du consommateur (un evenement rejete
        # peut ne pas appartenir au run en cours) ; voir aussi rejets_du_run.
        self.rejets = 0
        self.rejets_par_raison = Counter()
        self.derniers_rejets = []
        self.dernier_rejet = None
        self.reinitialiser(None)

    def reinitialiser(self, run):
        self.run = run
        self.t_sim = 0
        self.t_sim_lisible = "J01 00:00"
        self.agents = {}
        self.fil = []
        self.historique = []
        self.incidents = Counter()
        self.latences_ms = []     # duree du traitement dans le pont
        self.delais_ms = []       # t_traitement - t_emission, exigence C7
        self.vus = 0
        self.modele_social = "v1"
        self.cloisonne = False
        self.liens = []
        self.ids = OrderedDict()  # id o/m/p -> phrase lisible
        self.injections = []      # D3 : reperees sur la courbe pour en voir l'effet
        self.regards = []         # v2 : [qui voit, qui est vu, via, porte], jour en cours
        self.regards_t = None
        self.jours = None
        self.sens_groupes = []    # B1 : par releve, le sens de chaque groupe
        self.contre_tendances = []
        self._releve_avant = None
        self.dernier_seq = None   # seq du dernier evenement applique (contrat 1.9.0)
        self.doublons = 0         # recus deux fois (renvoi Kafka), ignores
        self.trous = 0            # seq sautes : evenements jamais recus
        self.regime = None        # regime du contrat lu dans l'en-tete (None = regles 1.x)
        self.rejets_du_run = 0    # rejets survenus depuis l'en-tete de ce run
        self.memoire_sens = False # en-tete : les souvenirs de decision disent le sens (variante)
        # B2 : l'indicateur d'emergence valide (emergence.py), au fil du flux.
        self.emergence = EmergenceFlux()
        self._raisons = {}        # (agent, t_sim) -> raison de sa decision.v1 (non diffuse)
        # Bande d'etat de la scene (demo du 17/12) : seulement ce que portent deja
        # l'en-tete du run, les horodatages des evenements, les decisions recues et
        # le bilan. Rien n'est estime : une valeur absente reste None (N/D a l'ecran).
        self.execution = {"mode": None, "modeles": {}, "t_emission_debut": None,
                          "t_emission_dernier": None, "duree_reelle_s": None,
                          "decisions": {"llm": 0, "regles": 0}, "bilan": None}

    def _agent(self, aid):
        if aid not in self.agents:
            p = self.profils.get(aid, {})
            self.agents[aid] = {
                "id": aid, "nom": p.get("nom", aid.capitalize()),
                "profil": p.get("profil", "?"), "groupe": p.get("groupe", "?"),
                "moteur": p.get("moteur", "?"), "porte": bool(p.get("porte", False)),
                "categorie": "aucun_sens", "sens": "", "raison": "",
                "memoire": [], "valide": True, "derniere_maj": None,
                "traits": p.get("traits"),
                "seuil": p.get("seuil"), "regle": None, "memoire_injectee": None,
                # Refonte visuelle : instant ou l'agent a retire le ruban qu'il portait,
                # d'apres ses seules decisions recues ; None s'il le porte ou ne l'a
                # jamais retire depuis le debut du flux.
                "abandon": None,
            }
        return self.agents[aid]

    def deja_vu(self, evt, cle=None):
        """Vrai pour un evenement de ce run deja applique : Kafka livre au moins
        une fois, un renvoi ne doit pas compter deux fois la meme decision.
        Un evenement sans seq (run anterieur a 1.9.0) n'est jamais ecarte."""
        if not isinstance(evt, dict):
            return False          # rejete ensuite par appliquer, jamais pris pour un doublon
        seq = evt.get("seq")
        if not _entier(seq) or self.dernier_seq is None or (cle or evt.get("run")) != self.run:
            return False
        if seq <= self.dernier_seq:
            self.doublons += 1
            return True
        return False

    def verifier(self, evt, cle=None):
        """Raison du rejet de evt, ou None s'il respecte le contrat.

        L'evenement n'est pas modifie (le contrat convertit certains entiers en
        flottants : la verification porte sur une copie). Le regime est celui de
        l'en-tete du run en cours ; pour un autre run, ou avant tout en-tete, ce
        sont les regles 1.x, les plus tolerantes. Un en-tete se verifie toujours
        avec son propre regime."""
        if not isinstance(evt, dict):
            return f"l'evenement n'est pas un objet ({type(evt).__name__})"
        copie = {k: v for k, v in evt.items() if k not in CHAMPS_DU_CONSOMMATEUR}
        meme_run = (cle or evt.get("run")) == self.run
        ok, raison = contrat.verifier(copie, self.regime if meme_run else None)
        return None if ok else raison

    def rejeter(self, evt, raison, cle=None):
        """Compte et garde un rejet ; l'etat du campus n'est pas touche.

        Le seq d'un evenement rejete du run en cours compte comme traite : sans
        cela, chaque evenement suivant le ferait rattraper puis rejeter de nouveau."""
        d = evt if isinstance(evt, dict) else {}
        seq = d.get("seq")
        run = cle or (d.get("run") if isinstance(d.get("run"), str) else None)
        if run == self.run and run is not None and _entier(seq) \
                and (self.dernier_seq is None or seq > self.dernier_seq):
            if self.dernier_seq is not None and seq > self.dernier_seq + 1:
                self.trous += seq - self.dernier_seq - 1
            self.dernier_seq = seq
        if run == self.run:
            self.rejets_du_run += 1
        self.rejets += 1
        # Par categorie de raison ("champ absent : porte" -> "champ absent") pour
        # que le compte reste lisible ; le detail est dans derniers_rejets.
        self.rejets_par_raison[str(raison).split(" : ")[0][:60]] += 1
        self.dernier_rejet = {
            "run": run, "seq": seq if _entier(seq) else None,
            "schema": d.get("schema") if isinstance(d.get("schema"), str) else None,
            "t_sim": d.get("t_sim") if _entier(d.get("t_sim")) else None,
            "raison": str(raison)[:300],
            "t_reception": datetime.now().isoformat(timespec="milliseconds"),
        }
        self.derniers_rejets = (self.derniers_rejets + [self.dernier_rejet])[-REJETS_GARDES:]
        return None

    def appliquer(self, evt, cle=None):
        """Integre un evenement et renvoie l'evenement horodate, ou None s'il est
        rejete (voir verifier ; la raison est dans dernier_rejet)."""
        if not self.valider:
            return self._appliquer(evt, cle)   # comportement d'origine, exceptions comprises
        raison = self.verifier(evt, cle)
        if raison:
            return self.rejeter(evt, raison, cle)
        try:
            return self._appliquer(evt, cle)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
            # Filet : un evenement conforme au contrat que la reconstruction ne
            # sait pas lire. Il est rejete et compte comme les autres ; ce qu'il
            # avait deja modifie avant l'erreur n'est pas defait.
            return self.rejeter(evt, f"application impossible : {type(e).__name__} {e}", cle)

    def _appliquer(self, evt, cle=None):
        schema = evt.get("schema", "")
        if schema in SCHEMAS_RUN or (cle and cle != self.run):
            self.reinitialiser(cle or evt.get("run"))
        if evt.get("seq") is not None:
            if self.dernier_seq is not None and evt["seq"] > self.dernier_seq + 1:
                self.trous += evt["seq"] - self.dernier_seq - 1
            self.dernier_seq = evt["seq"]
        if schema in SCHEMAS_RUN:
            try:
                self.regime = contrat.regime(evt)
            except ValueError:
                self.regime = None   # seulement sans validation : sinon l'en-tete est rejete
            self.modele_social = modele_social(evt)
            self.cloisonne = bool(evt.get("cloisonne", False))
            self.jours = evt.get("jours")
            self.memoire_sens = bool(evt.get("memoire_sens", False))
            self._lire_entete(evt)
        self.vus += 1
        self._horodater_run(evt)

        # Horodatage du traitement : la deuxieme horloge exigee par C3, meme
        # format et meme precision que t_emission pour pouvoir les soustraire.
        traite = datetime.now()
        evt["t_traitement"] = traite.isoformat(timespec="milliseconds")
        evt["delai_ms"] = None
        if self.en_direct and evt.get("t_emission"):
            try:
                emis = datetime.fromisoformat(evt["t_emission"])
                evt["delai_ms"] = round((traite - emis).total_seconds() * 1000, 1)
                self.delais_ms.append(evt["delai_ms"])
            except ValueError:
                pass
        if evt.get("t_sim") is not None:
            self.t_sim = evt["t_sim"]
            self.t_sim_lisible = evt.get("t_sim_lisible", "")

        # B2 : nourri avant le releve, pour que l'historique ait l'accord de ce releve.
        self.emergence.appliquer(evt)
        if schema == "population.v1":
            for a in evt.get("agents", []):
                self.profils[a["id"]] = a
                x = self._agent(a["id"])
                x["porte"] = bool(a.get("porte"))
                x["categorie"] = "cercle_creatif" if a.get("porte") else "aucun_sens"
                if a.get("moteur") == "regles":
                    # seuil absent : run anterieur au lot 1, la regle le dit.
                    x["seuil"] = a.get("seuil")
                    x["regle"] = regle_lisible(a.get("profil"), a.get("seuil"),
                                               self.modele_social == "v1.1")
        elif schema == "perception.v1":
            self._memoire_injectee(evt)
        elif schema == "population.v2":
            for a in evt.get("agents", []):
                self.profils[a["id"]] = a
                x = self._agent(a["id"])
                x["porte"] = bool(a.get("porte"))
                x["categorie"] = a.get("categorie") or (
                    "cercle_creatif" if a.get("porte") else "aucun_sens")
                x.update({"sens_percu": "aucun_sens", "confiance": None, "termes": None,
                          "sources": [], "sources_quand": "", "vu": None})
        elif schema == "reseau.v1":
            self.liens = [{"a": l["a"], "b": l["b"], "type": l["type"]}
                          for l in evt.get("liens", [])]
            self.cloisonne = bool(evt.get("cloisonne", self.cloisonne))
        elif schema == "perception.v2":
            self._percevoir(evt)
        elif schema == "decision.v2":
            self._decider_v2(evt)
        elif schema == "decision.v1":
            self._compter_decision(evt)
            a = self._agent(evt["agent"])
            self._noter_abandon(a, evt)
            # sens_libre : evenement V2 d'Ephemere (contrat 1.12) ; absent en V1.
            a.update({k: evt[k] for k in ("porte", "categorie", "sens", "raison",
                                          "moteur", "valide", "sens_libre") if k in evt})
            a["derniere_maj"] = evt.get("t_sim_lisible")
            self._raisons[(evt["agent"], evt["t_sim"])] = evt.get("raison", "")
            a["memoire"] = (a["memoire"] + [{
                "t_sim_lisible": evt.get("t_sim_lisible", ""),
                "fait": ("il porte le ruban" if evt["porte"] else "il ne le porte pas"),
                "raison": evt.get("raison", ""),
            }])[-8:]
        elif schema in ("publication.v1", "publication.v2"):
            a = self._agent(evt["agent"])
            dest = evt.get("destinataire")
            self._au_fil({
                "auteur": a["nom"], "texte": evt["texte"],
                "portee": evt.get("portee", "campus"),
                "destinataire": self.agents[dest]["nom"] if dest in self.agents else dest,
                "categorie": evt.get("categorie"),
                "t_sim_lisible": evt.get("t_sim_lisible", ""),
            })
            if evt.get("id"):
                ou = "lui a écrit" if evt.get("portee") == "personne" else "a publié"
                self._retenir(evt["id"], f"{a['nom']} {ou} : \"{evt['texte']}\"")
        elif schema == "replique.v1" and evt.get("valide"):
            # Conversation privee (A2) : au fil comme un message prive, et dans
            # la memoire du destinataire pour l'inspection (D2).
            a = self._agent(evt["agent"])
            dest = evt["destinataire"]
            self._au_fil({"auteur": a["nom"], "texte": evt["texte"], "portee": "personne",
                          "destinataire": self._nom(dest), "categorie": evt.get("categorie"),
                          "t_sim_lisible": evt.get("t_sim_lisible", "")})
            d = self._agent(dest)
            d["memoire"] = (d["memoire"] + [{
                "t_sim_lisible": evt.get("t_sim_lisible", ""),
                "fait": f"{a['nom']} m'a répondu : \"{evt['texte']}\"", "raison": "",
            }])[-8:]
        elif schema == "injection.v1":
            self._injecter(evt)
        elif schema == "incident.v1":
            self.incidents[evt.get("nature", "?")] += 1
            if evt.get("agent"):
                self._agent(evt["agent"])["valide"] = False
        elif schema == "bilan.v1":
            self._lire_bilan(evt)
        elif schema == "indicateurs.v1":
            self.historique = [h for h in self.historique if h["t_sim"] < evt["t_sim"]]
            self.historique.append({
                "t_sim": evt["t_sim"], "t_sim_lisible": evt.get("t_sim_lisible", ""),
                "taux_adoption": evt["taux_adoption"],
                "sens_dominant": evt["sens_dominant"],
                "part_sens_dominant": evt["part_sens_dominant"],
                # B2 : accord exprime (agents LLM, six sens) au meme releve, ou None.
                "accord_exprime": self.emergence.provisoire()["lectures"]["six_sens"]["accord_exprime"],
            })
            self._relever_groupes(evt)
        return evt

    def _noter_abandon(self, a, evt):
        """Retrait du ruban : l'agent le portait et sa decision dit qu'il ne le porte
        plus. Une decision invalide garde l'etat de la veille, donc ne compte pas."""
        if "porte" not in evt:
            return
        if a["porte"] and not evt["porte"]:
            a["abandon"] = evt.get("t_sim_lisible", "")
        elif evt["porte"]:
            a["abandon"] = None

    def _injecter(self, evt):
        """Une injection.v1 : reperee sur la courbe (D3) et, si elle porte un texte,
        affichee dans le fil avec sa provenance. Rien n'est republie ni recree :
        c'est le texte de l'evenement, tel que le simulateur l'a applique."""
        details = evt.get("details") if isinstance(evt.get("details"), dict) else {}
        texte = details.get("texte") if isinstance(details.get("texte"), str) else None
        entree = {"t_sim": evt.get("t_sim", self.t_sim),
                  "t_sim_lisible": evt.get("t_sim_lisible", ""),
                  "nature": evt.get("nature", "?"), "texte": texte,
                  "source": evt.get("source"), "commande_id": evt.get("commande_id"),
                  "seq": evt.get("seq"), "statut": evt.get("statut"),
                  "t_sim_scene": evt.get("t_sim_scene")}
        self.injections.append(entree)
        if texte:
            # Jamais fusionne avec un message d'agent de meme texte (_au_fil le ferait).
            self.fil = (self.fil + [{
                "auteur": AUTEURS_INJECTION.get(entree["nature"], details.get("auteur") or "injection"),
                "auteurs": [AUTEURS_INJECTION.get(entree["nature"], details.get("auteur") or "injection")],
                "texte": texte, "portee": "campus", "destinataire": None, "categorie": None,
                "t_sim_lisible": entree["t_sim_lisible"], "premier": entree["t_sim_lisible"], "n": 1,
                "injection": {k: entree[k] for k in ("nature", "source", "commande_id", "seq",
                                                     "statut", "t_sim_scene")},
            }])[-12:]

    def _au_fil(self, m):
        """Un message identique a un message deja au fil s'y ajoute, au lieu de
        repousser les autres : "c'est depasse x12, J24 a J26"."""
        meme = next((f for f in self.fil if f["texte"] == m["texte"] and not f.get("injection")),
                    None)
        if meme is None:
            m.update({"n": 1, "premier": m["t_sim_lisible"], "auteurs": [m["auteur"]]})
            self.fil = (self.fil + [m])[-12:]
            return
        self.fil.remove(meme)
        meme["n"] += 1
        meme.update({k: m[k] for k in ("auteur", "portee", "destinataire", "t_sim_lisible")})
        if m["auteur"] not in meme["auteurs"]:
            meme["auteurs"].append(m["auteur"])
        self.fil.append(meme)

    def _relever_groupes(self, evt):
        """Sens de chaque groupe au releve (B1), et contre-tendances du jour."""
        groupes = {}
        for a in self.agents.values():
            g = groupes.setdefault(a["groupe"], {"total": 0, "porteurs": 0, "repartition": Counter()})
            g["total"] += 1
            g["porteurs"] += a["porte"]
            g["repartition"][a["categorie"]] += 1
        for g in groupes.values():
            dominant, nb = g["repartition"].most_common(1)[0]
            g.update({"dominant": dominant, "part": round(nb / g["total"], 3),
                      "repartition": dict(g["repartition"])})
        self.sens_groupes = [s for s in self.sens_groupes if s["t_sim"] < evt["t_sim"]] + [
            {"t_sim": evt["t_sim"], "t_sim_lisible": evt.get("t_sim_lisible", ""),
             "groupes": groupes}]

        etat = {i: (a["porte"], a["categorie"]) for i, a in self.agents.items()}
        avant, self._releve_avant = self._releve_avant, etat
        if avant is None:
            return
        seuil = max(2, PART_ENSEMBLE * len(etat))
        ironie = [i for i, (p, c) in etat.items() if p and c == "ironie"
                  and avant.get(i, (False, ""))[:2] != (True, "ironie")]
        abandon = [i for i, (p, _) in etat.items() if not p and avant.get(i, (False, ""))[0]]
        for nature, qui in (("ironie", ironie), ("abandon", abandon)):
            if len(qui) >= seuil:
                self.contre_tendances.append({
                    "t_sim": evt["t_sim"], "t_sim_lisible": evt.get("t_sim_lisible", ""),
                    "nature": nature, "qui": sorted(self._nom(i) for i in qui)})

    def _retenir(self, ident, phrase):
        self.ids[ident] = phrase
        while len(self.ids) > IDS_GARDES:
            self.ids.popitem(last=False)

    def _nom(self, aid):
        return self.agents[aid]["nom"] if aid in self.agents else aid

    def _percevoir(self, evt):
        """Ce que l'agent a vu ce jour-la, et de quoi resoudre ses futures sources."""
        a = self._agent(evt["agent"])
        obs = evt.get("observations", [])
        # Les regards du jour, pour le plan du campus : chaque jour remplace le precedent.
        if evt.get("t_sim") != self.regards_t:
            self.regards, self.regards_t = [], evt.get("t_sim")
        self.regards += [[evt["agent"], o["qui"], o.get("via", ""), bool(o["porte"])]
                         for o in obs]
        for o in obs:
            via = {"fort": "un proche", "faible": "une connaissance"}.get(o.get("via"), "croisé")
            self._retenir(o["id"], f"vu {self._nom(o['qui'])} ({via}, "
                                   f"{o['groupe'].replace('_', ' ')}) "
                                   f"{'avec' if o['porte'] else 'sans'} le ruban")
        a["vu"] = {
            "personnes": len(obs),
            "porteurs": sum(1 for o in obs if o["porte"]),
            "porteurs_noms": [self._nom(o["qui"]) for o in obs if o["porte"]],
            "messages": len(evt.get("messages", [])),
            "publications": len(evt.get("publications", [])),
        }
        for m in evt.get("messages", []):
            a["memoire"] = (a["memoire"] + [{
                "t_sim_lisible": evt.get("t_sim_lisible", ""),
                "fait": f"{m.get('nom_auteur', self._nom(m.get('de', '')))} m'a dit : "
                        f"\"{m.get('texte', '')}\"", "raison": "",
            }])[-8:]

    def _memoire_injectee(self, evt):
        """Les souvenirs que le dernier prompt de l'agent a recus, en ses lignes.

        perception.v1 donne genre, t_sim et fait de chaque souvenir choisi (et
        sens_affiche avec --memoire-sens) ; la raison d'un souvenir de decision
        est celle du decision.v1 du meme agent au meme t_sim (une seule decision
        par agent et par minute). Une raison introuvable (evenement manquant ou
        rejete) est signalee : complet=False, jamais inventee."""
        manquantes = []
        choisis = []
        for m in evt.get("souvenirs", []):
            t = m.get("t_sim")
            souvenir = {"genre": m.get("genre", ""), "t_sim": t, "fait": m.get("fait", ""),
                        "t_sim_lisible": Horloge(t).lisible() if isinstance(t, int) else "",
                        "raison": ""}
            if souvenir["genre"] == "decision":
                if (evt["agent"], t) in self._raisons:
                    souvenir["raison"] = self._raisons[(evt["agent"], t)]
                else:
                    manquantes.append(souvenir["t_sim_lisible"])
                if "sens_affiche" in m:
                    souvenir["categorie"] = m["sens_affiche"]
            choisis.append(souvenir)
        t_dec = evt.get("t_decision", evt.get("t_sim"))
        self._agent(evt["agent"])["memoire_injectee"] = {
            "t_decision": t_dec,
            "t_sim_lisible": Horloge(t_dec).lisible() if isinstance(t_dec, int) else "",
            "lignes": mettre_en_forme_souvenirs(None, choisis=choisis,
                                                avec_sens=self.memoire_sens).split("\n"),
            "nb": len(choisis), "complet": not manquantes,
            "raisons_introuvables": manquantes,
        }

    def _lire_entete(self, evt):
        """Mode d'execution et modeles LLM, tels que l'en-tete du run les declare."""
        modeles = evt.get("modeles") if isinstance(evt.get("modeles"), dict) else {}
        self.execution["mode"] = evt.get("mode") if isinstance(evt.get("mode"), str) else None
        self.execution["modeles"] = {
            k: v.get("modele") for k, v in modeles.items()
            if isinstance(v, dict) and isinstance(v.get("modele"), str)}

    def _horodater_run(self, evt):
        """Temps reel du run : ecart entre l'emission de l'en-tete et celle du
        dernier evenement recu (horloge du simulateur, la meme en direct et en
        rejeu). Aucun horodatage lisible : la duree reste inconnue."""
        t = evt.get("t_emission")
        if not isinstance(t, str):
            return
        try:
            emis = datetime.fromisoformat(t)
        except ValueError:
            return
        ex = self.execution
        if ex["t_emission_debut"] is None:
            ex["t_emission_debut"] = t
        ex["t_emission_dernier"] = t
        try:
            ex["duree_reelle_s"] = round(
                (emis - datetime.fromisoformat(ex["t_emission_debut"])).total_seconds(), 1)
        except ValueError:
            ex["duree_reelle_s"] = None

    def _compter_decision(self, evt):
        """Decisions RECUES par moteur. Ce n'est pas le nombre d'appels LLM (une
        decision peut couter plusieurs appels, ou aucun si elle est invalide) :
        ce nombre-la n'est connu qu'au bilan."""
        cle = "regles" if evt.get("moteur") == "regles" else "llm"
        self.execution["decisions"][cle] += 1

    def _lire_bilan(self, evt):
        par_taille = evt.get("par_taille") if isinstance(evt.get("par_taille"), dict) else {}
        self.execution["bilan"] = {
            "appels": evt.get("appels"), "appels_ombres": evt.get("appels_ombres"),
            "duree_run_s": evt.get("duree_run_s"), "interrompu": evt.get("interrompu"),
            "incidents": evt.get("incidents"),
            "par_taille": {k: {c: v.get(c) for c in ("modele", "appels", "erreurs",
                                                     "latence_moy_s", "latence_max_s")}
                           for k, v in par_taille.items() if isinstance(v, dict)}}

    def _decider_v2(self, evt):
        self._compter_decision(evt)
        a = self._agent(evt["agent"])
        self._noter_abandon(a, evt)
        avant_porte, avant_sens = a["porte"], a["categorie"]
        a.update({k: evt[k] for k in ("porte", "categorie", "sens", "sens_percu", "confiance",
                                      "raison", "moteur", "valide", "termes") if k in evt})
        # Les sources du dernier CHANGEMENT d'avis : la plupart des jours, rien
        # ne change et la decision n'en cite aucune.
        if evt.get("sources"):
            a["sources"] = [{"id": i, "texte": self.ids.get(i, "(hors fenêtre)")}
                            for i in evt["sources"]]
            a["sources_quand"] = evt.get("t_sim_lisible", "")
        a["derniere_maj"] = evt.get("t_sim_lisible")
        faits = []
        if a["porte"] != avant_porte:
            faits.append("met le ruban" if a["porte"] else "enlève le ruban")
        if a["categorie"] != avant_sens:
            faits.append(f"le lit désormais comme {a['categorie'].replace('_', ' ')}")
        if faits:
            a["memoire"] = (a["memoire"] + [{
                "t_sim_lisible": evt.get("t_sim_lisible", ""),
                "fait": ", ".join(faits), "raison": evt.get("raison", ""),
            }])[-8:]

    def indicateurs(self):
        """Recalcules en direct, sans attendre le prochain releve (exigence B2)."""
        n = len(self.agents) or 1
        cats = Counter(a["categorie"] for a in self.agents.values())
        dominant, nb = cats.most_common(1)[0] if cats else ("aucun_sens", 0)
        return {
            "t_sim": self.t_sim, "t_sim_lisible": self.t_sim_lisible,
            "taux_adoption": sum(a["porte"] for a in self.agents.values()) / n,
            # "autre" (V2) seulement s'il est present : un run V1 garde les six sens.
            "repartition_sens": {s: cats.get(s, 0) for s in
                                 (SENS_V2 if cats.get("autre") else SENS)},
            "sens_dominant": dominant, "part_sens_dominant": nb / n,
            "incidents": dict(self.incidents),
            "evenements_vus": self.vus,
            "doublons_ecartes": self.doublons, "evenements_manquants": self.trous,
            # B2 : adoption et part_sens_dominant ci-dessus portent sur TOUS les
            # agents ; l'indicateur d'emergence valide (agents LLM) est ici.
            "emergence": self.emergence.provisoire(),
            "evenements_rejetes": self.rejets,
            "rejets_du_run": self.rejets_du_run,
            "rejets_par_raison": dict(self.rejets_par_raison),
            "dernier_rejet": self.dernier_rejet,
            "delai_traitement_ms": resumer_delais(self.delais_ms),
        }

    def instantane(self):
        return {"type": "etat", "run": self.run, "modele_social": self.modele_social,
                "cloisonne": self.cloisonne, "liens": self.liens,
                "agents": sorted(self.agents.values(), key=lambda a: a["nom"]),
                "indicateurs": self.indicateurs(),
                "historique": self.historique, "fil": self.fil,
                "injections": self.injections, "regards": self.regards,
                "regards_t": self.regards_t, "jours": self.jours,
                "sens_groupes": self.sens_groupes,
                "contre_tendances": self.contre_tendances,
                "execution": self.execution_lisible()}

    def execution_lisible(self):
        """Bloc « execution » de l'instantane : copie, plus la duree de traitement
        dans le pont (en direct seulement : en rejeu elle ne mesure que la relecture)."""
        ex = copy.deepcopy(self.execution)
        ex["traitement_pont_ms"] = resumer_delais(self.latences_ms) if self.en_direct else None
        return ex


def resumer_delais(delais):
    """Moyenne, mediane, 95e centile et pire cas du delai emission -> traitement."""
    if not delais:
        return None
    tries = sorted(delais)
    return {"n": len(tries), "moyen": round(sum(tries) / len(tries), 1),
            "median": tries[len(tries) // 2],
            "p95": tries[min(len(tries) - 1, int(len(tries) * 0.95))],
            "max": tries[-1]}
