"""Outils partagés par les scripts du skill acquereur.

Lecture des fiches au format commun (data/schema/commun.schema.json), chemins
du projet, mise en forme des montants et des textes. Bibliothèque standard
seulement : rien à installer.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import sys
import unicodedata

# scripts/ -> acquereur/ -> skills/ -> .claude/ -> workspace/ -> jarvis/ -> projet
ICI = pathlib.Path(__file__).resolve().parent
WORKSPACE = ICI.parents[3]
PROJET = ICI.parents[5]

EXEMPLES = PROJET / "data" / "acquereurs" / "docs" / "exemples"
# Paquet Poliris de démonstration (Annonces.csv, Config.txt, Photos.cfg, photos) :
# une agence fictive sur deux secteurs, Haut-Rhin et Lyon nord, biens fictifs.
# Un vrai export d'agence se branche avec JARVIS_FLUX_ANNONCES (dossier, .zip ou URL).
FLUX_DEMO = EXEMPLES / "flux"
# Médianes DVF des communes de la démo, pour fonctionner sans réseau (agrégats seulement).
DVF_GRAINE = EXEMPLES / "dvf-cache.json"
# Stock importé du flux, au format commun, dans le dossier de travail (non versionné).
DOSSIER_STOCK = ("acquereurs", "stock")
# Biens créés par l'équipe : les mandats, et la fiche de bien commune si elle est
# rangée à part. Un dossier absent est simplement ignoré.
DOSSIERS_MANDATS = ("mandats", "biens")


def sortie_utf8() -> None:
    """Console Windows : force l'UTF-8 pour ne pas casser les accents du JSON."""
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def repondre(resultat: dict, code: int = 0) -> None:
    """Un script répond toujours par un JSON sur la sortie standard."""
    print(json.dumps(resultat, ensure_ascii=False, indent=2))
    sys.exit(code)


def echec(message: str, **extra) -> None:
    repondre({"success": False, "erreur": message, **extra}, code=1)


def journal(message: str) -> None:
    """Une ligne de mise au point sur la sortie d'erreur, seulement avec DEBUG=true (réglage du socle)."""
    if os.environ.get("DEBUG", "").lower() == "true":
        print(f"[acquereur] {message}", file=sys.stderr)


def aujourd_hui() -> str:
    return dt.date.today().isoformat()


# ------------------------------------------------------------------ fiches

def lire_json(chemin: pathlib.Path) -> dict:
    return json.loads(chemin.read_text("utf-8"))


def ecrire_json(chemin: pathlib.Path, donnees: dict) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2) + "\n", "utf-8")


def champ(bloc: dict | None, cle: str) -> tuple[str, object]:
    """Lit un champ { etat, valeur }. Renvoie (etat, valeur).

    etat vaut "absent" si le sujet n'a jamais été abordé : ce n'est pas un « non ».
    """
    if not isinstance(bloc, dict) or cle not in bloc:
        return "absent", None
    c = bloc[cle]
    if not isinstance(c, dict):
        return "absent", None
    return c.get("etat", "absent"), c.get("valeur")


def valeur(bloc: dict | None, cle: str, defaut=None):
    """La valeur d'un champ renseigné, sinon `defaut`."""
    etat, v = champ(bloc, cle)
    return v if etat == "renseigne" else defaut


def renseigne(v) -> dict:
    return {"etat": "renseigne", "valeur": v}


# ------------------------------------------------------------------ textes

def normaliser(texte: str) -> str:
    """Minuscules, sans accents ni ponctuation : « Écully » -> « ecully »."""
    texte = unicodedata.normalize("NFD", str(texte).lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texte).split())



def euros(montant: float) -> str:
    """245000 -> « 245 000 € » (espace fine insécable, comme en français)."""
    return f"{int(round(montant)):,}".replace(",", " ") + " €"


def euros_oral(montant: float) -> str:
    """245000 -> « 245 000 euros », pour la voix."""
    return f"{int(round(montant)):,}".replace(",", " ") + " euros"


def pourcent(x: float) -> str:
    return f"{x:.0f} %"
