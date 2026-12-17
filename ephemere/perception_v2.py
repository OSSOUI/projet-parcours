"""Perception imparfaite de la V2 d'Ephemere (lot 2 : 2.1, 2.2, 2.5).

Active seulement si la configuration contient le bloc ephemere_v2.perception.
Sans lui, rien ne change : Monde.adoption_percue (V1, exacte) reste la regle.

Ce qu'un agent voit, chaque jour :
  - son groupe, en entier, avec les noms (lui-meme exclu) ;
  - k contacts tires au hasard hors de son groupe (contacts_campus), un tirage
    par agent et par jour, dans un flux DEDIE derive de la graine :
    random.Random("contacts:<graine>:<agent>:<jour>"). Le tirage ne depend ni
    de l'ordre des agents, ni du mode (synchrone, asynchrone), ni du nombre
    d'appels deja faits : il ne decale aucun autre tirage du run ;
  - la figure populaire, visible de tous (2.5).
Ce qu'il voit porter est l'etat REEL du monde au moment ou il regarde : une
observation ne peut contenir qu'un porteur reel (coherence, test du lot 2).

Toute tendance vient des observations passees de l'agent lui-meme
(agent["observations"]), jamais d'un compteur global du campus.

Agents a regles (2.2) :
  percu = poids_groupe * part du groupe + poids_campus * part des contacts
          + bruit gaussien (sigma = bruit_sigma), borne a [0, 1]
  Le bruit a son propre flux : random.Random("bruit:<graine>:<agent>:<t_sim>").
  Figure populaire (2.5), des qu'elle a pris position (porte, ou a porte) :
  percu = (1 - poids_figure) * percu + poids_figure * [elle porte]
  Son abandon compte donc aussi : il tire la perception vers le bas.

Tous les nombres viennent de la configuration ; aucun n'a de valeur par defaut
dans ce module (une cle manquante arrete le run avant qu'il commence).
"""
import random

CLES = ("contacts_campus", "poids_groupe", "poids_campus", "bruit_sigma", "poids_figure")
MEMOIRE_OBSERVATIONS = 10   # observations gardees par agent (affichage : la precedente)
MENEURS = ("pionnier", "figure_populaire")


def bloc_v2(config):
    return (config or {}).get("ephemere_v2") or {}


