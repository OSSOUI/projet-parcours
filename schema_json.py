"""Phase 2.3 : export du contrat d'evenements en JSON Schema (draft 2020-12).

    python3 schema_json.py --ecrire      # ecrit schemas/evenements-<version>.schema.json
    python3 schema_json.py --verifier    # le fichier est-il a jour ? (code 1 sinon)

Une seule source : ephemere/contrat.py. Le schema est GENERE depuis ses tables
(ENVELOPPE, OPTIONNELS, CORPS, FACULTATIFS, PARAMETRES, ARCHIVE, listes fermees) ;
il ne se modifie jamais a la main. Ni Pydantic ni autre dependance : le moteur
ne change pas, et contrat.verifier reste le controle de reference.

Le schema decrit le regime 1.x (le regime courant) : champs connus verifies,
champs inconnus toleres. Ce qu'il exprime : presence et type des champs, listes
fermees, motifs (empreintes, commit), bornes simples, dictionnaires fermes.

Ce que JSON Schema n'exprime pas, et qui reste dans contrat.verifier (liste
reprise dans le schema, cle x-ephemere.non_exprime) :
  - les invariants temporels I1 a I6, qui comparent plusieurs champs ou
    dependent de l'en-tete du run (mode, parametres) ;
  - le regime 2.x (champs inconnus refuses, champs exiges), qui depend de
    l'en-tete et non de l'evenement ;
  - le format ISO 8601 des heures reelles (datetime.fromisoformat) ;
  - run.v1 reserve aux contrats 1.x, injection "appliquee" avec details ignores,
    t_sim_scene <= t_sim ;
  - entier et flottant : JSON Schema ne distingue pas 5 de 5.0 (5.0 est un
    "integer"). Un champ (float, null) du contrat refuse 5 ; un champ int refuse
    5.0. Sur ces deux cas, le schema est PLUS TOLERANT que le contrat.

valider() est un validateur minimal du sous-ensemble de JSON Schema qu'emet
generer() (type, enum, const, required, properties, additionalProperties,
items, pattern, minimum, exclusiveMinimum, allOf, if/then, $ref local). Il
sert aux tests ; tout validateur JSON Schema 2020-12 lit le meme fichier.
"""
import argparse
import json
import os
import re
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

from ephemere import contrat  # noqa: E402

DOSSIER = os.path.join(RACINE, "schemas")
NUL = type(None)
TYPES = {str: "string", int: "integer", float: "number", bool: "boolean",
         list: "array", dict: "object", NUL: "null"}
NON_EXPRIME = [
    "invariants temporels I1 a I6 (contrat._temps) : comparaisons entre champs, mode et parametres de l'en-tete",
    "regime 2.x : champs inconnus refuses et champs exiges, selon l'en-tete du run",
    "format ISO 8601 de t_reception_reel et t_demande_reel",
    "run.v1 reserve aux contrats 1.x",
    "injection.v1 : statut appliquee incompatible avec details.ignoree ; 0 <= t_sim_scene <= t_sim",
    "champ (float, null) : le contrat refuse l'entier JSON (5), le schema l'accepte",
    "champ entier : le contrat refuse 5.0, le schema l'accepte (JSON Schema : 5.0 est un entier)",
]
# 1.12.0 (V2 d'Ephemere) : ce que le schema de cette version ne dit pas.
NON_EXPRIME_1_12 = [
    "decision.v1 : categorie autre seulement si l'evenement porte sens_libre (le schema l'admet toujours)",
    "indicateurs.v1 : sens_dominant autre seulement si la repartition compte autre",
    "decision.v1 : sens_libre de 15 mots au plus",
]
SENS = sorted(contrat.SENS)


def chemin_schema(version=None):
    return os.path.join(DOSSIER, f"evenements-{version or contrat.VERSION_CONTRAT}.schema.json")


def type_json(attendu):
    types = attendu if isinstance(attendu, tuple) else (attendu,)
    noms = [TYPES[t] for t in types]
    return {"type": noms[0] if len(noms) == 1 else noms}


def dictionnaire_ferme(table):
    return {"type": "object", "required": sorted(table), "additionalProperties": False,
            "properties": {k: type_json(v) for k, v in table.items()}}


def nullable(regle):
    """La meme regle, null accepte en plus (enum ou motif sur une chaine nullable)."""
    return {"anyOf": [regle, {"type": "null"}]}


