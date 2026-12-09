"""Phase 2.5 : interactions sociales DERIVEES des evenements existants.

Le simulateur n'ecrit aucun evenement nouveau : tout vient du journal, et se
reconstruit a l'identique a chaque lecture. Chaque interaction est une arete
orientee dans le SENS DE L'INFLUENCE, d'un emetteur vers un recepteur, et garde
le seq de l'evenement qui l'atteste (et celui de la publication lue, quand il y
en a une).

    python3 interactions_sociales.py runs/<run>.jsonl ...    # bilan par run

Types d'interaction :
  message_prive  publication.v1/v2 de portee "personne" : auteur -> destinataire
                 (ref_seq : la publication elle-meme)
  replique       replique.v1 : agent -> destinataire (conversation, tour)
  lecture        un message ou une publication que l'agent a REELLEMENT recu dans
                 son prompt ou sa perception : auteur -> lecteur
                   v1 : perception.v1.messages, rattache a la publication par
                        (auteur, t_sim, texte), parmi les publications ANTERIEURES ;
                   v2 : perception.v2.messages (canal = lien) et .publications
                        (canal = portee), rattaches par id de publication.v2
  observation    perception.v2.observations : la personne vue -> l'observateur
                 (canal = via : fort, faible, lieu ; porte = ce qui a ete vu)

Emetteur "_injection" : un message injecte depuis la scene (D3). Sa lecture
porte canal "injection" et ref_seq = l'evenement injection.v1, si le texte y est.

Les liens du reseau (reseau.v1) sont des RELATIONS, pas des interactions : ils
sont rendus a part. Une publication de portee "campus" n'est pas une
interaction par elle-meme : ses lectures le sont.

Une lecture qu'aucune publication anterieure n'explique (ou que deux expliquent)
reste une lecture, avec ref_seq vide : elle est comptee dans le bilan
(non_rattachees, ambigues), jamais devinee.
"""
import hashlib
import json
import sys

COLONNES = ("run", "seq", "rang", "schema_source", "t_sim", "type", "emetteur", "recepteur",
            "canal", "ref_seq", "conversation", "tour", "porte")
COLONNES_LIENS = ("run", "seq", "a", "b", "type", "poids")