class PerceptionV2:
    def __init__(self, parametres, graine):
        manquantes = [c for c in CLES if c not in parametres]
        if manquantes:
            raise SystemExit("ephemere_v2.perception incomplet, cle(s) manquante(s) : "
                             + ", ".join(manquantes))
        self.k = int(parametres["contacts_campus"])
        self.poids_groupe = float(parametres["poids_groupe"])
        self.poids_campus = float(parametres["poids_campus"])
        self.sigma = float(parametres["bruit_sigma"])
        self.poids_figure = float(parametres["poids_figure"])
        if self.k < 0 or self.sigma < 0 or not 0 <= self.poids_figure <= 1:
            raise SystemExit(f"ephemere_v2.perception invalide : {parametres}")
        self.graine = graine

    @classmethod
    def depuis_config(cls, config, graine):
        """None si la configuration n'active pas la perception V2."""
        p = bloc_v2(config).get("perception")
        return cls(p, graine) if p else None

    # ------------------------------------------------------------ tirages
    def contacts(self, agent, monde, t_sim):
        """Les k personnes croisees hors du groupe, ce jour-la (ids, ordre fixe)."""
        if monde.cloisonne:
            return []
        jour = t_sim // 1440
        autres = sorted(a["id"] for a in monde.agents.values()
                        if a["groupe"] != agent["groupe"])
        rng = random.Random(f"contacts:{self.graine}:{agent['id']}:{jour}")
        return sorted(rng.sample(autres, min(self.k, len(autres))))

    def bruit(self, agent, t_sim):
        if not self.sigma:
            return 0.0
        return random.Random(f"bruit:{self.graine}:{agent['id']}:{t_sim}").gauss(0.0, self.sigma)

    # -------------------------------------------------------- observation
    def observer(self, agent, monde, t_sim):
        """Ce que l'agent voit a t_sim, sur l'etat reel du monde. Memorise une fois
        par (agent, t_sim) dans agent["observations"] : une ombre ou un second
        appel au meme instant relit la meme observation."""
        obs = agent.get("observations") or []
        if obs and obs[-1]["t_sim"] == t_sim:
            return obs[-1]
        pairs = [a for a in monde.agents.values()
                 if a["groupe"] == agent["groupe"] and a["id"] != agent["id"]]
        contacts = [monde.agents[i] for i in self.contacts(agent, monde, t_sim)]
        figures = [a for a in monde.agents.values()
                   if a["profil"] == "figure_populaire" and a["id"] != agent["id"]]
        vus = {a["id"]: a for a in pairs + contacts + figures}
        o = {
            "t_sim": t_sim,
            "groupe": [a["id"] for a in pairs],
            "porteurs_groupe": [a["id"] for a in pairs if a["porte"]],
            "contacts": [a["id"] for a in contacts],
            "porteurs_contacts": [a["id"] for a in contacts if a["porte"]],
            # La figure : porte, a porte puis enleve, ou n'a jamais pris position.
            "figures": {a["id"]: ("porte" if a["porte"]
                                  else "a_enleve" if a.get("minutes_porte", 0) > 0
                                  else "jamais")
                        for a in figures},
            "meneurs_vus": sorted(i for i, a in vus.items()
                                  if a["porte"] and a["profil"] in MENEURS),
        }
        agent["observations"] = (obs + [o])[-MEMOIRE_OBSERVATIONS:]
        return o

    def precedente(self, agent, t_sim):
        """L'observation precedente de l'agent (strictement avant t_sim), ou None."""
        avant = [o for o in agent.get("observations") or [] if o["t_sim"] < t_sim]
        return avant[-1] if avant else None

    # ------------------------------------------------------- agents a regles
    def percu_regles(self, agent, monde, t_sim):
        o = self.observer(agent, monde, t_sim)
        parts = []
        if o["groupe"]:
            parts.append((self.poids_groupe, len(o["porteurs_groupe"]) / len(o["groupe"])))
        if o["contacts"]:
            parts.append((self.poids_campus, len(o["porteurs_contacts"]) / len(o["contacts"])))
        poids = sum(p for p, _ in parts)
        # Seul dans son groupe, ou sans contact (campus coupe) : l'autre source
        # prend tout le poids. Ni l'un ni l'autre : il ne voit personne.
        base = sum(p * v for p, v in parts) / poids if poids else 0.0
        base += self.bruit(agent, t_sim)
        positions = [s for s in o["figures"].values() if s != "jamais"]
        if positions and self.poids_figure:
            signal = sum(s == "porte" for s in positions) / len(positions)
            base = (1 - self.poids_figure) * base + self.poids_figure * signal
        return min(1.0, max(0.0, base))

    # ---------------------------------------------------------- agents LLM
    def texte_campus(self, agent, monde, t_sim):
        """La ligne "sur le campus" du prompt V2 : des faits observes, pas de compteur
        global, pas de mot de la liste des sens."""
        o = self.observer(agent, monde, t_sim)
        if not o["contacts"]:
            texte = "tu n'as croise personne hors de ton groupe aujourd'hui"
        else:
            texte = (f"aujourd'hui, parmi les {len(o['contacts'])} personnes que tu as "
                     f"croisees hors de ton groupe, {len(o['porteurs_contacts'])} portaient "
                     f"le ruban")
        p = self.precedente(agent, t_sim)
        if p is not None:
            vus = len(p["groupe"]) + len(p["contacts"])
            porteurs = len(p["porteurs_groupe"]) + len(p["porteurs_contacts"])
            texte += (f" ; a ton passage precedent (jour {p['t_sim'] // 1440 + 1}), "
                      f"tu en avais vu {porteurs} sur {vus} personnes croisees")
        for fid, etat in sorted(o["figures"].items()):
            nom = monde.agents[fid]["nom"]
            texte += {"porte": f"\n- {nom}, que tout le campus connait, porte le ruban",
                      "a_enleve": f"\n- {nom}, que tout le campus connait, a enleve son ruban",
                      "jamais": f"\n- {nom}, que tout le campus connait, ne porte pas le ruban",
                      }[etat]
        return texte
