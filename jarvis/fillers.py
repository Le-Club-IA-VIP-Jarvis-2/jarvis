"""Phrases d'attente de Jarvis, choisies selon ce que l'agent fait vraiment.

Elles sont lues à voix haute à quelqu'un qui n'est pas technicien : jamais de nom
d'outil, de fichier ou de commande, et jamais d'annonce d'une action qui n'a pas lieu.
"""

import random
from dataclasses import dataclass

READ_TOOLS = {"Read", "Glob", "Grep", "NotebookRead", "file_search"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
WEB_TOOLS = {"WebSearch", "WebFetch", "web_search", "web_fetch"}
READ_COMMANDS = {"ls", "cat", "head", "tail", "wc", "grep", "find", "pwd", "cd"}

# (mot cherché dans l'action, ce qu'on lit, ce qu'on écrit)
SUBJECTS = [
    # Scripts du skill acquereur : avant « acquereur », qui est aussi dans leur chemin.
    ("rapprocher", "les biens", "la recherche des biens"),
    ("envoyer_selection", "les envois", "l'envoi de la sélection"),
    ("estimation", "les estimations", "l'estimation"),
    ("mandat", "les mandats", "le mandat"),
    ("acquereur", "les acquéreurs", "la fiche de l'acquéreur"),
]

PROGRESS = ["Je continue, ça avance.", "Encore un petit moment.", "Je suis toujours dessus."]


@dataclass(frozen=True)
class Activity:
    key: str
    phrases: tuple[str, ...]


THINKING = Activity("thinking", ("Un instant.", "Je réfléchis.", "Laisse-moi une seconde."))
WRAPPING_UP = Activity("wrap_up", ("Je prépare ma réponse.", "J'arrive avec la réponse."))


def _subject(args: dict) -> tuple[str, str] | None:
    text = str(args).lower()
    for word, read_as, write_as in SUBJECTS:
        if word in text:
            return read_as, write_as
    return None


def describe(tool: str, args: dict | None) -> Activity:
    """Traduit une action de l'agent en phrases compréhensibles à l'oral."""
    args = args or {}
    subject = _subject(args)
    command = str(args.get("command", "")).split()
    reading = tool in READ_TOOLS or (tool == "Bash" and command[:1]
                                     and command[0] in READ_COMMANDS)
    if tool in WEB_TOOLS:
        return Activity("web", ("Je cherche sur internet.", "Je regarde ce que je trouve en ligne."))
    if reading:
        if subject:
            return Activity(f"read:{subject[0]}", (f"Je regarde {subject[0]}.",
                                                   f"Je consulte {subject[0]}."))
        return Activity("read", ("Je consulte les documents.", "Je regarde dans les dossiers."))
    if tool in WRITE_TOOLS:
        if subject:
            return Activity(f"write:{subject[1]}", (f"J'enregistre {subject[1]}.",
                                                    f"Je mets à jour {subject[1]}."))
        return Activity("write", ("J'enregistre ça.", "Je note ça."))
    if subject:
        return Activity(f"work:{subject[1]}", (f"Je travaille sur {subject[1]}.",))
    return Activity("work", ("Je m'en occupe.", "Je suis dessus."))


def pick(activity: Activity, last_key: str | None, last_phrase: str | None) -> str:
    """Annonce une nouvelle activité ; si elle dure, dit simplement que ça avance."""
    choices = PROGRESS if activity.key == last_key else activity.phrases
    return random.choice([p for p in choices if p != last_phrase] or list(choices))
