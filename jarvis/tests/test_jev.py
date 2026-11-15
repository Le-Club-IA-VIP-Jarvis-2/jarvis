"""Jev derrière un drapeau, testé avec un faux Jev local : aucun appel réel, aucune clé réelle.

Fiches fictives dans un dossier temporaire : aucune donnée réelle.
"""

import asyncio
import json
import logging
import time

import pytest
from aiohttp import web

import jev as jev_mod
import jev_comparer
from anticipation import Anticipateur, Index
from jev import Jev, depuis_env, masquer
from test_anti_echo import Speaker
from test_anticipation import ecrire_fiche, ws  # noqa: F401  (fixture)
from test_robustesse_agent import session  # noqa: F401  (fixture)

CLE = "cle-de-test-0123456789"


class FauxJev:
    """POST /v1/systemone : réponse, statut et délai réglables ; les corps reçus sont gardés."""

    def __init__(self):
        self.reponses = {"adresse": ("adresse", 0.9), "intention": ("afficher_mandat", 0.9)}
        self.statut = 200
        self.delai = 0.0
        self.brut: str | None = None
        self.corps: list[dict] = []
        self.entetes: list[str] = []
        self._runner = None

    async def _repondre(self, request):
        self.corps.append(await request.json())
        self.entetes.append(request.headers.get("Authorization", ""))
        await asyncio.sleep(self.delai)
        if self.brut is not None:
            return web.Response(text=self.brut, status=self.statut)
        if self.statut != 200:
            return web.json_response({"error": "non"}, status=self.statut)
        question = next(iter(self.corps[-1]["questions"]))
        choix, confiance = self.reponses[question]
        return web.json_response({"answers": {question: {"choice": choix, "confidence": confiance,
                                                         "probabilities": {choix: confiance}}},
                                  "usage": {"input_tokens": 120}})

    async def start(self) -> str:
        app = web.Application()
        app.router.add_post("/v1/systemone", self._repondre)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        return f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}/v1/systemone"

    async def stop(self):
        await self._runner.cleanup()


def avec_faux_jev(regler, scenario, m=None):
    """Lance le faux Jev, branche un client dessus (dans main si m est donné), joue le scénario."""
    faux = FauxJev()
    regler(faux)

    async def tout():
        url = await faux.start()
        client = Jev(CLE, url=url)
        if m is not None:
            m.JEV = client
        try:
            return await scenario(client)
        finally:
            await client.close()
            await faux.stop()

    return faux, asyncio.run(tout())


# -- le client seul

def test_drapeau_et_cle(caplog):
    caplog.set_level(logging.INFO)
    assert depuis_env({}) is None
    assert depuis_env({"JEV_ACTIF": "false", "TYPESAFE_API_KEY": CLE}) is None
    assert depuis_env({"JEV_ACTIF": "true"}) is None
    assert "TYPESAFE_API_KEY est vide" in caplog.text
    client = depuis_env({"JEV_ACTIF": "true", "TYPESAFE_API_KEY": CLE})
    assert isinstance(client, Jev) and CLE not in repr(client)


def test_reponse_lue():
    faux, avis = avec_faux_jev(lambda f: None, lambda c: c.trier("[NOM] est là"))
    assert avis == ("adresse", 0.9)
    assert faux.entetes == [f"Bearer {CLE}"]
    corps = faux.corps[0]
    assert corps["model"] == "jev-latest" and set(corps["questions"]["adresse"]["criteria"]) == set(jev_mod.TRI)
    assert CLE not in json.dumps(corps)


def test_delai_depasse_repli_rapide():
    def regler(f):
        f.delai = 0.6

    async def scenario(c):
        debut = time.monotonic()
        avis = await c.trier("bonjour")
        return avis, time.monotonic() - debut

    _, (avis, duree) = avec_faux_jev(regler, scenario)
    assert avis is None and duree < 0.45


@pytest.mark.parametrize("statut,brut,reponse", [
    (401, None, None), (429, None, None), (500, None, None),
    (200, "pas du json", None),
    (200, None, ("supprimer_tout", 0.99)),     # option hors liste
    (200, None, ("adresse", 7)),               # confiance impossible
])
def test_erreurs_repli(statut, brut, reponse, caplog):
    caplog.set_level(logging.DEBUG)

    def regler(f):
        f.statut, f.brut = statut, brut
        if reponse:
            f.reponses["adresse"] = reponse

    _, avis = avec_faux_jev(regler, lambda c: c.trier("bonjour"))
    assert avis is None
    assert CLE not in caplog.text


