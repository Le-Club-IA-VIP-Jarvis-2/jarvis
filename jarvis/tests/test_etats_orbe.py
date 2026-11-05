"""États de l'orbe de Daniel pendant une phrase d'attente : recherche ou travail."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import fillers  # noqa: E402
import main  # noqa: E402


def phase(tool, args=None):
    return main.phase_orbe(tool, args, fillers.describe(tool, args))


def test_lecture_et_web_sont_des_recherches():
    assert phase("file_search") == "searching"
    assert phase("Read", {"file_path": "acquereurs/x.json"}) == "searching"
    assert phase("Grep", {"pattern": "Dupont"}) == "searching"
    assert phase("WebSearch", {"query": "prix m2 Lyon"}) == "searching"
    assert phase("Bash", {"command": "ls mandats"}) == "searching"


def test_scripts_de_recherche_des_skills():
    for script in ("acquereur/scripts/rapprocher.py acquereurs/n.json",
                   "lecture-mandats/scripts/voir_mandats.py --jour"):
        assert phase("Bash", {"command": f"python .claude/skills/{script}"}) == "searching"


def test_ecritures_et_commandes_sont_du_travail():
    assert phase("Write", {"file_path": "acquereurs/x.json"}) == "working"
    assert phase("Edit", {"file_path": "mandats/m.json"}) == "working"
    assert phase("Bash", {"command": "python .claude/skills/mandat/scripts/mandat.py valider m.json"}) == "working"
