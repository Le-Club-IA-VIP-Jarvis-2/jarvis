"""À qui tu parles : règles locales, sans modèle (adresse.classer)."""

import pytest

from adresse import classer


@pytest.mark.parametrize("phrase", [
    "Jarvis, affiche le mandat Keller",
    "stop",
    "affiche le mandat Keller",
    "tu peux montrer la carte de l'estimation",
    "est-ce que tu peux préparer le mail",
])
def test_adresse(phrase):
    assert classer(phrase, fenetre_ouverte=False)[0] == "adresse"


@pytest.mark.parametrize("phrase", [
    "Muriel, tu as vu le dossier ?",
    "euh",
    "hmm ouais",
    "ok",
    "Colmar",
])
def test_pas_adresse(phrase):
    assert classer(phrase, fenetre_ouverte=False)[0] == "pas_adresse"


@pytest.mark.parametrize("phrase", [
    "nouvelle estimation pour une maison à Colmar",   # vocabulaire métier seul
    "le mandat Keller est bien signé",
    "tu crois que le prix est bon",                   # tutoiement sans autre indice
])
def test_incertain(phrase):
    assert classer(phrase, fenetre_ouverte=False)[0] == "incertain"


def test_fenetre_de_conversation():
    assert classer("oui", fenetre_ouverte=True)[0] == "adresse"
    assert classer("nouvelle estimation pour une maison à Colmar", fenetre_ouverte=True)[0] == "adresse"
    assert classer("euh", fenetre_ouverte=True)[0] == "pas_adresse"
    assert classer("Muriel, tu as vu ?", fenetre_ouverte=True)[0] == "pas_adresse"


def test_politesse_seule_ne_plante_pas():
    assert classer("tu peux", fenetre_ouverte=False)[0] == "pas_adresse"


def test_raison_sans_le_texte():
    decision, raison = classer("Muriel, tu as vu le dossier Keller ?", fenetre_ouverte=False)
    assert "Keller" not in raison and "Muriel" not in raison
