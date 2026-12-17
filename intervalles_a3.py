"""Decision A3 du gel Q1/Q2 : intervalles de confiance DESCRIPTIFS par inversion du test gele.

Outil SEPARE et NON GELE (resultats/phase4/GEL_Q1_Q2_ADDITIF_A3.md). Il ne lit
que les sorties de l'analyse gelee (q1.json, q2.json, q2_additif_a1.json) et ne
change ni le test, ni les primaires, ni Holm. La conclusion confirmatoire reste
celle de q1.json et q2.json (p de Holm sur les primaires).

Methode : pour une mesure, a = valeurs de la premiere condition (temoin), b =
valeurs de la seconde, sans les None (comme analyse_phase4.comparer). Pour un
decalage d, p(d) est la p du test gele (statistiques.permutation_independante,
memes permutations, meme graine) applique a (a - d, b). L'intervalle a 95 %
est l'ensemble des d tels que p(d) > 0,05. En d = 0, p(0) est exactement la p
brute de l'analyse gelee : l'intervalle exclut 0 si et seulement si p brute <= 0,05.

Calcul : les permutations sont tirees UNE fois, comme dans le code gele (meme
Random(graine), meme rng.shuffle sur une liste de meme longueur). Pour chaque
permutation, la difference des moyennes de (a - d, b) vaut T(0) - d * c, avec
c = m/na - (na - m)/nb (m = nombre d'unites de a dans le premier groupe). Les
bornes sont trouvees par dichotomie, puis controlees : (1) p(0) recalculee par
le code gele = p de l'analyse gelee ; (2) aux bornes et juste au-dela, la p du
code gele tombe du bon cote du seuil ; (3) une grille de 201 points confirme que
l'ensemble {p(d) > alpha} est bien un intervalle.

Sens : difference = moyenne(premiere condition) - moyenne(seconde), le meme sens
que le champ `difference` de q1.json et q2.json.

    python3 intervalles_a3.py --question Q1            # APRES --analyser Q1
    python3 intervalles_a3.py --question Q2            # APRES --analyser Q2
    python3 intervalles_a3.py --additif-a1             # APRES profondeur_contenus.py --question Q2
    python3 intervalles_a3.py --fichier <q.json> --sortie <x.json>   # essai sur un autre fichier

Lecture seule ; --sortie refuse d'ecraser. Intervalles NON ajustes pour la
multiplicite : ils decrivent la precision, ils ne decident de rien.
"""
import argparse
import itertools
import json
import math
import os
import random
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

import statistiques as S  # noqa: E402

NIVEAU = 0.95
PERMUTATIONS = 9999          # = experiences_phase4.ANALYSE["permutations"] (gele)
GRAINE = 0                   # = experiences_phase4.ANALYSE["graine"] (gele)
TOLERANCE = 1e-12            # = la tolerance de statistiques.permutation_independante
ITERATIONS = 60              # dichotomie
GRILLE = 201
DOSSIER = os.path.join(RACINE, "resultats", "phase4")
QUESTIONS = {"Q1": ("q1.json", "q1_intervalles_a3.json"),
             "Q2": ("q2.json", "q2_intervalles_a3.json")}
ADDITIF_A1 = ("q2_additif_a1.json", "q2_additif_a1_intervalles_a3.json")


def _ecart(x, y):
    return sum(x) / len(x) - sum(y) / len(y)


