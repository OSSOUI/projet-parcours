"""Agents a regles de la V2 d'Ephemere (lot 2 : 2.2, 2.4, 2.5).

Memes regles par profil que la V1 (Regles.regle, inchangee). Seules changent,
et seulement si la configuration ou une option les active :

  perception (2.2, 2.5)  ephemere_v2.perception : PerceptionV2.percu_regles
                         (groupe, contacts du jour, bruit, figure populaire)
                         au lieu de Monde.adoption_percue ;
  --lassitude-proba (2.4) parametres dans ephemere_v2.lassitude_proba :
      p = borne(base + par_jour * jours_de_port + sans_meneur * [aucun meneur
          observe], 0, p_max)
      Un tirage par decision, dans un flux dedie :
      random.Random("lassitude:<graine>:<agent>:<t_sim>"). Seulement pour un
      agent a regles qui porte, dont le profil a des parametres, et que la
      regle normale garderait porteur. Apres l'abandon, la readoption suit la
      regle normale. Rien n'est impose aux agents LLM.

--lassitude-suiveurs (v1.1) garde exactement son comportement : Regles.regle
s'en charge, avec les meneurs de tout le campus, comme en V1.
"""
import random

from .contrat import SENS
from .regles_v1 import Regles

CLES_LASSITUDE = ("base", "par_jour", "sans_meneur", "p_max")


def probabilite_lassitude(params, jours_de_port, sans_meneur):
    p = (params["base"] + params["par_jour"] * jours_de_port
         + params["sans_meneur"] * (1 if sans_meneur else 0))
    return min(params["p_max"], max(0.0, p))


def lire_lassitude(config):
    """Parametres par profil de ephemere_v2.lassitude_proba, verifies."""
    bloc = ((config or {}).get("ephemere_v2") or {}).get("lassitude_proba")
    if not bloc or not bloc.get("profils"):
        raise SystemExit("--lassitude-proba : bloc ephemere_v2.lassitude_proba.profils "
                         "absent de la configuration.")
    profils = {}
    for profil, params in bloc["profils"].items():
        manquantes = [c for c in CLES_LASSITUDE if c not in params]
        if manquantes:
            raise SystemExit(f"ephemere_v2.lassitude_proba.profils.{profil} : "
                             f"cle(s) manquante(s) : {', '.join(manquantes)}")
        if not 0 <= params["p_max"] <= 1:
            raise SystemExit(f"ephemere_v2.lassitude_proba.profils.{profil} : "
                             "p_max doit etre dans [0, 1]")
        profils[profil] = {c: float(params[c]) for c in CLES_LASSITUDE}
    return profils


class ReglesEphemereV2(Regles):
    def __init__(self, graine, lassitude_suiveurs=False, lassitude=None):
        super().__init__(lassitude_suiveurs=lassitude_suiveurs)
        self.graine = graine
        self.lassitude = lassitude or {}   # {profil: parametres}, vide = pas de lassitude probabiliste

    def decider(self, agent, monde, t_sim, horloge_lisible=""):
        perception = getattr(monde, "perception_v2", None)
        percu = (perception.percu_regles(agent, monde, t_sim) if perception
                 else monde.adoption_percue(agent))
        d = self.regle(agent, monde, percu)
        params = self.lassitude.get(agent["profil"])
        if params and agent["porte"] and d["porte"]:
            if perception:
                sans_meneur = not perception.observer(agent, monde, t_sim)["meneurs_vus"]
            else:
                sans_meneur = not monde.meneurs_porteurs()
            jours = agent["minutes_porte"] // 1440
            p = probabilite_lassitude(params, jours, sans_meneur)
            u = random.Random(f"lassitude:{self.graine}:{agent['id']}:{t_sim}").random()
            d["lassitude"] = {"p": round(p, 4), "jours_de_port": jours,
                              "sans_meneur": sans_meneur, "abandon": u < p}
            if u < p:
                d.update(porte=False, categorie="ringard", sens=SENS["ringard"],
                         raison=f"lassitude (p = {p:.2f}), adoption percue {percu:.0%}")
        if perception:
            d["raison"] = d["raison"].replace("adoption percue", "adoption observee")
        return d