class Derivation:
    """Derivation au fil du journal : ajouter() un evenement, recevoir ses interactions.

    Il faut fournir les evenements dans l'ordre du journal : une lecture ne se
    rattache qu'a une publication deja vue (causalite).
    """

    def __init__(self, run=None):
        self.run = run
        self.pub_v1 = {}          # (auteur, t_sim, texte) -> [seq, ...]
        self.portee_v1 = {}       # seq -> portee
        self.pub_v2 = {}          # id -> (seq, agent, t_sim, portee)
        self.liens = []
        self.bilan = {"interactions": 0, "par_type": {}, "lectures": 0, "rattachees": 0,
                      "non_rattachees": 0, "ambigues": 0, "liens": 0}

    def _ligne(self, evt, seq, rang, type_, emetteur, recepteur, canal=None, ref_seq=None,
               conversation=None, tour=None, porte=None):
        self.bilan["interactions"] += 1
        self.bilan["par_type"][type_] = self.bilan["par_type"].get(type_, 0) + 1
        return {"run": self.run or evt.get("run"), "seq": seq, "rang": rang,
                "schema_source": evt["schema"], "t_sim": evt.get("t_sim"), "type": type_,
                "emetteur": emetteur, "recepteur": recepteur, "canal": canal,
                "ref_seq": ref_seq, "conversation": conversation, "tour": tour,
                "porte": None if porte is None else bool(porte)}

    def _lecture(self, evt, seq, rang, emetteur, canal, refs):
        self.bilan["lectures"] += 1
        ref = None
        if len(refs) == 1:
            ref = refs[0]
            self.bilan["rattachees"] += 1
        elif refs:
            self.bilan["ambigues"] += 1
        else:
            self.bilan["non_rattachees"] += 1
        return self._ligne(evt, seq, rang, "lecture", emetteur, evt.get("agent"), canal, ref)

    def ajouter(self, evt, seq):
        """Interactions attestees par cet evenement (liste, eventuellement vide)."""
        s = evt.get("schema")
        sortie = []
        if s in ("publication.v1", "publication.v2"):
            if s == "publication.v1":
                cle = (evt.get("agent"), evt.get("t_sim"), evt.get("texte"))
                self.pub_v1.setdefault(cle, []).append(seq)
                self.portee_v1[seq] = evt.get("portee")
            else:
                self.pub_v2[evt.get("id")] = (seq, evt.get("agent"), evt.get("t_sim"),
                                              evt.get("portee"))
            if evt.get("portee") == "personne":
                sortie.append(self._ligne(evt, seq, 0, "message_prive", evt.get("agent"),
                                          evt.get("destinataire"), "personne", seq))
        elif s == "injection.v1":
            # Une injection de la scene (D3) ajoute au fil un message d'auteur
            # "_injection" (ephemere/commandes.appliquer). Sa lecture se rattache a
            # l'injection quand le texte est dans les details (P5) ; sinon (anciens
            # runs, textes par defaut non ecrits) elle reste non rattachee : le
            # texte par defaut de l'epoque n'est pas devine.
            texte = (evt.get("details") or {}).get("texte")
            if texte:
                self.pub_v1.setdefault(("_injection", evt.get("t_sim"), texte), []).append(seq)
                self.portee_v1[seq] = "injection"
        elif s == "replique.v1":
            sortie.append(self._ligne(evt, seq, 0, "replique", evt.get("agent"),
                                      evt.get("destinataire"), "conversation", None,
                                      evt.get("conversation"), evt.get("tour")))
        elif s == "perception.v1":
            for rang, m in enumerate(evt.get("messages") or []):
                refs = self.pub_v1.get((m.get("auteur"), m.get("t_sim"), m.get("texte")), [])
                canal = self.portee_v1.get(refs[0]) if len(refs) == 1 else None
                sortie.append(self._lecture(evt, seq, rang, m.get("auteur"), canal, refs))
        elif s == "perception.v2":
            rang = 0
            for m in evt.get("messages") or []:
                p = self.pub_v2.get(m.get("id"))
                ok = p is not None and p[1] == m.get("de") and p[2] == m.get("t_sim")
                sortie.append(self._lecture(evt, seq, rang, m.get("de"), m.get("lien"),
                                            [p[0]] if ok else []))
                rang += 1
            for m in evt.get("publications") or []:
                p = self.pub_v2.get(m.get("id"))
                ok = p is not None and p[1] == m.get("agent") and p[2] == m.get("t_sim")
                sortie.append(self._lecture(evt, seq, rang, m.get("agent"), m.get("portee"),
                                            [p[0]] if ok else []))
                rang += 1
            for o in evt.get("observations") or []:
                sortie.append(self._ligne(evt, seq, rang, "observation", o.get("qui"),
                                          evt.get("agent"), o.get("via"), porte=o.get("porte")))
                rang += 1
        elif s == "reseau.v1":
            for l in evt.get("liens") or []:
                self.liens.append({"run": self.run or evt.get("run"), "seq": seq, "a": l.get("a"),
                                   "b": l.get("b"), "type": l.get("type"), "poids": l.get("poids")})
                self.bilan["liens"] += 1
        return sortie


def deriver(evenements, run=None):
    """(interactions, liens, bilan) d'une suite d'evenements, dans l'ordre du journal."""
    d = Derivation(run)
    interactions = []
    for i, evt in enumerate(evenements):
        interactions.extend(d.ajouter(evt, evt.get("seq", i)))
    return interactions, d.liens, d.bilan


def lire(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def empreinte(interactions, liens):
    """Empreinte canonique : deux derivations du meme journal la partagent."""
    texte = json.dumps([[r[c] for c in COLONNES] for r in interactions]
                       + [[l[c] for c in COLONNES_LIENS] for l in liens],
                       ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def main(chemins):
    if not chemins:
        print(__doc__)
        return 1
    for c in chemins:
        interactions, liens, bilan = deriver(lire(c))
        print(f"{c} : {bilan['interactions']} interactions {bilan['par_type']} ; "
              f"lectures rattachees {bilan['rattachees']}/{bilan['lectures']} "
              f"(ambigues {bilan['ambigues']}, non rattachees {bilan['non_rattachees']}) ; "
              f"{bilan['liens']} liens ; empreinte {empreinte(interactions, liens)[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
