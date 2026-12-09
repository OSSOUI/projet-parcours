"""Phase 4.1 : graphe social, projection RECONSTRUITE depuis un journal.

Le journal JSONL reste la source de verite. Ce module n'ecrit rien dans runs/,
ne garde aucun etat entre deux lectures, et rend le meme graphe a chaque
projection du meme journal (empreinte identique). Aucune dependance.

    python3 graphe_social.py runs/<run>.jsonl ...            # bilan par run
    python3 graphe_social.py --sortie DOSSIER runs/<run>.jsonl  # noeuds.jsonl, aretes.jsonl

Noeuds : agent, groupe, publication (portee campus), message (portee personne),
evenement (injection de la scene). Les communautes ne sont PAS des noeuds :
elles sont calculees par l'analyse (reseaux.py), jamais lues dans le journal.

Aretes. Chacune garde son type, son run, le seq et le rang de l'evenement qui
l'atteste, son schema d'origine, son temps simule, et deux sens :
  source -> cible   le sens grammatical du type (A_LU : lecteur -> publication) ;
  de -> vers        le sens de l'influence possible, entre agents (l'auteur lu
                    -> le lecteur), comme la table interactions de la Phase 2.

  nature "observee"          un evenement atteste l'interaction elle-meme
     A_PUBLIE    agent -> publication               publication.v1/v2, portee campus
     A_ENVOYE    agent -> agent destinataire        publication.v1/v2, portee personne
     A_LU        lecteur -> publication | message | evenement   perception.v1/v2
     A_OBSERVE   observateur -> agent vu            perception.v2.observations
     A_REPONDU   agent -> agent                     replique.v1 (toute replique
                                                    repond au tour precedent)
     A_VU_PORTER observateur -> agent vu portant    perception.v1.vue.porteurs_groupe :
                                                    les porteurs du groupe montres dans
                                                    le prompt (prenoms, resolus en id ;
                                                    un prenom ambigu n'est pas devine)
  nature "structure"         une relation du monde, declaree, pas une interaction
     APPARTIENT_A agent -> groupe                   population.v1/v2
     CONNAIT     agent -- agent (fort | faible)     reseau.v1 (fixe pour le run)
  nature "attribuee_moteur"  le moteur A REGLES ecrit lui-meme ce qui a change
                             une croyance (decision.v2.sources) : c'est son
                             mecanisme, pas une inference de l'analyse
     SOURCE_DECLAREE  emetteur de la source -> decideur

Ne sont PAS crees, faute de donnees qui les justifient : INFLUENCE (une
inference, voir phenomenes.py), PARTAGE (aucun evenement de reprise),
INTERAGIT_AVEC (un agregat : reseaux.graphe_agents le calcule a la demande).

Hors du graphe, la projection garde aussi :
  etats        ruban et sens DECLARES a chaque decision (incidents compris) ;
  perceptions  les (agent, t_sim) dont la perception est ecrite : sans elle, ce
               que l'agent a recu est inconnu (agents a regles en v1).

Entrees :
  projeter_journal(chemin)  le journal, lu par ephemere.journal.lire (seq verifie,
                            numero de ligne pour les runs anterieurs a 1.9.0) ;
  projeter(evenements)      un flux (Kafka, republication) : doublons identiques
                            ignores, doublons divergents refuses et comptes, seq
                            manquants listes, remise dans l'ordre des seq.
"""
import argparse
import hashlib
import json
import os
import sys

from ephemere import journal as J
from interactions_sociales import Derivation

TYPES_OBSERVES = ("A_PUBLIE", "A_ENVOYE", "A_LU", "A_OBSERVE", "A_REPONDU", "A_VU_PORTER")
TYPES_STRUCTURE = ("APPARTIENT_A", "CONNAIT")
TYPES_ATTRIBUES = ("SOURCE_DECLAREE",)
NATURE = {**{t: "observee" for t in TYPES_OBSERVES},
          **{t: "structure" for t in TYPES_STRUCTURE},
          **{t: "attribuee_moteur" for t in TYPES_ATTRIBUES}}
INJECTION = "_injection"


