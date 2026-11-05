"""Tests des filtres Jinja2 et de l'arrondi monétaire (tâche 1)."""

import jinja2


# --- lettres ---------------------------------------------------------------


def test_lettres_nombre_simple(mandat):
    assert mandat.lettres(345000) == "trois cent quarante-cinq mille"


def test_lettres_quatre_vingts(mandat):
    assert mandat.lettres(80) == "quatre-vingts"


def test_lettres_undefined(mandat):
    assert mandat.lettres(jinja2.ChainableUndefined()) == ""


def test_lettres_none(mandat):
    assert mandat.lettres(None) == ""


def test_lettres_texte_non_numerique(mandat):
    assert mandat.lettres("pas un nombre") == "pas un nombre"


def test_lettres_booleen(mandat):
    assert mandat.lettres(True) == "True"


# --- euros -------------------------------------------------------------


def test_euros_nombre_entier(mandat):
    assert mandat.euros(345000) == "345 000 €"


def test_euros_nombre_flottant_arrondi(mandat):
    assert mandat.euros(15000.4) == "15 000 €"


def test_euros_undefined(mandat):
    assert mandat.euros(jinja2.ChainableUndefined()) == ""


def test_euros_none(mandat):
    assert mandat.euros(None) == ""


def test_euros_texte_non_numerique(mandat):
    assert mandat.euros("pas un nombre") == "pas un nombre"


def test_euros_booleen(mandat):
    assert mandat.euros(True) == "True"


# --- date_longue ---------------------------------------------------------


def test_date_longue_jour_normal(mandat):
    assert mandat.date_longue("1982-03-14") == "14 mars 1982"


def test_date_longue_premier_jour(mandat):
    assert mandat.date_longue("2026-05-01") == "1er mai 2026"


def test_date_longue_mois_aout(mandat):
    assert mandat.date_longue("2026-08-09") == "9 août 2026"


def test_date_longue_texte_invalide(mandat):
    assert mandat.date_longue("pas une date") == "pas une date"


def test_date_longue_undefined(mandat):
    assert mandat.date_longue(jinja2.ChainableUndefined()) == ""


def test_date_longue_none(mandat):
    assert mandat.date_longue(None) == ""


# --- arrondi_euro ----------------------------------------------------------


def test_arrondi_euro_demi_vers_le_haut(mandat):
    assert mandat.arrondi_euro(17250.5) == 17251
