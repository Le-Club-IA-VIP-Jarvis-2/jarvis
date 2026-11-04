#!/usr/bin/env python3
"""Fiche acquéreur imprimable, en PDF.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python .claude/skills/acquereur/scripts/fiche_pdf.py acquereurs/2026-11-04-01.json

Écrit acquereurs/documents/<fiche>-fiche.pdf : contact, recherche, sélection en
cours (avec les pistes proches et leur écart) et historique des envois. Lit
seulement la fiche et les biens, ne modifie rien. Réponse : un JSON.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from carte import nom_contact  # noqa: E402
from commun import WORKSPACE, echec, lire_json, repondre, sortie_utf8, valeur  # noqa: E402
from documents_pdf import pdf_disponible, pdf_fiche  # noqa: E402
from rapprochement import charger_biens, classer, lire_criteres, resume_criteres  # noqa: E402


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fiche")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = parser.parse_args()
    workspace = pathlib.Path(args.workspace).resolve()
    chemin = (workspace / args.fiche).resolve()
    if chemin.parent != workspace / "acquereurs" or not chemin.is_file():
        echec(f"Fiche acquéreur introuvable : {args.fiche}")
    fiche = lire_json(chemin)
    if fiche.get("type_fiche") != "acquereur":
        echec("Ce n'est pas une fiche acquéreur.")
    if not pdf_disponible():
        echec("Le PDF n'est pas disponible sur ce poste (bibliothèques du mandat absentes).")

    selection = valeur(fiche.get("feature"), "selection") or {}
    par_ref = {b["_ref"]: b for b in charger_biens(workspace)[0]}
    crit, souhaites, _ = lire_criteres(fiche)
    biens = []
    for rang, ref in ([(i, r) for i, r in enumerate(selection.get("correspondants", []), 1)]
                      + [(f"P{i}", r) for i, r in enumerate(selection.get("proches", []), 1)]):
        if ref in par_ref:
            r = classer(par_ref[ref], crit, souhaites) or classer(par_ref[ref], {}, set())
            r["rang"] = rang
            biens.append(r)
    pdf = pdf_fiche(workspace, chemin, fiche, nom_contact(fiche),
                    [c["texte"] + (" (souhaité)" if c["souhaite"] else "") for c in resume_criteres(fiche)], biens)
    repondre({"success": True, "pdf": pdf.relative_to(workspace).as_posix(),
              "resume_oral": f"La fiche de {nom_contact(fiche).replace('M. ', 'monsieur ', 1).replace('Mme ', 'madame ', 1)} est prête en PDF, rangée avec ses documents."})


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        echec(f"{exc.__class__.__name__} : {exc}")
