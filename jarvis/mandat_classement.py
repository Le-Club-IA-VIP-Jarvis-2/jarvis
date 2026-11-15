"""Classement des mandats validés avec les noms choisis."""
import pathlib
from classement_pdf import ranger as ranger_personnalise


def ranger(workspace: pathlib.Path, fiche: dict, pdf: pathlib.Path, fiche_id: str | None = None) -> pathlib.Path:
    return ranger_personnalise(workspace, fiche, pdf, 'mandat-' + (fiche_id or pdf.stem))
