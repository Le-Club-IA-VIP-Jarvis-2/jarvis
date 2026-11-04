"""Faux serveur Gradium pour les tests : aucun crédit consommé.

Il imite la parole (speech/tts, du silence) et la session d'écoute (speech/asr) : « ready » après le réglage, un
« step » avec la probabilité de silence pour chaque trame de 80 ms, un « text »
pour une trame qui commence par WORD:<mot>, « flushed », « end_of_stream »,
et surtout la limite de durée : au bout de `limit` secondes, il envoie l'erreur
de Gradium (« Session exceeded maximum duration of 300 seconds ») et ferme en 1008.
"""

import asyncio
import base64
import json
import time

from aiohttp import WSCloseCode, web


def trame(mot: str | None = None, taille: int = 3840) -> bytes:
    """Une trame de 80 ms : du silence, ou un « mot » reconnu par le faux serveur."""
    debut = f"WORD:{mot}|".encode() if mot else b""
    return debut + b"\0" * (taille - len(debut))


class FauxGradium:
    def __init__(self, limit: float = 300.0):
        self.limit = limit
        self.sessions = 0
        self.ouvertes = 0
        self.max_simultanees = 0
        self.trames = 0
        self.mots: list[str] = []
        self.coupures_1008 = 0
        self.paroles: list[str] = []
        self._runner = None
        self.port = 0

    async def _asr(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self.sessions += 1
        self.ouvertes += 1
        self.max_simultanees = max(self.max_simultanees, self.ouvertes)
        debut = None

        async def limite():
            await asyncio.sleep(self.limit)
            self.coupures_1008 += 1
            await ws.send_json({"type": "error", "code": 1008,
                                "message": "Session exceeded maximum duration of 300 seconds"})
            await ws.close(code=WSCloseCode.POLICY_VIOLATION,
                           message=b"Session exceeded maximum duration of 300 seconds")

        minuteur = None
        try:
            async for msg in ws:
                data = json.loads(msg.data)
                kind = data.get("type")
                if kind == "setup":
                    debut = time.monotonic()
                    minuteur = asyncio.create_task(limite())
                    await ws.send_json({"type": "ready", "request_id": f"faux-{self.sessions}",
                                        "sample_rate": 24000})
                elif kind == "audio":
                    pcm = base64.b64decode(data["audio"])
                    self.trames += 1
                    parle = pcm.startswith(b"WORD:")
                    if parle:
                        mot = pcm[5:pcm.index(b"|")].decode()
                        self.mots.append(mot)
                        await ws.send_json({"type": "text", "text": mot, "start_s": 0})
                    p = 0.0 if parle else 0.99
                    await ws.send_json({"type": "step", "vad": [{"inactivity_prob": p}] * 3})
                elif kind == "flush":
                    await ws.send_json({"type": "flushed", "flush_id": data.get("flush_id")})
                elif kind == "end_of_stream":
                    await ws.send_json({"type": "end_of_stream"})
                    await ws.close()
        finally:
            self.ouvertes -= 1
            if minuteur:
                minuteur.cancel()
        return ws

    async def _tts(self, request):
        """Parole : 80 ms de silence par texte reçu, puis la fin du flux. Les textes sont gardés."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            data = json.loads(msg.data)
            kind = data.get("type")
            if kind == "setup":
                await ws.send_json({"type": "ready", "request_id": "faux-tts"})
            elif kind == "text" and data.get("text", "").strip() not in ("", "<flush>"):
                self.paroles.append(data["text"])
                await ws.send_json({"type": "audio", "audio": base64.b64encode(b"\0" * 3840).decode()})
            elif kind == "end_of_stream":
                await ws.send_json({"type": "end_of_stream"})
                await ws.close()
        return ws

    async def start(self, port: int = 0) -> str:
        app = web.Application()
        app.router.add_get("/api/speech/asr", self._asr)
        app.router.add_get("/api/speech/tts", self._tts)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", port)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{self.port}/api/"

    async def stop(self) -> None:
        if self._runner:
            await self._runner.cleanup()


if __name__ == "__main__":
    # Pour un essai de bout en bout sans crédit : GRADIUM_BASE_URL=http://127.0.0.1:<port>/api/
    import sys

    async def servir():
        faux = FauxGradium(limit=float(sys.argv[2]) if len(sys.argv) > 2 else 300.0)
        print("faux Gradium sur", await faux.start(int(sys.argv[1]) if len(sys.argv) > 1 else 8806), flush=True)
        while True:
            await asyncio.sleep(5)
            if faux.paroles:
                print("PAROLE :", " ".join(faux.paroles), flush=True)
                faux.paroles.clear()

    asyncio.run(servir())
