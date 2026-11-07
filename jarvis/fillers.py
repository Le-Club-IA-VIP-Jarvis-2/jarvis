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
    ("envoyer_document", "les envois", "le mail"),
    ("voir_mandats", "les mandats", "les mandats"),
    ("estimation", "les estimations", "l'estimation"),
    ("mandat", "les mandats", "le mandat"),
    ("acquereur", "les acquéreurs", "la fiche de l'acquéreur"),
]

# Président, 06/11 : plutôt que « je regarde » ou « je réfléchis », des phrases courtes et
# naturelles qui meublent, comme le ferait un assistant au téléphone. Toujours vraies :
# elles décrivent ce qui se passe, sans annoncer un résultat qu'on n'a pas encore.
PAR_SUJET = {
    "la recherche des biens": ("Je passe en revue les biens de l'agence.", "Voyons quels biens on a dans ce secteur.",
                               "Je croise ses critères avec nos biens."),
    "l'envoi de la sélection": ("Je prépare le mail.", "Je mets la sélection en forme."),
    "le mail": ("Je prépare le mail.", "Je joins le document au mail."),
    "les mandats": ("Je sors le portefeuille de mandats.", "Je rassemble les mandats."),
    "l'estimation": ("Je mets l'estimation au propre.", "Je prépare l'avis de valeur."),
    "le mandat": ("Je remplis le mandat.", "Je prépare les papiers du mandat."),
    "la fiche de l'acquéreur": ("Je complète sa fiche.", "Je range ses critères."),
}

PROGRESS = ["Je suis toujours dessus, ça avance.", "Ça avance, encore un instant.", "Je termine, ça arrive.",
            "Toujours en cours, j'y suis presque."]


@dataclass(frozen=True)
class Activity:
    key: str
    phrases: tuple[str, ...]


THINKING = Activity("thinking", ("D'accord, je m'en occupe.", "C'est parti, je lance ça.", "Entendu, je m'y mets.",
                                 "Je m'en occupe tout de suite.", "Très bien, je travaille dessus."))
WRAPPING_UP = Activity("wrap_up", ("C'est presque prêt.", "J'ai ce qu'il faut, je prépare la réponse."))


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
        return Activity("web", ("Je vérifie en ligne.", "Petite vérification sur internet."))
    if reading and subject:
        return Activity(f"read:{subject[0]}", (f"Je retrouve {subject[0]}.", f"Je sors {subject[0]}."))
    if subject and subject[1] in PAR_SUJET:
        return Activity(f"work:{subject[1]}", PAR_SUJET[subject[1]])
    if reading:
        return Activity("read", ("Je retrouve le dossier.", "Je sors les éléments."))
    if tool in WRITE_TOOLS:
        return Activity("write", ("Je note tout ça.", "C'est noté, j'enregistre."))
    return Activity("work", ("Je m'en occupe.", "C'est en cours."))


def pick(activity: Activity, last_key: str | None, last_phrase: str | None) -> str:
    """Annonce une nouvelle activité ; si elle dure, dit simplement que ça avance."""
    choices = PROGRESS if activity.key == last_key else activity.phrases
    return random.choice([p for p in choices if p != last_phrase] or list(choices))
