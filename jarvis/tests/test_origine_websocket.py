"""Origine du WebSocket : la machine locale toujours, une démo en ligne seulement si elle est déclarée."""

import importlib

import pytest


@pytest.fixture
def main(monkeypatch):
    monkeypatch.setenv("JARVIS_PORT", "8000")
    import main as m
    return importlib.reload(m)


def test_local_toujours_accepte(main, monkeypatch):
    monkeypatch.delenv("JARVIS_ALLOWED_ORIGIN_SUFFIX", raising=False)
    assert main.allowed_origin("http://127.0.0.1:8000")
    assert main.allowed_origin("http://localhost:8000")
    assert not main.allowed_origin("http://127.0.0.1:9999")
    assert not main.allowed_origin(None)
    assert not main.allowed_origin("https://hackaton.nixavel.ai")  # rien de déclaré : local seulement


def test_demo_en_ligne(main, monkeypatch):
    monkeypatch.setenv("JARVIS_ALLOWED_ORIGIN_SUFFIX", ".trycloudflare.com,//hackaton.nixavel.ai")
    assert main.allowed_origin("https://abc-def.trycloudflare.com")
    assert main.allowed_origin("https://hackaton.nixavel.ai")
    # Pas de faux amis : HTTP, domaine qui finit pareil, sous-domaine d'un nom exact.
    assert not main.allowed_origin("http://hackaton.nixavel.ai")
    assert not main.allowed_origin("https://evilhackaton.nixavel.ai")
    assert not main.allowed_origin("https://x.hackaton.nixavel.ai")
    assert not main.allowed_origin("https://eviltrycloudflare.com")
    assert not main.allowed_origin("https://trycloudflare.com")
    assert not main.allowed_origin("https://hackaton.nixavel.ai.evil.com")
