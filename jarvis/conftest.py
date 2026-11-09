"""Isolation des essais : aucun accès hérité à une messagerie réelle."""
import os
import pytest


@pytest.fixture(autouse=True)
def isoler_envois_reels(monkeypatch):
    for key in list(os.environ):
        if key.startswith(('JARVIS_ENVOI', 'JARVIS_SMTP', 'JARVIS_COMPOSIO')) or key in ('COMPOSIO_API_KEY','JARVIS_DEMO_ENVOI_SIMULE'):
            monkeypatch.delenv(key, raising=False)
