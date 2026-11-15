"""Temps de réaction : lignes « latence : » par étape, sans jamais le texte dit."""

import asyncio
import logging

from agents.base import AgentConfig, AgentEvent
from agents.claude_code import ClaudeCodeAgent
from latence import Chrono
from latence_rapport import lire, tableau
from test_robustesse_agent import session  # noqa: F401  (fixture)


class Horloge:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def lignes(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "jarvis.latence"]


def test_une_ligne_par_etape_et_par_tour(caplog):
    caplog.set_level(logging.INFO)
    h = Horloge()
    c = Chrono(h)
    c.marque("premier_jeton")            # avant tout tour : rien
    c.debut("fin_parole")
    h.t += 0.85
    c.marque("premier_jeton")
    h.t += 1
    c.marque("premier_jeton")            # déjà noté pour ce tour
    c.debut("saisie")
    h.t += 0.2
    c.marque("premier_jeton")
    assert lignes(caplog) == [
        "latence : tour 1 fin_parole +0 ms", "latence : tour 1 premier_jeton +850 ms",
        "latence : tour 2 saisie +0 ms", "latence : tour 2 premier_jeton +200 ms"]


def test_rapport():
    journal = ["12:00:00.001 jarvis.latence latence : tour 1 fin_parole +0 ms",
               "12:00:00.300 jarvis.latence latence : tour 1 fin_phrase_stt +300 ms",
               "12:00:02.000 jarvis.latence latence : tour 1 premier_jeton +2000 ms",
               "autre ligne",
               "12:01:00.000 jarvis.latence latence : tour 2 saisie +0 ms",
               "12:01:01.000 jarvis.latence latence : tour 2 premier_jeton +1000 ms"]
    tours = lire(journal)
    assert tours == {1: {"fin_parole": 0, "fin_phrase_stt": 300, "premier_jeton": 2000},
                     2: {"saisie": 0, "premier_jeton": 1000}}
    t = tableau(tours)
    assert t.splitlines()[0] == "| tour | fin_parole | fin_phrase_stt | saisie | premier_jeton |"
    assert t.splitlines()[-1] == "| médiane | 0 | 300 | 0 | 1500 |"


def test_etapes_de_l_agent(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    import agents.claude_code as cc
    chrono = Chrono()
    monkeypatch.setattr(cc, "CHRONO", chrono)
    agent = ClaudeCodeAgent(AgentConfig(workdir=tmp_path, system_prompt="x"))
    chrono.debut("fin_parole")
    flux = [
        {"type": "stream_event", "event": {"type": "content_block_start", "index": 0,
                                           "content_block": {"type": "text"}}},
        {"type": "stream_event", "event": {"type": "content_block_delta", "index": 0,
                                           "delta": {"type": "text_delta", "text": "Je regarde"}}},
        {"type": "stream_event", "event": {"type": "content_block_start", "index": 1,
                                           "content_block": {"type": "tool_use"}}},
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}]}},
    ]
    for msg in flux:
        agent._handle(msg)
    etapes = [m.split()[4] for m in lignes(caplog)]
    assert etapes == ["fin_parole", "premier_jeton", "debut_outil", "outil_signale"]


def test_message_tape_et_lecture_sans_le_texte(session, monkeypatch, caplog, tmp_path):  # noqa: F811
    m, s = session
    s.anticipe = m.Anticipateur(tmp_path)
    caplog.set_level(logging.INFO)
    chrono = Chrono()
    monkeypatch.setattr(m, "CHRONO", chrono)
    envoyes = []

    class Agent:
        busy = False

        async def send(self, phrase):
            envoyes.append(phrase)

    monkeypatch.setattr(m.HUB, "agent", Agent())

    async def noter(payload):
        pass

    s.send_json = noter

    async def scenario():
        await s.on_command({"type": "say", "text": "estimation maison Keller secrète"})
        await s.on_command({"type": "lecture", "en_cours": True, "phase": "voice"})
        await s.on_agent_event(AgentEvent("turn_done", text="ok", data={"is_error": False}))

    asyncio.run(scenario())
    assert envoyes == ["estimation maison Keller secrète"]
    assert [x.split()[4] for x in lignes(caplog)] == ["saisie", "lecture", "fin_tour"]
    assert not any("Keller" in r.getMessage() for r in caplog.records if r.levelno >= logging.INFO)
