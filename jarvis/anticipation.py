"""Le bon document prêt avant d'être demandé.

Quand tu cites un client connu (nom, prénom, ville, « mandat 3 »), Jarvis prépare sa carte
en silence dans workspace/.anticipe/ (dossier que la page ne surveille pas : rien ne
s'affiche tout seul) et propose une petite pastille « Afficher ». La carte n'est copiée à
sa place habituelle (*/cartes/) qu'après ton clic.

Index, score et choix du document : règles pures, sans modèle ni réseau.
"""

import asyncio
import collections
import contextlib
import dataclasses
import json
import logging
import pathlib
import secrets
import shutil
import sys

from adresse import normalize

log = logging.getLogger("jarvis.anticipation")

SEUIL = 0.8                # en dessous, aucune suggestion
GARDES = 10                # rendus gardés dans .anticipe/ pour la session
DOSSIER = ".anticipe"
SCRIPT = pathlib.Path(__file__).with_name("rendu_anticipe.py")
DOSSIERS = {"mandat": "mandats", "estimation": "estimations"}
MOTS_TYPE = {"mandat": "mandat", "mandats": "mandat", "estimation": "estimation",
             "estimations": "estimation", "avis": "estimation"}
NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
           "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14,
           "quinze": 15, "seize": 16, "vingt": 20}


@dataclasses.dataclass(frozen=True)
class Entite:
    type: str                    # « mandat » ou « estimation »
    fiche: str                   # chemin dans le workspace : mandats/2026-11-06-01.json
    noms: tuple[str, ...]        # normalisés
    prenoms: tuple[str, ...]
    ville: str
    numero: int | None           # numéro d'un mandat validé
    titre: str                   # « Mandat n° 2 · Durand, Colmar »

    @property
    def carte(self) -> str:
        """Où la feature range cette carte (même chemin que ses scripts)."""
        if self.type in ("mandat", "liste"):
            return "lecture_mandats/cartes/mandats.html"
        return f"estimations/cartes/{pathlib.Path(self.fiche).stem}.html"


# Tous les mandats : rendu par le chemin rapide de Jev (jamais proposé en pastille).
LISTE_MANDATS = Entite("liste", "mandats", (), (), "", None, "Tous les mandats")


def _valeur(bloc, cle):
    champ = (bloc or {}).get(cle)
    return champ.get("valeur") if isinstance(champ, dict) and champ.get("etat") == "renseigne" else None


def lire_entites(workdir: pathlib.Path) -> list[Entite]:
    entites = []
    for sorte, dossier in DOSSIERS.items():
        for chemin in sorted((workdir / dossier).glob("*.json")):
            try:
                fiche = json.loads(chemin.read_text("utf-8"))
            except (OSError, ValueError):
                continue
            if fiche.get("type_fiche") != sorte:
                continue
            proprios = [p for p in fiche.get("proprietaires") or [] if isinstance(p, dict)]
            noms = tuple(n for n in (normalize(str(_valeur(p, "nom") or "")) for p in proprios) if len(n) >= 3)
            prenoms = tuple(n for n in (normalize(str(_valeur(p, "prenom") or "")) for p in proprios) if len(n) >= 3)
            ville = normalize(str(_valeur(fiche.get("bien"), "ville") or ""))
            f = fiche.get("feature")
            numero = _valeur(f, "numero_mandat") if _valeur(f, "statut_mandat") == "valide" else None
            numero = numero if isinstance(numero, int) else None
            qui = ", ".join(x for x in (" et ".join(n.title() for n in dict.fromkeys(noms)), ville.title()) if x)
            tete = (f"Mandat n° {numero}" if numero else "Mandat") if sorte == "mandat" else "Estimation"
            entites.append(Entite(sorte, f"{dossier}/{chemin.name}", noms, prenoms, ville, numero,
                                  f"{tete} · {qui}" if qui else tete))
    return entites


class Index:
    """Les entités connues, relues seulement quand une fiche change sur le disque."""

    def __init__(self, workdir: pathlib.Path):
        self.workdir = workdir
        self._signature = None
        self._entites: list[Entite] = []

    def entites(self) -> list[Entite]:
        signature = []
        for dossier in DOSSIERS.values():
            for chemin in (self.workdir / dossier).glob("*.json"):
                with contextlib.suppress(OSError):
                    signature.append((chemin.name, chemin.stat().st_mtime_ns))
        signature = tuple(sorted(signature))
        if signature != self._signature:
            self._signature, self._entites = signature, lire_entites(self.workdir)
        return self._entites


def _numero_dit(mots: list[str]) -> int | None:
    for i, mot in enumerate(mots[:-1]):
        if mot in ("mandat", "numero", "n"):
            suivant = mots[i + 1]
            if suivant == "numero" and i + 2 < len(mots):
                suivant = mots[i + 2]
            if suivant.isdigit():
                return int(suivant)
            if suivant in NOMBRES:
                return NOMBRES[suivant]
    return None


