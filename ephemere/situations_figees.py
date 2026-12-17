"""Situations figees : le prompt exact de chaque decision LLM d'un run, sans modele.

Lot 2, A1 et A3. Generalise documentation/comprehension/outils/reconstituer_prompt.py
(gele par empreinte par T1/T2, T4, T5 : il n'est PAS modifie) :
- toutes les perceptions d'un journal, a n'importe quel t_sim, en un passage ;
- config et corpus lus dans l'archive figee references/ref-phase1, verifiee par son
  manifeste (meme source que le rejeu P0), jamais dans la copie de travail ;
- deux prompts par decision : R, le prompt complet, et S, le meme prompt avec le
  masque sans_souvenirs de DecideurLLM._consigne (seul le bloc des souvenirs change) ;
- controle sans modele : la perception recalculee doit egaler celle du journal
  (vue, messages, documents, souvenirs), et le gabarit doit avoir l'empreinte
  enregistree dans l'en-tete du run.

Les prompts sont fabriques par la VRAIE fonction du simulateur
(DecideurLLM._consigne) : aucune copie du gabarit ici.
"""
import hashlib
import json
import os
import re

import reference_figee
from ephemere import population
from ephemere.agents_llm import CONSIGNE, SYSTEME, DecideurLLM
from ephemere.rag import Base

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE = "ref-phase1"
EMPREINTE_GABARIT = hashlib.sha256((SYSTEME + CONSIGNE).encode("utf-8")).hexdigest()[:12]
_FAIT_DECISION = re.compile(r"^j'ai decide de (porter|ne pas porter) le ruban$")


class SituationInvalide(ValueError):
    """Le journal ne permet pas de reconstituer fidelement ses prompts."""


def lisible(t):
    j, r = divmod(t, 1440)
    return f"J{j + 1:02d} {r // 60:02d}:{r % 60:02d}"


class MondeFige:
    """Juste ce que _consigne lit du monde, fige d'apres perception.v1."""

    def __init__(self, vue, pairs, messages, nb_agents):
        self.vue, self._pairs, self._messages, self.cloisonne = vue, pairs, messages, False
        m = re.match(r"(\d+) etudiants sur (\d+) le portent, (.*)", vue["campus"])
        if m is None:
            raise SituationInvalide(f"ligne de campus inattendue : {vue['campus']!r}")
        self._n, self._tendance = int(m.group(1)), m.group(3)
        self.agents = {i: None for i in range(nb_agents)}

    def porteurs_du_groupe(self, agent):
        return [p for p in self._pairs if p["nom"] in self.vue["porteurs_groupe"]], self._pairs

    def fil_visible(self, agent, t_sim, limite=6):
        return self._messages

    def porteurs(self):
        return [None] * self._n

    def tendance(self):
        return self._tendance


def dossier_reference(reference=REFERENCE):
    """Dossier de l'archive figee, apres verification de config/ et corpus/."""
    probleme = reference_figee.ecarts(reference, ["config", "corpus"])
    if probleme:
        raise SituationInvalide(f"archive {reference} alteree : " + " ; ".join(probleme[:3]))
    return reference_figee.dossier(reference)


def geste_du_souvenir(s):
    """True / False pour un souvenir de decision, None sinon."""
    if s.get("genre") != "decision":
        return None
    m = _FAIT_DECISION.match(s.get("fait", ""))
    return None if m is None else m.group(1) == "porter"


