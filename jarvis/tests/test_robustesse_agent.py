"""Robustesse pour la démo : relance de Claude Code, message oral clair, phrases d'attente."""

import asyncio
import importlib
import pathlib
import sys
import types

import pytest

from agents.base import AgentConfig, AgentEvent
from agents.claude_code import ClaudeCodeAgent

FAUX = pathlib.Path(__file__).resolve().parent / "faux_claude.py"


async def prochain(agent, kind, delai=10):
    async def attendre():
        async for ev in agent.events():
            if ev.kind == kind:
                return ev
    return await asyncio.wait_for(attendre(), delai)


@pytest.mark.skipif(sys.platform == 'win32', reason='Ce faux lanceur Claude utilise un script shell POSIX ; le runtime local utilise Codex.')
def test_relance_apres_plantage(tmp_path, monkeypatch):
    lanceur = tmp_path / "claude"
    lanceur.write_text(f"#!/bin/sh\nexec {sys.executable} {FAUX} \"$@\"\n")
    lanceur.chmod(0o755)
    monkeypatch.setenv("JARVIS_CLAUDE_BIN", str(lanceur))
    monkeypatch.setenv("FAUX_CLAUDE_COMPTEUR", str(tmp_path / "n"))

    async def scenario():
        agent = ClaudeCodeAgent(AgentConfig(workdir=tmp_path, system_prompt="x"))
        await agent.start()
        premier = agent.proc
        await agent.send("bonjour")
        fin = await prochain(agent, "turn_done")
        assert fin.data["is_error"] and fin.data["crash"]
        # Relancé tout seul, sans attendre la demande suivante.
        for _ in range(50):
            if agent.proc is not None and agent.proc is not premier:
                break
            await asyncio.sleep(0.1)
        assert agent.proc is not None and agent.proc is not premier
        await agent.send("tu es là ?")
        fin = await prochain(agent, "turn_done")
        assert not fin.data["is_error"] and fin.text == "Réponse"
        await agent.stop()
        assert (tmp_path / "n").read_text() == "2"

    asyncio.run(scenario())


class FauxSpeaker:
    def __init__(self):
        self.dit = []
        self.phases = []
        self._bloc = ""

    def say(self, t):
        self._bloc += t

    def say_waiting(self, t, phase, is_current=None):
        """Phrase d'attente avec l'état visuel de l'orbe (travail de Daniel)."""
        self.dit.append(t.strip())
        self.phases.append(phase)

    def end(self):
        if self._bloc.strip():
            self.dit.append(self._bloc.strip())
        self._bloc = ""


@pytest.fixture
def session(monkeypatch):
    import main as m
    m = importlib.reload(m)
    monkeypatch.setattr(m, "FILLER_DELAY", 0.4)
    monkeypatch.setattr(m, "FILLER_REPEAT", 0.6)
    s = m.VoiceSession(types.SimpleNamespace(), "voix")
    s.speaker = FauxSpeaker()
    return m, s


def test_phrase_attente_si_silence(session):
    m, s = session

    async def scenario():
        await s.on_agent_event(AgentEvent("turn_start", text="cherche"))
        await s.on_agent_event(AgentEvent("tool_start", tool_name="Bash", data={"input": {
            "command": "python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json"}}))
        await asyncio.sleep(1.4)
        await s.on_agent_event(AgentEvent("turn_done", text="ok", data={"is_error": False}))
        return list(s.speaker.dit)

    dit = asyncio.run(scenario())
    assert dit, "aucune phrase d'attente après le délai"
    assert "biens" in dit[0]  # elle dit ce que fait l agent : « Je travaille sur la recherche des biens. »
    # Le rapprochement est une recherche : l'orbe de Daniel passe en « recherche ».
    assert s.speaker.phases[0] == "searching"


def test_message_oral_apres_plantage(session):
    m, s = session

    async def scenario():
        await s.on_agent_event(AgentEvent("turn_start", text="cherche"))
        await s.on_agent_event(AgentEvent("turn_done", text="boum", data={"is_error": True, "crash": True}))

    asyncio.run(scenario())
    assert any("je redémarre" in d for d in s.speaker.dit)


def test_message_oral_agent_injoignable(session):
    m, s = session

    async def scenario():
        await s.on_agent_event(AgentEvent("turn_start", text="cherche"))
        await s.on_agent_event(AgentEvent("turn_done", text="x", data={"is_error": True, "injoignable": True}))

    asyncio.run(scenario())
    assert any("joindre mon assistant" in d for d in s.speaker.dit)
