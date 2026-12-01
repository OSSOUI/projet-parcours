"""Reconstitue le prompt exact d'une decision LLM, a partir du journal seul.

Lecture seule : aucun appel au modele, aucun fichier ecrit. Le prompt n'est pas
enregistre dans le journal ; on le refabrique avec la VRAIE fonction du
simulateur (DecideurLLM._consigne), en lui donnant ce que perception.v1 a
enregistre : vue, messages, souvenirs, documents. Le script verifie ensuite
que la perception recalculee est identique a celle du journal.

    python3 documentation/comprehension/outils/reconstituer_prompt.py \
        runs/explo_04_llm7b_g101.jsonl salma J03 [--json]

Ce qui est reconstitue, et pourquoi c'est sur :
- profil, groupe, personnalite : population.construire(config, n, graine), deterministe ;
- raison des souvenirs de decision : decision.v1 de l'agent a ce t_sim (simuler.py, appliquer) ;
- passages des documents : corpus/ par id et numero (rag.Base) ;
- noms des auteurs des messages : population ;
- gabarit : agents_llm.CONSIGNE et SYSTEME, inchanges depuis le commit 62e661e.
Limite : le prompt reconstitue suppose que le code et le corpus sont ceux du run.
"""
import argparse, json, os, re, sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, RACINE)
from ephemere import population  # noqa: E402
from ephemere.agents_llm import DecideurLLM, SYSTEME  # noqa: E402
from ephemere.rag import Base  # noqa: E402


def lisible(t):
    j, r = divmod(t, 1440)
    return f"J{j + 1:02d} {r // 60:02d}:{r % 60:02d}"


class MondeFige:
    """Juste ce que _consigne lit du monde, fige d'apres perception.v1."""

    def __init__(self, vue, pairs, messages, nb_agents):
        self.vue, self._pairs, self._messages, self.cloisonne = vue, pairs, messages, False
        m = re.match(r"(\d+) etudiants sur (\d+) le portent, (.*)", vue["campus"])
        self._n, self._tendance = int(m.group(1)), m.group(3)
        self.agents = {i: None for i in range(nb_agents)}

    def porteurs_du_groupe(self, agent):
        porteurs = [p for p in self._pairs if p["nom"] in self.vue["porteurs_groupe"]]
        return porteurs, self._pairs

    def fil_visible(self, agent, t_sim, limite=6):
        return self._messages

    def porteurs(self):
        return [None] * self._n

    def tendance(self):
        return self._tendance


def reconstituer(journal, agent_id, jour):
    ev = [json.loads(l) for l in open(journal, encoding="utf-8") if l.strip()]
    h = ev[0]
    t = (int(jour.lstrip("J")) - 1) * 1440
    per = next(e for e in ev if e["schema"] == "perception.v1" and e["agent"] == agent_id and e["t_sim"] == t)
    decs = [e for e in ev if e["schema"] == "decision.v1" and e["agent"] == agent_id]
    agents, _ = population.construire(os.path.join(RACINE, "config", h["config"]), h["nb_agents"], h["graine"])
    pop = {a["id"]: a for a in agents}
    a = dict(pop[agent_id])
    a["porte"], a["categorie"] = per["vue"]["porte"], per["vue"]["categorie"]
    # minutes_porte, comme simuler.appliquer : temps ecoule ajoute quand la decision dit porte
    minutes, derniere = 0, 0
    for d in decs:
        if d["t_sim"] >= t:
            break
        if d["porte"]:
            minutes += d["t_sim"] - derniere
        derniere = d["t_sim"]
    a["minutes_porte"] = minutes
    raison = {d["t_sim"]: d["raison"] for d in decs}
    a["memoire"] = [dict(s, t_sim_lisible=lisible(s["t_sim"]),
                         raison=raison.get(s["t_sim"], "") if s["genre"] == "decision" else "")
                    for s in per["souvenirs"]]
    pairs = [p for p in agents if p["groupe"] == a["groupe"] and p["id"] != agent_id]
    msgs = [{"agent": m["auteur"], "t_sim": m["t_sim"], "texte": m["texte"],
             "nom_auteur": pop[m["auteur"]]["nom"]} for m in per["messages"]]
    base = Base(os.path.join(RACINE, h.get("corpus", "corpus")))
    docs = []
    for d in per["documents"]:
        doc = next(x for x in base.documents if x.id == d["id"] and x.numero == d["numero"])
        docs.append({"id": doc.id, "titre": doc.titre, "source": doc.source, "jour": doc.jour,
                     "passage": doc.passage, "numero": doc.numero})
    decideur = DecideurLLM(client=None, taille=per["moteur"], definitions=h.get("definitions", "courtes"))
    consigne, perception = decideur._consigne(a, MondeFige(per["vue"], pairs, msgs, h["nb_agents"]),
                                              t, lisible(t), docs)
    controle = {k: perception[k] == per[k] for k in ("vue", "messages", "documents")}
    controle["souvenirs"] = [(s["genre"], s["t_sim"], s["fait"]) for s in perception["souvenirs"]] == \
                            [(s["genre"], s["t_sim"], s["fait"]) for s in per["souvenirs"]]
    return {"run": h["run"], "agent": agent_id, "jour": jour, "seq_perception": per["seq"],
            "systeme": SYSTEME, "consigne": consigne, "reponse_brute": per["reponse_brute"],
            "controle_perception_identique": controle}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("journal"); p.add_argument("agent"); p.add_argument("jour")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    r = reconstituer(a.journal, a.agent, a.jour)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1)); return
    print(f"== {r['run']} {r['agent']} {r['jour']} (perception #{r['seq_perception']})")
    print("controle, perception recalculee == journal :", r["controle_perception_identique"])
    print("\n--- SYSTEME ---\n" + r["systeme"] + "\n\n--- CONSIGNE ---\n" + r["consigne"])
    print("\n--- REPONSE BRUTE ---\n" + str(r["reponse_brute"]))


if __name__ == "__main__":
    main()
