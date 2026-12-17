"""Injection d'evenements en direct, depuis la scene (exigence D3).

La scene Godot envoie sa demande au pont, qui la publie dans le topic
ephemere.commandes. La simulation lit ce topic SANS BLOQUER entre deux pas de
temps : si rien n'est arrive, elle continue immediatement.

Les injections disponibles reprennent les leviers d'experimentation de la fiche
du sujet. Chacune agit sur le monde, pas sur les agents : on bouscule la
situation, on ne force la decision de personne.

Commande (P5). Le pont publie, avec la cle Kafka = run vise :
  commande_id     identifiant unique, attribue par le pont, recopie dans injection.v1
  run             run vise par la scene ; None = commande non adressee (ancien pont)
  nature, details, source
  t_demande_reel  heure reelle de la demande, cote pont (ISO 8601)
  t_sim_scene     minute simulee que la scene affichait a la demande
Le simulateur y ajoute t_reception_reel a la lecture. Une commande illisible,
invalide, destinee a un autre run ou deja recue n'est jamais perdue en silence :
elle est rendue dans Ecoute.rejets et le simulateur l'isole dans les rejets du
run (origine "commande"), sans rien appliquer.
"""
import json
import uuid
from datetime import datetime

TOPIC_COMMANDES = "ephemere.commandes"

# Natures que appliquer() sait traiter.
NATURES = ("message", "relais_massif", "tendance_rivale", "cloisonnement")

# Textes appliques quand la commande n'en donne pas. Ils sont recopies dans les
# details de injection.v1 : l'evenement dit tout ce que la scene a vu changer.
TEXTE_MESSAGE = "il parait que le ruban ne veut plus rien dire"
AUTEUR_MESSAGE = "Anonyme"
TEXTE_RELAIS = "Le ruban au poignet, nouveau signe de ralliement du campus ?"
TEXTE_RIVALE = "nouveaux badges emailles a l'atelier, serie limitee"

CHAMPS_COMMANDE = {"commande_id": str, "run": (str, type(None)), "nature": str,
                   "details": dict, "source": str, "t_demande_reel": (str, type(None)),
                   "t_sim_scene": (int, type(None)), "t_reception_reel": str}


def heure_reelle():
    return datetime.now().isoformat(timespec="milliseconds")


def nouvelle_commande(nature, details, run, t_sim_scene=None, source="scene_godot"):
    """Commande complete, telle que le pont la publie."""
    return {"commande_id": uuid.uuid4().hex, "run": run, "nature": nature,
            "details": details, "source": source, "t_demande_reel": heure_reelle(),
            "t_sim_scene": t_sim_scene}


def valider_commande(commande, run=None):
    """Raison du refus d'une commande, ou None si elle est recevable.

    run : celui du simulateur ; une commande adressee a un autre run est refusee.
    La nature doit etre connue : une demande que le monde ne sait pas appliquer
    n'est pas une injection.
    """
    if not isinstance(commande, dict):
        return f"commande qui n'est pas un objet : {type(commande).__name__}"
    for champ, attendu in CHAMPS_COMMANDE.items():
        if champ not in commande:
            if champ in ("nature", "details"):
                return f"champ absent : {champ}"
            continue
        v = commande[champ]
        if isinstance(v, bool) or not isinstance(v, attendu):
            return f"{champ} : {type(v).__name__} au lieu de {attendu}"
    if commande["nature"] not in NATURES:
        return f"nature inconnue : {commande['nature']!r}"[:200]
    if "commande_id" in commande and not commande["commande_id"].strip():
        return "commande_id vide"
    if commande.get("t_sim_scene") is not None and commande["t_sim_scene"] < 0:
        return f"t_sim_scene negatif : {commande['t_sim_scene']}"
    for champ in ("t_demande_reel", "t_reception_reel"):
        if commande.get(champ) is not None:
            try:
                datetime.fromisoformat(commande[champ])
            except ValueError:
                return f"{champ} n'est pas une heure ISO 8601 : {commande[champ]!r}"[:200]
    if run is not None and commande.get("run") not in (None, run):
        return f"commande destinee au run {commande['run']!r}, pas a {run!r}"[:200]
    return None


