"""D'où vient ce que le micro entend : de la voix de Jarvis (l'écho, sans casque) ou de toi.

Règles pures, sans modèle ni réseau, testées seules (tests/test_anti_echo.py, tests/test_adresse.py).
"""

import re
import unicodedata

# Mots trop courants pour reconnaître un écho : on ne compare que les mots pleins.
MOTS_VIDES = {
    "le", "la", "les", "l", "de", "des", "du", "d", "un", "une", "et", "ou", "a", "au", "aux",
    "en", "est", "que", "qu", "qui", "je", "j", "tu", "il", "elle", "on", "nous", "vous", "ce",
    "c", "ca", "se", "s", "ne", "n", "pas", "pour", "par", "sur", "dans", "y", "me", "m", "te",
    "t", "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses", "avec", "plus", "bien",
}
# Un mot de l'une de ces familles coupe Jarvis pendant qu'il parle (sauf s'il vient de le dire).
MOTS_COUPURE = {"stop", "stoppe", "stopper", "jarvis", "arrete", "arreter", "annule", "tais"}
SEUIL_ECHO = 0.6     # part des paires de mots déjà dites par Jarvis au-delà de laquelle c'est l'écho
MOTS_POUR_COUPER = 3  # avec un casque : mots nouveaux nécessaires pour couper Jarvis


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def mots_pleins(texte: str) -> list[str]:
    return [m for m in normalize(texte).split() if m not in MOTS_VIDES]


def _paires(mots: list[str]) -> set[tuple[str, str]]:
    return set(zip(mots, mots[1:]))


def _suite_dans(courte: list[str], longue: list[str]) -> bool:
    n = len(courte)
    return any(longue[i:i + n] == courte for i in range(len(longue) - n + 1))


def est_echo(phrase: str, dit_par_jarvis: str, pendant_lecture: bool) -> bool:
    """La phrase entendue reprend-elle ce que Jarvis vient de dire ?

    On compare des paires de mots consécutifs, pas des mots isolés : « mandat Keller »
    ne devient pas un écho parce que Jarvis a parlé du mandat Keller. Une phrase de moins
    de 3 mots pleins n'est un écho que si elle arrive pendant la lecture et reprend
    exactement une suite de mots de Jarvis.
    """
    entendus, dits = mots_pleins(phrase), mots_pleins(dit_par_jarvis)
    if not entendus or not dits:
        return False
    if len(entendus) < 3:
        return pendant_lecture and _suite_dans(entendus, dits)
    paires = _paires(entendus)
    return len(paires & _paires(dits)) / len(paires) >= SEUIL_ECHO


def coupe_jarvis(debut_phrase: str, dit_par_jarvis: str, haut_parleur: bool) -> bool:
    """Pendant que Jarvis parle : ce début de phrase doit-il le faire taire ?

    « stop » ou « Jarvis » coupent tout de suite, sauf si Jarvis vient de dire ce mot
    (sa propre voix ne le coupe pas). Sans casque (haut-parleur), rien d'autre ne coupe.
    Avec un casque, il faut au moins MOTS_POUR_COUPER mots que Jarvis n'a pas dits.
    """
    entendus = normalize(debut_phrase).split()
    dits = set(normalize(dit_par_jarvis).split())
    if any(m in MOTS_COUPURE and m not in dits for m in entendus):
        return True
    if haut_parleur:
        return False
    return sum(1 for m in mots_pleins(debut_phrase) if m not in dits) >= MOTS_POUR_COUPER


# ------------------------------------------------------------------ à qui tu parles

# Pendant ce temps après la fin d'une réponse de Jarvis, tu lui réponds : c'est adressé.
FENETRE_CONVERSATION_S = 8.0
# Un ordre en tête de phrase : c'est à Jarvis que tu parles.
VERBES_ORDRE = {
    "fais", "fait", "affiche", "afficher", "montre", "montrer", "montre moi", "ouvre", "ferme",
    "envoie", "envoyer", "prepare", "preparer", "cherche", "chercher", "trouve", "imprime", "lance",
    "cree", "creer", "ajoute", "rajoute", "retire", "note", "enregistre", "lis", "relis", "dis",
    "donne", "calcule", "estime", "rappelle", "modifie", "change", "mets", "remplis", "complete",
    "genere", "redige", "ecris", "annule", "recommence", "continue", "reprends", "verifie",
    "compare", "liste", "resume", "explique", "rapproche", "passe", "va", "regarde", "corrige",
}
# Tournures polies avant l'ordre : « tu peux afficher… », « est-ce que tu peux… ».
POLITESSES = ("est ce que tu peux", "est ce que tu pourrais", "tu peux", "tu pourrais",
              "peux tu", "pourrais tu", "s il te plait", "alors", "maintenant")
REMPLISSAGE = {"euh", "heu", "hum", "hmm", "mh", "bah", "ben", "ah", "oh"}
# Réponses courtes : adressées pendant la fenêtre de conversation (Jarvis vient de demander), sinon non.
REPONSES = {"oui", "non", "ouais", "ouai", "ok", "okay", "d", "accord", "daccord", "merci", "super",
            "voila", "bon", "parfait", "exact", "exactement", "vas", "y"}
# « Muriel, tu… » : un prénom suivi d'une virgule, en tête de phrase.
TIERS_EN_TETE = re.compile(r"^\s*([A-ZÀ-Ý][a-zà-ÿ'-]+)\s*,")


def classer(phrase: str, *, fenetre_ouverte: bool) -> tuple[str, str]:
    """(« adresse » | « pas_adresse » | « incertain », raison). Le texte tapé ne passe pas ici :
    il est toujours adressé. L'écho de Jarvis est jeté avant (est_echo)."""
    texte = normalize(phrase)
    mots = texte.split()
    if not mots:
        return "pas_adresse", "vide"
    if "jarvis" in mots:
        return "adresse", "nom de Jarvis"
    if any(m in MOTS_COUPURE for m in mots):
        return "adresse", "mot d'arrêt"
    tiers = TIERS_EN_TETE.match(phrase)
    if tiers and normalize(tiers[1]) not in VERBES_ORDRE:
        return "pas_adresse", "prénom d'un tiers en tête"
    if all(m in REMPLISSAGE for m in mots):
        return "pas_adresse", "remplissage"
    debut = texte
    for politesse in POLITESSES:
        if debut.startswith(politesse + " "):
            debut = debut[len(politesse) + 1:]
    tete = debut.split()[:2]
    if tete and (tete[0] in VERBES_ORDRE or " ".join(tete) in VERBES_ORDRE):
        return "adresse", "ordre en tête"
    if fenetre_ouverte:
        return "adresse", "réponse à Jarvis"
    if len(mots) <= 2 or all(m in REPONSES | REMPLISSAGE for m in mots):
        return "pas_adresse", "trop court hors conversation"
    return "incertain", "sans indice"
