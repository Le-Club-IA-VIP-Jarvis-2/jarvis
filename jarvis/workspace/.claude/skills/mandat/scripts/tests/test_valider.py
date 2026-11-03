"""Tests de la commande `valider`, du registre et de l'idempotence (tâche 6).

Tout se passe en processus, dans `tmp_path`, avec le modèle et l'agence de
test (voir `test_apercu.py`) : jamais d'écriture dans le vrai
`jarvis/workspace/mandats/`.
"""

import datetime
import json
import shutil
from pathlib import Path

DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DOSSIER_TESTS = Path(__file__).resolve().parent

MODELE_TEST = DOSSIER_TESTS / "modele-test.html.j2"
AGENCE_TEST = DOSSIER_TESTS / "agence-test.json"

REGLAGES_TEST = {
    "modele": str(MODELE_TEST),
    "agence": str(AGENCE_TEST),
    "base_pourcentage_honoraires": "prix_affiche",
    "seuil_alerte_estimation_pct": 15,
}

AUJOURDHUI = datetime.date.today().isoformat()


def copier_fiche(tmp_path, nom_fixture, nom_cible=None):
    """Copie une fixture dans tmp_path/mandats/<nom_cible>.json et renvoie son chemin."""
    dossier = tmp_path / "mandats"
    dossier.mkdir(exist_ok=True)
    cible = dossier / f"{nom_cible or nom_fixture}.json"
    shutil.copy(DOSSIER_FIXTURES / f"{nom_fixture}.json", cible)
    return cible


def lire_fiche(chemin):
    return json.loads(chemin.read_text(encoding="utf-8"))


# --- fiche incomplète ---------------------------------------------------------


def test_fiche_incomplete_est_refusee_sans_rien_ecrire(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "incomplet")

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat["ok"] is False
    assert resultat["manquants"] or resultat["inconnus"]
    assert "numero_mandat" not in resultat
    assert not (tmp_path / "mandats" / "registre.csv").exists()
    assert not list((tmp_path / "mandats").glob("mandat-*.pdf"))


def test_main_valider_renvoie_le_code_1_sur_fiche_incomplete(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "incomplet")

    code = mandat.main(["valider", "mandats/incomplet.json"], reglages=REGLAGES_TEST)

    resultat = json.loads(capsys.readouterr().out)
    assert code == 1
    assert resultat["ok"] is False


# --- première validation -------------------------------------------------------


