"""Phase 3, etape 1 : les quatre niveaux de memoire, projetes depuis le journal.

Aucun appel au modele, aucune ecriture : le journal fait foi, cette projection
s'en deduit et se reconstruit a l'identique. Elle ne modifie pas le moteur.

    python3 memoire_niveaux.py                       # tous les runs a decisions LLM
    python3 memoire_niveaux.py runs/<run>.jsonl ...  # quelques runs
    python3 memoire_niveaux.py --json bilan.json     # bilan detaille (creation exclusive)

Chaque element de memoire porte : son niveau, sa nature, sa PROVENANCE (run#seq
de l'evenement qui l'a cree, ou corpus:<id>#<passage>), son proprietaire (L1)
ou son groupe (L2), son auteur et sa date de production.

  L1 individuel   decisions de l'agent, messages prives et repliques qu'il a
                  recus, ce qu'il voit lui-meme (porteurs de son groupe)
  L2 groupe       documents reserves a un groupe (chartes), messages du fil
                  de portee <groupe>
  L3 public       messages du fil de portee campus, corpus public (La Criee,
                  reglement), injections de la scene
  L4 observateur  tout le reste : indicateurs, ombres, bilans, narrations,
                  etat interne des autres agents. Jamais lisible par un agent.

lisible(lecteur, element, t_sim, contexte) est le point unique de controle
d'acces. Il reprend les regles que le moteur applique deja (monde.fil_visible,
rag.Document.lisible_par / existe_au_jour, monde.adresser, choisir_souvenirs) ;
il ne les change pas.

L'AUDIT rattache chaque element reellement injecte dans un prompt
(perception.v1 : souvenirs, messages, documents, vue) a sa provenance, puis
verifie que l'agent avait le droit de le lire a cet instant. Deux anomalies,
comptees et listees separement :
  acces_refuses     l'element existe mais l'agent n'avait pas le droit de le
                    lire a cet instant : une FUITE entre niveaux ;
  sans_provenance   aucun evenement du journal n'explique l'element injecte
                    (ex. injection de la scene dont le texte n'a pas ete ecrit,
                    avant P5) : on ne peut ni l'attribuer ni le controler.
Une seule exception,
connue et assumee : l'agregat du campus ("N etudiants sur M le portent") est
une mesure globale de l'etat du monde (L4) donnee aux agents v1 (decision D7,
DECISIONS_MEMOIRE_ENCADRANT.md). Il est compte a part, jamais cache.
"""
import argparse
import glob
import json
import os
import sys
from collections import Counter, defaultdict

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

from ephemere import rag  # noqa: E402

NIVEAUX = ("L1", "L2", "L3", "L4")
JOUR = 1440
CORPUS = os.path.join(RACINE, "corpus")
ANNEXES = (".direct.jsonl", ".traitement.jsonl", ".rejets.jsonl", ".narration.jsonl",
           ".scene_temoin.jsonl")


# ------------------------------------------------------------------ elements

def element(id_, niveau, nature, t_sim, source, auteur=None, proprietaire=None, groupe=None,
            texte=None, jour=None):
    assert niveau in NIVEAUX
    return {"id": id_, "niveau": niveau, "nature": nature, "t_sim": t_sim, "source": source,
            "auteur": auteur, "proprietaire": proprietaire, "groupe": groupe, "texte": texte,
            "jour": jour}


def corpus(dossier=CORPUS):
    """Passages du corpus : (id, numero) -> element L2 (reserve a des groupes) ou L3."""
    sortie = {}
    if not os.path.isdir(dossier):
        return sortie
    for nom in sorted(os.listdir(dossier)):
        if not nom.endswith(".md") or nom.startswith("00_"):
            continue
        for d in rag.lire_fichier(os.path.join(dossier, nom)):
            public = d.groupes == "tous"
            sortie[(d.id, d.numero)] = element(
                f"corpus:{d.id}#{d.numero}", "L3" if public else "L2", "document", None,
                f"corpus/{nom}", auteur=d.source,
                groupe=None if public else sorted(d.groupes), texte=d.passage, jour=d.jour)
    return sortie


# ------------------------------------------------------------------ acces

class Contexte:
    """Ce que lisible() doit savoir du run : groupes des agents, cloisonnement."""

    def __init__(self, agents=None, cloisonne_des=None):
        self.agents = agents or {}          # id -> {"groupe", "nom", ...}
        self.cloisonne_des = cloisonne_des  # t_sim a partir duquel le campus est cloisonne

    def groupe(self, agent_id):
        a = self.agents.get(agent_id)
        return a["groupe"] if a else None

    def cloisonne(self, t_sim):
        return self.cloisonne_des is not None and t_sim >= self.cloisonne_des


