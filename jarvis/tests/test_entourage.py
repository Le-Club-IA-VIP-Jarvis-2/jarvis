"""Règle d'envoi : seul ou avec du monde, fenêtre de conversation, Jarvis qui parle."""

import asyncio
import time

import pytest

from adresse import FENETRE_CONVERSATION_S
from test_anti_echo import Speaker, dire, jarvis  # noqa: F401  (fixture)
from test_robustesse_agent import session  # noqa: F401  (fixture)

INCERTAINE = ("nouvelle", "estimation", "pour", "une", "maison", "à", "Colmar")


def ignorees(page):
    return [p["text"] for p in page if p["type"] == "ignoree"]


def test_incertaine_avec_du_monde_ignoree(jarvis):  # noqa: F811
    s, envoyes, page = jarvis
    dire(s, *INCERTAINE)                       # Jarvis muet depuis longtemps
    assert envoyes == []
    assert ignorees(page) == [" ".join(INCERTAINE)]


def test_incertaine_seul_envoyee(jarvis):  # noqa: F811
    s, envoyes, page = jarvis
    s.entourage = "seul"
    dire(s, *INCERTAINE)
    assert envoyes == [" ".join(INCERTAINE)] and ignorees(page) == []


@pytest.mark.parametrize("entourage", ["seul", "monde"])
def test_pas_adressee_jamais_envoyee(jarvis, entourage):  # noqa: F811
    s, envoyes, page = jarvis
    s.entourage = entourage
    dire(s, "Muriel,", "tu", "as", "vu", "le", "dossier")
    assert envoyes == [] and len(ignorees(page)) == 1


@pytest.mark.parametrize("entourage", ["seul", "monde"])
def test_fenetre_de_conversation(jarvis, entourage):  # noqa: F811
    s, envoyes, page = jarvis
    s.entourage = entourage
    s.playback_end = time.monotonic() - (FENETRE_CONVERSATION_S - 1)
    dire(s, *INCERTAINE)
    assert envoyes == [" ".join(INCERTAINE)]


def test_apres_la_fenetre_regle_du_mode(jarvis):  # noqa: F811
    s, envoyes, page = jarvis
    s.playback_end = time.monotonic() - (FENETRE_CONVERSATION_S + 0.1)
    dire(s, *INCERTAINE)
    assert envoyes == []


@pytest.mark.parametrize("entourage", ["seul", "monde"])
def test_jarvis_parle_volume_baisse_rien_envoye(jarvis, entourage):  # noqa: F811
    s, envoyes, page = jarvis
    s.entourage = entourage
    s.playback_end = time.monotonic() + 5
    dire(s, *INCERTAINE)
    assert envoyes == [] and s.speaker.coupe == 0
    volumes = [p["bas"] for p in page if p["type"] == "volume"]
    assert volumes == [True, False]


def test_echo_ne_baisse_pas_le_volume(jarvis):  # noqa: F811
    s, _, page = jarvis
    s.playback_end = time.monotonic() + 5
    dire(s, "mandat", "Keller", "à", "Colmar", "est", "signé")
    assert not [p for p in page if p["type"] == "volume"]


def test_valeur_du_mode(jarvis):  # noqa: F811
    s, envoyes, _ = jarvis
    import main
    assert main.entourage_valide(None) == "monde"
    assert main.entourage_valide("n'importe") == "monde"
    asyncio.run(s.on_command({"type": "entourage", "valeur": "seul"}))
    dire(s, *INCERTAINE)
    assert envoyes == [" ".join(INCERTAINE)]


def test_texte_tape_toujours_envoye(jarvis):  # noqa: F811
    s, envoyes, _ = jarvis
    asyncio.run(s.on_command({"type": "say", "text": " ".join(INCERTAINE)}))
    assert envoyes == [" ".join(INCERTAINE)]