def test_premiere_validation_numerote_produit_le_pdf_et_le_registre(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat == {"ok": True, "numero_mandat": 1}

    pdf = tmp_path / "mandats" / "mandat-0001.pdf"
    assert pdf.is_file()
    assert pdf.read_bytes().startswith(b"%PDF")

    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert len(lignes) == 1
    assert set(lignes[0]) == {"numero_mandat", "valide_le", "fiche", "pdf"}
    assert lignes[0]["numero_mandat"] == "1"
    assert lignes[0]["valide_le"] == AUJOURDHUI
    assert lignes[0]["fiche"] == "complet-appartement.json"
    assert lignes[0]["pdf"] == "mandat-0001.pdf"

    fiche_ecrite = lire_fiche(fiche)
    assert fiche_ecrite["feature"]["numero_mandat"] == {"etat": "renseigne", "valeur": 1}
    assert fiche_ecrite["feature"]["statut_mandat"] == {"etat": "renseigne", "valeur": "valide"}
    assert fiche_ecrite["feature"]["valide_le"] == {"etat": "renseigne", "valeur": AUJOURDHUI}
    assert fiche_ecrite["statut_saisie"] == "complete"
    assert fiche_ecrite["modifie_le"] == AUJOURDHUI


def test_html_rendu_contient_le_numero_du_mandat(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")

    captures = {}

    def faux_ecrire_pdf(html, cible):
        captures["html"] = html
        cible.write_bytes(b"%PDF-fake")

    monkeypatch.setattr(mandat, "ecrire_pdf", faux_ecrire_pdf)

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat["ok"] is True
    assert "N° 1" in captures["html"]


# --- deuxième validation : idempotence -----------------------------------------


def test_deuxieme_validation_meme_numero_fiche_inchangee(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")

    premier = mandat.valider(fiche, REGLAGES_TEST)
    contenu_apres_premier = fiche.read_bytes()

    second = mandat.valider(fiche, REGLAGES_TEST)

    assert second == premier == {"ok": True, "numero_mandat": 1}
    assert fiche.read_bytes() == contenu_apres_premier

    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert len(lignes) == 1


def test_fiche_deja_validee_dont_le_pdf_a_disparu_est_regenere(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    mandat.valider(fiche, REGLAGES_TEST)
    contenu_fiche_avant = fiche.read_bytes()

    pdf = tmp_path / "mandats" / "mandat-0001.pdf"
    pdf.unlink()

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat == {"ok": True, "numero_mandat": 1}
    assert pdf.is_file()
    assert pdf.read_bytes().startswith(b"%PDF")
    assert fiche.read_bytes() == contenu_fiche_avant

    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert len(lignes) == 1


# --- deux fiches différentes ---------------------------------------------------


def test_deux_fiches_differentes_recoivent_des_numeros_consecutifs(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche_a = copier_fiche(tmp_path, "complet-appartement", "fiche-a")
    fiche_b = copier_fiche(tmp_path, "complet-appartement", "fiche-b")

    resultat_a = mandat.valider(fiche_a, REGLAGES_TEST)
    resultat_b = mandat.valider(fiche_b, REGLAGES_TEST)

    assert resultat_a == {"ok": True, "numero_mandat": 1}
    assert resultat_b == {"ok": True, "numero_mandat": 2}

    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert len(lignes) == 2
    assert (tmp_path / "mandats" / "mandat-0001.pdf").is_file()
    assert (tmp_path / "mandats" / "mandat-0002.pdf").is_file()


# --- récupération après plantage -----------------------------------------------


def test_ligne_de_registre_sans_numero_dans_la_fiche_reprend_ce_numero(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")

    registre = tmp_path / "mandats" / "registre.csv"
    registre.write_text(
        "numero_mandat;valide_le;fiche;pdf\n"
        f"7;{AUJOURDHUI};complet-appartement.json;mandat-0007.pdf\n",
        encoding="utf-8",
    )

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat == {"ok": True, "numero_mandat": 7}

    lignes = mandat.lire_registre(registre)
    assert len(lignes) == 1

    fiche_ecrite = lire_fiche(fiche)
    assert fiche_ecrite["feature"]["numero_mandat"] == {"etat": "renseigne", "valeur": 7}
    assert (tmp_path / "mandats" / "mandat-0007.pdf").is_file()


# --- lire_registre --------------------------------------------------------------


def test_lire_registre_renvoie_une_liste_vide_si_le_fichier_n_existe_pas(mandat, tmp_path):
    assert mandat.lire_registre(tmp_path / "registre.csv") == []


# --- main : code de sortie -----------------------------------------------------


def test_main_valider_renvoie_le_code_0_sur_fiche_complete(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "complet-appartement")

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    resultat = json.loads(capsys.readouterr().out)
    assert code == 0
    assert resultat == {"ok": True, "numero_mandat": 1}


# --- sortie JSON illisible (revue tâche 5, Minor 1) ----------------------------


def test_sortie_non_serialisable_renvoie_un_message_de_repli(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "complet-appartement")
    monkeypatch.setattr(mandat, "apercu", lambda *args, **kwargs: {"ok": True, "valeur": object()})

    code = mandat.main(["apercu", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    sortie = capsys.readouterr()
    resultat = json.loads(sortie.out)
    assert code == 1
    assert resultat == {"ok": False, "erreur": "Erreur inattendue (sortie illisible)."}
    assert "Traceback" not in sortie.out
