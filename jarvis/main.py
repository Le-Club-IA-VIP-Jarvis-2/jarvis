#!/usr/bin/env python3
"""JARVIS x Gradium : kit de départ du hackathon Projet Jarvis.

Tu parles -> Gradium transcrit -> Claude Code (en fond, sur ta machine) agit
et répond -> Gradium lit sa réponse à voix haute.

- La voix (écoute, fin de phrase, parole) : Gradium        -> voice.py
- Le cerveau et les mains : Claude Code (ou Codex, Gemini) -> agents/
- La personnalité de Jarvis                                -> jarvis.md
- L'interface (orbe + activité de l'agent)                 -> static/

Lancer :  python main.py   puis ouvrir http://127.0.0.1:8000
"""

import asyncio
import contextlib
import json
import io
import logging
import os
import pathlib
import re
import sys
import time
import urllib.parse

from dotenv import load_dotenv

# Console Windows : évite un plantage d'affichage sur un caractère exotique.
for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(errors="replace")

ROOT = pathlib.Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# Les skills lancent `python` : ce doit être le Python de Jarvis (son venv), même
# quand Jarvis est lancé sans start.sh (pm2, service, raccourci). Sans ça, `python`
# n'existe pas sur beaucoup de Linux et toutes les recherches sont refusées.
_BIN = os.path.dirname(sys.executable)
if os.environ.get("PATH", "").split(os.pathsep)[0] != _BIN:
    os.environ["PATH"] = _BIN + os.pathsep + os.environ.get("PATH", "")

import aiohttp  # noqa: E402
import fastapi  # noqa: E402
import gradium  # noqa: E402
from fastapi.responses import FileResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import fillers  # noqa: E402
from fiches import FicheError, FicheStore, StreamFilter, strip_blocks  # noqa: E402
from agents import AgentConfig, AgentEvent, create_agent  # noqa: E402
from anticipation import LISTE_MANDATS, Anticipateur  # noqa: E402
from adresse import FENETRE_CONVERSATION_S, classer, coupe_jarvis, est_echo, normalize  # noqa: E402
from jev import SEUIL_INTENTION, SEUIL_TRI, depuis_env, masquer  # noqa: E402
from latence import CHRONO  # noqa: E402
from voice import SAMPLE_RATE, Listener, Speaker  # noqa: E402

# ------------------------------------------------------------------ config

GRADIUM_API_KEY = os.environ.get("GRADIUM_API_KEY", "").strip()
# Serveurs européens par défaut (https://docs.gradium.ai/guides/data-residency).
GRADIUM_BASE_URL = os.environ.get("GRADIUM_BASE_URL", "https://eu.api.gradium.ai/api/")
AGENT_NAME = os.environ.get("JARVIS_AGENT", "claude")
AGENT_MODEL = os.environ.get("JARVIS_MODEL") or None
VOICE = os.environ.get("JARVIS_VOICE", "Clémence")  # voix par défaut choisie par le président le 06/11
WORKDIR = pathlib.Path(
    os.path.expanduser(os.environ.get("JARVIS_WORKDIR", str(ROOT / "workspace")))
).resolve()
GREETING = os.environ.get("JARVIS_GREETING", "Bonjour, je t'écoute.")
END_OF_TURN = float(os.environ.get("JARVIS_END_OF_TURN", "0.8"))
END_OF_TURN_HORIZON = int(os.environ.get("JARVIS_END_OF_TURN_HORIZON", "2"))
BARGE_IN = os.environ.get("JARVIS_BARGE_IN", "true").lower() == "true"
PERMISSION_TIMEOUT = float(os.environ.get("JARVIS_PERMISSION_TIMEOUT", "120"))
# Vocabulaire à bien reconnaître : vocabulaire.txt, plus JARVIS_KEYWORDS. Gradium
# refuse les espaces dans un mot et en accepte 500 au maximum.
KEYWORDS = list(dict.fromkeys(
    (ROOT / "vocabulaire.txt").read_text("utf-8").split()
    + os.environ.get("JARVIS_KEYWORDS", "").replace(",", " ").split()
))[:500]
# Secondes de silence avant une phrase d'attente (0 : désactivé), puis entre deux phrases.
FILLER_DELAY = float(os.environ.get("JARVIS_FILLER_DELAY", "0"))
FILLER_REPEAT = float(os.environ.get("JARVIS_FILLER_REPEAT", "8"))
# Président, 06/11 : dès que Jarvis passe à une nouvelle tâche, il le dit vite.
FILLER_NOUVELLE = float(os.environ.get("JARVIS_FILLER_NOUVELLE", "1.5"))
FILLER_MAX = int(os.environ.get("JARVIS_FILLER_MAX", "5"))  # par tour, pour ne pas lasser
# Gradium ferme une session d'écoute à 300 s : on la relaie avant (voir voice.Listener).
STT_ROTATE_S = float(os.environ.get("JARVIS_STT_ROTATE_S", "270"))
PORT = int(os.environ.get("JARVIS_PORT", "8000"))
# 127.0.0.1 par défaut. 0.0.0.0 seulement dans un conteneur sans port publié,
# derrière un proxy qui authentifie (VPS : Traefik + basicAuth).
HOST = os.environ.get("JARVIS_HOST", "127.0.0.1").strip() or "127.0.0.1"
DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
# Après la fin réelle de la voix de Jarvis, ce que le micro entend peut encore être son
# écho : le STT a environ 560 ms de retard.
TRAINE_ECHO_S = float(os.environ.get("JARVIS_TRAINE_ECHO_S", "0.8"))
# Jev (TypeSafe) : éteint sans JEV_ACTIF=true et TYPESAFE_API_KEY (voir jev.py).
JEV = depuis_env()

# Phrases qui arrêtent la tâche en cours au lieu d'être envoyées à l'agent.
STOP_WORDS = {"stop", "stoppe", "arrete", "arrete tout", "annule", "annule tout",
              "tais toi", "stop jarvis", "jarvis stop", "laisse tomber"}

# L'utilisateur de la voix ne valide rien de technique : ce qui n'est pas permis
# par workspace/.claude/settings.json est refusé sans question. Mettre à true
# seulement pour retrouver les cartes Autoriser / Refuser, devant l'écran.
ASK_PERMISSIONS = os.environ.get("JARVIS_ASK_PERMISSIONS", "false").lower() == "true"

# Voix françaises « flagship » de Gradium. Une voix clonée ou créée dans
# Gradium Studio marche aussi : mets son voice_id dans JARVIS_VOICE.
VOICES = {
    "Clémence": "m8gFF1h4OyN25fRO",
    "Marius": "biuhvu17TxVKOcyy", "Jules": "YKeBw3OV1RgpdhLh",
    "Gaspard": "iEu63s1rhn_kegTr", "Damien": "25AzBFyp6svYnJsj",
    "Augustin": "Tek4tJXiX6_yvXq7", "Solène": "YhIHaAfQ0cQPDV9R",
    "Noémie": "FXxJ9mANRq6BCTX5", "Maëlys": "s048cR1l2Jmu4k3B",
    "Coralie": "ZeSg853xFACESHHI", "Apolline": "6oIkS98REoVZ1dEw",
    "Mélanie (Québec)": "xynYWquoAsrvM7UY", "Maude (Québec)": "sBLwTd5womVX8JOw",
}


def resolve_voice(name_or_id: str | None) -> str:
    if not name_or_id:
        return VOICES["Clémence"]
    for name, vid in VOICES.items():
        if name_or_id.lower() in (name.lower(), name.split(" ")[0].lower(), vid.lower()):
            return vid
    return name_or_id


logging.basicConfig(level=logging.DEBUG if DEBUG else logging.INFO,
                    format="%(asctime)s.%(msecs)03d %(name)s %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("jarvis")
WORKDIR.mkdir(parents=True, exist_ok=True)
STATE_FILE = ROOT / ".jarvis-state.json"   # id de session de l'agent (mémoire)
DATA_DIR = ROOT.parent / "data"            # les listes d'obligatoires des features
# Carte du mandat rafraîchie à chaque bloc de fiche de mandat (voir _rafraichir_carte_mandat).
MANDAT_FICHE = re.compile(r"^mandats/[A-Za-z0-9_.-]+\.json$")
MANDAT_SCRIPT = WORKDIR / ".claude" / "skills" / "mandat" / "scripts" / "mandat.py"
ESTIMATION_FICHE = re.compile(r"^estimations/\d{4}-\d{2}-\d{2}-\d{2}\.json$")
ESTIMATION_SCRIPT = WORKDIR / ".claude" / "skills" / "estimation-carte" / "scripts" / "carte_estimation.py"


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state), "utf-8")