def lisible(lecteur, el, t_sim, ctx):
    """(True, None) si l'agent `lecteur` (id) a le droit de lire `el` a t_sim, sinon
    (False, raison). Regles du moteur, sans changement :

      L4             jamais ;
      temps          souvenir (decision, echange) : produit AVANT le pas (t < t_sim) ;
                     message du fil : publie au plus tard a t_sim (fil_visible) ;
                     document : paru au plus tard le jour de la decision ;
      L1             seulement son proprietaire ;
      L2             seulement les membres du groupe ;
      L3             tous ; en cloisonnement, pas les messages d'un autre groupe
                     (les injections de la scene restent visibles).
    """
    niveau, nature = el["niveau"], el["nature"]
    if niveau == "L4":
        return False, "L4 : reserve a l'observateur"
    if nature == "document":
        if el["jour"] > t_sim // JOUR + 1:
            return False, "document pas encore paru"
    elif nature in ("decision", "echange"):
        if el["t_sim"] >= t_sim:
            return False, "souvenir pas encore forme"
    elif nature in ("message", "injection"):
        if el["t_sim"] > t_sim:
            return False, "message pas encore publie"
    if niveau == "L1" and el["proprietaire"] != lecteur:
        return False, "L1 d'un autre agent"
    if niveau == "L2" and ctx.groupe(lecteur) not in (el["groupe"] or []):
        return False, "L2 d'un autre groupe"
    if (niveau == "L3" and nature == "message" and ctx.cloisonne(t_sim)
            and ctx.groupe(el["auteur"]) not in (None, ctx.groupe(lecteur))):
        return False, "cloisonnement : message d'un autre groupe"
    return True, None


# ------------------------------------------------------------------ projection

