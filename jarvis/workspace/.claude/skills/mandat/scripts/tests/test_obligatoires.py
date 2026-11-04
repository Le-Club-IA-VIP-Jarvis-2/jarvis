"""Tests du contrôle des champs obligatoires (`controler`).

Les règles viennent du vrai `data/mandats/docs/obligatoires.json` du dépôt
(chemin calculé depuis l'emplacement de ce fichier, jamais en dur). Les
fiches viennent de `scripts/fixtures/`, écrites pour ce contrôle.
"""

from pathlib import Path

import pytest

RACINE_DEPOT = Path(__file__).resolve().parents[7]
CHEMIN_OBLIGATOIRES = RACINE_DEPOT / "data" / "mandats" / "docs" / "obligatoires.json"
DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture(scope="session")
def regles(mandat):
    return mandat.charger_json(CHEMIN_OBLIGATOIRES)


def charger_fixture(mandat, nom):
    return mandat.charger_json(DOSSIER_FIXTURES / f"{nom}.json")


def test_fiche_complete_appartement_sans_manquant_ni_inconnu(mandat, regles):
    fiche = charger_fixture(mandat, "complet-appartement")
    assert mandat.controler(fiche, regles) == ([], [])


def test_maison_sans_estimation_sans_manquant_ni_inconnu(mandat, regles):
    fiche = charger_fixture(mandat, "maison-sans-estimation")
    assert mandat.controler(fiche, regles) == ([], [])


def test_fiche_incomplete_signale_les_bons_manquants_et_inconnus(mandat, regles):
    fiche = charger_fixture(mandat, "incomplet")
    manquants, inconnus = mandat.controler(fiche, regles)
    assert "feature.etat_civil[1].date_naissance" in manquants
    assert "feature.lots[0].surface_privative_m2" in manquants
    assert "feature.copropriete" in inconnus


def test_regime_matrimonial_exige_seulement_pour_l_indice_marie(mandat, regles):
    fiche = charger_fixture(mandat, "incomplet")
    manquants, _ = mandat.controler(fiche, regles)
    # Indice 0 : marié, régime manquant -> obligatoire.
    assert "feature.situation_familiale[0].regime_matrimonial" in manquants
    # Indice 1 : célibataire, régime manquant -> non obligatoire.
    assert "feature.situation_familiale[1].regime_matrimonial" not in manquants


def test_fiche_presque_vide_signale_les_manquants_de_base(mandat, regles):
    fiche = charger_fixture(mandat, "presque-vide")
    manquants, _ = mandat.controler(fiche, regles)
    assert "proprietaires[0].prenom" in manquants
    assert "bien.voie" in manquants
    assert "feature.honoraires_ttc_eur" in manquants


def test_liste_de_proprietaires_vide_est_manquante(mandat, regles):
    fiche = {"proprietaires": []}
    manquants, _ = mandat.controler(fiche, regles)
    assert "proprietaires" in manquants


def test_sous_champ_de_lot_au_format_champ_inconnu_part_dans_les_inconnus(mandat, regles):
    fiche = {
        "feature": {
            "copropriete": {"etat": "renseigne", "valeur": True},
            "lots": {
                "etat": "renseigne",
                "valeur": [
                    {"numero": {"etat": "inconnu"}, "principal": True, "surface_privative_m2": 50},
                ],
            },
        }
    }
    _, inconnus = mandat.controler(fiche, regles)
    assert "feature.lots[0].numero" in inconnus
