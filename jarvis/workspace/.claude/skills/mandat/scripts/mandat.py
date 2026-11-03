"""Moteur du mandat de vente, pour le skill Jarvis "mandat".

Deux commandes, lancées depuis `jarvis/workspace/` :

    python .claude/skills/mandat/scripts/mandat.py apercu mandats/<fichier>.json
    python .claude/skills/mandat/scripts/mandat.py valider mandats/<fichier>.json

`apercu` contrôle une fiche mandat, calcule les montants et rend le modèle
d'Amine en brouillon HTML. `valider` numérote au registre et produit le PDF.

`bien.prix_vente_eur` est le prix affiché, honoraires inclus. Le net vendeur
vaut ce prix moins les honoraires TTC, quelle que soit la partie qui les
supporte (`feature.honoraires_charge`).
"""

import datetime
from decimal import ROUND_HALF_UP, Decimal

import jinja2
from num2words import num2words

# --- Filtres et mise en forme ----------------------------------------------
#
# Ces filtres sont enregistrés dans l'environnement Jinja2 du modèle d'Amine.
# Ils ne doivent jamais lever d'exception : une fiche incomplète contient des
# valeurs `jinja2.Undefined` (via `ChainableUndefined`), et le texte libre
# d'une fiche saisie à la voix peut contenir n'importe quoi. Sur une entrée
# inattendue, `lettres` et `euros` rendent une chaîne vide pour une valeur
# absente (`Undefined` ou `None`), ou la valeur convertie en texte si elle
# n'est pas un nombre. `date_longue` rend la valeur telle quelle (en texte)
# si elle n'est pas une date ISO valide.

MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def _absente(valeur) -> bool:
    """Vrai pour une valeur manquante : Undefined (et ses sous-classes) ou None."""
    return isinstance(valeur, jinja2.Undefined) or valeur is None


def _est_nombre(valeur) -> bool:
    """Vrai pour un entier ou un flottant, à l'exclusion des booléens."""
    return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)


def arrondi_euro(valeur: float) -> int:
    """Arrondit un montant à l'euro le plus proche, le demi allant vers le haut."""
    return int(Decimal(str(valeur)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _entier(valeur):
    """Ramène un nombre (entier ou flottant) à un entier, en arrondissant les flottants."""
    return arrondi_euro(valeur) if isinstance(valeur, float) else valeur


def lettres(valeur) -> str:
    """Convertit un nombre en toutes lettres, en français, sans l'unité."""
    if _absente(valeur):
        return ""
    if not _est_nombre(valeur):
        return str(valeur)
    return num2words(_entier(valeur), lang="fr")


def euros(valeur) -> str:
    """Met en forme un montant en euros, avec espaces insécables et symbole €."""
    if _absente(valeur):
        return ""
    if not _est_nombre(valeur):
        return str(valeur)
    entier = _entier(valeur)
    signe = "-" if entier < 0 else ""
    chiffres = str(abs(entier))
    groupes = []
    while chiffres:
        groupes.append(chiffres[-3:])
        chiffres = chiffres[:-3]
    milliers = " ".join(reversed(groupes))
    return f"{signe}{milliers} €"


def date_longue(valeur) -> str:
    """Met en forme une date ISO (AAAA-MM-JJ) en texte long, sans locale système."""
    if _absente(valeur):
        return ""
    try:
        date = datetime.date.fromisoformat(str(valeur))
    except (ValueError, TypeError):
        return str(valeur)
    jour = "1er" if date.day == 1 else str(date.day)
    return f"{jour} {MOIS[date.month - 1]} {date.year}"
