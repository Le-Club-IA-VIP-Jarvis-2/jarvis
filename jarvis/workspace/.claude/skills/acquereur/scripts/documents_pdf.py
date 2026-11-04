"""PDF de la feature Acquéreurs : la sélection (jointe au mail) et la fiche imprimable.

Aucune nouvelle dépendance : on réutilise le moteur du mandat d'Amine
(skills/mandat/scripts/mandat.py), c'est-à-dire Jinja2 pour le gabarit,
xhtml2pdf pour le PDF, son écriture atomique et l'agence fictive commune
(data/mandats/docs/agence.json). Comme pour le mandat, les gabarits Jinja sont
rangés dans le socle de données : data/acquereurs/docs/modeles/, déclarés dans
data/acquereurs/docs/reglages.json, avec le style du modèle de mandat.

Si ces bibliothèques manquent, pdf_disponible() vaut False : le mail part sans
pièce jointe et on le dit, la recherche et l'envoi ne s'arrêtent jamais pour ça.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

ICI = pathlib.Path(__file__).resolve().parent
SCRIPTS_MANDAT = ICI.parents[1] / "mandat" / "scripts"

try:
    sys.path.insert(0, str(SCRIPTS_MANDAT))
    import mandat as _mandat  # noqa: E402
except Exception:  # skill mandat absent : pas de PDF
    _mandat = None
finally:
    if sys.path and sys.path[0] == str(SCRIPTS_MANDAT):
        sys.path.pop(0)

from commun import PROJET, valeur  # noqa: E402

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def pdf_disponible() -> bool:
    return _mandat is not None and _mandat.DEPENDANCE_ABSENTE is None


def date_longue(d: dt.date) -> str:
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


REGLAGES = PROJET / "data" / "acquereurs" / "docs" / "reglages.json"


def reglages() -> dict:
    """Chemins des modèles et de l'agence, relatifs à la racine du dépôt."""
    return json.loads(REGLAGES.read_text("utf-8"))


def agence() -> dict:
    """L'agence fictive commune, celle des mandats."""
    try:
        return json.loads((PROJET / reglages()["agence"]).read_text("utf-8"))
    except (OSError, ValueError):
        return {"nom_commercial": "Agence de démonstration", "adresse_siege": "", "email": ""}


def dossier_documents(workspace: pathlib.Path) -> pathlib.Path:
    d = workspace / "acquereurs" / "documents"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _rendre(cle_modele: str, contexte: dict, cible: pathlib.Path) -> pathlib.Path:
    html = _mandat.rendre_html(contexte, PROJET / reglages()[cle_modele])
    _mandat.ecrire_pdf(html, cible)
    return cible


def _bien_pdf(r: dict) -> dict:
    origine = r.get("origine", "")
    return {"ref": r["ref"], "titre": r["titre"], "lieu": r["lieu"], "secteur": r.get("secteur", ""),
            "prix": r["prix"], "atouts": r.get("atouts", []), "photo_data": r.get("photo_data"),
            "badge": origine if "mandat" in origine.lower() else "", "rang": r.get("rang", ""),
            "ecarts": r.get("ecarts", []) if r.get("categorie") == "proche" else []}


def pdf_selection(workspace: pathlib.Path, nom_fiche: str, nom: str, criteres: list[str],
                  biens: list[dict]) -> pathlib.Path | None:
    """acquereurs/documents/<fiche>-selection.pdf, ou None si le PDF est impossible."""
    if not pdf_disponible():
        return None
    cible = dossier_documents(workspace) / f"{pathlib.Path(nom_fiche).stem}-selection.pdf"
    return _rendre("modele_selection", {
        "agence": agence(), "nom": nom, "date": date_longue(dt.date.today()),
        "criteres": criteres, "biens": [_bien_pdf(r) for r in biens]}, cible)


def pdf_fiche(workspace: pathlib.Path, chemin_fiche: pathlib.Path, fiche: dict, nom: str,
              criteres: list[str], biens: list[dict]) -> pathlib.Path | None:
    """acquereurs/documents/<fiche>-fiche.pdf : la fiche acquéreur imprimable."""
    if not pdf_disponible():
        return None
    contact = fiche.get("contact") or {}
    feature = fiche.get("feature") or {}
    tel = valeur(contact, "telephone") or ""
    tel = " ".join(tel[i:i + 2] for i in range(0, len(tel), 2))

    def ligne(etiquette, bloc, cle, texte=None):
        etat = (bloc.get(cle) or {}).get("etat") if isinstance(bloc.get(cle), dict) else None
        v = texte if texte is not None else valeur(bloc, cle)
        manque = {"inconnu": "inconnu", "sans_objet": "sans objet"}.get(etat, "à compléter")
        return {"etiquette": etiquette, "valeur": v if v not in (None, "") else "", "manque": manque}

    statuts = {"brouillon": "brouillon", "a_completer": "à compléter", "complete": "complète"}
    selection = valeur(feature, "selection") or {}
    return _rendre("modele_fiche", {
        "agence": agence(), "nom": nom, "nom_fiche": chemin_fiche.name,
        "date": date_longue(dt.date.today()),
        "statut": statuts.get(fiche.get("statut_saisie"), fiche.get("statut_saisie") or "brouillon"),
        "cree_le": fiche.get("cree_le", ""), "modifie_le": fiche.get("modifie_le", ""),
        "contact": [ligne("Nom", contact, "nom", nom if valeur(contact, "nom") else None),
                    ligne("Téléphone", contact, "telephone", tel or None),
                    ligne("Mail", contact, "email")],
        "criteres": criteres,
        "projet": [ligne("Délai", feature, "delai"), ligne("Financement", feature, "financement"),
                   ligne("Commentaire", feature, "commentaire")],
        "selection_date": selection.get("date", ""),
        "biens": [_bien_pdf(r) for r in biens],
        "envois": valeur(feature, "envois", []) or [],
    }, dossier_documents(workspace) / f"{chemin_fiche.stem}-fiche.pdf")
