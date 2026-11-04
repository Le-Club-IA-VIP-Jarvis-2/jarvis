"""Pont des boutons de carte, côté serveur (main.carte_action et route /documents).

Lancer depuis jarvis/ : .venv/bin/python -m pytest -q tests
"""

import importlib
import os
import pathlib
import sys

import pytest

ICI = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture()
def main(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_WORKDIR", str(tmp_path))
    monkeypatch.syspath_prepend(str(ICI))
    sys.modules.pop("main", None)
    module = importlib.import_module("main")
    yield module
    sys.modules.pop("main", None)


def carte(tmp_path, nom="acquereurs/cartes/2026-11-04-01-mail.html", boutons=("envoyer", "modifier")):
    f = tmp_path / nom
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("<html><body>" + "".join(f'<button data-jarvis-action="{b}">x</button>' for b in boutons)
                 + "</body></html>", "utf-8")
    return nom


def test_clic_accepte_donne_la_phrase_fixe(main, tmp_path):
    nom = carte(tmp_path)
    phrase = main.carte_action("envoyer", nom, {"chemin": nom})
    assert phrase.startswith("Oui, envoie le mail.")
    assert nom in phrase


def test_action_inconnue_refusee(main, tmp_path):
    nom = carte(tmp_path)
    for action in ("supprimer", "envoyer; rm -rf", "", None, 3, ["envoyer"]):
        assert main.carte_action(action, nom, {"chemin": nom}) is None


def test_action_non_declaree_par_la_carte(main, tmp_path):
    nom = carte(tmp_path, boutons=("modifier",))
    assert main.carte_action("envoyer", nom, {"chemin": nom}) is None
    assert main.carte_action("modifier", nom, {"chemin": nom}) is not None


def test_seule_la_carte_affichee(main, tmp_path):
    a = carte(tmp_path, "acquereurs/cartes/a.html")
    b = carte(tmp_path, "acquereurs/cartes/b.html")
    assert main.carte_action("envoyer", a, {"chemin": b}) is None
    assert main.carte_action("envoyer", a, None) is None


def test_chemin_hors_cartes_refuse(main, tmp_path):
    (tmp_path / "secret.html").write_text('data-jarvis-action="envoyer"', "utf-8")
    for chemin in ("../secret.html", "secret.html", "acquereurs/cartes/../../secret.html", "/etc/passwd"):
        assert main.carte_action("envoyer", chemin, {"chemin": chemin}) is None


def test_carte_csp_garde_l_isolation(main):
    csp = main.CARTE_ENTETES["Content-Security-Policy"]
    assert "sandbox allow-scripts" in csp and "allow-same-origin" not in csp
    assert "default-src 'none'" in csp and "form-action 'none'" in csp


def test_route_documents(main, tmp_path):
    import asyncio
    import fastapi
    (tmp_path / "mandats").mkdir()
    (tmp_path / "mandats" / "mandat-0001.pdf").write_bytes(b"%PDF-1.4 test")
    (tmp_path / "mandats" / "2026-11-04-01.json").write_text("{}", "utf-8")
    r = asyncio.run(main.document("mandats/mandat-0001.pdf"))
    assert r.media_type == "application/pdf"
    for chemin in ("mandats/2026-11-04-01.json", "../main.py", "mandats/../../main.py", "mandats/x/y/z.pdf"):
        with pytest.raises(fastapi.HTTPException):
            asyncio.run(main.document(chemin))
