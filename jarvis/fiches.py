"""Enregistre les fiches sans passer par un outil de l'agent.

Réécrire une fiche avec un outil coûte plusieurs secondes à chaque phrase. L'agent
ajoute donc à sa réponse un bloc de quelques mots, jamais lu à voix haute :

    C'est noté. Combien de chambres ?
    <fiche>{"type": "estimation", "champs": {"bien.pieces": 4}}</fiche>

Jarvis le retire du texte et met la fiche à jour aussitôt. Un bloc ne peut écrire
que dans le dossier de sa feature, et uniquement les parties prévues d'une fiche.

Clés d'un bloc :
- type : estimation, mandat ou acquereur (obligatoire)
- champs : les champs à changer. Une valeur simple vaut « renseigné », {"etat": ...}
  garde son état, et null retire le champ
- statut : brouillon (par défaut à la création), a_completer ou complete
- nouvelle : true pour commencer une nouvelle fiche
- reprendre : l'identifiant d'une fiche existante, comme 2026-01-31-01
"""

import datetime
import json
import os
import pathlib
import re

OPEN, CLOSE = "<fiche>", "</fiche>"
MAX_BLOCK = 64 * 1024
FOLDERS = {"estimation": "estimations", "mandat": "mandats", "acquereur": "acquereurs"}
STATUTS = {"brouillon", "a_completer", "complete"}
ETATS = {"renseigne", "inconnu", "sans_objet"}
SECTIONS = {"contact", "bien", "criteres", "feature"}
KEY = re.compile(r"^[a-z][a-z0-9_]*$")
FICHE_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{2}$")
BLOCK = re.compile(re.escape(OPEN) + r".*?(?:" + re.escape(CLOSE) + r"|$)", re.DOTALL)


class FicheError(ValueError):
    """Bloc refusé : la fiche n'a pas été modifiée."""


def strip_blocks(text: str) -> str:
    """Retire les blocs d'un texte complet."""
    return BLOCK.sub("", text).strip()


class StreamFilter:
    """Sépare, au fil de l'eau, ce qui se dit et les blocs de fiche."""

    def __init__(self) -> None:
        self._buffer = ""
        self._in_block = False

    def feed(self, text: str) -> tuple[str, list[str], bool]:
        """Renvoie le texte à dire, les blocs complets, et si un bloc vient de s'ouvrir."""
        self._buffer += text
        spoken, blocks, opened = "", [], False
        while True:
            if self._in_block:
                end = self._buffer.find(CLOSE)
                if end < 0:
                    if len(self._buffer) > MAX_BLOCK:
                        self._buffer, self._in_block = "", False
                        blocks.append("")  # sera refusé, donc signalé
                    return spoken, blocks, opened
                blocks.append(self._buffer[:end])
                self._buffer = self._buffer[end + len(CLOSE):].lstrip()
                self._in_block = False
            else:
                start = self._buffer.find(OPEN)
                if start >= 0:
                    spoken += self._buffer[:start]
                    self._buffer = self._buffer[start + len(OPEN):]
                    self._in_block, opened = True, True
                    continue
                # Le début d'une balise peut arriver à la fin de ce morceau.
                keep = next((n for n in range(len(OPEN) - 1, 0, -1)
                             if self._buffer.endswith(OPEN[:n])), 0)
                cut = len(self._buffer) - keep
                spoken += self._buffer[:cut]
                self._buffer = self._buffer[cut:]
                return spoken, blocks, opened

    def flush(self) -> tuple[str, bool]:
        """Fin du texte : renvoie le reste à dire, et si un bloc est resté incomplet."""
        rest, broken = self._buffer, self._in_block
        self._buffer, self._in_block = "", False
        return ("" if broken else rest), broken


class FicheStore:
    """Écrit les fiches dans le dossier de travail de l'agent."""

    def __init__(self, workdir: pathlib.Path, current: str | None = None):
        self.workdir = pathlib.Path(workdir)
        self.current = current  # chemin relatif de la fiche en cours

    def apply(self, block: str) -> str:
        """Applique un bloc et renvoie le chemin relatif de la fiche écrite."""
        try:
            order = json.loads(block)
        except ValueError as exc:
            raise FicheError("bloc illisible") from exc
        if not isinstance(order, dict):
            raise FicheError("bloc illisible")
        kind = order.get("type")
        if kind not in FOLDERS:
            raise FicheError("type de fiche inconnu")
        statut = order.get("statut")
        if statut is not None and statut not in STATUTS:
            raise FicheError("statut inconnu")
        champs = order.get("champs") or {}
        if not isinstance(champs, dict):
            raise FicheError("champs illisibles")

        path, fiche = self._open(kind, order)
        for key, value in champs.items():
            self._set(fiche, key, value)
        if statut:
            fiche["statut_saisie"] = statut
        today = datetime.date.today().isoformat()
        fiche["modifie_le"] = today

        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(fiche, ensure_ascii=False, indent=2) + "\n", "utf-8")
        os.replace(tmp, path)
        self.current = path.relative_to(self.workdir).as_posix()
        return self.current

    def _open(self, kind: str, order: dict) -> tuple[pathlib.Path, dict]:
        folder = self.workdir / FOLDERS[kind]
        folder.mkdir(parents=True, exist_ok=True)
        resume = order.get("reprendre")
        if resume is not None:
            if not isinstance(resume, str) or not FICHE_ID.match(resume):
                raise FicheError("identifiant de fiche invalide")
            path = folder / f"{resume}.json"
            if not path.exists():
                raise FicheError("fiche à reprendre introuvable")
            return path, self._read(path)
        if self.current and not order.get("nouvelle"):
            path = self.workdir / self.current
            if path.parent == folder and path.exists():
                return path, self._read(path)
        return self._create(folder, kind)

    @staticmethod
    def _read(path: pathlib.Path) -> dict:
        try:
            fiche = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError) as exc:
            raise FicheError("fiche illisible") from exc
        if not isinstance(fiche, dict):
            raise FicheError("fiche illisible")
        return fiche

    @staticmethod
    def _create(folder: pathlib.Path, kind: str) -> tuple[pathlib.Path, dict]:
        today = datetime.date.today().isoformat()
        for number in range(1, 100):
            path = folder / f"{today}-{number:02d}.json"
            if not path.exists():
                return path, {"version_schema": 1, "type_fiche": kind,
                              "statut_saisie": "brouillon", "cree_le": today}
        raise FicheError("trop de fiches aujourd'hui")

    @staticmethod
    def _set(fiche: dict, key: object, value: object) -> None:
        parts = key.split(".") if isinstance(key, str) else []
        if len(parts) == 3 and parts[0] == "proprietaires" and parts[1].isdigit() and int(parts[1]) < 10:
            people = fiche.setdefault("proprietaires", [])
            while len(people) <= int(parts[1]):
                people.append({})
            target, name = people[int(parts[1])], parts[2]
        elif len(parts) == 2 and parts[0] in SECTIONS:
            target, name = fiche.setdefault(parts[0], {}), parts[1]
        else:
            raise FicheError(f"champ refusé : {key}")
        if not KEY.match(name):
            raise FicheError(f"champ refusé : {key}")
        if value is None:
            target.pop(name, None)
        elif isinstance(value, dict) and "etat" in value:
            if value["etat"] not in ETATS or set(value) - {"etat", "valeur"}:
                raise FicheError(f"état refusé : {key}")
            target[name] = value
        else:
            target[name] = {"etat": "renseigne", "valeur": value}