def test_masquage(ws):  # noqa: F811
    entites = Index(ws).entites()
    assert masquer("affiche le mandat 2 de Paul Durand à Colmar", entites) == \
        "affiche le mandat [NUMERO] de [NOM] [NOM] à [VILLE]"
    assert masquer("le mandat numéro deux", entites) == "le mandat numéro [NUMERO]"


# -- dans la session

@pytest.fixture
def jarvis(session, monkeypatch, ws):  # noqa: F811
    m, s = session
    s.speaker = Speaker("")
    s.anticipe = Anticipateur(ws)
    envoyes, page, affichages = [], [], []

    async def rendre(entite, sortie):
        (ws / sortie).parent.mkdir(exist_ok=True)
        (ws / sortie).write_text(f"<p>{entite.titre}</p>", "utf-8")
        return True

    monkeypatch.setattr(s.anticipe, "_rendre", rendre)

    class Agent:
        busy = False

        async def send(self, phrase):
            envoyes.append(phrase)

    async def check_cartes():
        affichages.append(True)

    async def noter(payload):
        page.append(payload)

    monkeypatch.setattr(m.HUB, "agent", Agent())
    monkeypatch.setattr(m.HUB, "_check_cartes", check_cartes)
    s.send_json = noter
    return m, s, ws, envoyes, page, affichages


def voix(s, phrase):
    async def scenario(_client):
        for mot in phrase.split():
            await s.on_user_text(mot)
        await s.on_voice_turn(phrase)
    return scenario


def cartes(ws):  # noqa: F811
    return sorted(p.relative_to(ws).as_posix() for p in ws.glob("*/cartes/*"))


def test_drapeau_eteint_comportement_inchange(jarvis):
    m, s, ws, envoyes, _, affichages = jarvis  # noqa: F811
    assert m.JEV is None                       # pas de JEV_ACTIF dans l'environnement des tests
    asyncio.run(voix(s, "affiche le mandat de monsieur Durand")(None))
    assert envoyes == ["affiche le mandat de monsieur Durand"] and affichages == []


def test_regles_sures_aucun_appel(jarvis):
    m, s, *_ = jarvis
    faux, _ = avec_faux_jev(lambda f: None, voix(s, "Muriel, tu as vu le dossier"), m)
    assert faux.corps == []
    faux, _ = avec_faux_jev(lambda f: None, voix(s, "affiche la météo de demain"), m)
    assert faux.corps == []                    # adressée, et rien d'affichable : pas d'attente de Jev


INCERTAINE = "nouvelle estimation pour une maison à Colmar"


@pytest.mark.parametrize("confiance,envoyee", [(0.9, True), (0.4, False)])
def test_incertaine_tranchee_par_jev(jarvis, confiance, envoyee):
    m, s, _, envoyes, page, _ = jarvis

    def regler(f):
        f.reponses["adresse"] = ("adresse", confiance)
        f.reponses["intention"] = ("autre", 0.9)

    faux, _ = avec_faux_jev(regler, voix(s, INCERTAINE), m)
    assert faux.corps[0]["state"].endswith("« nouvelle estimation pour une maison à [VILLE] »")
    assert envoyes == ([INCERTAINE] if envoyee else [])
    assert bool([p for p in page if p["type"] == "ignoree"]) is not envoyee


def test_chemin_rapide_sans_agent(jarvis):
    m, s, ws, envoyes, page, affichages = jarvis  # noqa: F811
    faux, _ = avec_faux_jev(lambda f: None, voix(s, "affiche le mandat de monsieur Durand"), m)
    assert envoyes == [] and affichages == [True]
    assert cartes(ws) == ["lecture_mandats/cartes/mandats.html"]
    assert [p["text"] for p in page if p["type"] == "dit"] == ["Voici le mandat de Durand."]
    assert s.speaker.dit == ["Voici le mandat de Durand."]
    assert "Durand" not in json.dumps(faux.corps)     # le nom vient de l'index, jamais envoyé
    # L'agent l'apprend au tour suivant.
    asyncio.run(s.on_user_turn("merci", rapide=False))
    assert envoyes[0].startswith("[Note de Jarvis : la carte « Mandat n° 2 · Durand, Colmar »")
    assert envoyes[0].endswith("\n\nmerci")


