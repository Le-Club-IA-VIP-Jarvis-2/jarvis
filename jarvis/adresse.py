"""D'où vient ce que le micro entend : de la voix de Jarvis (l'écho, sans casque) ou de toi.

Règles pures, sans modèle ni réseau, testées seules (tests/test_anti_echo.py).
"""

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
