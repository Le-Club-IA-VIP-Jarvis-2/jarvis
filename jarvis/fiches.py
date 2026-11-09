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
import copy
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


def _field(fiche: dict, key: str) -> dict:
    """Le champ d'une fiche, ou {} s'il n'a jamais été abordé."""
    parts = key.split(".")
    if parts[0] == "proprietaires":
        people = fiche.get("proprietaires") or []
        index = int(parts[1])
        return (people[index] if index < len(people) else {}).get(parts[2], {})
    return (fiche.get(parts[0]) or {}).get(parts[1], {})


def _text(value: object) -> str:
    if value is True:
        return "oui"
    if value is False:
        return "non"
    if isinstance(value, dict):
        if "present" in value:
            return " · ".join(filter(None, [_text(value["present"]), _text(value.get("detail", ""))]))
        return " · ".join(_text(v) for v in value.values())
    return str(value).replace("_", " ")


def checklist(fiche: dict, spec: dict) -> dict:
    """Les cartes de ce qui est obligatoire, avec ce qui est déjà renseigné."""
    cards, done, total = [], 0, 0
    for card in spec["cartes"]:
        items = []
        for item in card["champs"]:
            condition = item.get("si", {})
            if any(_field(fiche, k).get("valeur") != v for k, v in condition.items()):
                continue
            fields = [_field(fiche, key) for key in item["cles"]]
            states = [field.get("etat") for field in fields]
            if all(state in ("renseigne", "sans_objet") for state in states):
                state = "fait"
            elif "inconnu" in states:
                state = "inconnu"
            else:
                state = "manquant"
            value = " · ".join(_text(f["valeur"]) for f in fields if "valeur" in f)
            if value and item.get("unite"):
                value += f" {item['unite']}"
            items.append({"cle": item["cles"][0], "libelle": item["libelle"], "etat": state, "valeur": value})
            done += state == "fait"
            total += 1
        if items:
            cards.append({"titre": card["titre"], "champs": items})
    return {"titre": spec["titre"], "statut": fiche.get("statut_saisie", "brouillon"),
            "nom": pathlib.PurePath(fiche.get("_id", "")).stem, "faits": done, "total": total,
            "cartes": cards}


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

    def __init__(self, workdir: pathlib.Path, current: str | None = None, data_dir: pathlib.Path | None = None):
        self.workdir = pathlib.Path(workdir)
        self.current = current  # chemin relatif de la fiche en cours
        self.data_dir = pathlib.Path(data_dir) if data_dir is not None else None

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
        numero = fiche.get("feature", {}).get("numero_mandat", {}) if kind == "mandat" else {}
        if (isinstance(numero, dict) and numero.get("etat") == "renseigne"
                and isinstance(numero.get("valeur"), int) and numero["valeur"] > 0
                and (champs or statut or order.get("reprendre") is not None)):
            raise FicheError("mandat validé : créer une copie pour le corriger")
        for key, value in champs.items():
            self._set(fiche, key, value)
        if kind == "estimation" and champs and not statut and fiche.get("statut_saisie") == "complete":
            fiche["statut_saisie"] = "brouillon"  # une modification doit être confirmée à nouveau
        if kind == "estimation" and statut == "complete" and self.data_dir is not None:
            prix = _field(fiche, "feature.prix")
            v = prix.get("valeur") if prix.get("etat") == "renseigne" else None
            def positif(x):
                return isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x < float("inf")
            valide = positif(v) or (isinstance(v, dict) and positif(v.get("minimum"))
                                    and positif(v.get("maximum")) and v["minimum"] <= v["maximum"])
            if not valide:
                raise FicheError("valeur de vente manquante : demander un prix avant de finaliser")
            try:
                spec = json.loads((self.data_dir / "estimations" / "docs" / "obligatoires.json").read_text("utf-8"))
                controles = checklist(fiche, spec)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise FicheError("impossible de vérifier les champs obligatoires") from exc
            if controles["faits"] != controles["total"]:
                raise FicheError("champs obligatoires manquants ou inconnus : fiche non finalisée")
        if statut:
            fiche["statut_saisie"] = statut
        elif order.get("reprendre") is not None:
            fiche["statut_saisie"] = "brouillon"  # la saisie est rouverte : les cartes reviennent
        today = datetime.date.today().isoformat()
        fiche["modifie_le"] = today

        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(fiche, ensure_ascii=False, indent=2) + "\n", "utf-8")
        os.replace(tmp, path)
        self.current = path.relative_to(self.workdir).as_posix()
        return self.current

    def view(self, data_dir: pathlib.Path) -> dict | None:
        """Les cartes de la fiche en cours de saisie, ou None s'il n'y en a pas.

        Elles apparaissent au premier bloc de la fiche et disparaissent une fois le
        statut final envoyé : la saisie est alors terminée.
        Une feature sans liste d'obligatoires (obligatoires.json) n'a pas de cartes.
        Celle des mandats sert à leur contrôle et n'a pas ce format : pas de cartes non plus.
        """
        if not self.current:
            return None
        try:
            fiche = self._read(self.workdir / self.current)
        except FicheError:
            self.current = None
            return None
        if fiche.get("statut_saisie", "brouillon") != "brouillon":
            return None
        fiche = {**fiche, "_id": self.current}
        folder = FOLDERS.get(fiche.get("type_fiche"))
        try:
            spec = json.loads((data_dir / str(folder) / "docs" / "obligatoires.json").read_text("utf-8"))
        except (OSError, ValueError):
            return None
        if folder == "mandats" and "champs" in spec:
            from mandat_progress import checklist_mandat
            return checklist_mandat(fiche, spec)
        if "cartes" not in spec:
            return None
        return checklist(fiche, spec)

    def _open(self, kind: str, order: dict) -> tuple[pathlib.Path, dict]:
        folder = self.workdir / FOLDERS[kind]
        folder.mkdir(parents=True, exist_ok=True)
        copie = order.get("copie_de")
        if copie is not None:
            if kind != "mandat" or not isinstance(copie, str) or not FICHE_ID.fullmatch(copie):
                raise FicheError("mandat à copier invalide")
            source = (folder / f"{copie}.json").resolve()
            if source.parent != folder.resolve() or not source.is_file():
                raise FicheError("mandat à copier introuvable")
            original = self._read(source)
            numero = original.get("feature", {}).get("numero_mandat", {})
            if (original.get("type_fiche") != "mandat" or not isinstance(numero, dict)
                    or numero.get("etat") != "renseigne" or isinstance(numero.get("valeur"), bool)
                    or not isinstance(numero.get("valeur"), int) or numero["valeur"] < 1):
                raise FicheError("seul un mandat validé peut être copié")
            path, _ = self._create(folder, kind)
            fiche = copy.deepcopy(original)
            fiche["statut_saisie"] = "brouillon"
            fiche["cree_le"] = datetime.date.today().isoformat()
            fiche["feature"]["numero_mandat"] = {"etat": "sans_objet"}
            fiche["feature"].pop("statut_mandat", None)
            fiche["feature"].pop("valide_le", None)
            return path, fiche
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
