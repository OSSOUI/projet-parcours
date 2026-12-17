"""Phase 2.3 : le JSON Schema exporte dit la meme chose que contrat.verifier.

    python3 tests/test_schema_json.py

  1. schemas/evenements-<version>.schema.json est a jour (regenere = fichier) ;
  2. tous les evenements reels (journaux et narrations de runs/) : memes
     verdicts que contrat.verifier ;
  3. mutations systematiques d'evenements reels (champ retire, mauvais type,
     valeur hors liste fermee, schema inconnu, champ en plus, seq negatif ou
     booleen) : memes verdicts ;
  4. divergences documentees (x-ephemere.non_exprime) : elles existent bien,
     et seulement dans le sens annonce (schema plus tolerant) ;
  5. controle independant, SI la bibliotheque jsonschema est importable (elle
     n'est pas une dependance du projet) : le schema passe le meta-schema
     draft 2020-12, et jsonschema rend le meme verdict que schema_json.valider
     sur tous les evenements reels et toutes les mutations. Sans elle, la
     partie 5 est declaree SAUTEE, jamais reussie.
runs/ est lu, jamais ecrit.
"""
import copy
import json
import os
import sys
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import schema_json as S  # noqa: E402
from ephemere import contrat  # noqa: E402

RUNS = os.path.join(RACINE, "runs")
echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:300]}")
    if not condition:
        echecs.append(nom)


PLANTAGES = []   # entrees sur lesquelles contrat.verifier leve une exception (doit rester vide)


def v_contrat(evt, regime=None):
    """Verdict du contrat. Une exception est consignee dans PLANTAGES (et compte comme refus)."""
    try:
        return contrat.verifier(copy.deepcopy(evt), regime)[0]
    except Exception as e:  # noqa: BLE001
        PLANTAGES.append((evt.get("schema") if isinstance(evt, dict) else None, repr(e)[:120]))
        return False


def v_schema(evt, schema=None):
    s = S.valider(evt, schema or SCHEMA) is None
    if JS is not None:
        JS_BILAN["n"] += 1
        if JS.is_valid(evt) != s and len(JS_BILAN["desaccords"]) < 5:
            JS_BILAN["desaccords"].append((evt.get("schema") if isinstance(evt, dict) else None,
                                           s, JS.is_valid(evt)))
        elif JS.is_valid(evt) != s:
            JS_BILAN["desaccords"].append(None)
    return s


try:
    import jsonschema  # noqa: E402
except ImportError:
    jsonschema = None
JS, JS_BILAN = None, {"n": 0, "desaccords": []}


print("1. Fichier a jour")
with open(S.chemin_schema(), encoding="utf-8") as f:
    SCHEMA = json.load(f)
if jsonschema is not None:
    JS = jsonschema.Draft202012Validator(SCHEMA)
verifier("schema regenere = fichier versionne", S.texte(S.generer()) == S.texte(SCHEMA))
verifier("un $defs par schema du contrat", sorted(SCHEMA["$defs"]) == sorted(contrat.CORPS))

print("2. Evenements reels")
t0 = time.perf_counter()
matrice = {}            # (contrat, schema) -> nombre
desaccords = []
echantillons = {}       # schema -> quelques evenements reels, pour les mutations
fichiers = sorted(n for n in os.listdir(RUNS)
                  if n.endswith(".jsonl") and (n.count(".") == 1 or n.endswith(".narration.jsonl")))
with open(S.chemin_schema(contrat.VERSION_CONTRAT_V2), encoding="utf-8") as f:
    SCHEMA_V2 = json.load(f)