# ------------------------------------------------------------------ cartes
# Une feature affiche une carte en écrivant une page HTML dans
# workspace/<feature>/cartes/ (exemple : acquereurs/cartes/2026-11-03-01.html).
# Le serveur la repère après chaque action de l'agent et la montre à l'écran,
# dans un cadre isolé : la page ne peut lancer aucun script ni joindre ce serveur.
CARTE_CHEMIN = re.compile(r"^[a-z_]+/cartes/[A-Za-z0-9_.-]+\.html$")
# La carte peut lancer son propre petit script (boutons), mais reste isolée :
# origine opaque (pas de allow-same-origin), aucune requête réseau (default-src
# 'none'), aucun formulaire. Le seul canal vers Jarvis est postMessage, filtré
# par la page (static/index.html) puis par carte_action() ci-dessous.
CARTE_ENTETES = {
    "Content-Security-Policy": ("sandbox allow-scripts; default-src 'none'; style-src 'unsafe-inline'; "
                                "script-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'"),
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}

# Pont des boutons de carte. Une carte déclare un bouton avec
# data-jarvis-action="<action>" ; un clic envoie à la page {jarvis: 1,
# type: "action", action}. Seules les actions de cette table passent, et
# seulement si la carte affichée les déclare : le serveur envoie alors à
# l'agent la phrase FIXE de la table, comme si l'utilisateur l'avait dite.
# Rien de ce que la carte envoie n'est transmis tel quel à l'agent.
ACTIONS_CARTE = {
    "envoyer": ("Envoyer", "Oui, envoie le mail."),
    "modifier": ("Modifier", "Je veux modifier le mail avant l'envoi."),
    "preparer_mandat": ("Préparer le mandat", "Prépare le mandat pour ce bien."),
}

# Documents PDF qu'une carte peut ouvrir (lien « Voir le PDF ») : un PDF rangé
# directement dans le dossier d'une feature, ou dans son sous-dossier documents/.
DOCUMENT_CHEMIN = re.compile(r"^[a-z_]+/(?:documents/)?[A-Za-z0-9_.-]+\.pdf$")


def carte_action(action, chemin, carte_affichee: dict | None) -> str | None:
    """La phrase à envoyer à l'agent pour un clic sur une carte, ou None si refusé."""
    if not isinstance(action, str) or action not in ACTIONS_CARTE:
        return None
    if not isinstance(chemin, str) or not CARTE_CHEMIN.match(chemin):
        return None
    if not carte_affichee or carte_affichee.get("chemin") != chemin:
        return None  # la carte a changé entre-temps : on ignore le clic
    fichier = (WORKDIR / chemin).resolve()
    if WORKDIR not in fichier.parents or not fichier.is_file():
        return None
    try:
        page = fichier.read_text("utf-8", errors="replace")
    except OSError:
        return None
    if f'data-jarvis-action="{action}"' not in page:
        return None  # la carte ne propose pas ce bouton
    return f"{ACTIONS_CARTE[action][1]} (bouton « {ACTIONS_CARTE[action][0]} » de la carte {chemin})"


def cartes_modifiees(depuis: float) -> list[tuple[float, str]]:
    """Les cartes écrites après `depuis`, de la plus ancienne à la plus récente."""
    trouvees = []
    for chemin in WORKDIR.glob("*/cartes/*.html"):
        with contextlib.suppress(OSError):
            trouvees.append((chemin.stat().st_mtime, chemin.relative_to(WORKDIR).as_posix()))
    return sorted(t for t in trouvees if t[0] > depuis)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def accord_envoi_mail(demande: str, dernier_recap: str) -> bool:
    """Accord vocal sur un aperçu ; aucune action SMTP n'est faite ici."""
    sans_passe = re.sub(r'\b(?:je|j) (?:l )?ai (?:bien |deja )?(?:change|modifie|corrige)\b', '', demande)
    if re.search(r'\b(?:non|pas|jamais|attends|attendez|stop|annule|annuler|modifie|modifier|change|changer|corrige|corriger|si|quand|lorsque|pourquoi|comment|savoir)\b|\b(?:ne|n) (?:l )?(?:envoie|envoies|envoyez|envoyer|expedie|expediez|expedier)\b', sans_passe):
        return False
    sujet_mail = r'\b(?:envoi|envoyer|envoye|mail|courriel|expedier)\b'
    if re.search(r'\b(?:envoie|envoies|envoyez|expedie|expedies|expediez)\b', demande):
        return True
    if re.search(r'\b(?:peux tu|pouvez vous|tu peux|vous pouvez|merci de|je veux|je voudrais|je souhaite|je demande)\b.*\b(?:envoyer|expedier)\b', demande):
        return True
    if re.search(r'\b(?:je (?:te |vous )?confirme|j autorise)\b', demande) and re.search(sujet_mail, demande):
        return True
    oui = re.match(r'^(?:oui|ouais|ok|d accord|je confirme|confirme|vas y)\b', demande)
    question_mail = re.search(r'\b(?:envoi|envoie|envoyer|envoyez|expedie|expedier)\b', dernier_recap)
    return bool(oui and (re.search(sujet_mail, demande) or question_mail))

# Adresses mail dictées (président, 06/11) : la transcription écrit « arobase » comme un
# tiret (« marie.j-gmail.com »). On remet l'arobase avant de passer la phrase à l'agent,
# seulement devant un fournisseur de messagerie connu : « jean-pierre » ne bouge pas.
FOURNISSEURS_MAIL = ("gmail|googlemail|hotmail|outlook|live|msn|yahoo|icloud|me|orange|wanadoo|free|"
                     "sfr|neuf|bbox|laposte|aol|gmx|protonmail|proton")
MAIL_TIRET = re.compile(rf"(?<=\w)\s*[-‐‑–]\s*(?=(?:{FOURNISSEURS_MAIL})\s*(?:\.|\s+point\s+)\s*[a-z]{{2,4}}\b)",
                        re.IGNORECASE)
MAIL_AROBASE = re.compile(r"(?<=\w)\s+(?:arobase|arrobase|at)\s+(?=[\w-]+\s*(?:\.|\s+point\s+)\s*[a-z]{2,4}\b)",
                          re.IGNORECASE)
MAIL_POINT = re.compile(rf"(@(?:[\w-]+))\s+point\s+([a-z]{{2,4}})\b", re.IGNORECASE)


def arobases(texte: str) -> str:
    """« b.bernard-gmail.com » devient « b.bernard@gmail.com », « paul arobase free point fr » « paul@free.fr »."""
    texte = MAIL_TIRET.sub("@", texte)
    texte = MAIL_AROBASE.sub("@", texte)
    return MAIL_POINT.sub(r"\1.\2", texte)

# ------------------------------------------------------------------ le hub

