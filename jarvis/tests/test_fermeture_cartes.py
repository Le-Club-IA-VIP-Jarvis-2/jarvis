"""Fermer l'ancienne vue n'empêche pas d'afficher le parcours demandé ensuite."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import main
from agents.base import AgentEvent


@pytest.mark.parametrize(('phrase', 'masquee'), [
    ('Range le PDF puis ferme toutes les fenêtres.', True),
    ('Ferme toutes les fenêtres.', True),
    ('Ferme les fenêtres, puis retrouve mon estimation.', False),
    ('Ferme les cartes et commence un nouveau mandat.', False),
    ('Ferme les fenêtres et affiche le PDF.', False),
])
def test_derniere_demande_visuelle(phrase, masquee):
    async def scenario():
        hub = main.Hub()
        hub.agent = SimpleNamespace(busy=False)
        hub.broadcast = AsyncMock()
        hub._check_cartes = AsyncMock()
        hub.activity = [{'prompt': phrase, 'steps': [], 'reply': '', 'status': 'running'}]
        await hub._dispatch(AgentEvent('turn_done'))
        types = [call.args[0]['type'] for call in hub.broadcast.await_args_list]
        assert ('carte_masquer' in types) is masquee
    asyncio.run(scenario())