class JournalFige:
    """Un journal v1 a agents LLM, pret a rendre ses situations de decision."""

    def __init__(self, chemin, reference=REFERENCE):
        self.chemin = chemin
        with open(chemin, encoding="utf-8") as f:
            self.evenements = [json.loads(l) for l in f if l.strip()]
        h = self.entete = self.evenements[0]
        if h.get("schema") not in ("run.v1", "run.v2") or h.get("modele_social", "v1") != "v1":
            raise SituationInvalide(f"{chemin} : pas un run du moteur v1")
        if h.get("empreinte_prompt") != EMPREINTE_GABARIT:
            raise SituationInvalide(f"{chemin} : gabarit {h.get('empreinte_prompt')} "
                                    f"different du gabarit actuel {EMPREINTE_GABARIT}")
        ref = dossier_reference(reference)
        self.run, self.graine = h["run"], h["graine"]
        agents, _ = population.construire(os.path.join(ref, "config", h["config"]),
                                          h["nb_agents"], h["graine"])
        self.agents = agents
        self.pop = {a["id"]: a for a in agents}
        self.base = Base(os.path.join(ref, h.get("corpus", "corpus")))
        self._docs = {(d.id, d.numero): d for d in self.base.documents}
        self.definitions = h.get("definitions", "courtes")
        self.decisions = {}
        for e in self.evenements:
            if e["schema"] == "decision.v1":
                cle = (e["agent"], e["t_sim"])
                if cle in self.decisions:
                    raise SituationInvalide(f"{chemin} : deux decisions {cle}")
                self.decisions[cle] = e
        self._par_agent = {}
        for (ag, t), d in sorted(self.decisions.items(), key=lambda x: x[0][1]):
            self._par_agent.setdefault(ag, []).append(d)

    def _minutes_porte(self, agent_id, t):
        """Comme simuler.appliquer : temps ecoule ajoute quand la decision dit porte."""
        minutes, derniere = 0, 0
        for d in self._par_agent.get(agent_id, []):
            if d["t_sim"] >= t:
                break
            if d["porte"]:
                minutes += d["t_sim"] - derniere
            derniere = d["t_sim"]
        return minutes

    def situation(self, per):
        """Situation d'une perception.v1 : agent reconstitue, prompts R et S, controles."""
        ag, t = per["agent"], per["t_sim"]
        a = dict(self.pop[ag])
        a["porte"], a["categorie"] = per["vue"]["porte"], per["vue"]["categorie"]
        a["minutes_porte"] = self._minutes_porte(ag, t)
        a["memoire"] = [dict(s, t_sim_lisible=lisible(s["t_sim"]),
                             raison=(self.decisions[(ag, s["t_sim"])]["raison"]
                                     if s["genre"] == "decision" and (ag, s["t_sim"]) in self.decisions
                                     else ""))
                        for s in per["souvenirs"]]
        pairs = [p for p in self.agents if p["groupe"] == a["groupe"] and p["id"] != ag]
        msgs = [{"agent": m["auteur"], "t_sim": m["t_sim"], "texte": m["texte"],
                 "nom_auteur": self.pop[m["auteur"]]["nom"]} for m in per["messages"]]
        docs = []
        for d in per["documents"]:
            doc = self._docs.get((d["id"], d["numero"]))
            if doc is None:
                raise SituationInvalide(f"{self.run} {ag} {t} : passage {d} absent du corpus")
            docs.append({"id": doc.id, "titre": doc.titre, "source": doc.source, "jour": doc.jour,
                         "passage": doc.passage, "numero": doc.numero})
        decideur = DecideurLLM(client=None, taille=per["moteur"], definitions=self.definitions)
        monde = MondeFige(per["vue"], pairs, msgs, self.entete["nb_agents"])
        prompt_r, perception = decideur._consigne(a, monde, t, lisible(t), docs)
        prompt_s, _ = decideur._consigne(a, monde, t, lisible(t), docs, masque="sans_souvenirs")
        controle = {k: perception[k] == per[k] for k in ("vue", "messages", "documents")}
        controle["souvenirs"] = ([(s["genre"], s["t_sim"], s["fait"]) for s in perception["souvenirs"]]
                                 == [(s["genre"], s["t_sim"], s["fait"]) for s in per["souvenirs"]])
        controle["raisons"] = all(s["genre"] != "decision" or (ag, s["t_sim"]) in self.decisions
                                  for s in per["souvenirs"])
        dec = self.decisions.get((ag, t))
        controle["decision"] = dec is not None and dec.get("moteur") == per["moteur"]
        gestes = [g for g in (geste_du_souvenir(s) for s in per["souvenirs"]) if g is not None]
        return {
            "run": self.run, "graine": self.graine, "agent": ag, "t_sim": t, "jour": t // 1440 + 1,
            "profil": a["profil"], "groupe": a["groupe"], "moteur": per["moteur"],
            "seq_perception": per.get("seq"),
            "nb_souvenirs": len(per["souvenirs"]),
            "nb_echanges": sum(s["genre"] == "echange" for s in per["souvenirs"]),
            "dernier_geste_remembre": gestes[-1] if gestes else None,
            "porte_avant": a["porte"], "categorie_avant": a["categorie"],
            "decision": None if dec is None else {k: dec.get(k) for k in ("porte", "categorie", "valide")},
            "reponse_brute": per.get("reponse_brute"),
            "cle_origine": f"decision:{ag}:{t}",
            "prompt_r": prompt_r, "prompt_s": prompt_s,
            "controle": controle,
        }

    def situations(self, avec_souvenirs=False):
        for e in self.evenements:
            if e["schema"] == "perception.v1" and (e["souvenirs"] or not avec_souvenirs):
                yield self.situation(e)


def bloc_souvenirs(prompt):
    """Le texte entre "Ce dont tu te souviens :" et "Ce que tu as lu ou entendu"."""
    debut = prompt.index("Ce dont tu te souviens :")
    fin = prompt.index("Ce que tu as lu ou entendu")
    return prompt[:debut], prompt[debut:fin], prompt[fin:]


def seul_le_bloc_differe(r, s):
    """Vrai si R et S ne different que par le bloc des souvenirs, S disant "(rien...)"."""
    ar, br, cr = bloc_souvenirs(r)
    as_, bs, cs = bloc_souvenirs(s)
    return ar == as_ and cr == cs and bs == "Ce dont tu te souviens :\n- (rien pour l'instant)\n\n"


def empreinte(objet):
    return hashlib.sha256(json.dumps(objet, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
