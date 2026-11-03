"""Repères des notaires d'Alsace-Moselle, là où DVF n'existe pas (Haut-Rhin).

DVF ne couvre ni le Bas-Rhin, ni le Haut-Rhin, ni la Moselle : leurs ventes relèvent
du livre foncier. Les notaires d'Alsace-Moselle publient en revanche des prix médians
(base PERVAL), recopiés à la main, avec leur source et leur période, dans
data/acquereurs/docs/exemples/reperes-notaires-haut-rhin.json.

Un repère n'est PAS un prix du quartier : c'est une médiane à l'échelle d'une commune,
d'un secteur des notaires ou du département. Le texte affiché et lu le dit toujours.
- Appartements anciens : prix au m² médian.
- Maisons anciennes, terrains à bâtir : prix de vente médian (pas au m²).
"""

from __future__ import annotations

import json
from functools import lru_cache

from commun import EXEMPLES, normaliser, valeur

FICHIER = EXEMPLES / "reperes-notaires-haut-rhin.json"
SOURCE_COURTE = "notaires d'Alsace-Moselle"


@lru_cache(maxsize=1)
def charger() -> dict:
    try:
        return json.loads(FICHIER.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _secteur_de(ville: str, donnees: dict) -> str | None:
    voulu = normaliser(ville)
    for secteur, communes in donnees.get("rattachements", {}).get("secteurs", {}).items():
        if voulu in {normaliser(c) for c in communes}:
            return secteur
    return None


def _par_nom(table: dict, nom: str | None) -> dict | None:
    if not nom:
        return None
    voulu = normaliser(nom)
    return next((v for k, v in table.items() if normaliser(k) == voulu), None)


def repere(fiche: dict) -> dict | None:
    """Le repère le plus précis publié pour ce bien : commune, secteur, commune voisine, département.

    Renvoie None si le type de bien n'a pas de repère (local commercial, immeuble...).
    """
    donnees = charger()
    b = fiche.get("bien", {})
    type_bien = valeur(b, "type_bien")
    table = donnees.get("reperes", {}).get(type_bien)
    if not table:
        return None
    ville = valeur(b, "ville")
    secteur = _secteur_de(ville or "", donnees)
    voisin = False
    choix = _par_nom(table.get("communes", {}), ville) or _par_nom(table.get("secteurs", {}), secteur)
    if not choix and secteur:
        # Rien de publié pour la commune ni pour son secteur : la commune qui donne son nom
        # au secteur (Saint-Louis pour Huningue), annoncée comme repère voisin.
        choix = _par_nom(table.get("communes", {}), secteur)
        voisin = choix is not None
    choix = choix or table.get("departement")
    if not choix:
        return None
    perimetre = choix["perimetre"].replace("commune de ", "commune voisine de ", 1) if voisin else choix["perimetre"]
    return {"libelle": table["libelle"], "mesure": table["mesure"], "perimetre": perimetre,
            "valeur": choix["valeur"], "evolution_pct": choix.get("evolution_pct"), "voisin": voisin,
            "periode": donnees.get("periode_courte", ""), "source": SOURCE_COURTE,
            "publication": donnees.get("publie_le", "")}


def texte_evolution(e: float | None, oral: bool = False) -> str:
    """« en baisse de 4 % sur un an », « stable sur un an », ou rien."""
    if e is None:
        return ""
    if abs(e) < 1:
        return "stable sur un an"
    pct = "pour cent" if oral else " %"
    return f"en {'hausse' if e > 0 else 'baisse'} de {round(abs(e))} {pct} sur un an".replace("  ", " ")
