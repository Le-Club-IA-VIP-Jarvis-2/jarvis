"""Adaptateur OpenAI Codex CLI (expérimental).

Installe : npm install -g @openai/codex   puis   codex login
Active   : JARVIS_AGENT=codex dans .env

Les commandes de l'agent sont en lecture seule. Les ouvertures explicites
de fenêtres passent par une liste d'actions contrôlées.
"""

import asyncio
import os
import pathlib
import re
import subprocess
import webbrowser
from urllib.parse import urlsplit

from .base import AgentEvent, short
from .oneshot import OneShotAgent, npm_cli


_OPEN_REQUEST = re.compile(
    r"^(?:jarvis[\s,]+)?(?:(?:est-ce que )?tu peux\s+(?:m['’])?ouvrir"
    r"|peux[- ]tu\s+(?:m['’])?ouvrir|ouvre(?:[- ]moi)?|ouvrir|lance)\s+(.+?)\s*[.!?]?$",
    re.I,
)
_WEB_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}", re.I)
_SITES = {"wikipédia": "https://fr.wikipedia.org/", "wikipedia": "https://fr.wikipedia.org/",
          "google": "https://www.google.fr/"}


def _open_window(target: str) -> str:
    # La politesse transcrite à la fin ne fait pas partie du nom demandé.
    target = re.sub(r"[\s,;.!?]*(?:s['’]il te pla[iî]t|s['’]il vous pla[iî]t|stp|svp|merci)[\s,;.!?]*$",
                    "", target, flags=re.I).strip(" ,;.!?")
    target = re.sub(r"^(?:(?:le )?site |la |le |un |une )", "", target, flags=re.I)
    name = target.lower()
    if name == "calculatrice":
        executable = pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "calc.exe"
        if os.name != "nt" or not executable.is_file():
            raise ValueError("La calculatrice Windows n’est pas disponible.")
        subprocess.Popen([str(executable)], shell=False)
        return "J’ai ouvert la calculatrice."
    if name in {"fenêtre", "fenêtre du navigateur", "navigateur"}:
        url = "about:blank"
    else:
        url = _SITES.get(name, target)
        if _WEB_HOST.fullmatch(url):
            url = "https://" + url
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or not _WEB_HOST.fullmatch(host)
                or host.endswith((".local", ".localhost", ".internal", ".lan", ".home", ".test"))
                or parsed.netloc.lower() != host or re.search(r"[\s\\\x00-\x1f\x7f]", url)):
            raise ValueError("Je peux ouvrir la calculatrice, le navigateur ou un site HTTPS que tu m’indiques.")
    if not webbrowser.open(url, new=1):
        raise RuntimeError("Le navigateur n’a pas pu s’ouvrir.")
    return "J’ai ouvert la fenêtre du navigateur."


class CodexAgent(OneShotAgent):
    name = "Codex"

    async def run_turn(self, text: str) -> None:
        request = _OPEN_REQUEST.fullmatch(text.strip())
        if not request:
            await super().run_turn(text)
            # Codex peut émettre des annonces avant d'utiliser un outil. Ne les
            # lis pas après coup : seule la dernière réponse clôt le tour.
            if self._final and not self._error and not self._interrupted:
                self.emit(AgentEvent("text_delta", text=self._final))
                self.emit(AgentEvent("text_break"))
            return
        self.emit(AgentEvent("tool_start", tool_id="open_window", tool_name="open_window",
                             text="Ouvrir une fenêtre"))
        try:
            self._final = await asyncio.to_thread(_open_window, request[1])
        except (ValueError, RuntimeError, OSError) as exc:
            self._error = True
            self._final = str(exc)
        self.emit(AgentEvent("tool_end", tool_id="open_window", tool_name="open_window",
                             data={"is_error": self._error}))
        if not self._error and not self._interrupted:
            self.emit(AgentEvent("text_delta", text=self._final))

    def prompt_for(self, text: str) -> str:
        rules = ("Jarvis vocal utilise Codex en lecture seule. N'écris aucun fichier et ne modifie "
                 "jamais le projet. Résume les résultats longs dans ta réponse. Utilise la recherche web intégrée pour les demandes de recherche "
                 "sur Internet. Pour ouvrir une fenêtre, l'utilisateur peut dire « Ouvre la calculatrice », "
                 "« Ouvre le navigateur », « Ouvre Wikipédia » ou donner une adresse HTTPS. "
                 "N'affirme pas avoir lancé une action si elle n'a pas été exécutée.")
        return f"{super().prompt_for(text)}\n\n{rules}"

    def command(self, prompt: str) -> list[str]:
        cmd = npm_cli("codex", "@openai/codex", "bin/codex.js") + [
            "exec", "--json", "--ignore-user-config",
            "--sandbox", "read-only",
            "--skip-git-repo-check",
            "-c", 'approval_policy="never"',
            "-c", 'web_search="live"',
            "-c", 'mcp_servers={}',
        ]
        if os.name == "nt":
            cmd += ["-c", 'windows.sandbox="unelevated"']
        if self.config.model:
            cmd += ["--model", self.config.model]
        if self.session_id:
            cmd += ["resume", self.session_id]
        return cmd + [prompt]

    def parse(self, msg: dict) -> None:
        kind = msg.get("type")
        item = msg.get("item") or {}
        itype = item.get("type")
        if kind == "thread.started":
            self.set_session(msg.get("thread_id"))
        elif kind == "item.completed" and itype == "agent_message":
            # Plusieurs messages peuvent précéder la réponse finale.
            self._final = item.get("text", "")
        elif kind in ("turn.failed", "error"):
            self._error = True
            error = msg.get("error") or {}
            self._final = (error.get("message") if isinstance(error, dict) else str(error)) or msg.get("message", "erreur")
        elif kind in ("item.started", "item.completed") and itype in (
            "command_execution", "mcp_tool_call", "web_search", "file_change", "collab_tool_call"
        ):
            label = item.get("command") or item.get("query") or item.get("tool") or ""
            tool_name = f'{item.get("server", "mcp")}.{item.get("tool", "outil")}' if itype == "mcp_tool_call" else itype
            event = "tool_start" if kind == "item.started" else "tool_end"
            failed = item.get("status") in ("failed", "declined") or bool(item.get("exit_code"))
            self.emit(AgentEvent(event, tool_id=item.get("id", ""), tool_name=tool_name,
                                 text=short(label, 70), data={"is_error": failed}))
