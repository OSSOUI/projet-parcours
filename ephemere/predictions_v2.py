"""Lecture des predictions du protocole V2 (PREDICTIONS_V2.md, lots 9.3 et 10).

Ce module ne fait que LIRE le fichier : il ne l'ecrit jamais.

Structure attendue : sous « ## Predictions chiffrees », une section
« ### Configuration X — ... » par configuration (A, B, C), chacune avec les cinq
lignes « - <champ> : <valeur> » de CHAMPS. Un champ vide = prediction non renseignee.

Formes de valeur comprises (sinon : texte, garde tel quel, non compare) :
  nombre      0,45  0.45  45 %  12
  intervalle  0,3 - 0,5   30 % - 50 %   10 a 14
  null        null (jour du declin jamais atteint)
Une part ecrite en pour cent est ramenee a [0, 1].
"""
import re

CONFIGURATIONS = ("A", "B", "C")
CHAMPS = ("Pic", "Jour du pic", "Jour du déclin", "Niveau final",
          "Indice de sens partagé au jour 25")
# Cle de la mesure correspondante dans le tableau de resultats (lot 10).
MESURE_DE = {"Pic": "pic", "Jour du pic": "jour_pic", "Jour du déclin": "jour_declin",
             "Niveau final": "niveau_final",
             "Indice de sens partagé au jour 25": "indice_sens_jour_final"}
NON_RENSEIGNEE = "prédiction non renseignée"


class StructureInvalide(ValueError):
    pass


def lire(chemin):
    """{config: {champ: texte brut (str, '' si vide)}}. StructureInvalide si une
    configuration ou un champ manque, ou si un champ est en double."""
    with open(chemin, encoding="utf-8") as f:
        texte = f.read()
    if "## Predictions chiffrees" not in texte:
        raise StructureInvalide("section « ## Predictions chiffrees » absente")
    partie = texte.split("## Predictions chiffrees", 1)[1]
    partie = re.split(r"^## ", partie, flags=re.M)[0]
    sections = re.split(r"^### (.*)$", partie, flags=re.M)
    lu = {}
    for i in range(1, len(sections), 2):
        titre, corps = sections[i], sections[i + 1]
        m = re.match(r"Configuration ([A-Z])\b", titre)
        if m is None:
            continue                      # section d'un autre nom : ignoree
        cfg = m.group(1)
        if cfg in lu:
            raise StructureInvalide(f"configuration {cfg} en double")
        champs = {}
        for m in re.finditer(r"^- (.+?) :(.*)$", corps, flags=re.M):
            nom, valeur = m.group(1).strip(), m.group(2).strip()
            if nom in champs:
                raise StructureInvalide(f"configuration {cfg} : champ « {nom} » en double")
            champs[nom] = valeur
        lu[cfg] = champs
    for cfg in CONFIGURATIONS:
        if cfg not in lu:
            raise StructureInvalide(f"configuration {cfg} absente")
        manquants = [c for c in CHAMPS if c not in lu[cfg]]
        if manquants:
            raise StructureInvalide(f"configuration {cfg} : champ(s) absent(s) {manquants}")
    return {cfg: {c: lu[cfg][c] for c in CHAMPS} for cfg in CONFIGURATIONS}


def vides(predictions):
    return [(cfg, c) for cfg in CONFIGURATIONS for c in CHAMPS if not predictions[cfg][c]]


def _nombre(t, part):
    t = t.strip().replace(",", ".")
    pc = t.endswith("%")
    t = t.rstrip("%").strip()
    if not re.fullmatch(r"-?\d+(\.\d+)?", t):
        return None
    v = float(t)
    return v / 100 if (pc and part) else v


def interpreter(valeur, champ):
    """{'forme': vide|null|nombre|intervalle|texte, ...}"""
    part = not champ.startswith("Jour")
    v = (valeur or "").strip()
    if not v:
        return {"forme": "vide"}
    if v.lower() == "null":
        return {"forme": "null"}
    n = _nombre(v, part)
    if n is not None:
        return {"forme": "nombre", "valeur": n}
    m = re.fullmatch(r"(.+?)\s*(?:-|a|à)\s*(.+)", v)
    if m:
        a, b = _nombre(m.group(1), part), _nombre(m.group(2), part)
        if a is not None and b is not None:
            return {"forme": "intervalle", "bas": min(a, b), "haut": max(a, b)}
    return {"forme": "texte", "texte": v}


def comparer(valeur, champ, valeurs_mesurees):
    """Compare une prediction aux valeurs mesurees des runs valides (une par graine ;
    None = declin non atteint). Ne calcule rien pour une prediction vide."""
    p = interpreter(valeur, champ)
    base = {"prediction": valeur or None, "forme": p["forme"]}
    if p["forme"] == "vide":
        return {**base, "statut": NON_RENSEIGNEE}
    if not valeurs_mesurees:
        return {**base, "statut": "aucun run valide : pas de comparaison"}
    nuls = sum(v is None for v in valeurs_mesurees)
    chiffres = [v for v in valeurs_mesurees if v is not None]
    n = len(valeurs_mesurees)
    if p["forme"] == "texte":
        return {**base, "statut": "prediction non numerique : non comparee"}
    if p["forme"] == "null":
        return {**base, "statut": "comparee", "observe": f"{nuls}/{n} run(s) sans valeur (null)",
                "accord": nuls == n}
    if not chiffres:
        return {**base, "statut": "comparee", "observe": f"{n}/{n} run(s) sans valeur (null)",
                "accord": False}
    moy = sum(chiffres) / len(chiffres)
    sortie = {**base, "statut": "comparee", "moyenne_observee": round(moy, 4),
              "min_observe": min(chiffres), "max_observe": max(chiffres),
              "runs": n, "runs_sans_valeur": nuls}
    if p["forme"] == "nombre":
        sortie["ecart"] = round(moy - p["valeur"], 4)
    else:
        sortie["dans_intervalle"] = p["bas"] <= moy <= p["haut"]
        sortie["ecart"] = round(0.0 if sortie["dans_intervalle"]
                                else (moy - p["haut"] if moy > p["haut"] else moy - p["bas"]), 4)
    return sortie