class Inversion:
    """Le test gele, rendu fonction du decalage d."""

    def __init__(self, a, b, permutations=PERMUTATIONS, graine=GRAINE,
                 enumeration_max=S.ENUMERATION_MAX):
        self.a, self.b = list(a), list(b)
        self.permutations, self.graine = permutations, graine
        tout, na, nb = self.a + self.b, len(self.a), len(self.b)
        self.obs = _ecart(self.a, self.b)
        self.couples = []
        if math.comb(na + nb, na) <= enumeration_max:
            self.methode = "exacte"
            for idx in itertools.combinations(range(na + nb), na):
                choisi = set(idx)
                x = [tout[i] for i in idx]
                y = [tout[i] for i in range(na + nb) if i not in choisi]
                m = sum(i < na for i in idx)
                self.couples.append((_ecart(x, y), m / na - (na - m) / nb))
            self.ajout, self.denominateur = 0, len(self.couples)
        else:
            self.methode = "tiree"
            rng, base = random.Random(graine), list(range(na + nb))
            for _ in range(permutations):
                perm = base[:]
                rng.shuffle(perm)
                x = [tout[i] for i in perm[:na]]
                y = [tout[i] for i in perm[na:]]
                m = sum(i < na for i in perm[:na])
                self.couples.append((_ecart(x, y), m / na - (na - m) / nb))
            self.ajout, self.denominateur = 1, permutations + 1

    def p(self, d):
        seuil = abs(self.obs - d) - TOLERANCE
        return (self.ajout + sum(abs(t - d * c) >= seuil for t, c in self.couples)) / self.denominateur

    def p_gele(self, d):
        """La meme p, calculee par le code gele lui-meme (controle)."""
        return S.permutation_independante([x - d for x in self.a], self.b,
                                          permutations=self.permutations, graine=self.graine)["p"]

    def _echelle(self):
        def var(v):
            m = sum(v) / len(v)
            return sum((x - m) ** 2 for x in v) / (len(v) - 1)
        se = math.sqrt(var(self.a) / len(self.a) + var(self.b) / len(self.b))
        return se if se > 0 else max(abs(self.obs), 1.0)

    def _borne(self, sens, alpha):
        """Le dernier d (dans le sens donne) ou p(d) > alpha ; None si non borne."""
        dedans, pas = self.obs, self._echelle()
        for _ in range(60):
            dehors = self.obs + sens * pas
            if self.p(dehors) <= alpha:
                break
            dedans, pas = dehors, pas * 2
        else:
            return None, None
        for _ in range(ITERATIONS):
            milieu = (dedans + dehors) / 2
            if self.p(milieu) > alpha:
                dedans = milieu
            else:
                dehors = milieu
        return dedans, dehors

    def intervalle(self, niveau=NIVEAU):
        alpha = 1 - niveau
        bas, _ = self._borne(-1, alpha)
        haut, _ = self._borne(+1, alpha)
        r = {"difference": self.obs, "niveau": niveau, "borne_basse": bas, "borne_haute": haut,
             "methode_test": self.methode, "permutations": self.permutations, "graine": self.graine,
             "n": [len(self.a), len(self.b)], "p_0": self.p(0.0)}
        r["exclut_0"] = None if bas is None or haut is None else not (bas <= 0 <= haut)
        # mesure constante dans chaque condition (ex. les 8 mesures non informatives
        # de l'A/A) : l'intervalle se reduit a la tolerance du test, il n'apprend rien
        r["degenere"] = len(set(self.a)) == 1 and len(set(self.b)) == 1
        controles = {"p_0_code_gele": self.p_gele(0.0)}
        controles["p_0_identique_code_gele"] = controles["p_0_code_gele"] == r["p_0"]
        if bas is not None and haut is not None and not r["degenere"]:
            # un peu en dedans et un peu en dehors de chaque borne (marge 1e-7 x
            # l'echelle, bien au-dessus des arrondis, bien en dessous de la precision rapportee)
            marge = 1e-7 * self._echelle()
            controles["bornes_code_gele"] = (self.p_gele(bas + marge) > alpha
                                             and self.p_gele(haut - marge) > alpha
                                             and self.p_gele(bas - marge) <= alpha
                                             and self.p_gele(haut + marge) <= alpha)
            largeur = max(haut - bas, 1e-12)
            grille = [bas - largeur / 2 + 2 * largeur * k / (GRILLE - 1) for k in range(GRILLE)]
            controles["intervalle_d_un_seul_tenant"] = all(
                (self.p(d) > alpha) == (bas <= d <= haut) for d in grille)
            controles["coherent_avec_p_brute"] = r["exclut_0"] == (r["p_0"] <= alpha)
        r["controles"] = controles
        return r


def valeurs_question(q, cond_a, cond_b, nom):
    a = [r["mesures"].get(nom) for r in q["conditions"][cond_a]]
    b = [r["mesures"].get(nom) for r in q["conditions"][cond_b]]
    return [x for x in a if x is not None], [x for x in b if x is not None]