for nom in fichiers:
    regime, schema_run = None, None
    with open(os.path.join(RUNS, nom), encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            if not ligne.strip():
                continue
            evt = json.loads(ligne)
            if i == 0 and evt.get("schema") in contrat.SCHEMAS_RUN:
                regime = contrat.regime(evt)
                # V2 d'Ephemere : un run 1.12.0 se lit avec le schema de sa version.
                schema_run = SCHEMA_V2 if evt.get("version_contrat") == contrat.VERSION_CONTRAT_V2 \
                    else None
            c, s = v_contrat(evt, regime), v_schema(evt, schema_run)
            matrice[(c, s)] = matrice.get((c, s), 0) + 1
            if c != s and len(desaccords) < 5:
                desaccords.append((nom, i, evt.get("schema"), S.valider(evt, SCHEMA)))
            ech = echantillons.setdefault(evt.get("schema"), [])
            if c and len(ech) < 3 and (not ech or ech[-1] is not evt):
                ech.append(evt)
duree = time.perf_counter() - t0
n = sum(matrice.values())
print(f"     {len(fichiers)} fichiers, {n} evenements, {duree:.1f} s ; "
      f"matrice (contrat, schema) : { {f'{k[0]}/{k[1]}': v for k, v in matrice.items()} }")
verifier("memes verdicts sur tous les evenements reels", not desaccords, desaccords)
sans_exemple = sorted(set(contrat.CORPS) - set(echantillons))
print(f"     schemas sans exemple reel (mutations impossibles) : {sans_exemple or 'aucun'}")
verifier("au moins 20 schemas sur 22 ont des exemples reels",
         len(set(contrat.CORPS) & set(echantillons)) >= 20, sans_exemple)

print("3. Mutations")
MAUVAIS = {"string": 12345, "integer": "x", "number": "x", "boolean": "x",
           "array": "x", "object": "x", "null": "x"}
total, accords, differents = 0, 0, []


def comparer(etiquette, evt):
    global total, accords
    total += 1
    c, s = v_contrat(evt), v_schema(evt)
    if c == s:
        accords += 1
    else:
        differents.append((etiquette, c, s, S.valider(evt, SCHEMA)))


for nom_schema, evts in sorted(echantillons.items()):
    defs = SCHEMA["$defs"].get(nom_schema)
    if defs is None:
        continue
    for k, evt in enumerate(evts):
        for champ in sorted(set(contrat.ENVELOPPE) | set(contrat.CORPS[nom_schema])):
            m = {c: v for c, v in evt.items() if c != champ}
            comparer(f"{nom_schema}#{k} sans {champ}", m)
        tous = {**contrat.ENVELOPPE, **contrat.CORPS[nom_schema],
                **contrat.FACULTATIFS.get(nom_schema, {})}
        for champ, attendu in sorted(tous.items()):
            if champ not in evt:
                continue
            types = attendu if isinstance(attendu, tuple) else (attendu,)
            mauvais = 12345 if str not in types else ["pas", "une", "chaine"]
            if int in types or float in types:
                mauvais = "x"
            m = {**evt, champ: mauvais}
            comparer(f"{nom_schema}#{k} {champ}={mauvais!r}", m)
        for champ in ("categorie", "sens_percu", "masque", "reel_categorie", "sens_dominant",
                      "modele_social", "statut"):
            if isinstance(evt.get(champ), str):
                comparer(f"{nom_schema}#{k} {champ}=licorne", {**evt, champ: "licorne"})
        comparer(f"{nom_schema}#{k} champ en plus", {**evt, "champ_inconnu_p2": 1})
        comparer(f"{nom_schema}#{k} seq=-1", {**evt, "seq": -1})
        comparer(f"{nom_schema}#{k} seq=True", {**evt, "seq": True})
    comparer(f"{nom_schema} schema inconnu", {**evts[0], "schema": "licorne.v9"})
print(f"     {total} mutations, {accords} verdicts identiques")
verifier("memes verdicts sur toutes les mutations", not differents, differents[:5])

# Defaut releve par la Phase 2.3 et corrige a la validation (9/12) : un schema
# non hashable (liste, objet) levait TypeError au lieu d'un refus. Il n'y en a plus.
verifier("contrat.verifier ne leve aucune exception (reels et mutations)", not PLANTAGES,
         PLANTAGES[:3])

print("4. Divergences documentees (le schema est plus tolerant, jamais plus strict)")
dec = copy.deepcopy(echantillons["decision.v1"][0])
cas = [
    ("latence_s entier dans un champ (float, null)",
     {**dec, "latence_s": 5, "moteur": "llm_petit"}),
    ("seq flottant 3.0 dans un champ entier", {**dec, "seq": 3.0}),
    ("invariant temporel : t_decision posterieur a t_sim", {**dec, "t_decision": dec["t_sim"] + 60}),
]
for etiquette, evt in cas:
    c, s = v_contrat(evt), v_schema(evt)
    verifier(f"{etiquette} : contrat refuse, schema accepte", (c, s) == (False, True), (c, s))
verifier("chaque divergence est listee dans le schema", len(SCHEMA["x-ephemere"]["non_exprime"]) >= 6)

print("5. Controle independant par la bibliotheque jsonschema")
if jsonschema is None:
    print("     SAUTEE : jsonschema non installe (normal dans le .venv du projet)")
else:
    try:
        jsonschema.Draft202012Validator.check_schema(SCHEMA)
        meta = True
    except jsonschema.exceptions.SchemaError as e:
        meta = str(e)[:300]
    verifier(f"jsonschema {jsonschema.__version__ if hasattr(jsonschema, '__version__') else ''} : "
             f"meta-schema draft 2020-12 respecte", meta is True, meta)
    verifier(f"jsonschema = schema_json.valider sur {JS_BILAN['n']} evenements "
             f"(reels et mutations)", not JS_BILAN["desaccords"], JS_BILAN["desaccords"][:5])

if echecs:
    print(f"\n{len(echecs)} verification(s) en echec : {echecs}")
    sys.exit(1)
print("\nToutes les verifications passent.")