# Regles en plus du type, par (schema, champ). Toutes viennent de contrat.verifier.
def regles_champs(v2=False):
    enum_sens = {"enum": SENS}
    # 1.12 : "autre" admis pour decision.v1 et indicateurs.v1 (runs V2). La condition
    # exacte (seulement avec sens_libre, ou "autre" dans la repartition) n'est pas
    # exprimee ici : voir x-ephemere.non_exprime.
    enum_v2 = {"enum": sorted(contrat.SENS_V2)} if v2 else enum_sens
    r = {
        ("decision.v1", "categorie"): enum_v2,
        ("decision.v2", "categorie"): enum_sens,
        ("decision.v2", "sens_percu"): enum_sens,
        ("replique.v1", "categorie"): nullable(enum_sens),
        ("ombre.v1", "masque"): {"enum": list(contrat.MASQUES_OMBRE)},
        ("ombre.v1", "categorie"): nullable(enum_sens),
        ("ombre.v1", "reel_categorie"): enum_sens,
        ("indicateurs.v1", "sens_dominant"): enum_v2,
        ("run.v2", "modele_social"): {"enum": list(contrat.MODELES_SOCIAUX)},
        ("narration.v1", "statut"): {"enum": list(contrat.STATUTS_NARRATION)},
        ("narration.v1", "affirmations"): {"items": {
            "type": "object", "required": ["type"],
            "properties": {"type": {"enum": list(contrat.TYPES_AFFIRMATION)}}}},
        ("injection.v1", "statut"): {"enum": list(contrat.STATUTS_INJECTION)},
        ("injection.v1", "commande_id"): {"pattern": r"\S"},
    }
    for nom in contrat.SCHEMAS_DECISION:
        r[(nom, "t_decision")] = {"minimum": 0}
    for nom in ("decision.v1", "ombre.v1", "replique.v1"):
        r[(nom, "latence_s")] = {"anyOf": [{"type": "null"}, {"minimum": 0}]}
    r[("decision.v1", "reflexion_min")] = {"minimum": 0}
    return r


def schema_parametres():
    s = dictionnaire_ferme(contrat.PARAMETRES)
    s["properties"]["pas_min"]["exclusiveMinimum"] = 0
    s["properties"]["releve_min"]["exclusiveMinimum"] = 0
    s["properties"]["minutes_par_seconde"]["exclusiveMinimum"] = 0
    s["properties"]["passages"]["minimum"] = 0
    return s


def schema_archive():
    s = dictionnaire_ferme(contrat.ARCHIVE)
    p = s["properties"]
    p["fichier"]["pattern"] = r"^(?=.*\S)[^/\\]+$"
    for cle in ("config", "corpus", "prompts"):
        p[cle]["pattern"] = contrat.EMPREINTE.pattern
    p["git_commit"] = {"anyOf": [{"type": "null"},
                                 {"type": "string", "pattern": contrat.COMMIT.pattern}]}
    # git_propre vrai => git_commit non null
    s["allOf"] = [{"if": {"properties": {"git_propre": {"const": True}}},
                   "then": {"properties": {"git_commit": {"type": "string"}}}}]
    return s


def generer(version=None):
    """Schema d'une version publiee du contrat (defaut : VERSION_CONTRAT, 1.11.0).
    1.12.0 (V2 d'Ephemere) : les memes tables, plus contrat.AJOUTS_1_12."""
    version = version or contrat.VERSION_CONTRAT
    if version not in (contrat.VERSION_CONTRAT, contrat.VERSION_CONTRAT_V2):
        raise SystemExit(f"version de contrat sans schema : {version}")
    v2 = version == contrat.VERSION_CONTRAT_V2
    regles = regles_champs(v2)
    defs = {}
    for nom in sorted(contrat.CORPS):
        corps = contrat.CORPS[nom]
        props = {}
        facultatifs = {c: t for c, t in contrat.FACULTATIFS.get(nom, {}).items()
                       if v2 or c not in contrat.AJOUTS_1_12.get(nom, ())}
        for champ, attendu in {**corps, **facultatifs}.items():
            props[champ] = {**type_json(attendu), **regles.get((nom, champ), {})}
        # parametres et archive : dictionnaires fermes, quel que soit le schema (verifier()).
        props.setdefault("parametres", {})
        props["parametres"] = {**props["parametres"], **schema_parametres()}
        props.setdefault("archive", {})
        props["archive"] = {**props["archive"], **schema_archive()}
        defs[nom] = {"type": "object", "required": sorted(corps), "properties": props}
    enveloppe = {c: type_json(t) for c, t in contrat.ENVELOPPE.items()}
    enveloppe["schema"] = {"enum": sorted(contrat.CORPS)}
    enveloppe["seq"] = {"type": "integer", "minimum": 0}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://ephemere.local/schemas/evenements-{version}.schema.json",
        "title": f"Evenements d'Ephemere, contrat {version} (regime 1.x)",
        "description": ("Genere depuis ephemere/contrat.py par schema_json.py ; ne pas modifier a la "
                        "main. Identifiant d'un evenement : run#seq. La reference reste "
                        "contrat.verifier (voir x-ephemere.non_exprime)."),
        "x-ephemere": {"version_contrat": version, "regime": "1.x",
                       "identifiant": "run#seq",
                       "non_exprime": NON_EXPRIME + (NON_EXPRIME_1_12 if v2 else []),
                       "schemas_observateur": list(contrat.SCHEMAS_OBSERVATEUR)},
        "type": "object",
        "required": sorted(contrat.ENVELOPPE),
        "properties": enveloppe,
        "allOf": [{"if": {"required": ["schema"], "properties": {"schema": {"const": nom}}},
                   "then": {"$ref": f"#/$defs/{nom}"}} for nom in sorted(contrat.CORPS)],
        "$defs": defs,
    }