def deviner(texte: str, entites: list[Entite]) -> tuple[Entite, float] | None:
    """Le document que tu vas sans doute demander, avec sa confiance, ou None.

    nom + prénom, nom + ville, ou « mandat 3 » : 0,9 ; nom seul : 0,7 ; le mot du type
    (« mandat », « estimation ») ajoute 0,1. Plusieurs fiches à égalité : rien (ambigu).
    """
    mots = normalize(texte).split()
    phrase = f" {' '.join(mots)} "
    dans = lambda x: bool(x) and f" {x} " in phrase  # noqa: E731
    demande = next((MOTS_TYPE[m] for m in mots if m in MOTS_TYPE), None)
    numero = _numero_dit(mots) if "mandat" in mots else None
    scores = []
    for e in entites:
        score = 0.0
        if e.numero and numero == e.numero:
            score = 0.9
        if any(dans(n) for n in e.noms):
            score = max(score, 0.9 if any(dans(p) for p in e.prenoms) or dans(e.ville) else 0.7)
        if score and demande == e.type:
            score += 0.1
        if score:
            scores.append((round(score, 2), e))
    if not scores:
        return None
    meilleur = max(s for s, _ in scores)
    tete = [e for s, e in scores if s == meilleur]
    if meilleur < SEUIL or len(tete) > 1:
        return None
    return tete[0], meilleur


class Anticipateur:
    """Préchargements d'une session : au plus GARDES rendus, retrouvés par un id."""

    def __init__(self, workdir: pathlib.Path):
        self.workdir = workdir
        self.index = Index(workdir)
        self.rendus: collections.OrderedDict[str, dict] = collections.OrderedDict()

    def deviner(self, texte: str) -> tuple[Entite, float] | None:
        return deviner(texte, self.index.entites())

    def _mtime(self, entite: Entite) -> int | None:
        with contextlib.suppress(OSError):
            if entite.type == "liste":   # la plus récente des fiches de mandat, et leur nombre
                fiches = list((self.workdir / "mandats").glob("*.json"))
                return hash((len(fiches), max((f.stat().st_mtime_ns for f in fiches), default=0)))
            return (self.workdir / entite.fiche).stat().st_mtime_ns
        return None

    def precharger(self, entite: Entite) -> str:
        """Lance le rendu en silence (une seule fois par fiche inchangée) et rend son id."""
        mtime = self._mtime(entite)
        for ident, r in self.rendus.items():
            if r["entite"] == entite and r["mtime"] == mtime:
                return ident
        ident = secrets.token_urlsafe(8)
        sortie = f"{DOSSIER}/{ident}.html"
        self.rendus[ident] = {"entite": entite, "mtime": mtime, "sortie": sortie,
                              "tache": asyncio.create_task(self._rendre(entite, sortie))}
        while len(self.rendus) > GARDES:
            _, ancien = self.rendus.popitem(last=False)
            ancien["tache"].cancel()
            with contextlib.suppress(OSError):
                (self.workdir / ancien["sortie"]).unlink()  # notre propre fichier temporaire
        return ident

    async def _rendre(self, entite: Entite, sortie: str) -> bool:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(SCRIPT), entite.type, entite.fiche, sortie, cwd=self.workdir,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        try:
            _, err = await asyncio.wait_for(proc.communicate(), 20)
        except asyncio.TimeoutError:
            proc.kill()
            log.warning("Anticipation : rendu trop long (%s)", entite.type)
            return False
        except asyncio.CancelledError:
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
            await proc.wait()
            raise
        if proc.returncode:
            log.warning("Anticipation : rendu impossible (%s) %s", entite.type,
                        err.decode("utf-8", "replace").strip().splitlines()[-1:] if err else "")
            return False
        return True

    async def accepter(self, ident) -> str | None:
        """Copie la carte préparée à sa place habituelle ; rend son chemin, ou None si refusé."""
        r = self.rendus.get(ident) if isinstance(ident, str) else None
        if r is None:
            return None
        entite = r["entite"]
        mtime = self._mtime(entite)
        if mtime is None:
            return None                       # la fiche a disparu
        ok = await r["tache"]
        if not ok or mtime != r["mtime"]:     # la fiche a changé depuis : on refait le rendu
            r["mtime"] = mtime
            ok = await self._rendre(entite, r["sortie"])
            if not ok:
                return None
        cible = (self.workdir / entite.carte).resolve()
        if self.workdir not in cible.parents:
            return None
        cible.parent.mkdir(parents=True, exist_ok=True)
        temporaire = cible.with_suffix(".tmp")
        shutil.copyfile(self.workdir / r["sortie"], temporaire)
        temporaire.replace(cible)
        return entite.carte

    async def afficher(self, entite: Entite) -> str | None:
        """Rend la carte (ou reprend le rendu préparé) et la met à sa place habituelle."""
        return await self.accepter(self.precharger(entite))