def _canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Projection:
    """Graphe d'un run, construit evenement par evenement, dans l'ordre des seq."""

    def __init__(self, run=None):
        self.run = run
        self.noeuds = {}
        self.aretes = {}
        self._derivation = Derivation(run)
        self._vus = {}          # (agent, id) -> (genre, de, seq, rang, t_sim, categorie)
        self._pub_v2 = {}       # id -> (seq, auteur, t_sim, categorie, portee)
        self._pub_seq = {}      # seq -> cle du noeud publication | message
        self._injections = {}   # seq -> cle du noeud evenement
        self._evts = {}         # seq -> empreinte de l'evenement deja projete
        self._noms = {}         # prenom -> [id] (population)
        # Etat DECLARE de chaque agent a chaque decision (pas une arete) :
        # (t_sim, seq, agent, porte, categorie, valide, moteur), dans l'ordre des seq.
        self.etats = []
        # (agent, t_sim) de chaque perception ecrite : sans elle, ce que l'agent
        # a recu a ce pas n'est pas connu (agents a regles en v1).
        self.perceptions = set()
        self.controle = {"evenements": 0, "doublons": 0, "conflits": [], "seq_manquants": [],
                         "cibles_inconnues": 0, "boucles": 0, "prenoms_non_resolus": 0,
                         "lectures": {"rattachees": 0, "non_rattachees": 0, "ambigues": 0},
                         "sources": {"citees": 0, "resolues_vues": 0, "resolues_non_vues": 0,
                                     "non_resolues": 0}}

    # -- noeuds et aretes ---------------------------------------------------
    def _noeud(self, genre, ident, **attributs):
        cle = f"{genre}:{ident}"
        n = self.noeuds.setdefault(cle, {"cle": cle, "genre": genre, "id": ident})
        for k, v in attributs.items():
            if v is not None:
                n[k] = v
        return cle

    def _agent(self, ident):
        if ident is None:
            return None
        cle = f"agent:{ident}"
        if cle not in self.noeuds:
            # Un agent cite mais absent de la population : garde, marque inconnu.
            self.controle["cibles_inconnues"] += 1
            self._noeud("agent", ident, inconnu=True)
        return cle

    def _arete(self, type_, evt, seq, rang, source, cible, de=None, vers=None, ref_seq=None,
               **attributs):
        if de is not None and de == vers:
            self.controle["boucles"] += 1
        a = {"type": type_, "nature": NATURE[type_], "run": self.run, "seq": seq, "rang": rang,
             "schema_source": evt["schema"], "t_sim": evt.get("t_sim"), "source": source,
             "cible": cible, "de": de, "vers": vers, "ref_seq": ref_seq,
             "attributs": {k: v for k, v in attributs.items() if v is not None}}
        cle = (type_, seq, rang, source, cible)
        if cle in self.aretes:
            # Meme evenement projete deux fois : idempotent. Une arete differente
            # sous la meme cle serait une erreur de projection, pas une donnee.
            assert _canon(self.aretes[cle]) == _canon(a), f"arete divergente {cle}"
            return
        self.aretes[cle] = a

    # -- evenements ---------------------------------------------------------
    def ajouter(self, evt, seq):
        """Projette un evenement ; un seq deja vu n'est projete qu'une fois."""
        empreinte = _canon(evt)
        if seq in self._evts:
            if self._evts[seq] == empreinte:
                self.controle["doublons"] += 1
            else:
                self.controle["conflits"].append(seq)
            return
        self._evts[seq] = empreinte
        self.controle["evenements"] += 1
        if self.run is None:
            self.run = evt.get("run")
            self._derivation.run = self.run
        s = evt.get("schema")
        if s in ("population.v1", "population.v2"):
            for i, a in enumerate(evt.get("agents") or []):
                ag = self._noeud("agent", a["id"], nom=a.get("nom"), profil=a.get("profil"),
                                 groupe=a.get("groupe"), moteur=a.get("moteur"),
                                 porte_initial=a.get("porte"),
                                 affinites=(a.get("traits") or {}).get("affinites"))
                self.noeuds[ag].pop("inconnu", None)
                self._noms.setdefault(a.get("nom"), []).append(a["id"])
                if a.get("groupe"):
                    gr = self._noeud("groupe", a["groupe"])
                    self._arete("APPARTIENT_A", evt, seq, i, ag, gr)
        elif s == "reseau.v1":
            for i, l in enumerate(evt.get("liens") or []):
                a, b = self._agent(l.get("a")), self._agent(l.get("b"))
                self._arete("CONNAIT", evt, seq, i, a, b, de=l.get("a"), vers=l.get("b"),
                            lien=l.get("type"), poids=l.get("poids"))
        elif s in ("publication.v1", "publication.v2"):
            portee = evt.get("portee")
            genre = "message" if portee == "personne" else "publication"
            pub = self._noeud(genre, seq, auteur=evt.get("agent"), t_sim=evt.get("t_sim"),
                              portee=portee, id_publication=evt.get("id"),
                              categorie=evt.get("categorie"))
            self._pub_seq[seq] = pub
            if genre == "publication":
                self._arete("A_PUBLIE", evt, seq, 0, self._agent(evt.get("agent")), pub,
                            portee=portee, categorie=evt.get("categorie"))
            if s == "publication.v2":
                self._pub_v2[evt.get("id")] = (seq, evt.get("agent"), evt.get("t_sim"),
                                               evt.get("categorie"), portee)
        elif s == "injection.v1":
            self._injections[seq] = self._noeud("evenement", seq, nature=evt.get("nature"),
                                                t_sim=evt.get("t_sim"), source=evt.get("source"))
        elif s == "perception.v2":
            self._retenir_v2(evt, seq)
        elif s == "perception.v1":
            agent = evt.get("agent")
            for i, nom in enumerate((evt.get("vue") or {}).get("porteurs_groupe") or []):
                ids = self._noms.get(nom, [])
                if len(ids) != 1:
                    self.controle["prenoms_non_resolus"] += 1
                    continue
                self._arete("A_VU_PORTER", evt, seq, i, self._agent(agent), self._agent(ids[0]),
                            de=ids[0], vers=agent, champ="vue.porteurs_groupe", porte=True)
        elif s == "decision.v2":
            self._sources(evt, seq)
        if s in ("perception.v1", "perception.v2"):
            self.perceptions.add((evt.get("agent"), evt.get("t_sim")))
        if s in ("decision.v1", "decision.v2"):
            self.etats.append((evt.get("t_sim"), seq, evt.get("agent"), evt.get("porte"),
                               evt.get("categorie"), evt.get("valide"), evt.get("moteur")))

        for ligne in self._derivation.ajouter(evt, seq):
            self._interaction(evt, ligne)

    def _retenir_v2(self, evt, seq):
        """Ce que l'agent a percu, par id : de quoi verifier ses futures sources."""
        agent, rang = evt.get("agent"), 0
        for m in evt.get("messages") or []:
            self._vus[(agent, m.get("id"))] = ("message", m.get("de"), seq, rang, evt.get("t_sim"),
                                               m.get("categorie"))
            rang += 1
        for p in evt.get("publications") or []:
            self._vus[(agent, p.get("id"))] = ("publication", p.get("agent"), seq, rang,
                                               evt.get("t_sim"), p.get("categorie"))
            rang += 1
        for o in evt.get("observations") or []:
            self._vus[(agent, o.get("id"))] = ("observation", o.get("qui"), seq, rang,
                                               evt.get("t_sim"), None)
            rang += 1

    def _sources(self, evt, seq):
        agent = evt.get("agent")
        nature = "moteur_regles" if evt.get("moteur") == "regles" else "declaree_par_le_modele"
        c = self.controle["sources"]
        for rang, ident in enumerate(evt.get("sources") or []):
            c["citees"] += 1
            vu = self._vus.get((agent, ident))
            if vu is not None:
                genre, de, ref, ref_rang, t_vu, categorie = vu
                c["resolues_vues"] += 1
            elif ident in self._pub_v2:
                ref, de, t_vu, categorie, _ = self._pub_v2[ident]
                genre, ref_rang = "publication", None
                c["resolues_non_vues"] += 1
            else:
                c["non_resolues"] += 1
                continue
            self._arete("SOURCE_DECLAREE", evt, seq, rang, self._agent(de), self._agent(agent),
                        de=de, vers=agent, ref_seq=ref, id_source=ident, genre=genre,
                        rang_source=ref_rang, vue=vu is not None, categorie=categorie,
                        declarant=nature, categorie_decision=evt.get("categorie"))

    def _interaction(self, evt, l):
        t, seq, rang = l["type"], l["seq"], l["rang"]
        de, vers = l["emetteur"], l["recepteur"]
        if t == "message_prive":
            self._arete("A_ENVOYE", evt, seq, rang, self._agent(de), self._agent(vers), de=de,
                        vers=vers, ref_seq=l["ref_seq"], canal="personne")
            return
        if t == "replique":
            self._arete("A_REPONDU", evt, seq, rang, self._agent(de), self._agent(vers), de=de,
                        vers=vers, conversation=l["conversation"], tour=l["tour"],
                        categorie=evt.get("categorie"))
            return
        if t == "observation":
            self._arete("A_OBSERVE", evt, seq, rang, self._agent(vers), self._agent(de), de=de,
                        vers=vers, via=l["canal"], porte=l["porte"])
            return
        # lecture : vers l'objet lu quand il est identifie, sinon cible vide
        ref = l["ref_seq"]
        cible = self._pub_seq.get(ref) or self._injections.get(ref)
        lec = self.controle["lectures"]
        if ref is None:
            lec["non_rattachees"] += 1
        else:
            lec["rattachees"] += 1
        self._arete("A_LU", evt, seq, rang, self._agent(vers), cible,
                    de=None if de == INJECTION else de, vers=vers, ref_seq=ref,
                    canal=l["canal"], auteur=de)

    # -- bilan ------------------------------------------------------------
    def finir(self):
        """Seq manquants (trous) et rattachements ambigus, une fois le flux lu."""
        if self._evts:
            seqs = set(self._evts)
            self.controle["seq_manquants"] = sorted(set(range(min(seqs), max(seqs) + 1)) - seqs)
        self.controle["lectures"]["ambigues"] = self._derivation.bilan["ambigues"]
        return self

    def liste_aretes(self):
        return sorted(self.aretes.values(), key=lambda a: (a["seq"], a["rang"], a["type"],
                                                           str(a["source"]), str(a["cible"])))

    def liste_noeuds(self):
        return sorted(self.noeuds.values(), key=lambda n: n["cle"])

    def agents(self):
        return sorted(n["id"] for n in self.noeuds.values()
                      if n["genre"] == "agent" and not n.get("inconnu"))

    def empreinte(self):
        texte = _canon([self.liste_noeuds(), self.liste_aretes()])
        return hashlib.sha256(texte.encode("utf-8")).hexdigest()

    def bilan(self):
        par_type = {}
        for a in self.aretes.values():
            par_type[a["type"]] = par_type.get(a["type"], 0) + 1
        par_genre = {}
        for n in self.noeuds.values():
            par_genre[n["genre"]] = par_genre.get(n["genre"], 0) + 1
        return {"run": self.run, "noeuds": par_genre, "aretes": dict(sorted(par_type.items())),
                "controle": {**self.controle, "conflits": len(self.controle["conflits"]),
                             "seq_manquants": len(self.controle["seq_manquants"])},
                "empreinte": self.empreinte()}


