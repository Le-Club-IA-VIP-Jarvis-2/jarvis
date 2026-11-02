#!/usr/bin/env python3
"""Garde-fou de Jarvis : refuse tout accès aux fichiers hors du dossier du projet.

Lancé par Claude Code avant chaque outil (voir ../settings.json). Il passe avant
les autorisations : une action refusée ici n'est même pas proposée à l'utilisateur.
En cas de doute ou d'erreur, il refuse.

Limite : pour les commandes shell, il lit les chemins écrits dans la commande. Un
programme qui fabrique un chemin lui-même (python -c, par exemple) lui échappe,
mais ce genre de commande reste soumis à une demande d'autorisation.
"""

import json
import os
import pathlib
import re
import shlex
import sys

PROJECT = pathlib.Path(__file__).resolve().parents[4]
WORKSPACE_CLAUDE = pathlib.Path(__file__).resolve().parents[1]
PROTECTED = (WORKSPACE_CLAUDE / "settings.json", WORKSPACE_CLAUDE / "hooks")
SPECIAL = {"/dev/null", "/dev/stdin", "/dev/stdout", "/dev/stderr"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
READ_TOOLS = {"Read", "Glob", "Grep"}
READ_COMMANDS = {"ls", "pwd", "cd", "cat", "head", "tail", "wc", "find", "grep"}
FIND_ACTIONS = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}
PATH_KEYS = {"file_path", "path", "notebook_path"}
URL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
EMBEDDED_PATH = re.compile(r"(?:^|[=:,(])(~[^\s:,)]*|\.\.[^\s:,)]*|/[^\s:,)]*)")


def deny(reason: str) -> None:
    print(f"Refusé par le garde-fou de Jarvis : {reason}", file=sys.stderr)
    sys.exit(2)


def resolve(raw: str, cwd: pathlib.Path) -> pathlib.Path:
    path = pathlib.Path(os.path.expanduser(raw))
    return (path if path.is_absolute() else cwd / path).resolve()


def inside(path: pathlib.Path, parent: pathlib.Path) -> bool:
    return path == parent or parent in path.parents


def is_secret(path: pathlib.Path) -> bool:
    return path.name.startswith(".env")


def check_path(raw: str, cwd: pathlib.Path, write: bool = False) -> None:
    if raw in SPECIAL:
        return
    path = resolve(raw, cwd)
    if not inside(path, PROJECT):
        deny(f"{raw} est hors du dossier du projet.")
    if is_secret(path):
        deny("les fichiers .env ne sont pas accessibles.")
    if write and any(inside(path, protected) for protected in PROTECTED):
        deny("Jarvis ne peut pas modifier ses propres garde-fous.")


def is_read_only(tokens: list[str]) -> bool:
    """Vrai si la commande ne fait que lire : elle est alors permise d'office.

    Le grep récursif reste exclu, car il lirait les .env du dossier parcouru.
    """
    segment_start = True
    command = ""
    for token in tokens:
        if set(token) <= set(";&|()") and token:
            segment_start = True
            continue
        if set(token) & set("<>"):
            return False
        if segment_start:
            command, segment_start = token, False
            if command not in READ_COMMANDS:
                return False
            continue
        name = token.rsplit("/", 1)[-1]
        if name.startswith(".") and set(name) & set("*?["):
            return False
        if command == "find" and token in FIND_ACTIONS:
            return False
        if command == "grep" and (re.match(r"^-[a-zA-Z]*[rR]", token) or token == "--recursive"):
            return False
    return True


def check_bash(command: str, cwd: pathlib.Path) -> list[str]:
    if ".env" in command:
        deny("les fichiers .env ne sont pas accessibles.")
    if re.search(r"\$\{?(HOME|USER|TMPDIR|OLDPWD|PWD)\b|\$\(|`|\beval\b", command):
        deny("la commande fabrique un chemin impossible à vérifier.")
    if re.search(r"settings\.json|hooks/|hooks\b.*rester|rester_dans_le_projet", command):
        deny("Jarvis ne peut pas toucher à ses propres garde-fous.")
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>()")
    lexer.whitespace_split = True
    lexer.commenters = ""
    tokens = list(lexer)
    current = cwd
    for index, token in enumerate(tokens):
        if URL.match(token):
            continue
        if token.startswith(("/", "~", "..")):
            check_path(token, current)
        elif "/.." in token or token.startswith("./.."):
            check_path(token, current)
        else:
            for found in EMBEDDED_PATH.findall(token):
                check_path(found, current)
        if index and tokens[index - 1] == "cd":
            target = resolve(token, current)
            check_path(token, current)
            current = target
    if "cd" in tokens[-1:]:
        deny("cd sans dossier mène hors du projet.")
    for index, token in enumerate(tokens[:-1]):
        if token == "cd" and tokens[index + 1] and set(tokens[index + 1]) <= set(";&|"):
            deny("cd sans dossier mène hors du projet.")
    return tokens


def main() -> None:
    payload = json.load(sys.stdin)
    tool = payload.get("tool_name", "")
    args = payload.get("tool_input") or {}
    cwd = pathlib.Path(payload.get("cwd") or os.getcwd()).resolve()
    read_only_command = False
    if tool == "Bash":
        read_only_command = is_read_only(check_bash(str(args.get("command", "")), cwd))
    for key in PATH_KEYS:
        if args.get(key):
            check_path(str(args[key]), cwd, write=tool in WRITE_TOOLS)
    if tool == "Glob" and str(args.get("pattern", "")).startswith(("/", "~", "..")):
        check_path(str(args["pattern"]).split("*")[0] or "/", cwd)
    # La lecture dans le projet est permise d'office, quel que soit son emplacement
    # sur le poste : on évite ainsi un chemin absolu dans settings.json.
    if tool in READ_TOOLS or read_only_command:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
        }}))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        deny(f"vérification impossible ({exc.__class__.__name__}).")
