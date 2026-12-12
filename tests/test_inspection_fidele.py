"""D2 : l'inspection montre ce que l'agent a reellement recu, pas une reconstruction.

    python3 tests/test_inspection_fidele.py

  1. Pour un agent LLM (moteur v1), apres CHAQUE perception.v1, les lignes de
     memoire_injectee sont mot pour mot le bloc "Ce dont tu te souviens :" du
     prompt de cette decision (capture par un modele factice) : souvenirs de
     decision avec leur raison, echanges, souvenir ancien garde (A1), et la
     variante --memoire-sens (le sens d'alors). Synchrone et asynchrone.
  2. Pour un agent a regles, le seuil expose est son seuil reel (tire par
     population.construire) et la regle affichee le cite ; v1.1 ajoute la
     lassitude des suiveurs. Un run anterieur sans seuil le dit.
  3. Sur les journaux LLM de runs/ (lus, jamais modifies), chaque souvenir de
     decision retrouve sa raison : la memoire injectee est complete.
  4. Le pont diffuse ces champs a la scene (instantane JSON).

Aucun appel a un vrai modele ; les runs sont simules en dossier temporaire.

    python3 tests/test_inspection_fidele.py --etat <fichier.json>
ecrit en plus l'instantane du run synchrone, tel que le pont l'envoie, pour le
verificateur Godot (godot/verifier_inspection.gd).
"""
import contextlib
import glob
import hashlib
import io
import json
import os
import re
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import simuler as sim  # noqa: E402
from ephemere import population  # noqa: E402
from ephemere.campus import Campus  # noqa: E402
from ephemere.contrat import SENS  # noqa: E402

echecs = []


def verifier(nom, condition, detail=""):
    print(f"  ok   {nom}" if condition else f"  ECHEC {nom} {str(detail)[:600]}")
    if not condition:
        echecs.append(nom)


class ModeleFactice:
    """Repond selon la cle d'appel et garde chaque prompt. Ecrit souvent en prive
    au premier voisin cite, pour que des echanges entrent en memoire (A1)."""
    temperature = 0.3
    graine = 1          # le moteur passe alors la cle d'appel decision:<id>:<t>

    def __init__(self):
        self.derniere_mesure, self.dernier_brut = {}, None
        self.consignes = {}

    def empreintes(self):
        return {"llm_grand": "factice", "llm_petit": "factice"}

    def bilan(self):
        return {"appels": len(self.consignes), "tokens_entree": 0, "tokens_sortie": 0,
                "temps_llm_s": 0.0, "temps_attente_s": 0.0, "erreurs": 0, "par_taille": {}}

    def graine_appel(self, cle):
        return 1

    def json(self, systeme, consigne, taille="llm_petit", cle=None, **_):
        self.consignes.setdefault(cle, consigne)   # l'appel reel, pas une ombre
        h = int(hashlib.sha256(str(cle).encode()).hexdigest(), 16)
        voisin = re.search(r"Dans ton groupe il y a : ([^,.]+)", consigne)
        sens = sorted(SENS)[h % len(SENS)]
        rep = {"porte": bool(h % 3), "categorie": sens, "sens": f"pour moi, {SENS[sens]}",
               "raison": f"raison propre a {cle}",
               "destinataire": voisin.group(1) if voisin and h % 2 else "",
               "publication": f"message {h % 97}" if h % 2 else ""}
        self.derniere_mesure = {"taille": taille, "modele": "factice", "latence_s": 0.01}
        self.dernier_brut = json.dumps(rep, ensure_ascii=False)
        return rep


def bloc_souvenirs(consigne):
    return consigne.split("Ce dont tu te souviens :\n", 1)[1].split(
        "\n\nCe que tu as lu ou entendu", 1)[0]


