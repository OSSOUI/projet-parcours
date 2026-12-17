"""Schema d'architecture d'Ephemere (docs/architecture.png).

    python3 docs/architecture.py
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(16, 9.5))
ax.set_xlim(0, 160)
ax.set_ylim(0, 95)
ax.axis("off")

COMP, STOCK, EXT = "#e8f1fc", "#fdf0e6", "#f0f0f0"
BORD = {"comp": "#257de0", "stock": "#f47230", "ext": "#6b6b6b"}


def boite(x, y, l, h, titre, lignes, genre="comp"):
    fond = {"comp": COMP, "stock": STOCK, "ext": EXT}[genre]
    ax.add_patch(FancyBboxPatch((x, y), l, h, boxstyle="round,pad=0.6,rounding_size=1.5",
                                fc=fond, ec=BORD[genre], lw=2))
    ax.text(x + l / 2, y + h - 3, titre, ha="center", va="top", fontsize=13, weight="bold")
    ax.text(x + l / 2, y + h - 8, "\n".join(lignes), ha="center", va="top", fontsize=10, linespacing=1.4)
    return (x, y, l, h)


def fleche(p, q, texte="", decal=(0, 1.5), style="-|>", couleur="#333333", ls="-"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=18, lw=1.8, color=couleur,
                                 linestyle=ls, shrinkA=2, shrinkB=2))
    if texte:
        ax.text((p[0] + q[0]) / 2 + decal[0], (p[1] + q[1]) / 2 + decal[1], texte, ha="center",
                fontsize=9.5, color=couleur, bbox=dict(fc="white", ec="none", pad=1))


ax.text(80, 93, "Éphémère : composants, flux d'événements, stockages", ha="center", fontsize=17,
        weight="bold")

ollama = boite(2, 66, 30, 18, "Ollama (local)", ["qwen2.5:7b  (llm_grand)", "qwen2.5:3b  (llm_petit, V1)",
                                                  "température 0,9, graine d'appel"], "ext")
corpus = boite(2, 38, 30, 20, "corpus/", ["10 documents Markdown fictifs", "journal, chartes, Criée,",
                                          "règlement ; en-tête id, jour,", "groupes"], "stock")
config = boite(2, 10, 30, 20, "config/", ["population, profils, moteurs,", "personnalités (V1 : tessaline.json,",
                                          "V2 : tessaline_ephemere_v2.json)"], "stock")

simu = boite(44, 38, 40, 46, "Simulateur  simuler.py", [
    "monde : agents, fil du réseau, groupes",
    "horloge simulée (synchrone / asynchrone)",
    "agents à règles  |  agents LLM",
    "RAG BM25 (ephemere/rag.py)",
    "  filtres : date et groupe",
    "injections : Kafka ou --injection J",
    "",
    "Journal (ephemere/journal.py)",
    "  vérifie chaque événement (contrat",
    "  ephemere/contrat.py, schemas/)",
    "  écrit le fichier PUIS publie"])

runs = boite(44, 10, 40, 20, "runs/<run>.jsonl", ["journal d'événements, une ligne par", "événement (source de vérité)",
                                                   "+ .rejets.jsonl, .direct.jsonl,", "manifeste et résumé (V2)"], "stock")

kafka = boite(96, 52, 26, 32, "Kafka", ["topic", "ephemere.evenements", "clé = run", "", "topic",
                                        "ephemere.commandes", "clé = run visé"], "ext")

pont = boite(96, 10, 26, 34, "Pont  pont.py", ["lit Kafka (direct)", "ou un fichier (--rejeu)", "Campus : état reconstruit",
                                               "depuis les seuls événements", "WebSocket :8765",
                                               "remonte les injections"])

godot = boite(132, 32, 26, 44, "Scène Godot 4.7", ["godot/main.gd", "campus 3D / plan 2D", "bande d'état, inspection",
                                                   "courbe, Journal, Criée", "panneau d'injection", "(rumeur, relais massif,",
                                                   "tendance rivale,", "cloisonnement)"])

narr = boite(132, 4, 26, 18, "narratrice.py", ["lit runs/<run>.jsonl,", "écrit", "<run>.narration.jsonl"], "ext")

# flux
fleche((32, 75), (44, 75), "prompt / réponse JSON", (0, 1.8), style="<|-|>")
fleche((32, 48), (44, 52), "documents\n(3 au plus)", (0, 1.5))
fleche((32, 20), (44, 44), "", (0, 0))
ax.text(36, 33, "lecture", fontsize=9.5, color="#333333")
fleche((64, 38), (64, 30), "1. écrit", (5, 0))
fleche((84, 70), (96, 74), "2. publie\nevenements", (0, 2))
fleche((96, 60), (84, 58), "commandes\n(injections)", (0, -6), couleur=BORD["comp"])
fleche((109, 52), (109, 44), "événements", (7, 0))
fleche((109, 44), (109, 52), "", (0, 0), couleur=BORD["comp"])
ax.text(102, 47.5, "injections", fontsize=9.5, color=BORD["comp"], ha="right")
fleche((84, 20), (96, 20), "rejeu\n(sans Kafka\nni LLM)", (0, 2.5), ls="--")
fleche((122, 30), (132, 38), "", (0, 0), style="-|>")
ax.text(127, 27, "état,\naccusés", ha="center", va="top", fontsize=9, color="#333333")
fleche((132, 62), (122, 42), "", (0, 0), couleur=BORD["comp"])
ax.text(127, 69, "injection", ha="center", fontsize=9, color=BORD["comp"])
fleche((132, 13), (122, 15), "", (0, 0), ls=":")
ax.text(127, 9, "narrations", ha="center", fontsize=9, color="#333333")

ax.text(2, 2, "Bleu : composants du projet ; gris : services externes ; orange : stockages (fichiers). "
        "Flèche bleue : chemin d'une injection (scène → pont → Kafka → simulateur → journal → scène).",
        fontsize=10, color="#444444")
fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "architecture.png"), dpi=130,
            bbox_inches="tight")
print("ecrit docs/architecture.png")
