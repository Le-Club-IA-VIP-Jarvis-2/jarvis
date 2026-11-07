"""Installe le portefeuille de départ de l'agence (data/mandats/docs/portefeuille/).

Comme le stock de biens vient du flux de démonstration versionné, les mandats de départ
viennent d'un dossier versionné : tout le monde a la même agence. Rien n'est copié si
le dossier de travail a déjà un registre de mandats (on n'écrase jamais).

Usage, depuis jarvis/workspace : python .claude/skills/mandat/scripts/portefeuille.py
"""

from __future__ import annotations

import json
import pathlib
import shutil
import sys

# scripts/ -> mandat/ -> skills/ -> .claude/ -> workspace/ -> jarvis/ -> projet
PROJET = pathlib.Path(__file__).resolve().parents[6]
DEPART = PROJET / "data" / "mandats" / "docs" / "portefeuille"


def installer(workspace: pathlib.Path) -> list[str]:
    """Copie les mandats de départ dans workspace/mandats/. Rend la liste des fichiers copiés."""
    cible = pathlib.Path(workspace) / "mandats"
    if (cible / "registre.csv").exists() or not (DEPART / "registre.csv").is_file():
        return []
    cible.mkdir(parents=True, exist_ok=True)
    copies = []
    for f in sorted(DEPART.iterdir()):
        if f.suffix in (".json", ".pdf", ".csv") and not (cible / f.name).exists():
            shutil.copy2(f, cible / f.name)
            copies.append(f.name)
    return copies


if __name__ == "__main__":
    ici = pathlib.Path(__file__).resolve().parents[4]
    print(json.dumps({"success": True, "copies": installer(ici)}, ensure_ascii=False))
    sys.exit(0)
