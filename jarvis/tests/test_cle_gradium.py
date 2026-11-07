"""Clé Gradium des paramètres : elle remplace celle du .env pour cette page seulement.

Vrai serveur uvicorn en local, sans micro ni Gradium (aucun crédit).
"""

import asyncio
import importlib
import json
import socket
import types

import pytest
import uvicorn
import websockets


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def main(monkeypatch):
    import main as m
    m = importlib.reload(m)
    monkeypatch.setattr(m, "GRADIUM_API_KEY", "cle-du-env")
    monkeypatch.setattr(m.HUB, "agent", types.SimpleNamespace(busy=False))
    monkeypatch.setattr(m.HUB, "session", None)
    m.cles_utilisees = []

    class ClientNote:
        """Note la clé reçue, sans appeler Gradium."""
        def __init__(self, base_url, api_key):
            m.cles_utilisees.append(api_key)

    monkeypatch.setattr(m.gradium.client, "GradiumClient", ClientNote)
    monkeypatch.setattr(m, "Listener", lambda *a, **k: None)
    monkeypatch.setattr(m, "Speaker", lambda *a, **k: None)

    class SessionMuette(m.VoiceSession):
        async def run(self):
            while (await self.ws.receive())["type"] != "websocket.disconnect":
                pass

    monkeypatch.setattr(m, "VoiceSession", SessionMuette)
    return m


def test_forme_de_la_cle(main):
    assert main.cle_gradium({}) is None
    assert main.cle_gradium({"gradium_key": None}) is None
    assert main.cle_gradium({"gradium_key": "  "}) is None
    assert main.cle_gradium({"gradium_key": " gsk_abc.DEF-123 "}) == "gsk_abc.DEF-123"
    for mauvaise in ("court", "avec espace dedans", "a" * 201, 12345678, ["gsk_abcdefgh"]):
        with pytest.raises(ValueError):
            main.cle_gradium({"gradium_key": mauvaise})


async def demarrer(main, start: dict) -> tuple[dict, object]:
    """Ouvre une page avec ce message de départ : premier message reçu, et la session."""
    port = port_libre()
    main.PORT = port  # l'origine autorisée suit le port
    serveur = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                            log_level="warning", lifespan="off"))
    tache = asyncio.create_task(serveur.serve())
    while not serveur.started:
        await asyncio.sleep(0.05)
    try:
        ws = await websockets.connect(f"ws://127.0.0.1:{port}/ws", origin=f"http://127.0.0.1:{port}")
        await ws.send(json.dumps({"type": "start", **start}))
        premier = json.loads(await ws.recv())
        session = main.HUB.session
        await ws.close()
        return premier, session
    finally:
        serveur.should_exit = True
        await tache


def test_cle_des_parametres_utilisee(main):
    premier, session = asyncio.run(demarrer(main, {"gradium_key": "gsk_cle_de_muriel"}))
    assert premier["type"] == "hello"
    assert main.cles_utilisees == ["gsk_cle_de_muriel"]
    assert session.cle_perso


def test_sans_cle_des_parametres_celle_du_env(main):
    premier, session = asyncio.run(demarrer(main, {"gradium_key": None}))
    assert premier["type"] == "hello"
    assert main.cles_utilisees == ["cle-du-env"]
    assert not session.cle_perso


def test_cle_invalide_refusee_sans_la_repeter(main):
    premier, _ = asyncio.run(demarrer(main, {"gradium_key": "pas une clé !"}))
    assert premier["type"] == "error" and "invalide" in premier["message"]
    assert "pas une clé" not in premier["message"]
    assert main.cles_utilisees == []


def test_cle_des_parametres_suffit_sans_env(main, monkeypatch):
    monkeypatch.setattr(main, "GRADIUM_API_KEY", "")
    premier, _ = asyncio.run(demarrer(main, {"gradium_key": "gsk_cle_de_muriel"}))
    assert premier["type"] == "hello"
    assert main.cles_utilisees == ["gsk_cle_de_muriel"]


async def verifier(main, corps: dict, origine: str | None = "page") -> tuple[int, dict | None]:
    """POST /api/cle-gradium sur un vrai serveur : statut HTTP et réponse JSON."""
    import urllib.error
    import urllib.request
    port = port_libre()
    main.PORT = port
    serveur = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                            log_level="warning", lifespan="off"))
    tache = asyncio.create_task(serveur.serve())
    while not serveur.started:
        await asyncio.sleep(0.05)
    entetes = {"Content-Type": "application/json"}
    if origine:
        entetes["Origin"] = f"http://127.0.0.1:{port}" if origine == "page" else origine
    requete = urllib.request.Request(f"http://127.0.0.1:{port}/api/cle-gradium", method="POST",
                                     data=json.dumps(corps).encode(), headers=entetes)

    def envoyer():
        try:
            with urllib.request.urlopen(requete, timeout=5) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as exc:
            return exc.code, None
    try:
        return await asyncio.to_thread(envoyer)
    finally:
        serveur.should_exit = True
        await tache


def gradium_repond(main, monkeypatch, reponse):
    """Remplace l'appel des crédits : un dict pour une réponse, une exception sinon."""
    class Client:
        def __init__(self, base_url, api_key):
            main.cles_utilisees.append(api_key)

        async def credits(self):
            if isinstance(reponse, Exception):
                raise reponse
            return reponse

    monkeypatch.setattr(main.gradium.client, "GradiumClient", Client)


def refus_http(statut: int):
    import aiohttp
    return aiohttp.ClientResponseError(None, (), status=statut, message="Invalid or expired API key")


def test_verification_cle_acceptee(main, monkeypatch):
    gradium_repond(main, monkeypatch, {"remaining_credits": 285697, "allocated_credits": 295000})
    statut, r = asyncio.run(verifier(main, {"gradium_key": "gsk_cle_de_muriel"}))
    assert statut == 200 and r == {"ok": True, "restants": 285697}
    assert main.cles_utilisees == ["gsk_cle_de_muriel"]


def test_verification_cle_refusee_par_gradium(main, monkeypatch):
    gradium_repond(main, monkeypatch, refus_http(401))
    _, r = asyncio.run(verifier(main, {"gradium_key": "nimportequoi123"}))
    assert r["ok"] is False and "refuse" in r["raison"]


def test_verification_cle_sans_credits(main, monkeypatch):
    gradium_repond(main, monkeypatch, {"remaining_credits": 0})
    _, r = asyncio.run(verifier(main, {"gradium_key": "gsk_cle_vide_12"}))
    assert r["ok"] is False and "plus de crédits" in r["raison"]


def test_verification_forme_impossible_sans_appel(main, monkeypatch):
    gradium_repond(main, monkeypatch, {"remaining_credits": 10})
    _, r = asyncio.run(verifier(main, {"gradium_key": "pas une clé"}))
    assert r["ok"] is False
    assert main.cles_utilisees == []


def test_verification_refusee_depuis_un_autre_site(main, monkeypatch):
    gradium_repond(main, monkeypatch, {"remaining_credits": 10})
    statut, _ = asyncio.run(verifier(main, {"gradium_key": "gsk_cle_de_muriel"}, origine="https://evil.example"))
    assert statut == 403
    assert main.cles_utilisees == []


def test_erreur_gradium_signale_la_cle_des_parametres(main):
    envoyes = []
    session = main.VoiceSession.__new__(main.VoiceSession)
    session.cle_perso = True

    async def noter(payload):
        envoyes.append(payload)

    session.send_json = noter
    asyncio.run(session.on_error("Voix Gradium : 402 Payment Required"))
    assert "clé Gradium des paramètres" in envoyes[0]["message"]