def lire(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def simuler(tmp, nom, *options):
    client = ModeleFactice()
    args = sim.analyser(["--agents", "10", "--jours", "8", "--graine", "3", "--nom", nom,
                         "--energie", "non", "--minutes-par-seconde", "600", *options])
    with contextlib.redirect_stdout(io.StringIO()):
        chemin = sim.executer_v1(args, dossier=tmp, client=client)
    return lire(chemin), client


def comparer(evs, client):
    """Applique le journal ; apres chaque perception.v1, compare au prompt."""
    c = Campus(en_direct=False)
    comparees, ecarts, echanges, anciens, avec_raison, sens = 0, [], 0, 0, 0, 0
    for e in evs:
        c.appliquer(dict(e), evs[0]["run"])
        if e["schema"] != "perception.v1":
            continue
        cle = f"decision:{e['agent']}:{e['t_decision']}"
        attendu = bloc_souvenirs(client.consignes[cle])
        mi = c.agents[e["agent"]]["memoire_injectee"]
        obtenu = "\n".join(mi["lignes"])
        comparees += 1
        if obtenu != attendu or not mi["complet"]:
            ecarts.append({"cle": cle, "attendu": attendu, "obtenu": obtenu})
        echanges += sum(1 for s in e["souvenirs"] if s["genre"] == "echange")
        anciens += any(s["t_sim"] < e["t_decision"] - 4 * 1440 for s in e["souvenirs"])
        avec_raison += sum(1 for l in mi["lignes"] if "(raison propre a decision:" in l)
        sens += sum(1 for l in mi["lignes"] if "pour toi, le ruban voulait alors dire" in l)
    return c, {"comparees": comparees, "ecarts": ecarts, "echanges": echanges,
               "anciens": anciens, "avec_raison": avec_raison, "sens": sens}


with tempfile.TemporaryDirectory() as tmp:
    print("1. Memoire injectee = bloc de souvenirs du prompt, a chaque decision LLM")
    for titre, nom, options in (("synchrone", "d2_sync", ()),
                                ("asynchrone", "d2_async", ("--mode", "asynchrone")),
                                ("--memoire-sens", "d2_sens", ("--memoire-sens",))):
        evs, client = simuler(tmp, nom, *options)
        c, r = comparer(evs, client)
        verifier(f"{titre} : {r['comparees']} prompts compares, tous identiques et complets",
                 r["comparees"] >= 20 and not r["ecarts"], r["ecarts"][:1] or r["comparees"])
        verifier(f"{titre} : souvenirs de decision avec leur raison ({r['avec_raison']}) "
                 f"et echanges ({r['echanges']}) couverts",
                 r["avec_raison"] > 0 and r["echanges"] > 0, r)
        if titre == "--memoire-sens":
            verifier(f"--memoire-sens : le sens d'alors figure ({r['sens']} lignes)", r["sens"] > 0)
        else:
            verifier(f"{titre} : sans la variante, aucun sens ajoute", r["sens"] == 0)
        if titre == "synchrone":
            verifier(f"synchrone : souvenir de plus de 4 jours garde (A1) dans {r['anciens']} prompts",
                     r["anciens"] > 0)
            llm = [a for a in c.agents.values() if a["moteur"] != "regles"]
            verifier("chaque agent LLM a sa memoire injectee, datee de sa derniere decision",
                     llm and all(a["memoire_injectee"] and a["memoire_injectee"]["t_sim_lisible"]
                                 for a in llm))
            vide = Campus(en_direct=False)
            for e in evs:
                vide.appliquer(dict(e), evs[0]["run"])
                if e["schema"] == "perception.v1" and not e["souvenirs"]:
                    break
            premier = next(a for a in vide.agents.values() if a["memoire_injectee"])
            verifier("premiere decision : la memoire vide se lit comme dans le prompt",
                     premier["memoire_injectee"]["lignes"] == ["- (rien pour l'instant)"],
                     premier["memoire_injectee"])
            regles = [a for a in c.agents.values() if a["moteur"] == "regles"]
            verifier("un agent a regles n'a pas de memoire injectee (il n'a pas de prompt)",
                     regles and all(a["memoire_injectee"] is None for a in regles))
            sync_evs, sync_campus = evs, c

    print("\n2. Agents a regles : la regle et le seuil reels")
    agents, _ = population.construire(os.path.join(RACINE, "config", "tessaline.json"), 20, 7)
    vrais = {a["id"]: a["seuil"] for a in agents}
    for titre, options in (("v1", ()), ("v1.1", ("--lassitude-suiveurs",))):
        args = sim.analyser(["--tout-regles", "--agents", "20", "--jours", "2", "--graine", "7",
                             "--nom", f"d2_regles_{titre}", "--energie", "non", *options])
        with contextlib.redirect_stdout(io.StringIO()):
            evs = lire(sim.executer_v1(args, dossier=tmp))
        pop = next(e for e in evs if e["schema"] == "population.v1")
        verifier(f"{titre} : population.v1 publie le seuil de chaque agent a regles",
                 all(a["seuil"] == vrais[a["id"]] for a in pop["agents"]))
        c = Campus(en_direct=False)
        for e in evs:
            c.appliquer(dict(e), evs[0]["run"])
        verifier(f"{titre} : 0 rejet du consommateur", c.rejets == 0, c.rejets_par_raison)
        par_profil = {}
        for a in c.agents.values():
            par_profil.setdefault(a["profil"], a)
        mal = [a["id"] for a in c.agents.values() if a["seuil"] != vrais[a["id"]]]
        verifier(f"{titre} : seuil expose = seuil tire par la population", not mal, mal)
        for profil in ("pionnier", "suiveur", "figure_populaire"):
            a = par_profil.get(profil)
            if a:
                verifier(f"{titre} : {profil}, la regle cite son seuil "
                         f"({a['seuil']:.0%}) : {a['regle']}",
                         f"{a['seuil']:.0%}" in a["regle"])
        for profil in ("refractaire", "ironique"):
            a = par_profil.get(profil)
            if a:
                verifier(f"{titre} : {profil}, la regle dit que le seuil personnel n'est pas utilise",
                         "non utilisé" in a["regle"], a["regle"])
        s = par_profil.get("suiveur")
        if s:
            verifier(f"{titre} : lassitude des suiveurs dite seulement en v1.1",
                     ("aucun meneur" in s["regle"]) == (titre == "v1.1"), s["regle"])
        d = next(e for e in evs if e["schema"] == "decision.v1")
        a = c.agents[d["agent"]]
        verifier(f"{titre} : la raison de la derniere decision reste celle du journal",
                 a["raison"].startswith("regle a seuil, adoption percue"))

    ancien = os.path.join(RACINE, "runs", "exp_x0_repro_a.jsonl")
    if os.path.exists(ancien):
        evs = lire(ancien)
        c = Campus(en_direct=False)
        for e in evs:
            c.appliquer(dict(e), evs[0]["run"])
        r = [a for a in c.agents.values() if a["moteur"] == "regles"]
        a_seuil = [a for a in r if a["profil"] in ("pionnier", "suiveur", "figure_populaire")]
        verifier("run anterieur (exp_x0_repro_a) : seuil non publie, et la regle le dit",
                 a_seuil and all(a["seuil"] is None and "non publié" in a["regle"] for a in a_seuil)
                 and all(a["regle"] for a in r), [(a["profil"], a["regle"]) for a in r][:3])

    print("\n4. Le pont diffuse ces champs a la scene")
    etat = json.loads(json.dumps(sync_campus.instantane(), ensure_ascii=False))
    a = next(a for a in etat["agents"] if a["memoire_injectee"])
    verifier("memoire_injectee, seuil et regle dans l'instantane JSON",
             {"lignes", "t_sim_lisible", "complet"} <= set(a["memoire_injectee"])
             and all({"seuil", "regle"} <= set(x) for x in etat["agents"]))
    verifier("la table interne des raisons n'est pas diffusee", "_raisons" not in json.dumps(etat))
    if "--etat" in sys.argv:
        sortie = sys.argv[sys.argv.index("--etat") + 1]
        with open(sortie, "w", encoding="utf-8") as f:
            json.dump({"type": "etat", **etat}, f, ensure_ascii=False)
        print(f"  instantane ecrit dans {sortie}")

print("\n3. Journaux LLM de runs/ : chaque souvenir de decision retrouve sa raison")
perceptions = incompletes = journaux = 0
exemples = []
for chemin in sorted(glob.glob(os.path.join(RACINE, "runs", "*.jsonl"))):
    if os.path.basename(chemin).count(".") != 1:
        continue
    with open(chemin, encoding="utf-8") as f:
        if '"perception.v1"' not in f.read():
            continue
    evs = lire(chemin)
    if not evs or evs[0].get("schema") not in ("run.v1", "run.v2"):
        continue
    journaux += 1
    c = Campus(en_direct=False)
    for e in evs:
        c.appliquer(dict(e), evs[0]["run"])
        if e["schema"] == "perception.v1":
            perceptions += 1
            mi = c.agents[e["agent"]]["memoire_injectee"]
            if not mi["complet"]:
                incompletes += 1
                if len(exemples) < 3:
                    exemples.append((os.path.basename(chemin), e["agent"], mi["raisons_introuvables"]))
verifier(f"{journaux} journaux, {perceptions} memoires injectees : "
         f"{incompletes} raison(s) introuvable(s)",
         journaux > 0 and incompletes == 0, exemples)

print()
if echecs:
    print(f"{len(echecs)} verification(s) en echec.")
    sys.exit(1)
print("Toutes les verifications passent.")
