"""Tests du rendu HTML et PDF (`contexte`, `rendre_html`, `ecrire_pdf`, tache 4)."""

import copy
from pathlib import Path

DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DOSSIER_TESTS = Path(__file__).resolve().parent
MODELE_TEST = DOSSIER_TESTS / "modele-test.html.j2"

REGLAGES = {"base_pourcentage_honoraires": "prix_affiche", "seuil_alerte_estimation_pct": 15}

MONTANTS_VIDES = {
    "honoraires_ttc_eur": None,
    "net_vendeur_eur": None,
    "ecart_estimation_pct": None,
    "alertes": [],
}


def charger_fixture(mandat, nom):
    return mandat.charger_json(DOSSIER_FIXTURES / f"{nom}.json")


def charger_agence(mandat):
    return mandat.charger_json(DOSSIER_TESTS / "agence-test.json")


def rendre(mandat, fiche, agence, brouillon, montants):
    contexte = mandat.contexte(fiche, agence, brouillon, montants)
    return mandat.rendre_html(contexte, MODELE_TEST)


# --- bandeau brouillon -------------------------------------------------------


def test_brouillon_affiche_le_bandeau(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    html = rendre(mandat, fiche, charger_agence(mandat), True, MONTANTS_VIDES)
    assert "BROUILLON" in html


def test_definitif_n_affiche_pas_le_bandeau(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    html = rendre(mandat, fiche, charger_agence(mandat), False, MONTANTS_VIDES)
    assert "BROUILLON" not in html


# --- prix et agence -----------------------------------------------------------


def test_prix_en_lettres_et_en_euros_et_agence_presente(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    html = rendre(mandat, fiche, charger_agence(mandat), True, MONTANTS_VIDES)
    assert "trois cent quarante-cinq mille" in html
    assert "345" in html and "€" in html
    assert "Agence Test Fictive" in html


# --- paragraphe d'estimation ---------------------------------------------------


def test_estimation_presente_pour_l_appartement(mandat):
    fiche = charger_fixture(mandat, "complet-appartement")
    html = rendre(mandat, fiche, charger_agence(mandat), True, MONTANTS_VIDES)
    assert 'class="estimation"' in html


def test_estimation_absente_pour_la_maison_sans_estimation(mandat):
    fiche = charger_fixture(mandat, "maison-sans-estimation")
    html = rendre(mandat, fiche, charger_agence(mandat), True, MONTANTS_VIDES)
    assert 'class="estimation"' not in html


# --- fiche presque vide --------------------------------------------------------


def test_fiche_presque_vide_se_rend_sans_exception(mandat):
    fiche = charger_fixture(mandat, "presque-vide")
    montants = mandat.calculer(fiche, REGLAGES)
    html = rendre(mandat, fiche, charger_agence(mandat), True, montants)
    assert "BROUILLON" in html


# --- echappement ---------------------------------------------------------------


def test_nom_avec_balises_et_ampersand_est_echappe(mandat):
    fiche = copy.deepcopy(charger_fixture(mandat, "complet-appartement"))
    fiche["proprietaires"][0]["nom"]["valeur"] = "<b>X & Y</b>"
    html = rendre(mandat, fiche, charger_agence(mandat), True, MONTANTS_VIDES)
    assert "&lt;b&gt;X &amp; Y&lt;/b&gt;" in html
    assert "<b>X" not in html


# --- apercu sans ecart ----------------------------------------------------------


def test_apercu_sans_ecart_omet_la_cle(mandat):
    fiche = charger_fixture(mandat, "maison-sans-estimation")
    montants = mandat.calculer(fiche, REGLAGES)
    contexte = mandat.contexte(fiche, charger_agence(mandat), True, montants)
    assert "ecart_estimation_pct" not in contexte["apercu"]


# --- PDF -------------------------------------------------------------------------


def test_ecrire_pdf_produit_un_fichier_pdf_sans_temporaire_restant(mandat, tmp_path):
    fiche = charger_fixture(mandat, "complet-appartement")
    html = rendre(mandat, fiche, charger_agence(mandat), True, MONTANTS_VIDES)
    cible = tmp_path / "mandat-test.pdf"

    mandat.ecrire_pdf(html, cible)

    contenu = cible.read_bytes()
    assert contenu.startswith(b"%PDF")
    assert [chemin.name for chemin in tmp_path.iterdir()] == [cible.name]
