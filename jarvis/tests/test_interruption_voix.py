"""L'interruption suit la lecture réelle et coupe le navigateur avant le réseau."""
import asyncio
import time
from unittest.mock import AsyncMock
from types import SimpleNamespace
import main


def test_interruption_suit_lecture_navigateur(monkeypatch):
    async def scenario():
        monkeypatch.setattr(main, "BARGE_IN", True)
        monkeypatch.setattr(main.HUB, "agent", SimpleNamespace(interrupt=AsyncMock()))
        ws = AsyncMock()
        session = main.VoiceSession(ws, "fictive", text_only=True)
        ordre = []

        async def envoyer(payload):
            ordre.append(payload["type"])

        async def annuler():
            ordre.append("cancel")

        session.send_json = envoyer
        session.speaker = type("FauxHautParleur", (), {"cancel": staticmethod(annuler)})()
        await session.on_command({"type": "playback", "playing": True})
        assert session.speaking
        session._human_interrupt_until = time.monotonic() + 3
        await session.on_user_text("attends")
        assert ordre[0] == 'speech_activity'
        assert session.muted
        assert ordre.index("clear_audio") < ordre.index("cancel")
        await session.on_audio(b"1234", "voice")
        ws.send_bytes.assert_not_awaited()
        assert not session.speaking

    asyncio.run(scenario())


def test_echo_non_transmis_comme_demande():
    async def scenario():
        ws=AsyncMock()
        session=main.VoiceSession(ws,'fictive',text_only=True)
        session.client_playing=True
        assert await session.on_user_text('Je récapitule les informations') is False
        ws.send_json.assert_not_awaited()
        session.client_playing=False
        session._echo_until=time.monotonic()+1
        session._spoken_text='Le mandat reste en brouillon pour le moment'
        assert await session.on_user_text('le mandat reste en brouillon') is False
        ws.send_json.assert_not_awaited()
        await session.on_user_text('Oui je confirme')
        assert ws.send_json.await_count==2
    asyncio.run(scenario())


def test_stop_phrase_longue_ne_part_pas_au_modele(monkeypatch):
    async def scenario():
        agent = SimpleNamespace(busy=False, send=AsyncMock(), interrupt=AsyncMock())
        hub = SimpleNamespace(agent=agent, fiches=SimpleNamespace(current=None),
                              _mandat_confirmation=None, deny_all_permissions=AsyncMock())
        monkeypatch.setattr(main, 'HUB', hub)
        session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
        await session.on_user_turn('Stop je t’ai dit stop arrête de parler')
        agent.interrupt.assert_awaited_once()
        agent.send.assert_not_awaited()
    asyncio.run(scenario())


def test_debut_de_parole_coupe_sans_attendre_transcription(monkeypatch):
    async def scenario():
        monkeypatch.setattr(main, 'BARGE_IN', True)
        agent = SimpleNamespace(interrupt=AsyncMock())
        monkeypatch.setattr(main.HUB, 'agent', agent)
        session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
        session.speaker = SimpleNamespace(cancel=AsyncMock())
        session.client_playing = True
        await session.on_command({'type':'speech_start'})
        assert session.muted and not session.speaking
        session.speaker.cancel.assert_awaited_once()
        agent.interrupt.assert_awaited_once()
        await session.on_audio(b'1234', 'voice')
        session.ws.send_bytes.assert_not_awaited()
    asyncio.run(scenario())