class Projection:
    """Elements de memoire crees par le journal, au fil des evenements (ordre du journal)."""

    def __init__(self, run, corpus_passages=None):
        self.run = run
        self.ctx = Contexte()
        self.corpus = corpus(CORPUS) if corpus_passages is None else corpus_passages
        self.decisions = {}              # (agent, t_sim) -> element L1 decision
        self.echanges = defaultdict(list)  # (destinataire, t_sim, fait) -> [elements]
        self.messages = defaultdict(list)  # (auteur, t_sim, texte) -> [elements]
        self.porte = {}                  # agent -> porte, etat applique a la fin de chaque pas
        self.en_attente = []             # changements d'etat du pas courant (synchrone)
        self.t_pas = None
        self.compte = Counter()          # (niveau, nature) -> elements crees

    def _id(self, seq):
        return f"{self.run}#{seq}"

    def _noter(self, el):
        self.compte[(el["niveau"], el["nature"])] += 1
        return el

    def avancer(self, t_sim):
        """Debut d'un nouveau pas : les decisions du pas precedent sont appliquees."""
        if t_sim != self.t_pas:
            for agent, porte in self.en_attente:
                self.porte[agent] = porte
            self.en_attente = []
            self.t_pas = t_sim

    def ajouter(self, evt, seq):
        s = evt.get("schema") or ""
        t = evt.get("t_sim")
        if s.startswith("run."):
            if evt.get("cloisonne"):
                self.ctx.cloisonne_des = 0
            return
        if s in ("population.v1", "population.v2"):
            self.ctx.agents = {a["id"]: a for a in evt.get("agents", [])}
            self.porte = {a["id"]: bool(a.get("porte")) for a in evt.get("agents", [])}
            return
        if t is not None:
            self.avancer(t)
        if s == "decision.v1":
            a = evt["agent"]
            fait = f"j'ai decide de {'porter' if evt['porte'] else 'ne pas porter'} le ruban"
            el = element(self._id(seq), "L1", "decision", t, self._id(seq), auteur=a,
                         proprietaire=a, texte=fait)
            el["raison"] = evt.get("raison") or ""     # affichee dans le prompt avec le souvenir
            self.decisions[(a, t)] = self._noter(el)
            self.en_attente.append((a, bool(evt["porte"])))
        elif s == "publication.v1":
            a, portee = evt["agent"], evt.get("portee")
            nom = self.ctx.agents.get(a, {}).get("nom", a)
            if portee == "personne":
                dest = self._destinataire(evt.get("destinataire"))
                if dest:
                    fait = f"{nom} m'a dit : \"{evt['texte']}\""
                    self.echanges[(dest, t, fait)].append(self._noter(element(
                        self._id(seq), "L1", "echange", t, self._id(seq), auteur=a,
                        proprietaire=dest, texte=fait)))
            else:
                niveau = "L3" if portee == "campus" else "L2"
                self.messages[(a, t, evt["texte"])].append(self._noter(element(
                    self._id(seq), niveau, "message", t, self._id(seq), auteur=a,
                    groupe=None if niveau == "L3" else [portee], texte=evt["texte"])))
        elif s == "replique.v1" and evt.get("valide"):
            dest = evt.get("destinataire")
            nom = self.ctx.agents.get(evt["agent"], {}).get("nom", evt["agent"])
            fait = f"{nom} m'a dit : \"{evt['texte']}\""
            self.echanges[(dest, t, fait)].append(self._noter(element(
                self._id(seq), "L1", "echange", t, self._id(seq), auteur=evt["agent"],
                proprietaire=dest, texte=fait)))
        elif s == "injection.v1":
            d = evt.get("details") or {}
            if evt.get("nature") == "cloisonnement" and self.ctx.cloisonne_des is None:
                self.ctx.cloisonne_des = t
            if d.get("texte"):
                self.messages[("_injection", t, d["texte"])].append(self._noter(element(
                    self._id(seq), "L3", "injection", t, self._id(seq), auteur="_injection",
                    texte=d["texte"])))

    def _destinataire(self, nom):
        """Comme monde.adresser : le destinataire est designe par son nom."""
        if not nom:
            return None
        return next((i for i, a in self.ctx.agents.items()
                     if a.get("nom", "").lower() == str(nom).strip().lower()), None)

    # -------------------------------------------------------------- audit d'un prompt
    def resoudre(self, p, seq):
        """Chaque element injecte dans la perception p : (rubrique, element ou None, verdict)."""
        lecteur, t = p["agent"], p["t_sim"]
        sortie = []

        def juger(rubrique, candidats, detail):
            if not candidats:
                sortie.append((rubrique, None, (False, "sans provenance"), detail))
                return
            verdicts = [(el, lisible(lecteur, el, t, self.ctx)) for el in candidats]
            ok = [(el, v) for el, v in verdicts if v[0]]
            el, v = (ok or verdicts)[0]
            if len(ok) > 1:
                v = (True, f"ambigu ({len(ok)} provenances lisibles)")
            sortie.append((rubrique, el, v, detail))

        for m in p.get("souvenirs") or []:
            if m.get("genre") == "decision":
                el = self.decisions.get((lecteur, m.get("t_sim")))
                juger("souvenir_decision", [el] if el else [], m)
            else:
                juger("souvenir_echange", self.echanges.get((lecteur, m.get("t_sim"),
                                                             m.get("fait")), []), m)
        for m in p.get("messages") or []:
            juger("message", self.messages.get((m.get("auteur"), m.get("t_sim"),
                                                m.get("texte")), []), m)
        for d in p.get("documents") or []:
            el = self.corpus.get((d.get("id"), d.get("numero")))
            juger("document", [el] if el else [], d)
        vue = p.get("vue") or {}
        if "porteurs_groupe" in vue:
            # Observation directe : les porteurs de SON groupe, lui-meme exclu,
            # selon l'etat applique a la fin du pas precedent.
            g = self.ctx.groupe(lecteur)
            attendus = sorted(self.ctx.agents[i]["nom"] for i, pt in self.porte.items()
                              if pt and i != lecteur and self.ctx.groupe(i) == g)
            ok = sorted(vue["porteurs_groupe"]) == attendus
            sortie.append(("observation_groupe", element(
                f"{self.run}#{seq}:vue", "L1", "observation", t, self._id(seq),
                proprietaire=lecteur), (ok, None if ok else "porteurs vus != etat du groupe"),
                {"vus": vue["porteurs_groupe"], "attendus": attendus}))
        if isinstance(vue.get("campus"), str) and "etudiants sur" in vue["campus"]:
            sortie.append(("agregat_campus", element(
                f"{self.run}#{seq}:campus", "L4", "agregat", t, self._id(seq)),
                (False, "exception D7 : agregat du campus (L4) donne aux agents v1"),
                {"campus": vue["campus"]}))
        return sortie


# ------------------------------------------------------------------ audit d'un run