def test_liste_des_mandats(jarvis):
    m, s, ws, envoyes, _, _ = jarvis  # noqa: F811

    def regler(f):
        f.reponses["intention"] = ("liste_mandats", 0.95)

    avec_faux_jev(regler, lambda c: s.on_command({"type": "say", "text": "montre tous les mandats"}), m)
    assert envoyes == [] and cartes(ws) == ["lecture_mandats/cartes/mandats.html"]
    assert (ws / "lecture_mandats/cartes/mandats.html").read_text("utf-8") == "<p>Tous les mandats</p>"


@pytest.mark.parametrize("phrase,reponse", [
    ("affiche le dossier de Paul Durand", ("afficher_mandat", 0.9)),    # deux fiches Durand : ambigu
    ("affiche le mandat de monsieur Durand", ("afficher_mandat", 0.7)),  # confiance trop basse
    ("affiche le mandat de monsieur Durand", ("autre", 0.99)),
    ("affiche le mandat de monsieur Durand", ("afficher_estimation", 0.9)),  # pas le type de la fiche
    ("affiche le mandat de monsieur Durand", ("envoyer_mail", 0.99)),    # intention inconnue
])
def test_sinon_tour_d_agent(jarvis, phrase, reponse):
    m, s, ws, envoyes, _, affichages = jarvis  # noqa: F811

    def regler(f):
        f.reponses["intention"] = reponse

    avec_faux_jev(regler, voix(s, phrase), m)
    assert envoyes == [phrase] and affichages == [] and cartes(ws) == []


def test_agent_occupe(jarvis):
    m, s, ws, envoyes, _, _ = jarvis  # noqa: F811
    m.HUB.agent.busy = True
    faux, _ = avec_faux_jev(lambda f: None, voix(s, "affiche le mandat de monsieur Durand"), m)
    assert faux.corps == [] and envoyes == ["affiche le mandat de monsieur Durand"]


def test_clic_de_carte_jamais_par_jev(jarvis):
    m, s, _, envoyes, _, _ = jarvis
    faux, _ = avec_faux_jev(lambda f: None, lambda c: s.on_user_turn("affiche le mandat de monsieur Durand",
                                                                      rapide=False), m)
    assert faux.corps == [] and len(envoyes) == 1


def test_journaux_sans_cle_ni_texte(jarvis, caplog):
    m, s, *_ = jarvis
    caplog.set_level(logging.INFO)
    avec_faux_jev(lambda f: None, voix(s, "affiche le mandat de monsieur Durand"), m)
    avec_faux_jev(lambda f: setattr(f, "statut", 401), voix(s, INCERTAINE), m)
    assert CLE not in caplog.text
    assert "Durand" not in caplog.text and "Colmar" not in caplog.text


def test_rien_hors_des_cartes_et_de_anticipe(jarvis):
    m, s, ws, *_ = jarvis  # noqa: F811
    avant = {p.relative_to(ws).as_posix() for p in ws.rglob("*")}
    avec_faux_jev(lambda f: None, voix(s, "affiche le mandat de monsieur Durand"), m)
    nouveaux = {p.relative_to(ws).as_posix() for p in ws.rglob("*")} - avant
    assert nouveaux and all(n.startswith((".anticipe", "lecture_mandats")) for n in nouveaux)


# -- la comparaison

def test_comparaison_avec_le_faux_jev(ws):  # noqa: F811
    corpus = [
        {"phrase": "affiche le mandat de monsieur Durand", "adresse": True, "intention": "afficher_mandat"},
        {"phrase": "Muriel, tu as vu le dossier", "adresse": False},
        {"phrase": INCERTAINE, "adresse": True, "intention": "autre"},
    ]
    faux, tableau = avec_faux_jev(
        lambda f: None, lambda c: jev_comparer.comparer(corpus, c, Index(ws).entites(), 120))
    assert "| Règles locales | 2/3" in tableau            # l'incertaine n'est pas envoyée
    assert "| Règles, puis Jev si incertain | 3/3" in tableau
    assert "| Jev | 1/2" in tableau
    assert "Durand" not in json.dumps(faux.corps)
