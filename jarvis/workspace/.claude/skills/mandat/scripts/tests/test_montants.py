"""Tests du calcul des montants et des alertes (`calculer`, tâche 3)."""

import copy
from pathlib import Path

RACINE_DEPOT = Path(__file__).resolve().parents[7]
CHEMIN_REGLAGES_REEL = RACINE_DEPOT / "data" / "mandats" / "docs" / "reglages.json"
DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def charger_fixture(mandat, nom):
    return mandat.charger_json(DOSSIER_FIXTURES / f"{nom}.json")


def champ(valeur):
    return {"etat": "renseigne", "valeur": valeur}


def reglages(base="prix_affiche", seuil=15):
    return {"base_pourcentage_honoraires": base, "seuil_alerte_estimation_pct": seuil}


# --- cas simple, à partir de la fixture de la tâche 2 -----------------------


def test_prix_ttc_estimation_connus_donne_net_et_ecart_sans_alerte(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    resultat = mandat.calculer(fiche, reglages())
    assert resultat["honoraires_ttc_eur"] == 15000
    assert resultat["net_vendeur_eur"] == 330000
    assert resultat["ecart_estimation_pct"] == 1.5
    assert resultat["alertes"] == []


def test_net_vendeur_identique_quelle_que_soit_la_charge(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    fiche_acquereur = copy.deepcopy(fiche)
    fiche_acquereur["feature"]["honoraires_charge"] = champ("acquereur")

    resultat_vendeur = mandat.calculer(fiche, reglages())
    resultat_acquereur = mandat.calculer(fiche_acquereur, reglages())

    assert resultat_vendeur["net_vendeur_eur"] == 330000
    assert resultat_acquereur["net_vendeur_eur"] == 330000


def test_calculer_ne_modifie_jamais_la_fiche(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    avant = copy.deepcopy(fiche)
    mandat.calculer(fiche, reglages())
    assert fiche == avant


# --- honoraires au pourcentage seul ------------------------------------------


def test_pourcentage_sur_prix_affiche_calcule_le_montant_et_alerte_sur_la_base(mandat):
    fiche = {
        "bien": {"prix_vente_eur": champ(200000)},
        "feature": {"honoraires_pourcentage": champ(5)},
    }
    resultat = mandat.calculer(fiche, reglages(base="prix_affiche"))
    assert resultat["honoraires_ttc_eur"] == 10000
    assert len(resultat["alertes"]) == 1
    assert "base" in resultat["alertes"][0]
    assert "non tranchée" in resultat["alertes"][0]


def test_pourcentage_sur_net_vendeur_calcule_le_montant_correspondant(mandat):
    fiche = {
        "bien": {"prix_vente_eur": champ(200000)},
        "feature": {"honoraires_pourcentage": champ(5)},
    }
    resultat = mandat.calculer(fiche, reglages(base="net_vendeur"))
    assert resultat["honoraires_ttc_eur"] == mandat.arrondi_euro(200000 * 5 / 105)


def test_base_de_pourcentage_inconnue_leve_une_erreur_courte_en_francais(mandat):
    fiche = {
        "bien": {"prix_vente_eur": champ(200000)},
        "feature": {"honoraires_pourcentage": champ(5)},
    }
    try:
        mandat.calculer(fiche, reglages(base="autre_chose"))
        assert False, "une ValueError était attendue"
    except ValueError as erreur:
        texte = str(erreur)
        assert texte
        assert chr(0x2014) not in texte
        assert chr(0x2013) not in texte


# --- écart avec l'estimation --------------------------------------------------


def _fiche_ecart(prix, estimation=300000):
    return {
        "bien": {"prix_vente_eur": champ(prix)},
        "feature": {"estimation_agent_eur": champ(estimation)},
    }


def test_prix_nettement_au_dessus_de_l_estimation_leve_une_alerte(mandat):
    resultat = mandat.calculer(_fiche_ecart(350000), reglages())
    assert len(resultat["alertes"]) == 1
    assert "estimation" in resultat["alertes"][0]


def test_prix_nettement_au_dessous_de_l_estimation_leve_une_alerte(mandat):
    resultat = mandat.calculer(_fiche_ecart(250000), reglages())
    assert len(resultat["alertes"]) == 1
    assert "estimation" in resultat["alertes"][0]


def test_ecart_de_treize_pourcent_ne_leve_aucune_alerte(mandat):
    resultat = mandat.calculer(_fiche_ecart(340000), reglages())
    assert resultat["alertes"] == []


def test_ecart_de_quinze_pourcent_exactement_ne_leve_aucune_alerte(mandat):
    resultat = mandat.calculer(_fiche_ecart(345000), reglages())
    assert resultat["ecart_estimation_pct"] == 15.0
    assert resultat["alertes"] == []


# --- honoraires TTC et pourcentage incohérents --------------------------------


def test_ttc_et_pourcentage_incoherents_le_ttc_est_retenu_avec_une_alerte(mandat):
    fiche = {
        "bien": {"prix_vente_eur": champ(200000)},
        "feature": {
            "honoraires_ttc_eur": champ(20000),
            "honoraires_pourcentage": champ(5),
        },
    }
    resultat = mandat.calculer(fiche, reglages(base="prix_affiche"))
    assert resultat["honoraires_ttc_eur"] == 20000
    assert len(resultat["alertes"]) == 1
    assert "incohérent" in resultat["alertes"][0]
    assert "non tranchée" not in resultat["alertes"][0]


def test_ttc_et_pourcentage_coherents_a_un_euro_pres_ne_leve_aucune_alerte(mandat):
    fiche = {
        "bien": {"prix_vente_eur": champ(200000)},
        "feature": {
            "honoraires_ttc_eur": champ(10001),
            "honoraires_pourcentage": champ(5),
        },
    }
    resultat = mandat.calculer(fiche, reglages(base="prix_affiche"))
    assert resultat["honoraires_ttc_eur"] == 10001
    assert resultat["alertes"] == []


# --- fiche sans prix -----------------------------------------------------------


def test_fiche_sans_prix_rend_tout_a_none_sans_exception(mandat):
    resultat = mandat.calculer({}, reglages())
    assert resultat == {
        "honoraires_ttc_eur": None,
        "net_vendeur_eur": None,
        "ecart_estimation_pct": None,
        "alertes": [],
    }


# --- reglages.json réel --------------------------------------------------------


def test_reglages_json_reel_contient_les_bonnes_valeurs(mandat):
    reglages_reels = mandat.charger_json(CHEMIN_REGLAGES_REEL)
    assert reglages_reels["base_pourcentage_honoraires"] == "prix_affiche"
    assert reglages_reels["seuil_alerte_estimation_pct"] == 15