def intervalles_question(q, niveau=NIVEAU, journal=print):
    """Toutes les comparaisons d'une sortie de analyse_phase4 (q1.json ou q2.json)."""
    permutations = q["parametres"]["permutations"]
    graine = q["parametres"]["graine"]
    sortie = {}
    for cle, lignes in q["comparaisons"].items():
        cond_a, cond_b = cle.split(" vs ")
        sortie[cle] = []
        for l in lignes:
            a, b = valeurs_question(q, cond_a, cond_b, l["mesure"])
            r = {"mesure": l["mesure"], "role": l["role"], "p_brute_analyse_gelee": l["p"],
                 "p_holm_analyse_gelee": l["p_holm"]}
            if len(a) < 2 or len(b) < 2:
                r["intervalle"] = None
                r["raison"] = "moins de 2 valeurs dans une condition"
            else:
                inv = Inversion(a, b, permutations=permutations, graine=graine)
                r["intervalle"] = inv.intervalle(niveau)
                r["intervalle"]["controles"]["p_0_identique_analyse_gelee"] = (
                    r["intervalle"]["p_0"] == l["p"])
            sortie[cle].append(r)
            iv = r["intervalle"]
            journal(f"{cle:22} {l['mesure']:36} " + (
                "sans intervalle" if iv is None else
                f"diff={iv['difference']:.4g} [{_f(iv['borne_basse'])} ; {_f(iv['borne_haute'])}]"
                f" p={iv['p_0']:.4f}{' DEGENERE' if iv['degenere'] else ''} controles={'ok' if all(iv['controles'].values()) else 'ECHEC'}"))
    return sortie


def intervalles_additif_a1(r, niveau=NIVEAU, permutations=PERMUTATIONS, graine=GRAINE):
    """La secondaire A1 (sortie de profondeur_contenus.py --question Q2)."""
    cond_a, cond_b = r["conditions"]
    a = [x["profondeur_contenus"] for x in r["runs"][cond_a]]
    b = [x["profondeur_contenus"] for x in r["runs"][cond_b]]
    iv = Inversion(a, b, permutations=permutations, graine=graine).intervalle(niveau)
    iv["controles"]["p_0_identique_analyse_gelee"] = iv["p_0"] == r["p_brute"]
    return {f"{cond_a} vs {cond_b}": [{"mesure": r["mesure"], "role": "secondaire (additif A1)",
                                       "p_brute_analyse_gelee": r["p_brute"],
                                       "p_holm_analyse_gelee": None, "intervalle": iv}]}


def _f(x):
    return "non borne" if x is None else f"{x:.4g}"


def _sha(chemin):
    import hashlib
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def bilan_controles(intervalles):
    echecs = [(cle, l["mesure"], k) for cle, lignes in intervalles.items() for l in lignes
              if l["intervalle"] for k, v in l["intervalle"]["controles"].items()
              if isinstance(v, bool) and not v]
    return echecs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--question", choices=sorted(QUESTIONS))
    g.add_argument("--additif-a1", action="store_true")
    g.add_argument("--fichier", help="une sortie de analyse_phase4.py (essai)")
    ap.add_argument("--sortie", help="fichier JSON (jamais d'ecrasement)")
    args = ap.parse_args(argv)
    if args.question:
        entree = os.path.join(DOSSIER, QUESTIONS[args.question][0])
        sortie = args.sortie or os.path.join(DOSSIER, QUESTIONS[args.question][1])
    elif args.additif_a1:
        entree = os.path.join(DOSSIER, ADDITIF_A1[0])
        sortie = args.sortie or os.path.join(DOSSIER, ADDITIF_A1[1])
    else:
        entree, sortie = args.fichier, args.sortie
    if not os.path.exists(entree):
        raise SystemExit(f"{entree} absent : l'analyse gelee doit etre faite d'abord")
    with open(entree, encoding="utf-8") as f:
        donnees = json.load(f)
    intervalles = (intervalles_additif_a1(donnees) if args.additif_a1
                   else intervalles_question(donnees))
    echecs = bilan_controles(intervalles)
    resultat = {"statut": "descriptif, non ajuste, non confirmatoire (decision A3)",
                "entree": os.path.relpath(entree, RACINE) if entree.startswith(RACINE) else entree,
                "sha256_entree": _sha(entree), "sha256_outil": _sha(os.path.abspath(__file__)),
                "niveau": NIVEAU, "sens": "moyenne(premiere condition) - moyenne(seconde)",
                "intervalles": intervalles, "controles_en_echec": echecs}
    print(f"\ncontroles en echec : {len(echecs)}" + (f" {echecs}" if echecs else ""))
    if sortie:
        os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
        with open(sortie, "x", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"ecrit : {sortie}")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
