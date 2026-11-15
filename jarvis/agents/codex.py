"""Adaptateur OpenAI Codex CLI (expérimental).

Installe : npm install -g @openai/codex   puis   codex login
Active   : JARVIS_AGENT=codex dans .env

Les outils métier reprennent les permissions et le garde-fou de l'équipe.
Le shell natif reste désactivé : il ne contourne pas ce garde-fou.
"""

import asyncio
import os
import pathlib
import re
import subprocess
import webbrowser
import json
import sys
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
    prompt_via_stdin = True

    async def run_turn(self, text: str) -> None:
        request = _OPEN_REQUEST.fullmatch(text.strip())
        if request and re.search(r'\b(?:mail|email|courriel|brouillon)\b', request[1], re.I):
            request = None  # Un mail métier doit être traité par Jarvis, pas comme une application.
        if not request:
            await self._run(self.prompt_for(text))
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
        rules = (
            "Compatibilité Codex : tu disposes des outils MCP du serveur jarvis pour agir. "
            "Tu démarres dans jarvis/workspace. Les guides généraux de la racine sont ../../CONTRIBUTING.md et ../../AGENTS.md ; les SKILL.md sont sous .claude/skills/. "
            "Ils appliquent les permissions .claude/settings.json et le garde-fou de l'équipe. "
            "Les écritures métier sont autorisées par ces outils ; le sandbox read-only ne concerne que les outils natifs. "
            "Read = read_file, Glob/ls = list_files, Grep = search_files, Write = write_file, Edit = edit_file, "
            "Bash(python script arguments) = run_script(script, args). Les chemins sont relatifs au dossier de travail. "
            "N'utilise pas de balises <outil> : appelle réellement les outils. "
            "Avant une tâche métier, lis le SKILL.md correspondant ci-dessous et suis-le exactement, y compris "
            "ses confirmations et ses blocs <fiche> (ces blocs sont traités par l'application). "
            "La recherche de biens utilise le script rapprocher.py et le stock de l'agence, pas une recherche web. "
            "Pour une recherche sur Internet, utilise la recherche web intégrée. "
            "Ne modifie ni le code ni les réglages de Jarvis, conformément aux instructions de l'équipe. "
            "N'affirme jamais avoir exécuté une action qui n'a pas réussi."
            " Pour les mails, montre toujours l'aperçu avec l'adresse et les pièces jointes et attends un accord explicite. En mode destinataires réels, le serveur effectue l'envoi après accord : ne lance jamais --confirme toi-même et ne prétends pas qu'un mail est parti avant le résultat."
            " Termine l'action demandée dans ce tour : quand l'utilisateur demande un récapitulatif, donne réellement le récapitulatif dans la réponse finale, pas une promesse de le faire. Utilise les outils nécessaires avant la réponse finale. Ne termine jamais par 'je vais vérifier', 'je récapitulerai' ou 'je vérifie avant de vous récapituler'."
            " Pour afficher ou rouvrir un PDF existant, même après fermeture des fenêtres ou nouvelle conversation, appelle list_documents(query=nom_du_client), puis show_document(path=chemin retourné). Ne régénère pas le document juste pour le montrer. Si plusieurs documents correspondent, demande lequel, ou choisis le plus récent seulement si l'utilisateur le demande."
            " Pour un mandat incomplet demandé en PDF, exécute run_script avec le script .claude/skills/mandat/scripts/mandat.py et args ['apercu', 'mandats/IDENTIFIANT.json', '--pdf'] en remplaçant IDENTIFIANT par la fiche réelle. Ce PDF est un BROUILLON, sans numéro ni validation. Ne tente pas valider pour cet export. Pour le définitif, relis le SKILL mandat actualisé et envoie le bloc de confirmation prévu par l'application."
            " Le classement personnalisé des PDF est disponible. Ajoute --dossier, --sous-dossier et --nom-pdf avec les noms exacts dictés, chaque nom comme argument séparé. Pour ranger un mandat déjà généré utilise mandat.py avec ['ranger', 'mandats/IDENTIFIANT.json', '--dossier', 'NOM', '--sous-dossier', 'NOM', '--nom-pdf', 'NOM.pdf']. Pour une estimation existante utilise carte_estimation.py avec ['estimations/IDENTIFIANT.json', '--ranger', et ces mêmes options]. Ces options créent les dossiers dans le projet et conservent le classement pour les prochaines générations. Annonce la destination seulement si le résultat confirme le rangement."
        )
        rules += (
            " Pour le mail d'un acquéreur, envoyer_selection.py accepte --apercu --destinataire ADRESSE "
            "pour changer uniquement le destinataire sans modifier contact.email. "
            "Il accepte --joindre suivi des chemins techniques des PDF supplémentaires, y compris "
            "acquereurs/documents/IDENTIFIANT-fiche.pdf : la sélection est déjà jointe automatiquement. "
            "Si l'utilisateur demande la fiche et la sélection ensemble, génère d'abord la fiche PDF "
            "si nécessaire avec fiche_pdf.py puis prépare réellement cet aperçu avec les deux pièces. "
            "Ne lui demande pas de préparer le mail lui-même. Après accord, le serveur envoie le brouillon exact. "
            " Pour classer ou renommer le PDF d'un acquéreur, utilise run_script avec "
            "script='.claude/skills/acquereur/scripts/fiche_pdf.py', args=['acquereurs/IDENTIFIANT.json', "
            "'--ranger','--dossier','NOM DICTÉ','--sous-dossier','NOM DICTÉ','--nom-pdf','NOM DICTÉ.pdf']. "
            "Trouve d'abord l'identifiant dans acquereurs/. Pour la sélection des biens, ajoute '--selection'. "
            "Si le PDF de fiche n'existe pas encore, retire '--ranger' pour le générer et le classer. "
            "Utilise les noms exacts demandés et remplace la date d'aujourd'hui par la date locale réelle. "
            "Les fiches et sélections ont des PDF différents : demande lequel si c'est ambigu. "
            "Le JSON technique conserve son identifiant pour garder les liens valides. "
            "Ne réponds pas que le classement est impossible : cet outil est disponible, exécute-le et annonce le chemin confirmé."
        )
        skills = []
        for path in sorted((self.config.workdir / '.claude/skills').glob('*/SKILL.md')):
            header = path.read_text('utf-8').split('---', 2)[1]
            skills.append(f"{path.relative_to(self.config.workdir).as_posix()}\n{header.strip()}")
        prompt = super().prompt_for(text).replace('Tu es Claude Code :', 'Tu es Codex :')
        return f"{prompt}\n\n{rules}\n\nSkills de l'équipe :\n" + '\n\n'.join(skills)

    def command(self, prompt: str) -> list[str]:
        cmd = npm_cli("codex", "@openai/codex", "bin/codex.js") + [
            "exec", "--json", "--ignore-user-config",
            "--sandbox", "read-only",
            "--skip-git-repo-check",
            "-c", 'approval_policy="never"',
            "-c", 'web_search="live"',
            "-c", 'mcp_servers={}',
            "-c", 'features.shell_tool=false',
            "-c", 'features.view_image=false',
        ]
        server = {
            'command': sys.executable,
            'args': [str(pathlib.Path(__file__).resolve().parents[1] / 'codex_tools.py'),
                     '--workspace', str(self.config.workdir.resolve())],
            'env_vars': sorted(name for name in os.environ
                               if name.startswith('JARVIS_') or name in {'COMPOSIO_API_KEY', 'MANDAT_WORKSPACE'}),
            'required': True, 'startup_timeout_sec': 15, 'tool_timeout_sec': 150,
            'default_tools_approval_mode': 'approve',
        }
        # JSON strings/arrays are valid TOML values; no shell interpolation.
        config = '{' + ','.join(f'{key}={json.dumps(value)}' for key, value in server.items()) + '}'
        cmd += ['-c', 'mcp_servers.jarvis=' + config]
        if os.name == "nt":
            cmd += ["-c", 'windows.sandbox="unelevated"']
        if self.config.model:
            cmd += ["--model", self.config.model]
        effort = os.environ.get("JARVIS_REASONING_EFFORT", "").strip()
        if effort in {"none", "low", "medium", "high", "xhigh", "max"}:
            cmd += ["-c", f'model_reasoning_effort="{effort}"']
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
            args = item.get('arguments') or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            if not isinstance(args, dict):
                args = {}
            label = item.get("command") or item.get("query") or item.get("tool") or ""
            tool_name = f'{item.get("server", "mcp")}.{item.get("tool", "outil")}' if itype == "mcp_tool_call" else itype
            if itype == 'mcp_tool_call' and item.get('server') == 'jarvis':
                tool_name = {'read_file':'Read', 'list_files':'Glob', 'search_files':'Grep',
                             'write_file':'Write', 'edit_file':'Edit', 'run_script':'Bash'}.get(item.get('tool'), tool_name)
                if tool_name == 'Bash':
                    args = {'command':'python ' + args.get('script', '') + ' ' + ' '.join(args.get('args', []))}
                label = args.get('command') or args.get('path') or label
            event = "tool_start" if kind == "item.started" else "tool_end"
            failed = (item.get("status") in ("failed", "declined") or bool(item.get("exit_code"))
                      or bool((item.get('result') or {}).get('isError')) or bool(item.get('error')))
            self.emit(AgentEvent(event, tool_id=item.get("id", ""), tool_name=tool_name,
                                 text=short(label, 70), data={"is_error": failed, 'input':args}))