class Hub:
    """Garde l'agent en vie (il survit à un rechargement de la page), garde
    l'historique de son activité, et relaie ses événements à la session
    vocale connectée."""

    def __init__(self):
        self.agent = None
        self.session: "VoiceSession | None" = None
        self.activity: list[dict] = []   # un élément par tour de l'agent
        self._pump: asyncio.Task | None = None
        self._perm_timers: dict[str, asyncio.Task] = {}
        self._filter = StreamFilter()
        self._fiche_block_echec = False
        self._mandat_tache: asyncio.Task | None = None
        self._finalisation_mandat_tache: asyncio.Task | None = None
        self._mandat_confirmation: str | None = None
        self._mandat_a_rafraichir: str | None = None
        self._estimation_tache: asyncio.Task | None = None
        self._mail_tache: asyncio.Task | None = None
        self._estimations_a_rafraichir: set[str] = set()
        self.fiches = FicheStore(WORKDIR, data_dir=DATA_DIR)
        self.carte: dict | None = None     # dernière carte affichée
        self._cartes_vues = time.time()    # les cartes d'avant le démarrage ne s'affichent pas

    async def start_agent(self, resume: bool = True) -> None:
        state = load_state() if resume else {}
        if state.get("agent") != AGENT_NAME:
            state = {}
        self._filter = StreamFilter()
        self.fiches = FicheStore(WORKDIR, state.get("fiche"), data_dir=DATA_DIR)
        self.agent = create_agent(AGENT_NAME, AgentConfig(
            workdir=WORKDIR,
            system_prompt=(ROOT / "jarvis.md").read_text("utf-8"),
            model=AGENT_MODEL,
            resume=state.get("session_id") if AGENT_NAME != 'codex' or state.get('codex_tools_version') == 1 else None,
        ))
        self._pump = asyncio.create_task(self._pump_events(self.agent))
        try:
            await self.agent.start()
        except Exception as exc:  # agent pas installé... : la page l'affichera
            log.error("Impossible de démarrer l'agent : %s", exc)
            return
        log.info("Agent %s prêt (session %s)", self.agent.name,
                 state.get("session_id") or "nouvelle")

    async def reset(self) -> None:
        """Nouvelle conversation : l'agent oublie tout."""
        if self.agent:
            await self.agent.stop()
        if self._pump:
            self._pump.cancel()
        for timer in self._perm_timers.values():
            timer.cancel()
        self._perm_timers.clear()
        STATE_FILE.unlink(missing_ok=True)
        self.activity.clear()
        self.carte = None
        await self.start_agent(resume=False)
        await self.broadcast({"type": "reset"})
        await self.broadcast({"type": "fiche", "fiche": self.fiches.view(DATA_DIR)})

    async def broadcast(self, payload: dict) -> None:
        if self.session:
            await self.session.send_json(payload)

    async def _pump_events(self, agent) -> None:
        async for ev in agent.events():
            try:
                await self._on_event(ev)
            except Exception:
                log.exception("Erreur en traitant l'événement %s", ev.kind)

    def _save_state(self, session_id: str | None) -> None:
        save_state({"agent": AGENT_NAME, "session_id": session_id, "fiche": self.fiches.current,
                    **({'codex_tools_version': 1} if AGENT_NAME == 'codex' else {})})

    async def _warn_fiche(self, reason: object) -> None:
        """Une fiche non enregistrée se dit à voix haute : l'utilisateur ne regarde pas l'écran."""
        log.error("Fiche non enregistrée : %s", reason)
        if self.session and self.session.speaker:
            self.session.speaker.say("Attention, la fiche n'a pas été enregistrée. ")
            self.session.speaker.end()
            await self.session.on_error(f"Fiche non enregistrée : {reason}")

    async def _apply_block(self, block: str) -> bool:
        demande_validation = False
        try:
            ordre = json.loads(block)
            if isinstance(ordre, dict) and ordre.get('type') == 'mandat' and ordre.get('champs'):
                # Le nom ou le dossier du PDF ne change pas les termes confirmés.
                changements = set(ordre['champs'])
                classement_seul = all(k == 'feature.classement_pdf' or k.startswith('feature.classement_pdf.') for k in changements)
                if not classement_seul and ordre.get('statut') != 'complete':
                    self._mandat_confirmation = None
            if isinstance(ordre, dict) and ordre.get("type") == "mandat" and ordre.get("statut") == "complete":
                if self._finalisation_mandat_tache and not self._finalisation_mandat_tache.done():
                    raise FicheError("une validation de mandat est déjà en cours")
                dernier = normalize(self.activity[-1].get("prompt", "")) if self.activity else ""
                avant = normalize(self.activity[-2].get("reply", "")) if len(self.activity) >= 2 else ""
                accord = bool(re.search(r"\b(?:oui|ouais|confirme|confirmer|valide|valider)\b", dernier))
                refus = bool(re.search(r"\b(?:non|pas|attends|annule|corrige|modifie)\b", dernier))
                question = bool(re.search(r"\b(?:mandat|document|pdf)\b", avant) and re.search(r"\b(?:genere|generer|creer|cree|final|definitif|valider|valide)\b", avant))
                question = question or bool(re.search(r'\b(?:recapitulatif|recapitule|recapitulons)\b', avant) and re.search(r'\b(?:confirme|confirmez|confirmer|correct|validez|valider)\b', avant))
                question = question or self._mandat_confirmation == self.fiches.current
                if not (accord and not refus and question):
                    raise FicheError("le mandat exige une confirmation explicite après la question sur le document définitif")
                ordre["statut"] = "brouillon"
                block = json.dumps(ordre, ensure_ascii=False)
                demande_validation = True
            chemin = self.fiches.apply(block)
        except (FicheError, OSError, ValueError) as exc:
            await self._warn_fiche(exc)
            return False
        self._save_state(self.agent.session_id)
        await self.broadcast({"type": "fiche", "fiche": self.fiches.view(DATA_DIR)})
        if MANDAT_FICHE.match(chemin):
            self._rafraichir_carte_mandat(chemin)
            if demande_validation:
                self._finalisation_mandat_tache = asyncio.create_task(self._finaliser_mandat(chemin))
        elif ESTIMATION_FICHE.fullmatch(chemin):
            try:
                fiche = json.loads((WORKDIR / chemin).read_text("utf-8"))
            except (OSError, ValueError):
                return False
            if fiche.get("statut_saisie") in ("complete", "a_completer"):
                self._rafraichir_estimation(chemin)
        return True

    async def _finaliser_mandat(self, chemin: str) -> None:
        """Valide après l'accord, sans court-circuiter les règles du moteur de mandat."""
        try:
            if self._mandat_tache and not self._mandat_tache.done():
                await self._mandat_tache
            env = {**os.environ, "MANDAT_WORKSPACE": str(WORKDIR)}
            proc = await asyncio.create_subprocess_exec(
                sys.executable, str(MANDAT_SCRIPT), "valider", chemin, cwd=str(WORKDIR), env=env,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            out, err = await asyncio.wait_for(proc.communicate(), timeout=90)
            resultat = json.loads(out.decode("utf-8")) if out else {}
            if proc.returncode or not resultat.get("ok"):
                from mandat_progress import NOMS
                manques = resultat.get('manquants', []) + resultat.get('inconnus', [])
                libelles = list(dict.fromkeys(NOMS.get(re.sub(r'\[\d+\]', '', x).split('.')[-1], x) for x in manques))
                raise ValueError(('Il reste à préciser : ' + ', '.join(libelles) + '.') if libelles else resultat.get('erreur', 'Le moteur de mandat a refusé la validation.'))
            numero = resultat.get("numero_mandat")
            if not isinstance(numero, int) or isinstance(numero, bool) or numero < 1:
                raise ValueError("Le numéro du mandat n'a pas pu être vérifié.")
            fiche = json.loads((WORKDIR / chemin).read_text("utf-8"))
            pdf = WORKDIR / "mandats" / f"mandat-{numero:04d}.pdf"
            if not pdf.is_file():
                raise ValueError("Le mandat a été validé, mais son PDF est introuvable.")
            from mandat_classement import ranger
            try:
                ranger(WORKDIR, fiche, pdf, pathlib.PurePosixPath(chemin).stem)
                message = f"Le mandat numéro {numero} est validé et son PDF est rangé dans le dossier du propriétaire."
            except (OSError, ValueError) as exc:
                log.warning("Rangement du mandat impossible : %s", exc)
                message = f"Le mandat numéro {numero} est validé, mais son PDF n'a pas pu être rangé dans le dossier du propriétaire."
            await self.broadcast({"type": "fiche", "fiche": self.fiches.view(DATA_DIR)})
            self._mandat_confirmation = None
            await self._check_cartes()
            demande = normalize(self.activity[-1].get('prompt', '')) if self.activity else ''
            if (re.search(r'\b(?:affiche|afficher|montre|montrer|ouvre|ouvrir)\b', demande)
                    and re.search(r'\b(?:pdf|document)\b', demande)):
                await self.broadcast({'type': 'document_afficher', 'chemin': f'mandats/mandat-{numero:04d}.pdf'})
            await self._dispatch(AgentEvent("text_delta", text=message))
            await self._dispatch(AgentEvent("text_break"))
        except (OSError, ValueError, asyncio.TimeoutError) as exc:
            log.warning("Mandat non finalisé : %s", exc)
            message = "Le mandat n'est pas finalisé. " + str(exc)
            await self._dispatch(AgentEvent("text_delta", text=message))
            await self._dispatch(AgentEvent("text_break"))

    def _rafraichir_estimation(self, chemin: str) -> None:
        """Recrée la carte et le PDF seulement après l'enregistrement du statut confirmé."""
        self._estimations_a_rafraichir.add(chemin)
        if self._estimation_tache and not self._estimation_tache.done():
            return

        async def tourner() -> None:
            while self._estimations_a_rafraichir:
                cible = self._estimations_a_rafraichir.pop()
                try:
                    proc = await asyncio.create_subprocess_exec(
                        sys.executable, str(ESTIMATION_SCRIPT), cible, "--pdf", "--workspace", str(WORKDIR), cwd=str(WORKDIR),
                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                    out, err = await asyncio.wait_for(proc.communicate(), timeout=60)
                    resultat = json.loads(out.decode("utf-8")) if out else {}
                    if proc.returncode or not resultat.get("pdf"):
                        raise RuntimeError("Le PDF n'a pas pu être actualisé.")
                    await self._check_cartes()
                except (OSError, ValueError, RuntimeError, asyncio.TimeoutError) as exc:
                    log.warning("Estimation non actualisée : %s", exc)
                    message = "La fiche est enregistrée, mais je n'ai pas pu actualiser son PDF."
                    if self.session and self.session.speaker:
                        self.session.speaker.say(message + " ")
                        self.session.speaker.end()
                    if self.session:
                        await self.session.on_error(message)

        self._estimation_tache = asyncio.create_task(tourner())

    def _rafraichir_carte_mandat(self, chemin: str) -> None:
        """Met la carte du mandat à jour dès qu'un bloc est enregistré (06/11).

        Avant, seule la commande apercu lancée par le modèle l'écrivait : au premier
        tour, elle partait avant l'enregistrement du bloc et la carte n'arrivait qu'à
        la phrase suivante. Un seul apercu à la fois, relancé une fois si un bloc arrive
        pendant qu'il tourne. Rien ne change dans la conversation : la carte apparaît
        par la surveillance habituelle de workspace/*/cartes/.
        """
        self._mandat_a_rafraichir = chemin
        if self._mandat_tache and not self._mandat_tache.done():
            return

        async def tourner() -> None:
            while self._mandat_a_rafraichir:
                cible, self._mandat_a_rafraichir = self._mandat_a_rafraichir, None
                try:
                    proc = await asyncio.create_subprocess_exec(
                        sys.executable, str(MANDAT_SCRIPT), "apercu", cible, cwd=str(WORKDIR),
                        env={**os.environ, "MANDAT_WORKSPACE": str(WORKDIR)},
                        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
                    _, err = await asyncio.wait_for(proc.communicate(), timeout=30)
                    if proc.returncode not in (0, 1):
                        log.warning("Carte du mandat non rafraîchie (%s) : %s", proc.returncode, err[-300:])
                except Exception as exc:  # la carte est un plus : jamais d'erreur dans la conversation
                    log.warning("Carte du mandat non rafraîchie : %s", exc)
                await self._check_cartes()  # la page n'est sinon prévenue qu'à la fin d'un outil

        self._mandat_tache = asyncio.create_task(tourner())

    async def _on_event(self, ev: AgentEvent) -> None:
        if ev.kind == "turn_start":
            self._fiche_block_echec = False
        if ev.kind == "session":
            self._save_state(ev.data["session_id"])
            return

        # Les blocs de fiche ne sont ni lus à voix haute, ni affichés.
        if ev.kind == "text_delta":
            spoken, blocks, opened = self._filter.feed(ev.text)
            ev.text = spoken
            for block in blocks:
                if not await self._apply_block(block):
                    self._fiche_block_echec = True
            if self._fiche_block_echec:
                return
            if spoken:
                await self._dispatch(ev)
            if opened:  # la phrase est finie : la voix n'attend pas la fin du bloc
                await self._dispatch(AgentEvent("text_break"))
            return
        if ev.kind in ("text_break", "turn_done"):
            rest, broken = self._filter.flush()
            if rest:
                await self._dispatch(AgentEvent("text_delta", text=rest))
            if broken:
                await self._warn_fiche("bloc incomplet")
            if ev.kind == "turn_done":
                ev.text = "La fiche n'a pas pu être finalisée ; vérifie les informations demandées." if self._fiche_block_echec else strip_blocks(ev.text)
                texte = normalize(ev.text)
                question_mandat = re.search(r'\b(?:mandat|pdf|document)\b', texte) and re.search(r'\b(?:genere|generer|definitif|valider|confirme|confirmez|correct)\b', texte)
                question_recap = re.search(r'\b(?:recapitulatif|recapitule|recapitulons)\b', texte) and re.search(r'\b(?:confirme|confirmez|confirmer|correct|validez|valider)\b', texte)
                if MANDAT_FICHE.fullmatch(self.fiches.current or '') and '?' in ev.text and (question_mandat or question_recap):
                    self._mandat_confirmation = self.fiches.current
        await self._dispatch(ev)

    async def _dispatch(self, ev: AgentEvent) -> None:
        if ev.kind == "permission_request" and not ASK_PERMISSIONS:
            log.info("Action refusée sans question : %s %s", ev.tool_name, ev.text)
            await self.agent.respond_permission(ev.tool_id, False)
            return

        turn = self.activity[-1] if self.activity else None
        if ev.kind == "turn_start":
            turn = {"id": len(self.activity) + 1, "prompt": ev.text, "status": "running",
                    "steps": [], "reply": "", "started": time.time(), "ended": None}
            self.activity.append(turn)
            del self.activity[:-30]  # on garde les 30 derniers tours
        elif turn is None:
            return
        elif ev.kind == "text_delta":
            turn["reply"] += ev.text
        elif ev.kind == "tool_start":
            turn["steps"].append({"id": ev.tool_id, "tool": ev.tool_name,
                                  "label": ev.text, "status": "running"})
        elif ev.kind == "tool_end":
            status = "error" if ev.data.get("is_error") else "done"
            for step in turn["steps"]:
                if step["id"] == ev.tool_id:
                    step["status"] = status
                    if ev.text:
                        step["label"] = ev.text
                    break
            else:
                if ev.tool_name:
                    turn["steps"].append({"id": ev.tool_id, "tool": ev.tool_name,
                                          "label": ev.text, "status": status})
        elif ev.kind == "permission_request":
            self._perm_timers[ev.tool_id] = asyncio.create_task(
                self._permission_timeout(ev.tool_id))
        elif ev.kind == "turn_done":
            turn["status"] = ("stopped" if ev.data.get("interrupted")
                              else "error" if ev.data.get("is_error") else "done")
            if turn["status"] == "stopped":
                for step in turn["steps"]:
                    if step["status"] == "running":
                        step["status"] = "stopped"
            turn["ended"] = time.time()
            if not turn["reply"].strip():
                turn["reply"] = ev.text
            if not self.agent.busy:
                # Des messages envoyés pendant le travail sont traités ensemble :
                # sans ça, les tours précédents resteraient « en cours » à l'écran.
                for earlier in self.activity:
                    if earlier["status"] == "running":
                        earlier["status"], earlier["ended"] = "done", time.time()

        # L'entrée complète de l'outil n'est envoyée que pour une demande
        # d'autorisation : tu dois voir exactement ce que tu acceptes.
        data = {k: v for k, v in ev.data.items()
                if k != "input" or ev.kind == "permission_request"}
        await self.broadcast({"type": "agent", "event": ev.kind, "text": ev.text,
                              "tool_id": ev.tool_id, "tool_name": ev.tool_name,
                              "data": data,
                              "turn": turn, "busy": self.agent.busy})
        if self.session:
            await self.session.on_agent_event(ev)
        if ev.kind in ("tool_end", "turn_done"):
            await self._check_cartes()
        if ev.kind == 'tool_end' and ev.tool_name == 'jarvis.show_document' and not ev.data.get('is_error'):
            chemin = (ev.data.get('input') or {}).get('path','')
            fichier = (WORKDIR / chemin).resolve()
            if DOCUMENT_CHEMIN.fullmatch(chemin) and WORKDIR in fichier.parents and fichier.is_file():
                await self.broadcast({'type':'document_afficher','chemin':chemin})
        fermeture = re.search(r'\b(?:ferme|fermer|masque|masquer|cache|cacher)\b[^.;!?]{0,100}?\b(?:fenetres?|cartes?)\b', normalize(turn.get('prompt','')))
        suite = normalize(turn.get('prompt',''))[fermeture.end():] if fermeture else ''
        nouvelle_vue = re.search(r'\b(?:affiche|afficher|montre|montrer|ouvre|ouvrir|retrouve|retrouver|reprends|reprendre|recommence|recommencer|commence|commencer|demarre|demarrer|lance|lancer|cree|creer|prepare|preparer|corrige|corriger|modifie|modifier)\b', suite)
        if ev.kind == 'turn_done' and fermeture and not nouvelle_vue:
            self.carte = None
            await self.broadcast({'type':'carte_masquer'})
            await self.broadcast({'type':'fiche','fiche':None})

    async def _check_cartes(self) -> None:
        """Une feature a écrit ou mis à jour une carte : on l'affiche."""
        for mtime, chemin in cartes_modifiees(self._cartes_vues):
            self._cartes_vues = max(self._cartes_vues, mtime)
            self.carte = {"url": f"cartes/{chemin}?v={int(mtime * 1000)}", "chemin": chemin}
            await self.broadcast({"type": "carte", **self.carte})

    async def answer_permission(self, request_id: str, allow: bool) -> None:
        timer = self._perm_timers.pop(request_id, None)
        if timer:
            timer.cancel()
        await self.agent.respond_permission(request_id, allow)
        await self.broadcast({"type": "permission_answered", "id": request_id, "allow": allow})

    def oldest_permission(self) -> str | None:
        """La demande d'autorisation en attente depuis le plus longtemps."""
        return next(iter(self._perm_timers), None)

    async def deny_all_permissions(self) -> None:
        for request_id in list(self._perm_timers):
            await self.answer_permission(request_id, False)

    async def _permission_timeout(self, request_id: str) -> None:
        await asyncio.sleep(PERMISSION_TIMEOUT)
        self._perm_timers.pop(request_id, None)
        await self.agent.respond_permission(request_id, False)
        await self.broadcast({"type": "permission_answered", "id": request_id, "allow": False})


HUB = Hub()

# ------------------------------------------------------------------ session vocale

# Scripts des skills qui cherchent ou lisent : l'orbe passe en « recherche ».
SCRIPTS_RECHERCHE = ("rapprocher.py", "voir_mandats.py", "dvf.py", "reperes.py")


def phase_orbe(tool: str, args: dict | None, activity: fillers.Activity) -> str:
    """État de l'orbe pendant une action : recherche pour une lecture, le web ou un
    script de recherche des skills, travail pour le reste (Write, Edit, Bash...)."""
    kind = activity.key.split(":")[0]
    command = str((args or {}).get("command", ""))
    if kind in ("web", "read") or any(nom in command for nom in SCRIPTS_RECHERCHE):
        return "searching"
    return "working"


def entourage_valide(valeur) -> str:
    return "seul" if valeur == "seul" else "monde"


class VoiceSession:
    """Une connexion du navigateur : micro -> Gradium -> agent -> Gradium -> haut-parleur."""

    def __init__(self, ws: fastapi.WebSocket, voice_id: str, *, text_only: bool = False,
                 api_key: str | None = None, haut_parleur: bool = True, entourage: str | None = None):
        self.ws = ws
        # Sans casque, le micro entend la voix de Jarvis : seuls « stop » et « Jarvis » le coupent.
        self.haut_parleur = haut_parleur
        # « monde » (par défaut) : une phrase sans indice n'est pas envoyée ; « seul » : elle l'est.
        self.entourage = entourage_valide(entourage)
        self.volume_bas = False
        self.anticipe = Anticipateur(WORKDIR)  # cartes préparées avant d'être demandées
        self.listener = self.speaker = None
        self.cle_perso = api_key is not None  # clé collée dans les paramètres de la page
        if not text_only:
            self.client = gradium.client.GradiumClient(base_url=GRADIUM_BASE_URL,
                                                       api_key=api_key or GRADIUM_API_KEY)
            self.listener = Listener(self.client, "fr", self.on_user_text, self.on_voice_turn,
                                     self.on_error, end_of_turn=END_OF_TURN, keywords=KEYWORDS,
                                     horizon=END_OF_TURN_HORIZON,
                                     rotate_after=STT_ROTATE_S)
            self.speaker = Speaker(self.client, voice_id, self.on_audio, self.on_error)
        self._audio_phase = "voice"
        self.phase_now = "thinking"   # état de l'orbe pendant une phrase d'attente
        self.playback_end = 0.0   # heure estimée de fin de lecture côté navigateur
        self.client_playing = False  # lecture effectivement signalée par le navigateur
        self._human_interrupt_until = 0.0
        self._echo_until = 0.0
        self._spoken_text = ''
        self.muted = False        # True : on ne lit plus la suite du tour en cours
        self.spoke_this_turn = False
        self._send_lock = asyncio.Lock()
        self.last_activity = 0.0  # dernier son entendu (voix de Jarvis ou de l'utilisateur)
        self.text_open = False    # un bloc de texte de l'agent est en cours
        self.activity_now = fillers.THINKING  # ce que l'agent fait en ce moment
        self._filler_task: asyncio.Task | None = None

    # -- envoi vers le navigateur
    async def send_json(self, payload: dict) -> None:
        with contextlib.suppress(Exception):
            async with self._send_lock:
                await self.ws.send_json(payload)

    async def on_audio(self, pcm: bytes, phase: str) -> None:
        if self.muted:
            return
        now = time.monotonic()
        self.playback_end = max(now, self.playback_end) + len(pcm) / 2 / SAMPLE_RATE
        self._echo_until = self.playback_end + 1.0
        with contextlib.suppress(Exception):
            async with self._send_lock:
                if phase != self._audio_phase:
                    await self.ws.send_json({"type": "audio_phase", "phase": phase})
                    self._audio_phase = phase
                await self.ws.send_bytes(pcm)

    @property
    def speaking(self) -> bool:
        return self.client_playing or time.monotonic() < self.playback_end

    async def on_error(self, message: str) -> None:
        if self.cle_perso and "Gradium" in message:
            message += " (avec la clé Gradium des paramètres : vérifie-la ou retire-la)"
        await self.send_json({"type": "error", "message": message})

    async def shut_up(self) -> None:
        """Coupe la voix de Jarvis, tout de suite."""
        self.playback_end = 0.0
        self.client_playing = False
        await self.send_json({"type": "clear_audio"})
        if self.speaker:
            await self.speaker.cancel()

    async def interrupt(self) -> None:
        self.muted = True
        self._stop_fillers()
        await asyncio.gather(self.shut_up(), HUB.agent.interrupt(), HUB.deny_all_permissions())
        await self.send_json({"type": "interrupted", "busy": HUB.agent.busy})

    # -- ce que tu dis
    async def on_user_text(self, text: str) -> None:
        parole = normalize(text)
        # Le son des haut-parleurs n'est jamais une nouvelle demande.
        # Une interruption détectée localement rouvre immédiatement l'entrée.
        now = time.monotonic()
        if self.speaking and now > self._human_interrupt_until:
            return False
        mots = parole.split()
        if now < self._echo_until and len(mots) >= 3:
            from difflib import SequenceMatcher
            reference = normalize(self._spoken_text).split()
            n = len(mots)
            if any(SequenceMatcher(None, mots, reference[i:i+n]).ratio() >= .75 for i in range(max(0,len(reference)-n+1))):
                return False
        if normalize(text):
            await self.send_json({"type": "speech_activity", "active": True})
        await self.send_json({"type": "transcript", "role": "user", "text": text})
        self.last_activity = time.monotonic()  # ne pas parler par-dessus l'utilisateur
        self.mots_en_cours.append(text)
        if self.pres_de_lecture():
            # Peut-être l'écho de Jarvis : affiché seulement à la fin de la phrase, si ce n'en est pas un.
            self.retenus.append(text)
        else:
            if self.retenus:
                text = " ".join([*self.retenus, text])
                self.retenus = []
            await self.send_json({"type": "transcript", "role": "user", "text": text})
        if BARGE_IN and self.speaking and coupe_jarvis(" ".join(self.mots_en_cours),
                                                       self.dit_par_jarvis(), self.haut_parleur):
            log.debug("voix : barge-in %r", text)
            # Tu parles pendant que Jarvis parle : il se tait et n'enchaîne pas
            # sur la suite de sa réponse en cours.
            self.muted = True
            await self.shut_up()
            await HUB.agent.interrupt()

    async def on_user_turn(self, phrase: str, confirmation_carte: bool = False) -> None:
        phrase = arobases(phrase)
        await self.send_json({"type": "turn_end", "text": phrase})
        if not normalize(phrase):
            return  # que de la ponctuation (un « ? » transcrit en retard...)
        demande = normalize(phrase)
        # En mode réel, seul le serveur peut envoyer, après un accord sur le mail affiché.
        mail_reel = os.environ.get('JARVIS_ENVOI_DESTINATAIRES_REELS', '').lower() in {'1', 'true', 'oui', 'yes'}
        carte = (getattr(HUB, 'carte', None) or {}).get('chemin', '')
        correspondance = re.fullmatch(r'(estimations|mandats|acquereurs)/cartes/([A-Za-z0-9_.-]+)-mail\.html', carte)
        historique = getattr(HUB, 'activity', [])
        dernier_recap = normalize(historique[-1].get('reply', '')) if historique else ''
        demande_envoi = confirmation_carte or accord_envoi_mail(demande, dernier_recap)
        # Une reconnexion vocale ou l'ouverture d'un PDF peut vider la carte
        # courante. Retrouver seulement l'aperçu de la fiche active, encore en
        # attente d'accord, plutôt que transmettre cet accord au modèle.
        if mail_reel and not correspondance and demande_envoi:
            fiche_active = getattr(HUB.fiches, 'current', None) or ''
            fiche_mail = re.fullmatch(r'(estimations|mandats|acquereurs)/([A-Za-z0-9_.-]+)\.json', fiche_active)
            if fiche_mail:
                genre_mail, ident_mail = fiche_mail.groups()
                chemin_mail = f'{genre_mail}/cartes/{ident_mail}-mail.html'
                try:
                    contenu_mail = (WORKDIR / chemin_mail).read_text('utf-8')
                    if 'data-jarvis-action="envoyer"' in contenu_mail:
                        carte = chemin_mail
                        correspondance = re.fullmatch(r'(estimations|mandats|acquereurs)/cartes/([A-Za-z0-9_.-]+)-mail\.html', carte)
                except OSError:
                    pass
        if mail_reel and correspondance and demande_envoi:
            if HUB._mail_tache and not HUB._mail_tache.done():
                return
            genre, ident = correspondance.groups()
            script = (WORKDIR / '.claude/skills/acquereur/scripts/envoyer_selection.py' if genre == 'acquereurs'
                      else WORKDIR / '.claude/skills/envoi-document/scripts/envoyer_document.py')
            async def envoyer_confirme():
                # L'utilisateur peut confirmer pendant la fin du tour de
                # préparation. Garder son accord jusqu'à la libération de
                # l'agent au lieu de le perdre dans une réponse du modèle.
                limite = time.monotonic() + 15
                while HUB.agent.busy and time.monotonic() < limite:
                    await asyncio.sleep(.05)
                if HUB.agent.busy:
                    await self.send_json({'type': 'error', 'message': "Le mail n'a pas été envoyé : la préparation est encore en cours. Réessaie après sa fin."})
                    return
                await HUB._dispatch(AgentEvent('turn_start', text=phrase))
                await HUB._dispatch(AgentEvent('tool_start', tool_id='envoi-mail', tool_name='envoi_mail', text='Envoyer le mail confirmé'))
                try:
                    proc = await asyncio.create_subprocess_exec(sys.executable, str(script), f'{genre}/{ident}.json', '--confirme',
                        cwd=str(WORKDIR), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                        env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
                    sortie, _ = await asyncio.wait_for(proc.communicate(), timeout=90)
                    resultat = json.loads(sortie.decode('utf-8')) if sortie else {}
                    message = resultat.get('resume_oral') or resultat.get('erreur') or "Le mail n'a pas pu être envoyé."
                    if proc.returncode and not resultat.get('resume_oral'):
                        message = "Le mail n'a pas été envoyé. " + message
                except (OSError, ValueError, asyncio.TimeoutError):
                    message = "Le résultat de l'envoi n'a pas pu être vérifié. Consulte la messagerie avant de réessayer."
                await HUB._dispatch(AgentEvent('tool_end', tool_id='envoi-mail', tool_name='envoi_mail'))
                await HUB._dispatch(AgentEvent('text_delta', text=message))
                await HUB._dispatch(AgentEvent('text_break'))
                await HUB._dispatch(AgentEvent('turn_done', text=message))
            HUB._mail_tache = asyncio.create_task(envoyer_confirme())
            return
        if (HUB._mandat_confirmation == HUB.fiches.current and HUB._mandat_confirmation
                and not HUB.agent.busy
                and re.fullmatch(r'(?:oui|ouais|je confirme|confirme|tu peux valider|valide|vas y)(?: s il te plait)?', demande)
                and not re.search(r'\b(?:non|pas|attends|annule|corrige|modifie)\b', demande)):
            if not HUB._finalisation_mandat_tache or HUB._finalisation_mandat_tache.done():
                cible = HUB._mandat_confirmation
                HUB._mandat_confirmation = None
                async def finaliser():
                    await HUB._dispatch(AgentEvent('turn_start', text=phrase))
                    await HUB._dispatch(AgentEvent('tool_start', tool_id='validation-mandat', tool_name='mandat_validation', text='Vérifier et générer le mandat'))
                    await HUB._finaliser_mandat(cible)
                    await HUB._dispatch(AgentEvent('tool_end', tool_id='validation-mandat', tool_name='mandat_validation'))
                    await HUB._dispatch(AgentEvent('turn_done'))
                HUB._finalisation_mandat_tache = asyncio.create_task(finaliser())
            return
        demande = normalize(phrase)
        # Un mail préparé est une carte Jarvis, pas une application Windows.
        if (re.search(r'\b(?:ouvre|ouvrir|affiche|afficher|montre|montrer|rouvre|retrouve)\b', demande)
                and re.search(r'\b(?:mail|courriel|email)\b', demande) and not HUB.agent.busy):
            candidats = []
            for carte_mail in (WORKDIR / 'acquereurs' / 'cartes').glob('*-mail.html'):
                fiche_mail = WORKDIR / 'acquereurs' / (carte_mail.name[:-10] + '.json')
                try:
                    contact = json.loads(fiche_mail.read_text(encoding='utf-8')).get('contact', {})
                    noms = [normalize(str((contact.get(k) or {}).get('valeur') or '')) for k in ('prenom', 'nom')]
                    noms = [n for n in noms if len(n) > 1]
                    if noms and all(re.search(r'\b' + re.escape(n) + r'\b', demande) for n in noms):
                        candidats.append(carte_mail)
                except (OSError, ValueError, AttributeError):
                    continue
            if len(candidats) == 1:
                fichier = candidats[0]
                chemin = fichier.relative_to(WORKDIR).as_posix()
                HUB.carte = {'url': f'cartes/{chemin}?v={int(fichier.stat().st_mtime * 1000)}', 'chemin': chemin}
                await HUB.broadcast({'type': 'carte', **HUB.carte})
                await HUB._dispatch(AgentEvent('turn_start', text=phrase))
                message = "Voici l'aperçu du mail. Vérifie le destinataire avant de confirmer l'envoi."
                await HUB._dispatch(AgentEvent('text_delta', text=message))
                await HUB._dispatch(AgentEvent('text_break'))
                await HUB._dispatch(AgentEvent('turn_done', text=message))
                return
        ouvrir_pdf = re.fullmatch(r"(?:(?:jarvis|s il te plait|est ce que tu peux|peux tu|tu peux) )*(?:montre|montre moi|affiche|affiche moi|ouvre|ouvre moi|voir) (?:moi )?(?:le |mon |l )?(?:pdf|avis de valeur)(?: de l estimation| de cette estimation)?(?: s il te plait)?", demande)
        courant = HUB.fiches.current or ""
        if ouvrir_pdf and re.fullmatch(r"estimations/\d{4}-\d{2}-\d{2}-\d{2}\.json", courant) and not HUB.agent.busy:
            chemin = f"estimations/documents/{pathlib.PurePosixPath(courant).stem}-avis-de-valeur.pdf"
            if (WORKDIR / chemin).is_file():
                await HUB.broadcast({"type": "document_afficher", "chemin": chemin})
                HUB.agent.emit(AgentEvent("turn_start", text=phrase))
                HUB.agent.emit(AgentEvent("text_delta", text="Voici le PDF de l'estimation."))
                HUB.agent.emit(AgentEvent("text_break"))
                HUB.agent.emit(AgentEvent("turn_done", text="Voici le PDF de l'estimation."))
                return
        # Masquer l'interface ne supprime jamais les fiches et ne change aucun droit.
        if re.search(r"\b(?:ferme|fermer|masque|masquer|cache|cacher)\b.{0,80}\b(?:fenetres?|cartes?)\b", normalize(phrase)):
            HUB.carte = None
            await HUB.broadcast({"type": "carte_masquer"})
            await HUB.broadcast({"type": "fiche", "fiche": None})
        if (demande in STOP_WORDS or
                (re.search(r'\b(?:stop|stoppe|arrete de parler|tais toi)\b', demande)
                 and not re.search(r'\b(?:ne|n)\s+(?:t\s+)?arrete\s+pas\b', demande))):
            await self.interrupt()
            return
        if rapide and await self.chemin_rapide(phrase):
            return
        pour_agent = phrase
        if self.note_agent:
            pour_agent, self.note_agent = f"{self.note_agent}\n\n{phrase}", None
        try:
            await HUB.agent.send(pour_agent)
        except Exception as exc:
            log.error("Agent : %s", exc)
            await self.on_error(f"Agent : {exc}")
            # Clôt le tour ouvert (phrases d'attente, écran) et le dit à l'oral.
            HUB.agent.emit(AgentEvent("turn_done", text=f"Agent : {exc}",
                                      data={"is_error": True, "injoignable": True}))

    # -- phrases d'attente
    def _stop_fillers(self) -> None:
        if self._filler_task:
            self._filler_task.cancel()
            self._filler_task = None

    async def _filler_loop(self) -> None:
        """Comble les blancs tant que l'agent travaille sans rien dire."""
        said, last, last_key = 0, None, None
        while said < FILLER_MAX and not self.muted:
            await asyncio.sleep(0.5)
            now = time.monotonic()
            if self.speaking or self.text_open or HUB.oldest_permission():
                self.last_activity = now
            elif now - self.last_activity >= (
                FILLER_DELAY if not said
                else FILLER_NOUVELLE if self.activity_now.key not in (last_key, "wrap_up", "thinking")
                else FILLER_REPEAT):
                spoken_activity = self.activity_now
                last = fillers.pick(spoken_activity, last_key, last)
                last_key = spoken_activity.key
                # Ne pas lire une phrase encore en attente si l'activité a changé.
                self.speaker.say_waiting(
                    last, self.phase_now,
                    lambda activity=spoken_activity: (
                        self.activity_now is activity and HUB.agent.busy and not self.muted
                    ),
                )
                self.last_activity = now
                said += 1

    # -- ce que fait l'agent
    async def on_agent_event(self, ev: AgentEvent) -> None:
        if self.speaker is None:
            return
        log.debug("agent %s %r (muted=%s)", ev.kind, ev.text[:60], self.muted)
        # Seul ce qui s'entend compte : une suite d'actions rapides reste un silence.
        if ev.kind in ("turn_start", "text_delta", "text_break"):
            self.last_activity = time.monotonic()
        if ev.kind == "tool_start":
            self.activity_now = fillers.describe(ev.tool_name, ev.data.get("input"))
            self.phase_now = phase_orbe(ev.tool_name, ev.data.get("input"), self.activity_now)
        elif ev.kind == "tool_end":
            self.activity_now = fillers.WRAPPING_UP
            self.phase_now = "thinking"
        if ev.kind == "text_delta":
            self.text_open = True
        elif ev.kind == "text_break":
            self.text_open = False

        if ev.kind == "turn_start":
            self.muted, self.spoke_this_turn, self.text_open = False, False, False
            self.activity_now, self.phase_now = fillers.THINKING, "thinking"
            self._stop_fillers()
            if FILLER_DELAY > 0 and FILLER_MAX > 0:
                self._filler_task = asyncio.create_task(self._filler_loop())
        elif ev.kind == "turn_done":
            CHRONO.marque("fin_tour")
            self.text_open = False
            self._stop_fillers()

        if ev.kind == "text_delta" and not self.muted:
            self._spoken_text = (self._spoken_text + ' ' + ev.text)[-10000:]
            self.spoke_this_turn = True
            self.speaker.say(ev.text)
        elif ev.kind == "text_break" and not self.muted:
            self.speaker.end()
        elif ev.kind == "permission_request":
            self.speaker.end()
            self.speaker.say("J'ai besoin de ton autorisation, regarde l'écran. ")
            self.speaker.end()
        elif ev.kind == "turn_done" and ev.data.get("is_error") and not self.muted:
            if ev.data.get("injoignable"):
                self.speaker.say("Désolé, je n'arrive pas à joindre mon assistant. "
                                 "Réessaie dans un instant. ")
                self.speaker.end()
            elif ev.data.get("crash"):
                # Claude Code a planté : il est relancé tout seul, la demande est perdue.
                self.speaker.say("Désolé, j'ai eu un souci technique et je redémarre. "
                                 "Peux-tu répéter ta demande ? ")
                self.speaker.end()
            elif not self.spoke_this_turn and ev.text != "Tâche interrompue.":
                self.speaker.say("Désolé, ça n'a pas marché. Le détail est à l'écran. ")
                self.speaker.end()

    # -- boucle principale
    async def run(self) -> None:
        if self.listener and self.speaker:
            self.listener.start()
            self.speaker.start()
            if GREETING:
                self.speaker.say(GREETING + " ")
                self.speaker.end()
        try:
            while True:
                msg = await self.ws.receive()
                if msg["type"] == "websocket.disconnect":
                    break
                if msg.get("bytes") and self.listener:
                    self.listener.feed(msg["bytes"])
                elif msg.get("text"):
                    await self.on_command(json.loads(msg["text"]))
        finally:
            self._stop_fillers()
            if self.listener:
                await self.listener.stop()
            if self.speaker:
                await self.speaker.stop()

    async def on_command(self, cmd: dict) -> None:
        kind = cmd.get("type")
        if kind == "interrupt":            # bouton « Stop »
            await self.interrupt()
        elif kind == "speech_start" and BARGE_IN and self.speaking:
            self._human_interrupt_until = time.monotonic() + 3.0
            self.muted = True
            self._stop_fillers()
            await self.shut_up()
            await HUB.agent.interrupt()
        elif kind == "playback":
            self.client_playing = cmd.get("playing") is True
        elif kind == "voice":
            voice_id = cmd.get("voice_id")
            if self.speaker and (voice_id in VOICES.values() or voice_id == resolve_voice(VOICE)):
                self.speaker.voice_id = voice_id
                await self.send_json({"type": "voice_changed", "voice_id": voice_id})
        elif kind == "permission":         # boutons Autoriser / Refuser
            await HUB.answer_permission(cmd.get("id", ""), bool(cmd.get("allow")))
        elif kind == "reset":              # bouton « Nouvelle conversation »
            await self.shut_up()
            await HUB.reset()
        elif kind == "carte_action":       # bouton d'une carte (pont postMessage)
            phrase = carte_action(cmd.get("action"), cmd.get("chemin"), HUB.carte)
            if phrase is None:
                log.info("Clic de carte refusé : %r", {k: cmd.get(k) for k in ("action", "chemin")})
                return
            await self.send_json({"type": "transcript", "role": "user",
                                  "text": f"[{ACTIONS_CARTE[cmd['action']][0]}]"})
            await self.on_user_turn(phrase, confirmation_carte=cmd.get('action') == 'envoyer')
        elif kind == "say":                # champ texte : écrire au lieu de parler
            text = str(cmd.get("text", "")).strip()
            if text:
                CHRONO.debut("saisie")
                await self.suggerer(text)
                await self.on_user_turn(text)
        elif kind == "suggestion_ok":      # clic sur « Afficher » d'une pastille
            chemin = await self.anticipe.accepter(cmd.get("id"))
            if chemin:
                await HUB._check_cartes()      # affichée par le chemin habituel des cartes
            else:
                await self.send_json({"type": "suggestion_perimee"})
        elif kind == "entourage":          # interrupteur « Seul / Avec du monde »
            self.entourage = entourage_valide(cmd.get("valeur"))
        elif kind == "lecture":            # la page commence ou finit de jouer la voix
            if cmd.get("en_cours") is True:
                self.lecture_page = True
                if cmd.get("phase") == "voice":
                    CHRONO.marque("lecture")
            elif self.lecture_page:
                self.lecture_page, self.fin_lecture_page = False, time.monotonic()

# ------------------------------------------------------------------ serveur

@contextlib.asynccontextmanager
async def lifespan(_app):
    await HUB.start_agent()
    yield
    if HUB.agent:
        await HUB.agent.stop()
    if JEV:
        await JEV.close()


app = fastapi.FastAPI(title="JARVIS x Gradium", lifespan=lifespan)


# Clé Gradium de remplacement : collée dans les paramètres, gardée par ce navigateur
# seulement, envoyée à chaque démarrage. Sert quand la clé du .env n'a plus de crédits.
# Jamais écrite sur le disque ni dans les journaux.
CLE_GRADIUM = re.compile(r"[A-Za-z0-9_.\-]{8,200}")


def cle_gradium(start: dict) -> str | None:
    """La clé des paramètres de la page, ou None pour celle du .env.
    ValueError si ce qui a été collé n'a pas la forme d'une clé."""
    cle = start.get("gradium_key")
    if cle is None or (isinstance(cle, str) and not cle.strip()):
        return None
    if not isinstance(cle, str) or not CLE_GRADIUM.fullmatch(cle.strip()):
        raise ValueError("clé Gradium des paramètres invalide")
    return cle.strip()


def allowed_origin(origin: str | None) -> bool:
    # Le serveur peut lancer des actions sur ta machine : seule la page
    # servie par Jarvis lui-même a le droit de s'y connecter.
    if origin in {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}:
        return True
    # Démo en ligne seulement (tunnel HTTPS, proxy) : JARVIS_ALLOWED_ORIGIN_SUFFIX.
    # « .exemple.fr » accepte les sous-domaines, « demo.exemple.fr » ce seul nom.
    # Vide par défaut : rien d'autre que la machine locale.
    if not origin or not origin.startswith("https://"):
        return False
    host = (urllib.parse.urlsplit(origin).hostname or "").lower()
    for entry in os.environ.get("JARVIS_ALLOWED_ORIGIN_SUFFIX", "").split(","):
        entry = entry.strip().lower().removeprefix("https:").lstrip("/")
        if not entry or entry == ".":
            continue
        if entry.startswith(".") and host.endswith(entry) and len(host) > len(entry):
            return True
        if host == entry:
            return True
    return False


@app.websocket("/ws")
async def ws_endpoint(ws: fastapi.WebSocket):
    if not allowed_origin(ws.headers.get("origin")):
        await ws.close(code=4003)
        return
    await ws.accept()
    start = await ws.receive_json()
    text_only = start.get("text_only") is True
    try:
        api_key = cle_gradium(start)
    except ValueError as exc:
        await ws.send_json({"type": "error", "message": f"{exc} : corrige-la ou retire-la"})
        await ws.close()
        return
    if not (api_key or GRADIUM_API_KEY) and not text_only:
        await ws.send_json({"type": "error", "message": "Clé Gradium manquante : GRADIUM_API_KEY dans .env, "
                                                        "ou une clé dans les paramètres"})
        await ws.close()
        return
    # Une seule page à la fois. Une nouvelle page ne coupe jamais en silence celle
    # qui est active : elle est refusée (4001) et propose « Reprendre ici ». Ce n'est
    # qu'après ce clic (takeover) que l'ancienne est fermée (4000), avec le même bouton.
    if HUB.session:
        if not start.get("takeover"):
            await ws.close(code=4001, reason="Jarvis est déjà ouvert sur un autre écran")
            return
        with contextlib.suppress(Exception):
            await HUB.session.ws.close(code=4000, reason="Jarvis a été repris sur un autre écran")
    session = VoiceSession(ws, resolve_voice(start.get("voice_id") or VOICE), text_only=text_only,
                           api_key=api_key, haut_parleur=start.get("haut_parleur") is not False,
                           entourage=start.get("entourage"))
    HUB.session = session
    # Une page qui arrive (ou revient) s'ouvre sur l'accueil : aucune carte n'est
    # rejouée. Seule la page qui affiche déjà la carte (elle passe du texte à la
    # voix) la garde, et les boutons de la carte restent valables pour elle.
    if not (HUB.carte and start.get("carte") == HUB.carte["chemin"]):
        HUB.carte = None
    await session.send_json({"type": "hello", "activity": HUB.activity,
                             "busy": HUB.agent.busy, "fiche": HUB.fiches.view(DATA_DIR)})
    try:
        await session.run()
    except fastapi.WebSocketDisconnect:
        pass
    finally:
        if HUB.session is session:
            HUB.session = None


@app.post("/api/cle-gradium")
async def verifier_cle_gradium(request: fastapi.Request):
    """Demande à Gradium si la clé collée dans les paramètres marche et ce qu'il lui
    reste, avant que la page ne l'enregistre. La clé n'est ni gardée ni journalisée."""
    if not allowed_origin(request.headers.get("origin")):
        raise fastapi.HTTPException(status_code=403)
    try:
        cle = cle_gradium(await request.json())
    except (ValueError, json.JSONDecodeError):
        return {"ok": False, "raison": "Ce n'est pas une clé Gradium : vérifie le copier-coller"}
    if cle is None:
        return {"ok": False, "raison": "Colle une clé Gradium"}
    client = gradium.client.GradiumClient(base_url=GRADIUM_BASE_URL, api_key=cle)
    try:
        credits = await asyncio.wait_for(client.credits(), timeout=10)
    except aiohttp.ClientResponseError as exc:
        if exc.status in (401, 403):
            return {"ok": False, "raison": "Gradium refuse cette clé (invalide ou expirée)"}
        return {"ok": False, "raison": f"Gradium a répondu une erreur ({exc.status}), réessaie"}
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return {"ok": False, "raison": "Gradium injoignable, réessaie dans un instant"}
    restants = credits.get("remaining_credits")
    if isinstance(restants, (int, float)) and restants <= 0:
        return {"ok": False, "raison": "Cette clé n'a plus de crédits"}
    return {"ok": True, "restants": restants}


@app.get("/api/info")
async def info():
    """Pour la page : ce qui est configuré, ce qui manque."""
    from agents.base import find_executable
    cli = {"claude": "claude", "codex": "codex", "gemini": "gemini"}.get(AGENT_NAME, AGENT_NAME)
    return {
        "agent": HUB.agent.name if HUB.agent else AGENT_NAME,
        "workdir": str(WORKDIR),
        "fiche": HUB.fiches.view(DATA_DIR),
        "voices": [{"name": n, "voice_id": v} for n, v in VOICES.items()],
        "default_voice_id": resolve_voice(VOICE),
        "checks": {
            "gradium_key": bool(GRADIUM_API_KEY),
            "agent_cli": find_executable(cli) is not None or bool(os.environ.get("JARVIS_CLAUDE_BIN")),
            "agent_cli_name": cli,
        },
    }


@app.get("/cartes/{chemin:path}")
async def carte(chemin: str):
    """Sert une carte d'une feature, et rien d'autre du dossier de travail."""
    fichier = (WORKDIR / chemin).resolve()
    if not CARTE_CHEMIN.match(chemin) or WORKDIR not in fichier.parents or not fichier.is_file():
        raise fastapi.HTTPException(status_code=404)
    return FileResponse(fichier, media_type="text/html", headers=CARTE_ENTETES)


@app.get("/documents/{chemin:path}")
async def document(chemin: str):
    """Sert un PDF produit par une feature (mandat, sélection), et rien d'autre."""
    fichier = (WORKDIR / chemin).resolve()
    if not DOCUMENT_CHEMIN.match(chemin) or WORKDIR not in fichier.parents or not fichier.is_file():
        raise fastapi.HTTPException(status_code=404)
    return FileResponse(fichier, media_type="application/pdf", headers={
        "Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store", "Content-Disposition": f'inline; filename="{fichier.name}"'})


@app.get("/apercu-pdf/{chemin:path}")
async def apercu_pdf(chemin: str, page: int = 0):
    """Aperçu du seul PDF autorisé, rendu localement sans modifier le document."""
    fichier = (WORKDIR / chemin).resolve()
    if not DOCUMENT_CHEMIN.fullmatch(chemin) or WORKDIR not in fichier.parents or not fichier.is_file():
        raise fastapi.HTTPException(status_code=404)
    try:
        import pypdfium2 as pdfium
        with pdfium.PdfDocument(str(fichier)) as pdf:
            if page == 0:
                return {"pages": len(pdf)}
            if page < 1 or page > len(pdf):
                raise fastapi.HTTPException(status_code=404)
            feuille = pdf[page - 1]
            try:
                image = feuille.render(scale=1.3).to_pil()
                tampon = io.BytesIO()
                image.save(tampon, format="PNG")
                return Response(tampon.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
            finally:
                feuille.close()
    except (OSError, ValueError, RuntimeError) as exc:
        raise fastapi.HTTPException(status_code=500, detail="Impossible d'afficher le PDF.") from exc


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/")
async def index():
    return FileResponse(ROOT / "static" / "index.html")


def installer_portefeuille() -> None:
    """Portefeuille de départ de l'agence (mandats versionnés dans data/mandats/docs/portefeuille/),
    comme le stock de biens : installé une seule fois, jamais par-dessus un registre existant.
    Appelé au lancement du serveur seulement (pas à l'import : les tests gardent un dossier vide)."""
    try:
        sys.path.insert(0, str(WORKDIR / ".claude" / "skills" / "mandat" / "scripts"))
        import portefeuille  # noqa: E402
        copies = portefeuille.installer(WORKDIR)
        if copies:
            log.info("Portefeuille de départ installé : %d fichiers", len(copies))
    except Exception as exc:  # le démarrage ne dépend jamais de ce confort
        log.warning("Portefeuille de départ non installé : %s", exc)


if __name__ == "__main__":
    import threading
    import webbrowser

    import uvicorn

    url = f"http://127.0.0.1:{PORT}"
    print(f"\n  JARVIS x Gradium -> {url}   (Ctrl+C pour arrêter)\n")
    if os.environ.get("JARVIS_OPEN_BROWSER", "true").lower() == "true":
        threading.Timer(1.5, webbrowser.open, [url]).start()
    # Jamais exposé directement sur le réseau : voir HOST.
    installer_portefeuille()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