def projeter_journal(chemin):
    """Projection d'un journal de runs/, seq verifie par ephemere.journal.lire."""
    run = os.path.basename(chemin)[:-len(".jsonl")] if chemin.endswith(".jsonl") else None
    p = Projection(run)
    for e in J.lire(chemin):
        p.ajouter(e, e["seq"])
    return p.finir()


def projeter(evenements, run=None):
    """Projection d'un flux : chaque evenement doit porter son seq.

    Les evenements sont remis dans l'ordre des seq (un flux Kafka republie peut
    arriver dans le desordre) ; l'ordre d'arrivee departage des doublons.
    """
    sans = [i for i, e in enumerate(evenements) if not isinstance(e.get("seq"), int)]
    if sans:
        raise ValueError(f"{len(sans)} evenement(s) sans seq : un flux doit porter ses seq ; "
                         "pour un journal ancien, utiliser projeter_journal")
    p = Projection(run)
    for _, e in sorted(enumerate(evenements), key=lambda x: (x[1]["seq"], x[0])):
        p.ajouter(e, e["seq"])
    return p.finir()


def ecrire(projection, dossier):
    """noeuds.jsonl et aretes.jsonl ; refuse d'ecraser un fichier existant."""
    os.makedirs(dossier, exist_ok=True)
    for nom, lignes in (("noeuds.jsonl", projection.liste_noeuds()),
                        ("aretes.jsonl", projection.liste_aretes())):
        with open(os.path.join(dossier, nom), "x", encoding="utf-8") as f:
            for l in lignes:
                f.write(_canon(l) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("journaux", nargs="+")
    ap.add_argument("--sortie", help="dossier ou ecrire noeuds.jsonl et aretes.jsonl (un seul run)")
    args = ap.parse_args(argv)
    if args.sortie and len(args.journaux) != 1:
        ap.error("--sortie : un seul journal")
    for c in args.journaux:
        p = projeter_journal(c)
        b = p.bilan()
        print(json.dumps(b, ensure_ascii=False))
        if args.sortie:
            ecrire(p, args.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
