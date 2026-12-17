"""Agents a regles du modele social v1, a profils (exigences A6 et E1).

Version de reference : les runs du 21 octobre (tag v1-profils) doivent se
reproduire a l'identique avec ce module. Le modele v2, a traits, le remplacera
sans le supprimer.

Modele a seuils inspire de Granovetter (1978), avec la distinction qui
fait tout le sel d'Ephemere : un pionnier ABANDONNE quand la mode devient
banale, alors qu'un suiveur n'adopte que lorsqu'elle l'est devenue.

Lassitudes :
  pionnier          quitte au-dela de son seuil de banalite (vers 50 %) ;
  figure populaire  quitte au bout de lassitude_minutes de port ;
  suiveur           quitte quand plus aucun meneur ne le porte, seulement
                    avec lassitude_suiveurs (v1.1, tag v1.1-profils). Sans
                    elle, un suiveur ne repart jamais et la mode reste au plateau.

Ces agents servent a deux choses, a ne pas confondre :
  A6  ils vivent au milieu des agents LLM, dans le meme run ;
  E1  un run ou TOUS les agents sont a regles sert de baseline.
"""


class Regles:
    seuil_banalite = 0.5      # au-dela, un pionnier considere que c'est devenu banal
    lassitude_minutes = 5760  # 4 jours simules : la figure populaire passe a autre chose

    def __init__(self, lassitude_suiveurs=False):
        self.lassitude_suiveurs = lassitude_suiveurs

    def decider(self, agent, monde, t_sim, horloge_lisible=""):
        return self.regle(agent, monde, monde.adoption_percue(agent))

    def regle(self, agent, monde, percu):
        """La regle de chaque profil, pour une adoption percue donnee. La V2
        (regles_ephemere_v2) l'appelle avec sa propre perception."""
        profil, porte = agent["profil"], agent["porte"]

        if profil == "pionnier":
            porte = percu < agent["seuil"]
            cat = "cercle_creatif" if porte else "ringard"  # le pionnier part quand c'est banal
        elif profil == "suiveur":
            # Sans meneur pour le porter, le ruban n'a plus de modele a copier.
            sans_meneur = self.lassitude_suiveurs and not monde.meneurs_porteurs()
            lasse = porte and sans_meneur
            porte = (percu >= agent["seuil"] or (porte and percu >= 0.2)) and not sans_meneur
            if lasse:
                cat = "ringard"
            elif percu >= 0.6:
                cat = "suivre_la_foule"
            else:
                cat = "tendance" if porte else "aucun_sens"
        elif profil == "figure_populaire":
            lasse = agent["minutes_porte"] >= self.lassitude_minutes
            porte = (percu >= agent["seuil"] or porte) and not lasse
            cat = "tendance" if porte else ("ringard" if lasse else "aucun_sens")
        elif profil == "refractaire":
            porte = False
            cat = "suivre_la_foule" if percu >= 0.3 else "aucun_sens"
        elif profil == "ironique":
            porte = percu >= self.seuil_banalite
            cat = "ironie" if porte else "aucun_sens"
        else:
            cat = agent["categorie"]

        from .contrat import SENS
        return {"porte": bool(porte), "categorie": cat, "sens": SENS[cat],
                "raison": f"regle a seuil, adoption percue {percu:.0%}",
                "publication": "", "destinataire": "",
                "valide": True, "moteur": "regles"}


# La regle de chaque profil, en clair, pour l'inspection (D2). Elle decrit
# Regles.decider ci-dessus : a modifier ensemble. {seuil} = seuil personnel de
# l'agent (population.v1, depuis contrat 1.11 et cette version du producteur).
REGLES_LISIBLES = {
    "pionnier": "porte tant que l'adoption perçue reste sous {seuil} ; au-delà, "
                "c'est devenu banal et il l'enlève",
    "suiveur": "met le ruban quand l'adoption perçue atteint {seuil}, le garde "
               "tant qu'elle reste au moins à 20 %",
    "figure_populaire": "met le ruban quand l'adoption perçue atteint {seuil}, "
                        "puis le garde, jusqu'à s'en lasser après "
                        f"{Regles.lassitude_minutes // 1440} jours de port",
    "refractaire": "ne porte jamais le ruban (seuil personnel non utilisé)",
    "ironique": f"porte le ruban par ironie dès que l'adoption perçue atteint "
                f"{Regles.seuil_banalite:.0%}, seuil commun (seuil personnel non utilisé)",
}
LASSITUDE_SUIVEURS_LISIBLE = " ; l'enlève dès qu'aucun meneur ne le porte plus (v1.1)"


def regle_lisible(profil, seuil=None, lassitude_suiveurs=False):
    """La regle appliquee par un agent a regles, ou None pour un profil inconnu."""
    modele = REGLES_LISIBLES.get(profil)
    if modele is None:
        return None
    texte = modele.format(seuil=f"{seuil:.0%}" if isinstance(seuil, (int, float))
                          else "son seuil (non publié dans ce run)")
    if profil == "suiveur" and lassitude_suiveurs:
        texte += LASSITUDE_SUIVEURS_LISIBLE
    return texte
