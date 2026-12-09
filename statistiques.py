"""Module statistique partage des analyses (Phase 3). Bibliotheque standard seulement.

Il reprend, sans les modifier, les deux methodes deja employees par le projet :

  permutation_appariee   permutation par UNITE (agent, graine) : chaque unite echange
                         ses deux cotes d'un bloc ; exacte si 2^n <= 2^18, tiree
                         sinon (1000 tirages). Meme algorithme et memes tirages que
                         experience_memoire.permutation_agents (fichier gele) ;
  bootstrap_grappes      bootstrap par GRAPPES (agents, graines) tirees avec remise,
                         intervalle a 95 % par centiles. Memes tirages que
                         ephemere.mesures_llm.comparer_confusion ;
  test_du_signe          p unilaterale d'un test du signe (ex. HE1 : E > A dans 5
                         graines sur 5, p = 1/32).

L'unite de tirage est toujours une grappe (agent, run, graine), jamais une
decision : les decisions d'un meme agent ne sont pas independantes.
tests/test_statistiques.py verifie l'identite avec les fonctions d'origine.
"""
import itertools
import math
import random

PERMUTATIONS = 1000
ENUMERATION_MAX = 2 ** 18


def permutation_appariee(valeurs, statistique, graine=0, enumeration_max=ENUMERATION_MAX,
                         permutations=PERMUTATIONS):
    """p unilaterale (statistique >= observee) d'une permutation par unite.

    valeurs : liste, par unite, de (cote1, cote2) ; statistique(liste) -> nombre.
    """
    observe = statistique(valeurs)
    n = len(valeurs)
    if 2 ** n <= enumeration_max:
        tirages = itertools.product((False, True), repeat=n)
        total, methode = 2 ** n, "exacte"
    else:
        rng = random.Random(graine)
        tirages = ([rng.random() < 0.5 for _ in range(n)] for _ in range(permutations))
        total, methode = permutations, "tiree"
    au_moins = 0
    for echange in tirages:
        v = [(b, a) if e else (a, b) for (a, b), e in zip(valeurs, echange)]
        au_moins += statistique(v) >= observe - 1e-12
    p = au_moins / total if methode == "exacte" else (1 + au_moins) / (1 + total)
    return {"observe": observe, "p": p, "methode": methode, "agents": n}


def bootstrap_grappes(grappes, statistique, tirages=2000, graine=0, niveau=0.95):
    """Estimation et intervalle par centiles, en tirant les grappes avec remise.

    grappes : identifiants (tries pour un tirage reproductible) ;
    statistique(liste d'identifiants tires) -> nombre, ou None si non definie
    (ce tirage est alors ignore, comme dans comparer_confusion).
    """
    grappes = sorted(grappes)
    estimation = statistique(grappes)
    hasard = random.Random(graine)
    valeurs = []
    for _ in range(tirages):
        tire = [hasard.choice(grappes) for _ in grappes]
        v = statistique(tire)
        if v is not None:
            valeurs.append(v)
    intervalle = None
    if valeurs:
        valeurs.sort()
        bas = (1 - niveau) / 2
        intervalle = [valeurs[int(bas * len(valeurs))],
                      valeurs[min(len(valeurs) - 1, int((1 - bas) * len(valeurs)))]]
    return {"estimation": estimation, "intervalle": intervalle, "niveau": niveau,
            "tirages": tirages, "tirages_valides": len(valeurs), "graine": graine,
            "grappes": len(grappes)}


def test_du_signe(positifs, n):
    """p unilaterale : probabilite d'au moins `positifs` succes sur n sous p = 1/2."""
    return sum(math.comb(n, k) for k in range(positifs, n + 1)) / 2 ** n