def auditer(chemin, corpus_passages=None, details=20):
    run = os.path.basename(chemin)[:-len(".jsonl")]
    proj = Projection(run, corpus_passages)
    par_rubrique = defaultdict(Counter)
    par_niveau = Counter()
    anomalies, ambigus, d7 = [], 0, 0
    prompts = 0
    entete = None
    with open(chemin, encoding="utf-8") as f:
        for i, ligne in enumerate(f):
            if not ligne.strip():
                continue
            e = json.loads(ligne)
            if entete is None:
                entete = e
            seq = e.get("seq", i)
            if e.get("schema") == "perception.v1":
                proj.avancer(e["t_sim"])
                prompts += 1
                for rubrique, el, (ok, raison), detail in proj.resoudre(e, seq):
                    if rubrique == "agregat_campus":
                        d7 += 1
                        par_niveau["L4 (D7)"] += 1
                        continue
                    par_rubrique[rubrique]["injectes"] += 1
                    if el is not None:
                        par_rubrique[rubrique]["avec_provenance"] += 1
                        par_niveau[el["niveau"]] += 1
                    if ok:
                        par_rubrique[rubrique]["lisibles"] += 1
                        ambigus += bool(raison)
                    else:
                        cle = "sans_provenance" if el is None else "acces_refuses"
                        par_rubrique[rubrique][cle] += 1
                        if len(anomalies) < details:
                            anomalies.append({"type": cle, "seq": seq, "agent": e["agent"], "t_sim": e["t_sim"],
                                           "rubrique": rubrique, "raison": raison,
                                           "element": el and el["id"], "detail": detail})
            proj.ajouter(e, seq)
    n_refus = sum(c["acces_refuses"] for c in par_rubrique.values())
    n_sans = sum(c["sans_provenance"] for c in par_rubrique.values())
    return {"run": run, "corpus_trace": bool(entete and entete.get("corpus")),
            "prompts": prompts,
            "elements_crees": {f"{n}/{k}": v for (n, k), v in sorted(proj.compte.items())},
            "injectes_par_niveau": dict(sorted(par_niveau.items())),
            "par_rubrique": {r: dict(c) for r, c in sorted(par_rubrique.items())},
            "acces_refuses": n_refus, "sans_provenance": n_sans, "exemples_anomalies": anomalies,
            "ambigus": ambigus, "agregat_campus_d7": d7}


def runs_llm(dossier=os.path.join(RACINE, "runs")):
    """Journaux principaux qui contiennent au moins une perception.v1."""
    sortie = []
    for c in sorted(glob.glob(os.path.join(dossier, "*.jsonl"))):
        if os.path.basename(c).count(".") != 1:
            continue
        with open(c, encoding="utf-8") as f:
            if any('"perception.v1"' in l for l in f):
                sortie.append(c)
    return sortie


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("journaux", nargs="*")
    p.add_argument("--json", help="bilan detaille (creation exclusive)")
    a = p.parse_args(argv)
    chemins = a.journaux or runs_llm()
    passages = corpus()
    bilans = [auditer(c, passages) for c in chemins]
    tot = defaultdict(Counter)
    niv = Counter()
    for b in bilans:
        for r, c in b["par_rubrique"].items():
            tot[r].update(c)
        niv.update(b["injectes_par_niveau"])
    print(f"{len(bilans)} runs, {sum(b['prompts'] for b in bilans)} prompts audites")
    for r, c in sorted(tot.items()):
        print(f"  {r:20s} injectes {c['injectes']:>7}  provenance {c['avec_provenance']:>7}  "
              f"lisibles {c['lisibles']:>7}  acces refuses {c['acces_refuses']:>4}  "
              f"sans provenance {c['sans_provenance']:>4}")
    print(f"  par niveau : {dict(sorted(niv.items()))}")
    print(f"  acces refuses (fuites) : {sum(b['acces_refuses'] for b in bilans)} ; "
          f"sans provenance : {sum(b['sans_provenance'] for b in bilans)} ; ambigus : "
          f"{sum(b['ambigus'] for b in bilans)} ; runs sans corpus trace : "
          f"{sum(not b['corpus_trace'] for b in bilans)}")
    for b in bilans:
        if b["acces_refuses"] or b["sans_provenance"]:
            print(f"  {b['run']} : {b['acces_refuses']} acces refuse(s), {b['sans_provenance']} "
                  f"sans provenance ; ex. {b['exemples_anomalies'][:1]}")
    if a.json:
        with open(a.json, "x", encoding="utf-8") as f:
            json.dump({"runs": bilans, "totaux": {r: dict(c) for r, c in tot.items()},
                       "par_niveau": dict(niv)}, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
