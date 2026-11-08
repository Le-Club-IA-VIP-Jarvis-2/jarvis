"""La voix de Jarvis : écoute (STT) et parole (TTS) avec Gradium.

- Listener : envoie le micro à Gradium, reçoit le texte, et détecte la fin
  de ta phrase grâce au VAD sémantique de Gradium (probabilité que tu aies
  fini de parler, calculée toutes les 80 ms).
- Speaker : reçoit le texte de l'agent au fil de l'eau et le transforme en
  audio, en streaming. Peut être coupé net (quand tu interromps Jarvis).

Doc : https://docs.gradium.ai/guides/recipes/turn-taking
      https://docs.gradium.ai/guides/recipes/llm-to-tts
"""

import asyncio
import collections
import contextlib
import logging
import re
import time
from typing import Awaitable, Callable

import gradium

from latence import CHRONO

log = logging.getLogger("jarvis.voice")

SAMPLE_RATE = 24000          # micro et haut-parleur : PCM 16 bits mono 24 kHz
CHUNK_BYTES = 1920 * 2       # Gradium travaille par trames de 80 ms


class Listener:
    """Écoute en continu. Appelle on_text à chaque bout de phrase reconnu,
    puis on_turn avec la phrase complète quand tu as fini de parler.

    Gradium ferme une session STT au bout de 300 secondes (code 1008,
    « Session exceeded maximum duration »). Pour que la voix ne se coupe pas,
    le Listener ouvre une nouvelle session AVANT la limite (rotate_after,
    270 s par défaut), de préférence pendant un silence, au plus tard
    rotate_grace secondes après. La nouvelle session est prête avant que
    l'ancienne ne soit fermée : l'audio passe de l'une à l'autre sans trou,
    et les derniers mots de l'ancienne arrivent encore dans la même phrase.
    Une fermeture inattendue est rouverte tout de suite, sans perdre l'audio
    en attente ni les mots déjà reconnus.
    """

    def __init__(
        self,
        client: gradium.client.GradiumClient,
        language: str,
        on_text: Callable[[str], Awaitable[None]],
        on_turn: Callable[[str], Awaitable[None]],
        on_error: Callable[[str], Awaitable[None]],
        end_of_turn: float = 0.8,
        keywords: list[str] | None = None,
        horizon: int = 2,
        rotate_after: float = 270.0,
        rotate_grace: float = 20.0,
    ):
        self.client = client
        self.language = language
        self.on_text, self.on_turn, self.on_error = on_text, on_turn, on_error
        # Seuil sur la probabilité de silence pendant les prochaines secondes.
        # Plus haut = Jarvis attend plus longtemps avant de répondre.
        self.end_of_turn = end_of_turn
        # Durée de ce silence : 0 = 0,5 s, 1 = 1 s, 2 = 2 s, 3 = 3 s.
        self.horizon = horizon
        self.keywords = keywords or []
        self.rotate_after = rotate_after
        self.rotate_grace = rotate_grace
        self.audio: asyncio.Queue[bytes] = asyncio.Queue(maxsize=200)
        self._task: asyncio.Task | None = None
        # État de la phrase en cours, partagé entre deux sessions qui se relaient.
        self._buf = b""
        self._words: list[str] = []
        self._quiet = 0
        self._flush_id = 0
        self._flush_owner = None     # session qui attend son « flushed »
        # Compteurs, pour les journaux et les tests.
        self.sessions_opened = 0
        self.rotations = 0
        self.unexpected_closes = 0

    def start(self) -> None:
        self._task = asyncio.create_task(self._run_forever())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    def feed(self, pcm: bytes) -> None:
        try:
            self.audio.put_nowait(pcm)
        except asyncio.QueueFull:
            pass  # réseau lent : on perd un bout d'audio plutôt que de bloquer

    # -- sessions

    async def _open(self):
        """Ouvre une session STT prête à recevoir l'audio : (contexte, stt)."""
        config = {"language": self.language, "delay_in_frames": 7}  # le minimum, soit 560 ms
        if self.keywords:
            config["keywords"] = {"words": self.keywords, "boost": 3}
        cm = self.client.stt_realtime(model_name="default", input_format="pcm",
                                      json_config=config, wait_for_ready_on_start=True)
        stt = await cm.__aenter__()
        self.sessions_opened += 1
        log.info("STT : session %d ouverte", self.sessions_opened)
        return cm, stt

    @staticmethod
    async def _close(session) -> None:
        if session:
            with contextlib.suppress(Exception):
                await session[0].__aexit__(None, None, None)

    async def _run_forever(self) -> None:
        nxt, failures = None, 0
        try:
            while True:
                try:
                    cur, nxt = nxt or await self._open(), None
                    failures = 0
                    nxt = await self._serve(cur)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    nxt = None
                    if "maximum duration" in str(exc):
                        # La limite des 300 s, atteinte malgré tout : on rouvre aussitôt.
                        log.info("STT : limite de durée atteinte, réouverture")
                        continue
                    failures += 1
                    log.warning("STT : %s", exc)
                    if failures >= 2:  # une coupure isolée se répare sans alerter l'écran
                        await self.on_error(f"Écoute Gradium : {exc}")
                    await asyncio.sleep(min(3.0, 0.5 * failures))
        finally:
            await self._close(nxt)

    async def _serve(self, cur):
        """Fait vivre une session. Renvoie la session suivante, déjà ouverte, si elle
        a été relayée avant la limite, ou None si le serveur l'a fermée."""
        opened = time.monotonic()
        draining = {"on": False}
        sender = asyncio.create_task(self._send_audio(cur[1]))
        receiver = asyncio.create_task(self._receive(cur[1], draining))
        relay = asyncio.create_task(self._relay_when_due(opened))
        try:
            await asyncio.wait({receiver, relay}, return_when=asyncio.FIRST_COMPLETED)
            if not relay.done() or relay.cancelled():
                # Fermeture par le serveur avant le relais : on rouvre tout de suite.
                self.unexpected_closes += 1
                receiver.result()  # remonte l'erreur éventuelle
                log.info("STT : session fermée par le serveur, réouverture")
                return None
            nxt = relay.result()
            # Bascule : l'audio part désormais vers la nouvelle session.
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
            self.rotations += 1
            log.info("STT : relais vers une nouvelle session après %.0f s", time.monotonic() - opened)
            # L'ancienne livre ses derniers mots puis se termine.
            draining["on"] = True
            with contextlib.suppress(Exception):
                await cur[1].send_eos()
            with contextlib.suppress(Exception, asyncio.TimeoutError):
                await asyncio.wait_for(asyncio.shield(receiver), 5)
            return nxt
        finally:
            for t in (sender, relay, receiver):
                t.cancel()
            await asyncio.gather(sender, relay, receiver, return_exceptions=True)
            if self._flush_owner is cur[1]:
                self._flush_owner = None  # le « flushed » n'arrivera plus : on redemandera
            await self._close(cur)

    async def _relay_when_due(self, opened: float):
        """Ouvre la session suivante à l'heure, de préférence pendant un silence."""
        while True:
            await asyncio.sleep(0.2)
            age = time.monotonic() - opened
            if age < self.rotate_after:
                continue
            if age < self.rotate_after + self.rotate_grace and (self._words or self._flush_owner):
                continue  # tu parles : on attend la fin de la phrase
            try:
                return await self._open()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("STT : relais impossible pour l'instant (%s)", exc)
                await asyncio.sleep(2)

    async def _send_audio(self, stt) -> None:
        while True:
            self._buf += await self.audio.get()
            while len(self._buf) >= CHUNK_BYTES:
                await stt.send_audio(self._buf[:CHUNK_BYTES])
                self._buf = self._buf[CHUNK_BYTES:]

    async def _receive(self, stt, draining: dict) -> None:
        async for msg in stt:
            kind = msg.get("type")
            if kind == "text":
                text = msg.get("text", "").strip()
                if text:
                    log.debug("voix : stt texte %r (start_s=%s)", text, msg.get("start_s"))
                    self._words.append(text)
                    await self.on_text(text)
            elif kind in ("step", "vad"):
                vad = msg.get("vad") or []
                if draining["on"]:
                    continue  # la session qui se termine ne décide plus de la fin de phrase
                if not vad or not self._words or self._flush_owner:
                    self._quiet = 0
                    continue
                prob = vad[min(self.horizon, len(vad) - 1)]["inactivity_prob"]
                self._quiet = self._quiet + 1 if prob > self.end_of_turn else 0
                if self._quiet >= 2:
                    # Tu as fini de parler : on demande à Gradium de livrer
                    # tout de suite les derniers mots en attente.
                    CHRONO.debut("fin_parole")
                    log.debug("voix : stt fin de parole")
                    self._flush_id += 1
                    self._flush_owner = stt
                    await stt.send_flush(flush_id=self._flush_id)
            elif kind == "flushed":
                if self._flush_owner is not stt:
                    continue
                self._flush_owner, self._quiet = None, 0
                phrase = " ".join(self._words).strip()
                self._words = []
                if phrase:
                    CHRONO.marque("fin_phrase_stt")
                    log.debug("voix : stt fin de phrase %r", phrase)
                    await self.on_turn(phrase)
            elif kind == "end_of_stream":
                return


