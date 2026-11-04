"""Fonction acquéreur : la fiche est rangée dans le dossier de l'agence et le fait du client mémorisé."""
import json
import os
import pathlib
import shutil
import subprocess
import sys


SKILLS = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILLS.parents[2] / "tests"))

from test_agence import ACQUEREUR, lieux  # noqa: E402,F401  (même jeu d'essai que le socle)



def test_rapprocher_range_et_memorise(lieux):
    """De bout en bout : le script de la fonction acquéreur range sa fiche et note le fait du client."""
    ws, ag, mem = lieux
    shutil.rmtree(ws / "acquereurs" / "documents")
    shutil.rmtree(ws / "acquereurs" / "envois")
    (ws / "acquereurs" / "nouveau.json").write_text(json.dumps(ACQUEREUR), "utf-8")
    (ws / "acquereurs" / "2026-11-04-01.json").unlink()
    p = subprocess.run([sys.executable, str(SKILLS / "acquereur" / "scripts" / "rapprocher.py"),
                        "acquereurs/nouveau.json", "--workspace", str(ws)], cwd=ws, capture_output=True,
                       text=True, encoding="utf-8", env={**os.environ, "JARVIS_HORS_LIGNE": "1"})
    res = json.loads(p.stdout)
    assert res["success"], res
    assert res["agence"]["rangement"]["range"] is True
    fait = (mem / "clients.md").read_text("utf-8")
    assert "Mme Sophie Bernard cherche : appartement, 3 pièces et plus" in fait and "balcon" in fait.lower()
    assert list(ag.rglob(pathlib.Path(res["fiche"]).name))
