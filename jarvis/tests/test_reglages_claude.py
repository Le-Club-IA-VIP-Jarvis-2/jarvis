"""Les droits du projet (settings.json) sont passés à Claude Code au lancement."""

import pathlib

from agents.base import AgentConfig
from agents.claude_code import ClaudeCodeAgent

WORKSPACE = pathlib.Path(__file__).resolve().parent.parent / "workspace"


def args_pour(workdir, monkeypatch):
    monkeypatch.setenv("JARVIS_CLAUDE_BIN", "/bin/true")
    return ClaudeCodeAgent(AgentConfig(workdir=workdir, system_prompt="x"))._args()


def test_settings_du_projet_passes(monkeypatch):
    args = args_pour(WORKSPACE, monkeypatch)
    i = args.index("--settings")
    assert pathlib.Path(args[i + 1]) == WORKSPACE / ".claude" / "settings.json"
    assert args[args.index("--setting-sources") + 1] == "project"  # réglages globaux toujours ignorés


def test_sans_settings_rien_ajoute(tmp_path, monkeypatch):
    assert "--settings" not in args_pour(tmp_path, monkeypatch)
