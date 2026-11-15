"""Tableau des temps de réaction à partir d'un journal de Jarvis.

    python main.py 2>&1 | tee jarvis.log      (puis parler à Jarvis)
    python latence_rapport.py jarvis.log

Une ligne par tour, une colonne par étape (ms depuis la fin de ta phrase,
ou depuis l'envoi d'un message tapé), puis la médiane de chaque colonne.
"""

import re
import statistics
import sys

from latence import ETAPES

LIGNE = re.compile(r"latence : tour (\d+) (\w+) \+(\d+) ms")


def lire(lignes) -> dict[int, dict[str, int]]:
    tours: dict[int, dict[str, int]] = {}
    for ligne in lignes:
        m = LIGNE.search(ligne)
        if m:
            tours.setdefault(int(m[1]), {})[m[2]] = int(m[3])
    return tours


def tableau(tours: dict[int, dict[str, int]]) -> str:
    colonnes = [e for e in ETAPES if any(e in t for t in tours.values())]
    lignes = ["| tour | " + " | ".join(colonnes) + " |",
              "|---" * (len(colonnes) + 1) + "|"]
    for n, t in sorted(tours.items()):
        lignes.append(f"| {n} | " + " | ".join(str(t.get(e, "")) for e in colonnes) + " |")
    medianes = [statistics.median(v) if (v := [t[e] for t in tours.values() if e in t]) else ""
                for e in colonnes]
    lignes.append("| médiane | " + " | ".join(f"{m:g}" if m != "" else "" for m in medianes) + " |")
    return "\n".join(lignes)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        tours = lire(f)
    print(tableau(tours) if tours else "Aucune ligne « latence : » dans ce journal.")
