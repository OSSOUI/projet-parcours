"""Lance pont.py --rejeu sur une COPIE d'un run, sans jamais ecrire dans runs/.

pont.py ecrit <run>.pont.json (et parfois <run>.traitement.jsonl) a cote du run, dans
RACINE/runs. Lance en place sur un run historique, il ecraserait ces fichiers. Ce
lanceur copie le run (et sa narration) dans un dossier temporaire et y redirige
RACINE. pont.py n'est pas modifie.

    python3 tests/pont_rejeu_isole.py runs/<run>.jsonl <dossier_tmp> [vitesse] [port]
puis, par exemple :
    Godot --path godot -s res://verifier_2d3d.gd -- <images> <dossier_tmp>/runs/<run>.jsonl 3 5
"""
import argparse
import asyncio
import os
import shutil
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import pont as P  # noqa: E402


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    source, dossier = sys.argv[1], os.path.abspath(sys.argv[2])
    vitesse = float(sys.argv[3]) if len(sys.argv) > 3 else 0.12
    port = int(sys.argv[4]) if len(sys.argv) > 4 else 8765
    if dossier.startswith(os.path.join(RACINE, "runs")):
        raise SystemExit("le dossier temporaire ne peut pas etre sous runs/")
    os.makedirs(os.path.join(dossier, "runs"), exist_ok=True)
    copie = os.path.join(dossier, "runs", os.path.basename(source))
    shutil.copy2(source, copie)
    narration = source[:-len(".jsonl")] + ".narration.jsonl"
    if os.path.exists(narration):
        shutil.copy2(narration, copie[:-len(".jsonl")] + ".narration.jsonl")
    P.RACINE = dossier
    args = argparse.Namespace(rejeu=copie, vitesse=vitesse, kafka=None, sans_injections=False,
                              hote="localhost", port=port, run=None, narrations=None,
                              depuis_debut=False)
    asyncio.run(P.principal(args))


if __name__ == "__main__":
    main()
