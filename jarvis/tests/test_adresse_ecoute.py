"""Adresse d'écoute : la machine locale par défaut, autre chose seulement si c'est demandé."""

import importlib


def test_local_par_defaut(monkeypatch):
    monkeypatch.delenv("JARVIS_HOST", raising=False)
    import main
    assert importlib.reload(main).HOST == "127.0.0.1"


def test_vide_reste_local(monkeypatch):
    monkeypatch.setenv("JARVIS_HOST", "  ")
    import main
    assert importlib.reload(main).HOST == "127.0.0.1"


def test_conteneur(monkeypatch):
    monkeypatch.setenv("JARVIS_HOST", "0.0.0.0")
    import main
    assert importlib.reload(main).HOST == "0.0.0.0"
