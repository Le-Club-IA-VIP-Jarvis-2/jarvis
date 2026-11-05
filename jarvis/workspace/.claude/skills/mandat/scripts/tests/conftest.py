"""Fixtures partagées pour les tests du moteur du mandat.

`mandat.py` n'est pas un module installé : on le charge par chemin de
fichier avec `importlib`, à chaque session de tests, et on l'expose comme
fixture nommée `mandat`. On l'enregistre aussi dans `sys.modules` sous ce
nom pour que `monkeypatch.setattr("mandat.xxx", ...)` fonctionne dans les
tâches suivantes.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

CHEMIN_MANDAT = Path(__file__).resolve().parents[1] / "mandat.py"


@pytest.fixture(scope="session")
def mandat():
    spec = importlib.util.spec_from_file_location("mandat", CHEMIN_MANDAT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["mandat"] = module
    spec.loader.exec_module(module)
    return module