class Ecoute:
    """Lecteur non bloquant du topic des commandes.

    conso : un consommateur deja construit (tests) ; sinon KafkaConsumer.
    """

    def __init__(self, serveurs, topic=TOPIC_COMMANDES, run=None, conso=None):
        if conso is None:
            from kafka import KafkaConsumer
            conso = KafkaConsumer(
                topic, bootstrap_servers=serveurs, auto_offset_reset="latest",
                enable_auto_commit=False, group_id=None, consumer_timeout_ms=1)
        self.conso = conso
        self.run = run
        self.vues = set()       # commande_id deja recus : un doublon est refuse
        self.rejets = []        # {"raison", "commande"} a isoler par le simulateur

    def recuperer(self):
        """Renvoie les commandes recevables arrivees depuis le dernier appel.

        Chacune porte t_reception_reel. Les autres vont dans self.rejets.
        """
        recues = []
        for lots in self.conso.poll(timeout_ms=10, max_records=20).values():
            for m in lots:
                recu = heure_reelle()
                try:
                    commande = json.loads(m.value.decode("utf-8"))
                except (ValueError, UnicodeDecodeError, AttributeError) as e:
                    brut = m.value.decode("utf-8", "replace") if isinstance(m.value, bytes) \
                        else repr(m.value)
                    self.rejets.append({"raison": f"commande illisible : {e}"[:200],
                                        "commande": {"brut": brut, "t_reception_reel": recu}})
                    continue
                raison = valider_commande(commande, self.run)
                ident = commande.get("commande_id") if isinstance(commande, dict) else None
                if raison is None and ident is not None and ident in self.vues:
                    raison = f"commande deja recue : {ident}"
                if raison is not None:
                    self.rejets.append({"raison": raison, "commande": commande})
                    continue
                if ident is not None:
                    self.vues.add(ident)
                recues.append({**commande, "t_reception_reel": recu})
        return recues

    def prendre_rejets(self):
        """Les commandes refusees depuis le dernier appel, une seule fois."""
        rejets, self.rejets = self.rejets, []
        return rejets


def appliquer(commande, monde, horloge):
    """Applique une injection au monde. Renvoie (nature, details_effectifs).

    Les details effectifs disent tout ce qui a ete applique, textes par defaut
    compris (P5) : l'evenement suffit a savoir ce que le campus a vu.
    """
    nature = commande.get("nature", "")
    details = dict(commande.get("details") or {})
    t = horloge.minutes

    if nature == "message":
        # Un message anonyme apparait sur le reseau interne.
        texte = details.get("texte") or TEXTE_MESSAGE
        auteur = details.get("auteur", AUTEUR_MESSAGE)
        monde.fil.append({"agent": "_injection", "nom_auteur": auteur,
                          "texte": texte, "t_sim": t, "portee": "campus"})
        details["texte"] = texte
        details["auteur"] = auteur

    elif nature == "relais_massif":
        # Le levier "vitesse d'exposition" de la fiche : tout le campus voit
        # le ruban d'un coup, sans qu'aucune decision ne soit forcee.
        # Le curseur de lecture revient au debut : au prochain passage, chacun
        # relit les messages qu'il avait deja vus, en plus de l'article. Le
        # temps de port (minutes_porte) n'est pas touche.
        for a in monde.agents.values():
            a["vu_jusqu_a"] = 0
        texte = details.get("texte") or TEXTE_RELAIS
        monde.fil.append({"agent": "_injection", "nom_auteur": "Le journal etudiant",
                          "texte": texte, "t_sim": t, "portee": "campus"})
        details["texte"] = texte
        details["agents_touches"] = len(monde.agents)

    elif nature == "tendance_rivale":
        # Le levier "tendance rivale a mi-parcours".
        texte = details.get("texte") or TEXTE_RIVALE
        monde.fil.append({"agent": "_injection", "nom_auteur": "Atelier serigraphie",
                          "texte": texte, "t_sim": t, "portee": "campus"})
        details["texte"] = texte

    elif nature == "cloisonnement":
        # Les groupes cessent de se voir : seul le groupe compte desormais.
        monde.poids_groupe, monde.poids_campus = 1.0, 0.0
        details["perception"] = "groupe seul"

    else:
        return nature, {"ignoree": True, **details}
    return nature, details


def lire_programme(valeurs, jours):
    """--injection NATURE@JOUR (repetable) -> [(nature, jour)], verifie avant le run.
    Le jour se compte comme l'horloge affichee : J1 commence a la minute 0."""
    programme = []
    for v in valeurs or []:
        nature, _, jour = str(v).partition("@")
        if nature not in NATURES or not jour.isdigit() or not 1 <= int(jour) <= jours:
            raise SystemExit(f"--injection {v!r} : attendu NATURE@JOUR, NATURE parmi "
                             f"{', '.join(NATURES)}, JOUR entre 1 et {jours}")
        programme.append((nature, int(jour)))
    return programme


class InjectionsProgrammees:
    """Injections fixees AVANT le run (reproductibles), servies comme des commandes de
    la scene : chacune part une fois, au premier passage de l'horloge au debut de
    son jour (J<jour> 00:00), avec source "programmee" et un identifiant stable.
    Les commandes de la scene (Kafka), s'il y en a, passent aussi."""

    def __init__(self, programme, horloge, autre=None):
        self.restant = [(i, n, j) for i, (n, j) in enumerate(programme)]
        self.horloge = horloge
        self.autre = autre

    def lier(self, journal):
        if hasattr(self.autre, "lier"):
            self.autre.lier(journal)

    def recuperer(self):
        dues = [x for x in self.restant if self.horloge.minutes >= (x[2] - 1) * 1440]
        self.restant = [x for x in self.restant if x not in dues]
        recues = [{"nature": n, "details": {}, "source": "programmee",
                   "commande_id": f"programme-{i}-{n}-J{j}", "t_demande_reel": None,
                   "t_sim_scene": None} for i, n, j in dues]
        return recues + (self.autre.recuperer() if self.autre is not None else [])

    def prendre_rejets(self):
        return getattr(self.autre, "prendre_rejets", lambda: [])()
