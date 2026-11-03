#!/usr/bin/env python3
"""Importe le stock de l'agence depuis son flux d'annonces Poliris.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python3 .claude/skills/acquereur/scripts/importer_flux.py
    python3 .claude/skills/acquereur/scripts/importer_flux.py --source export.zip
    python3 .claude/skills/acquereur/scripts/importer_flux.py --source https://.../Annonces.csv

La source par défaut est la variable JARVIS_FLUX_ANNONCES, sinon le paquet de
démonstration (data/acquereurs/docs/exemples/flux/). Brancher un vrai
export d'agence revient à changer cette variable : rien d'autre ne change.

Chaque annonce de vente devient une fiche au format commun dans
acquereurs/stock/<référence>.json. Comme chez les portails, l'import « annule et
remplace » : une annonce absente du nouveau flux sort du stock. Les prix du secteur
(DVF) des communes du stock sont ensuite calculés en arrière-plan.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import dvf  # noqa: E402
from commun import (DOSSIER_STOCK, FLUX_DEMO, WORKSPACE, aujourd_hui, echec, ecrire_json,  # noqa: E402
                    lire_json, repondre, sortie_utf8, valeur)
from poliris import convertir, decouper, lire_paquet, nom_fichier  # noqa: E402

META = "_import.json"


def source_par_defaut() -> str:
    return os.environ.get("JARVIS_FLUX_ANNONCES") or str(FLUX_DEMO)


def dossier_stock(workspace: pathlib.Path) -> pathlib.Path:
    return workspace.joinpath(*DOSSIER_STOCK)


def importer(workspace: pathlib.Path, source: str) -> dict:
    """Lit le flux, remplace le stock, et renvoie le compte rendu de l'import."""
    debut = time.monotonic()
    texte, encodage, config, photos = lire_paquet(source)
    annonces = decouper(texte)
    jour = aujourd_hui()
    fiches, rejets, refs = {}, [], set()
    for champs in annonces:
        fiche, motif = convertir(champs, jour)
        if not fiche:
            rejets.append(motif)
            continue
        nom = nom_fichier(valeur(fiche["feature"], "reference_annonce"))
        if nom in refs:
            rejets.append(f"{nom} : référence en double, seule la première est gardée")
            continue
        refs.add(nom)
        fiches[nom] = fiche

    stock = dossier_stock(workspace)
    stock.mkdir(parents=True, exist_ok=True)
    for ancien in stock.glob("*.json"):  # annule et remplace
        if ancien.stem not in fiches and not ancien.name.startswith("_"):
            ancien.unlink()
    dossier_photos = stock / "photos"
    for nom, fiche in fiches.items():
        # Les photos jointes au paquet sont copiées à côté du stock ; une URL est gardée telle quelle.
        for photo in valeur(fiche["feature"], "photos", []) or []:
            if photo in photos:
                dossier_photos.mkdir(exist_ok=True)
                (dossier_photos / photo).write_bytes(photos[photo].read_bytes())
        ecrire_json(stock / f"{nom}.json", fiche)
    versions = sorted({c[300] for c in annonces if len(c) > 300 and c[300]})
    agences = sorted({c[0] for c in annonces if c and c[0]})
    meta = {
        "source": source, "encodage": encodage, "format": "Poliris",
        "versions_format": versions, "version_config": config.get("Version"),
        "identifiants_agence": agences, "photos_jointes": len(photos), "importe_le": jour,
        "source_modifiee": date_source(source),
        "annonces_lues": len(annonces), "biens_importes": len(fiches), "rejets": rejets,
        "duree_s": round(time.monotonic() - debut, 2),
    }
    ecrire_json(stock / META, meta)
    return meta


def date_source(source: str) -> float | None:
    """Dernière modification d'un fichier ou d'un dossier source local (None pour une URL)."""
    chemin = pathlib.Path(source)
    if not chemin.exists():
        return None
    if chemin.is_dir():
        return max((f.stat().st_mtime for f in chemin.iterdir() if f.is_file()), default=0.0)
    return chemin.stat().st_mtime


def stock_a_jour(workspace: pathlib.Path, source: str) -> bool:
    """Vrai si le stock existe et qu'un fichier source local n'a pas changé depuis l'import."""
    try:
        meta = lire_json(dossier_stock(workspace) / META)
    except (OSError, ValueError):
        return False
    if meta.get("source") != source:
        return False
    return date_source(source) is None or meta.get("source_modifiee") == date_source(source)


def communes_du_stock(workspace: pathlib.Path) -> list[tuple[str, str]]:
    demandes = set()
    for chemin in dossier_stock(workspace).glob("*.json"):
        if chemin.name.startswith("_"):
            continue
        b = lire_json(chemin).get("bien", {})
        if valeur(b, "code_postal") and valeur(b, "ville"):
            demandes.add((valeur(b, "code_postal"), valeur(b, "ville")))
    return sorted(demandes)


def main() -> None:
    sortie_utf8()
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source", default=source_par_defaut(), help="Annonces.csv, archive .zip ou URL")
    p.add_argument("--attendre-dvf", action="store_true", help="calculer les prix du secteur avant de rendre la main")
    p.add_argument("--sans-dvf", action="store_true")
    p.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = p.parse_args()
    workspace = pathlib.Path(args.workspace).resolve()
    try:
        meta = importer(workspace, args.source)
    except (OSError, ValueError) as exc:
        echec(f"Flux illisible : {exc}")
    dvf_res = None
    if not args.sans_dvf:
        demandes = communes_du_stock(workspace)
        dvf_res = dvf.actualiser(workspace, demandes) if args.attendre_dvf \
            else {"arriere_plan": dvf.lancer_en_arriere_plan(workspace, demandes)}
    n = meta["biens_importes"]
    repondre({"success": True,
              "resume_oral": f"Stock mis à jour : {n} bien{'s' if n > 1 else ''} en vente.",
              **meta, "dvf": dvf_res})


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        echec(f"{exc.__class__.__name__} : {exc}")
