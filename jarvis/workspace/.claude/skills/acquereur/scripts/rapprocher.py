#!/usr/bin/env python3
"""Cherche les biens qui correspondent à une fiche acquéreur et dessine sa carte.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python3 .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json

- Une fiche nommée « nouveau.json » reçoit son nom définitif, AAAA-MM-JJ-NN.json :
  Jarvis n'a pas à chercher le prochain numéro libre.
- La sélection est enregistrée dans la fiche (feature.selection), la carte dans
  acquereurs/cartes/<fiche>.html.
- Réponse : un JSON sur la sortie standard, avec resume_oral à lire tel quel.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from carte import carte_html  # noqa: E402
from commun import (WORKSPACE, aujourd_hui, champ, echec, ecrire_json, lire_json,  # noqa: E402
                    renseigne, repondre, sortie_utf8)
from rapprochement import charger_biens, rapprocher, resume_oral  # noqa: E402

NOM_DEFINITIF = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{2}$")

# Champs obligatoires d'une fiche acquéreur (data/acquereurs/docs/spec.md).
OBLIGATOIRES = [("contact", "nom"), ("contact", "telephone"), ("criteres", "types_bien"),
                ("criteres", "budget_eur"), ("criteres", "villes")]


def nom_libre(dossier: pathlib.Path) -> pathlib.Path:
    """Le prochain AAAA-MM-JJ-NN.json libre du jour."""
    jour = aujourd_hui()
    for n in range(1, 100):
        chemin = dossier / f"{jour}-{n:02d}.json"
        if not chemin.exists():
            return chemin
    raise RuntimeError("plus de 99 fiches aujourd'hui")


def manquants(fiche: dict) -> list[str]:
    """Les champs obligatoires jamais abordés. Un champ « inconnu » ne bloque pas."""
    return [f"{bloc}.{cle}" for bloc, cle in OBLIGATOIRES if champ(fiche.get(bloc), cle)[0] == "absent"]


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fiche", help="fiche acquéreur, par exemple acquereurs/nouveau.json")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    parser.add_argument("--sans-exemples", action="store_true",
                        help="ignorer les biens de démonstration de data/")
    args = parser.parse_args()

    workspace = pathlib.Path(args.workspace).resolve()
    dossier = workspace / "acquereurs"
    chemin = (workspace / args.fiche).resolve() if not pathlib.Path(args.fiche).is_absolute() \
        else pathlib.Path(args.fiche).resolve()
    if chemin.parent != dossier:
        echec("La fiche doit être dans le dossier acquereurs du dossier de travail.")
    if not chemin.exists():
        echec(f"Fiche introuvable : {args.fiche}")
    try:
        fiche = lire_json(chemin)
    except ValueError as exc:
        echec(f"Fiche illisible, JSON invalide : {exc}")
    if fiche.get("type_fiche") != "acquereur":
        echec("type_fiche doit valoir « acquereur ».")
    if not isinstance(fiche.get("criteres"), dict) and not (fiche.get("feature") or {}).get("criteres_complementaires"):
        echec("La fiche n'a aucun critère de recherche.")

    # Nom définitif pour une nouvelle fiche, sans donnée personnelle dans le nom.
    if not NOM_DEFINITIF.match(chemin.stem):
        ancien, chemin = chemin, nom_libre(dossier)
        ancien.rename(chemin)

    fiche.setdefault("version_schema", 1)
    fiche.setdefault("statut_saisie", "brouillon")
    fiche.setdefault("cree_le", aujourd_hui())
    fiche["modifie_le"] = aujourd_hui()

    biens, avert = charger_biens(workspace, avec_exemples=not args.sans_exemples)
    res = rapprocher(fiche, biens)
    res["avertissements"] = avert + res["avertissements"]

    fiche.setdefault("feature", {})["selection"] = renseigne({
        "date": aujourd_hui(),
        "correspondants": [r["ref"] for r in res["correspondants"]],
        "proches": [r["ref"] for r in res["proches"]],
    })
    ecrire_json(chemin, fiche)

    carte = dossier / "cartes" / f"{chemin.stem}.html"
    carte.parent.mkdir(parents=True, exist_ok=True)
    carte.write_text(carte_html(fiche, res, chemin.name), "utf-8")

    def compact(r):
        return {k: r[k] for k in ("rang", "ref", "titre_oral", "prix", "alertes", "ecarts")}

    repondre({
        "success": True,
        "fiche": chemin.relative_to(workspace).as_posix(),
        "carte": carte.relative_to(workspace).as_posix(),
        "resume_oral": resume_oral(res),
        "correspondants": [compact(r) for r in res["correspondants"]],
        "proches": [compact(r) for r in res["proches"]],
        "nb_biens_parcourus": res["nb_biens_parcourus"],
        "champs_obligatoires_manquants": manquants(fiche),
        "email_connu": champ(fiche.get("contact"), "email")[0] == "renseigne",
        "avertissements": res["avertissements"],
    })


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # toujours une réponse JSON lisible par Jarvis
        echec(f"{exc.__class__.__name__} : {exc}")
