"""Anti-écho : sans casque, Jarvis ne se coupe plus et ne se répond plus à lui-même."""

import asyncio
import logging
import time

import pytest

from adresse import coupe_jarvis, est_echo
from test_robustesse_agent import FauxSpeaker, session  # noqa: F401  (fixture)

DIT = "Le mandat Keller à Colmar est signé depuis mardi, je prépare la carte."


# -- règles seules

def test_echo_exact_pendant_la_lecture():
    assert est_echo("mandat Keller à Colmar est signé", DIT, pendant_lecture=True)


def test_paires_dans_un_autre_ordre_pas_un_echo():
    assert not est_echo("Colmar signé Keller mandat", DIT, pendant_lecture=True)


def test_phrase_courte_apres_la_lecture_jamais_rejetee():
    assert not est_echo("mandat Keller", DIT, pendant_lecture=False)
    assert est_echo("mandat Keller", DIT, pendant_lecture=True)   # suite exacte pendant la lecture
    assert not est_echo("Keller mandat", DIT, pendant_lecture=True)


def test_coupure():
    assert coupe_jarvis("stop", DIT, haut_parleur=True)
    assert coupe_jarvis("Jarvis attends", DIT, haut_parleur=True)
    assert not coupe_jarvis("Jarvis", "Ici Jarvis, je t'écoute.", haut_parleur=True)  # sa propre voix
    assert not coupe_jarvis("non mais la maison de Muriel", DIT, haut_parleur=True)
    assert coupe_jarvis("non mais la maison de Muriel", DIT, haut_parleur=False)       # casque : 3 mots nouveaux
    assert not coupe_jarvis("mandat Keller Colmar", DIT, haut_parleur=False)          # que des mots de Jarvis


# -- dans la session vocale

class Speaker(FauxSpeaker):
    def __init__(self, dit):
        super().__init__()
        self.texte = dit
        self.coupe = 0

    def dit_recemment(self, secondes=15.0):
        return self.texte

    async def cancel(self):
        self.coupe += 1


@pytest.fixture
def jarvis(session, monkeypatch, tmp_path):  # noqa: F811
    m, s = session
    s.speaker = Speaker(DIT)
    s.anticipe = m.Anticipateur(tmp_path)  # aucun client connu : pas de carte préparée
    envoyes, page = [], []

    class Agent:
        busy = False

        async def send(self, phrase):
            envoyes.append(phrase)

    monkeypatch.setattr(m.HUB, "agent", Agent())

    async def noter(payload):
        page.append(payload)

    s.send_json = noter
    return s, envoyes, page


def dire(s, *mots):
    async def scenario():
        for mot in mots:
            await s.on_user_text(mot)
        await s.on_voice_turn(" ".join(mots))
    asyncio.run(scenario())


def test_echo_jete_sans_bruit(jarvis, caplog):
    s, envoyes, page = jarvis
    caplog.set_level(logging.INFO)
    s.playback_end = time.monotonic() + 5          # Jarvis parle
    dire(s, "mandat", "Keller", "à", "Colmar", "est", "signé")
    assert envoyes == [] and page == [] and s.speaker.coupe == 0
    assert not any("Keller" in r.getMessage() for r in caplog.records if r.levelno >= logging.INFO)


def test_echo_pendant_la_traine(jarvis):
    s, envoyes, page = jarvis
    s.playback_end = time.monotonic() - 0.3        # fini il y a 300 ms
    dire(s, "je", "prépare", "la", "carte")
    assert envoyes == [] and page == []


def test_stop_coupe_jarvis(jarvis):
    s, _, page = jarvis
    s.playback_end = time.monotonic() + 5
    asyncio.run(s.on_user_text("stop"))
    assert s.speaker.coupe == 1 and {"type": "clear_audio"} in page


def test_jarvis_dit_son_nom_ne_se_coupe_pas(jarvis):
    s, _, _ = jarvis
    s.speaker.texte = "Ici Jarvis, je regarde."
    s.playback_end = time.monotonic() + 5
    asyncio.run(s.on_user_text("Jarvis"))
    assert s.speaker.coupe == 0


def test_casque_trois_mots_nouveaux_coupent(jarvis):
    s, _, _ = jarvis
    s.haut_parleur = False
    s.playback_end = time.monotonic() + 5
    for mot in ("non", "mais", "la", "maison", "Muriel"):
        asyncio.run(s.on_user_text(mot))
    assert s.speaker.coupe == 1


def test_haut_parleur_pas_de_coupure_sans_stop(jarvis):
    s, _, _ = jarvis
    s.playback_end = time.monotonic() + 5
    for mot in ("non", "mais", "la", "maison", "Muriel"):
        asyncio.run(s.on_user_text(mot))
    assert s.speaker.coupe == 0


def test_vraie_phrase_apres_la_lecture_envoyee(jarvis):
    s, envoyes, page = jarvis
    s.playback_end = time.monotonic() - 5
    dire(s, "mandat", "Keller")
    assert envoyes == ["mandat Keller"]
    assert [p["text"] for p in page if p["type"] == "transcript"] == ["mandat", "Keller"]


def test_vraie_phrase_pendant_la_lecture_affichee_a_la_fin(jarvis):
    s, envoyes, page = jarvis
    s.playback_end = time.monotonic() + 5
    dire(s, "affiche", "Colmar", "signé")
    assert envoyes == ["affiche Colmar signé"]
    assert [p["text"] for p in page if p["type"] == "transcript"] == ["affiche Colmar signé"]


def test_etat_reel_de_la_lecture(jarvis):
    s, _, _ = jarvis

    async def scenario():
        await s.on_command({"type": "lecture", "en_cours": True, "phase": "voice"})
        assert s.speaking
        await s.on_command({"type": "lecture", "en_cours": False, "phase": None})
        assert not s.speaking and s.pres_de_lecture()   # traîne de 800 ms

    asyncio.run(scenario())