def texte(schema):
    return json.dumps(schema, ensure_ascii=False, indent=1, sort_keys=False) + "\n"


# ------------------------------------------------------------------ validateur minimal
def _est(valeur, t):
    if t == "null":
        return valeur is None
    if t == "boolean":
        return isinstance(valeur, bool)
    if t == "integer":
        return (isinstance(valeur, int) and not isinstance(valeur, bool)) or (
            isinstance(valeur, float) and valeur.is_integer())
    if t == "number":
        return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
    if t == "string":
        return isinstance(valeur, str)
    if t == "array":
        return isinstance(valeur, list)
    if t == "object":
        return isinstance(valeur, dict)
    raise ValueError(f"type JSON inconnu : {t}")


def valider(valeur, schema, racine=None, chemin="$"):
    """None si la valeur respecte le schema, sinon la premiere raison (texte)."""
    racine = racine or schema
    if "$ref" in schema:
        nom = schema["$ref"].rsplit("/", 1)[1]
        raison = valider(valeur, racine["$defs"][nom], racine, chemin)
        if raison:
            return raison
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_est(valeur, t) for t in types):
            return f"{chemin} : type {type(valeur).__name__}, attendu {types}"
    if "const" in schema and not (valeur == schema["const"]
                                  and isinstance(valeur, bool) == isinstance(schema["const"], bool)):
        return f"{chemin} : {valeur!r} different de {schema['const']!r}"
    if "enum" in schema and valeur not in schema["enum"]:
        return f"{chemin} : {valeur!r} hors de la liste fermee"
    if isinstance(valeur, str) and "pattern" in schema and not re.search(schema["pattern"], valeur):
        return f"{chemin} : {valeur!r} ne suit pas le motif {schema['pattern']}"
    est_nombre = isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
    if est_nombre and "minimum" in schema and valeur < schema["minimum"]:
        return f"{chemin} : {valeur} < {schema['minimum']}"
    if est_nombre and "exclusiveMinimum" in schema and valeur <= schema["exclusiveMinimum"]:
        return f"{chemin} : {valeur} <= {schema['exclusiveMinimum']}"
    if isinstance(valeur, dict):
        for champ in schema.get("required", []):
            if champ not in valeur:
                return f"{chemin} : champ absent : {champ}"
        props = schema.get("properties", {})
        for champ, sous in props.items():
            if champ in valeur:
                raison = valider(valeur[champ], sous, racine, f"{chemin}.{champ}")
                if raison:
                    return raison
        if schema.get("additionalProperties") is False:
            inconnus = sorted(set(valeur) - set(props))
            if inconnus:
                return f"{chemin} : champs inconnus {inconnus}"
    if isinstance(valeur, list) and "items" in schema:
        for i, v in enumerate(valeur):
            raison = valider(v, schema["items"], racine, f"{chemin}[{i}]")
            if raison:
                return raison
    if "anyOf" in schema and all(valider(valeur, s, racine, chemin) for s in schema["anyOf"]):
        return f"{chemin} : aucune des variantes ne convient"
    for sous in schema.get("allOf", []):
        if "if" in sous:
            if valider(valeur, sous["if"], racine, chemin) is None and "then" in sous:
                raison = valider(valeur, sous["then"], racine, chemin)
                if raison:
                    return raison
        else:
            raison = valider(valeur, sous, racine, chemin)
            if raison:
                return raison
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ecrire", action="store_true")
    g.add_argument("--verifier", action="store_true")
    p.add_argument("--version", default=None,
                   help="version du contrat (defaut VERSION_CONTRAT ; 1.12.0 pour la V2)")
    args = p.parse_args()
    chemin, attendu = chemin_schema(args.version), texte(generer(args.version))
    if args.ecrire:
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8") as f:
                if f.read() == attendu:
                    print(f"deja a jour : {os.path.relpath(chemin, RACINE)}")
                    return 0
            raise SystemExit(f"{chemin} existe et differe : une version de contrat publiee ne "
                             "change pas. Changer VERSION_CONTRAT d'abord.")
        os.makedirs(DOSSIER, exist_ok=True)
        with open(chemin, "x", encoding="utf-8") as f:
            f.write(attendu)
        print(f"ecrit : {os.path.relpath(chemin, RACINE)}")
        return 0
    if not os.path.exists(chemin):
        print(f"absent : {os.path.relpath(chemin, RACINE)}")
        return 1
    with open(chemin, encoding="utf-8") as f:
        ok = f.read() == attendu
    print(("a jour : " if ok else "PERIME : ") + os.path.relpath(chemin, RACINE))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
