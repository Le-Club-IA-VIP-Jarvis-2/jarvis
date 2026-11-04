"""Page unique : une nouvelle page ne coupe pas en silence la page active.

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
    monkeypatch.setattr(m, "GRADIUM_API_KEY", "faux")
    monkeypatch.setattr(m.HUB, "agent", types.SimpleNamespace(busy=False))
    monkeypatch.setattr(m.HUB, "session", None)

    class SessionMuette(m.VoiceSession):
        """Ni micro ni Gradium : la page reste juste connectée."""
        async def run(self):
            while (await self.ws.receive())["type"] != "websocket.disconnect":
                pass

    monkeypatch.setattr(m, "VoiceSession", SessionMuette)
    return m


async def scenario(main):
    port = port_libre()
    main.PORT = port
    serveur = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                            log_level="warning", lifespan="off"))
    tache = asyncio.create_task(serveur.serve())
    while not serveur.started:
        await asyncio.sleep(0.05)
    url, origine = f"ws://127.0.0.1:{port}/ws", f"http://127.0.0.1:{port}"

    async def ouvrir(takeover=False):
        ws = await websockets.connect(url, origin=origine)
        await ws.send(json.dumps({"type": "start", "takeover": takeover}))
        return ws

    try:
        a = await ouvrir()
        assert json.loads(await a.recv())["type"] == "hello"
        page_a = main.HUB.session

        # Une 2e page sans clic : refusée (4001), la 1re n'est pas coupée.
        b = await ouvrir()
        with pytest.raises(websockets.ConnectionClosed) as refus:
            await b.recv()
        assert refus.value.rcvd.code == 4001
        assert main.HUB.session is page_a
        await a.ping()  # toujours vivante

        # Clic sur « Reprendre ici » : la nouvelle page prend la main, l'ancienne le sait (4000).
        c = await ouvrir(takeover=True)
        assert json.loads(await c.recv())["type"] == "hello"
        with pytest.raises(websockets.ConnectionClosed) as coupe:
            await a.recv()
        assert coupe.value.rcvd.code == 4000
        assert "repris" in coupe.value.rcvd.reason
        assert main.HUB.session is not page_a
        await c.close()
    finally:
        serveur.should_exit = True
        await tache


def test_nouvelle_page_refusee_puis_reprise(main):
    asyncio.run(scenario(main))


def test_accueil_sans_carte_rejouee(main):
    """Une page qui arrive s'ouvre sur l'accueil : la dernière carte n'est pas rejouée.
    Seule la page qui l'affiche déjà (elle passe du texte à la voix) la garde."""
    async def essai():
        port = port_libre()
        main.PORT = port
        serveur = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port,
                                                log_level="warning", lifespan="off"))
        tache = asyncio.create_task(serveur.serve())
        while not serveur.started:
            await asyncio.sleep(0.05)
        url, origine = f"ws://127.0.0.1:{port}/ws", f"http://127.0.0.1:{port}"
        carte = {"url": "cartes/acquereurs/cartes/x.html?v=1", "chemin": "acquereurs/cartes/x.html"}
        try:
            main.HUB.carte = dict(carte)
            ws = await websockets.connect(url, origin=origine)
            await ws.send(json.dumps({"type": "start", "carte": carte["chemin"]}))
            hello = json.loads(await ws.recv())
            assert "carte" not in hello and main.HUB.carte == carte      # la même page garde sa carte
            await ws.close()
            while main.HUB.session is not None:
                await asyncio.sleep(0.05)
            ws = await websockets.connect(url, origin=origine)
            await ws.send(json.dumps({"type": "start"}))
            assert "carte" not in json.loads(await ws.recv())
            assert main.HUB.carte is None                                # une nouvelle page : l'accueil
            await ws.close()
        finally:
            serveur.should_exit = True
            await tache
    asyncio.run(essai())