# ------------------------------------------------------------------ parole

_CODE_FENCE = re.compile(r"```")
_MARKDOWN = re.compile(r"(\*\*|__|\*|`|^#+\s*|^\s*[-•]\s+)", re.MULTILINE)
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")


class Speaker:
    """Transforme le texte de l'agent en voix, au fil de l'eau."""

    def __init__(
        self,
        client: gradium.client.GradiumClient,
        voice_id: str,
        on_audio: Callable[[bytes, str], Awaitable[None]],
        on_error: Callable[[str], Awaitable[None]],
    ):
        self.client = client
        self.voice_id = voice_id
        self.on_audio, self.on_error = on_audio, on_error
        self._queue: asyncio.Queue[str | tuple[str, str, Callable[[], bool] | None] | None] = asyncio.Queue()
        self._buffer = ""
        self._in_code = False
        self._worker: asyncio.Task | None = None
        # Ce que Jarvis a dit récemment (heure, texte) : sert à reconnaître son écho.
        self.dits: collections.deque[tuple[float, str]] = collections.deque(maxlen=200)

    def dit_recemment(self, secondes: float = 15.0) -> str:
        limite = time.monotonic() - secondes
        return " ".join(texte for heure, texte in self.dits if heure >= limite)

    def start(self) -> None:
        self._worker = asyncio.create_task(self._work())

    async def stop(self) -> None:
        if self._worker:
            self._worker.cancel()
            await asyncio.gather(self._worker, return_exceptions=True)

    def say(self, text: str) -> None:
        """Ajoute du texte (même un morceau de mot). Seuls les mots complets partent."""
        self._buffer += text
        cut = max(self._buffer.rfind(" "), self._buffer.rfind("\n"))
        if cut >= 0:
            ready, self._buffer = self._buffer[:cut], self._buffer[cut + 1:]
            self._push(ready)

    def end(self) -> None:
        """Fin d'un bloc de texte : on prononce ce qui reste."""
        self._push(self._buffer)
        self._buffer = ""
        self._queue.put_nowait(None)

    def say_waiting(self, text: str, phase: str, is_current: Callable[[], bool] | None = None) -> None:
        """Ajoute une phrase d’attente distincte, avec son état visuel."""
        self._queue.put_nowait((text, phase, is_current))
        self._queue.put_nowait(None)

    async def cancel(self) -> None:
        """Coupe la parole immédiatement (tu as interrompu Jarvis)."""
        self._buffer, self._in_code = "", False
        while not self._queue.empty():
            self._queue.get_nowait()
        await self.stop()
        self.start()

    def _push(self, text: str) -> None:
        # Le code et le markdown ne se lisent pas à voix haute.
        parts = _CODE_FENCE.split(text)
        spoken = []
        for i, part in enumerate(parts):
            if i > 0:
                self._in_code = not self._in_code
            if not self._in_code:
                spoken.append(part)
        text = _MARKDOWN.sub("", _LINK.sub(r"\1", "".join(spoken)))
        text = " ".join(text.split())
        if text:
            self._queue.put_nowait(text)

    async def _work(self) -> None:
        while True:
            first = await self._queue.get()
            if first is None:
                continue
            try:
                if isinstance(first, tuple):
                    text, phase, is_current = first
                    if is_current is not None and not is_current():
                        continue
                else:
                    text, phase = first, "voice"
                await self._speak(text, phase)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("TTS : %s", exc)
                await self.on_error(f"Voix Gradium : {exc}")

    async def _speak(self, first: str, phase: str) -> None:
        """Une session TTS par bloc de texte : ouverte au premier mot,
        fermée quand le bloc est fini."""
        log.debug("TTS : %r", first)
        async with self.client.tts_realtime(
            model_name="default",
            voice_id=self.voice_id,
            output_format="pcm_24000",
            json_config={"rewrite_rules": "fr"},
        ) as tts:

            async def pump_audio():
                premier = True
                async for msg in tts:
                    if msg.get("type") == "audio":
                        if premier:
                            premier = False
                            log.debug("voix : tts début (%s)", phase)
                            CHRONO.marque("premier_son" if phase == "voice" else "premiere_attente")
                        await self.on_audio(msg["audio"], phase)
                    elif msg.get("type") == "end_of_stream":
                        return

            reader = asyncio.create_task(pump_audio())
            try:
                text = first
                while text is not None:
                    self.dits.append((time.monotonic(), text))
                    await tts.send_text(text)
                    text = await self._queue.get()
                await tts.send_text("<flush>")
                await tts.send_eos()
                await reader
            finally:
                reader.cancel()
