"""Test d'intégration avec le modèle d'Amine (tâche 7).

Les fichiers d'Amine (modèle, agence, exemples) ne sont pas sur cette
branche : ils vivent sur `origin/amine/mandats`. Le test est sauté au
niveau du module s'ils sont absents, avec un message explicite. S'ils sont
présents (merge ou miroir de vérification), le test lance `mandat.py` par
sous-processus avec les vrais réglages, sur les cinq mandats d'Amine et
`presque-vide.json`, et vérifie le contrat de rendu (manquants, inconnus,
alertes, PDF).
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE_DEPOT = Path(__file__).resolve().parents[7]
DOSSIER_EXEMPLES = RACINE_DEPOT / "data" / "mandats" / "docs" / "exemples"
MODELE_AMINE = RACINE_DEPOT / "data" / "mandats" / "docs" / "modeles" / "mandat.html.j2"
AGENCE_AMINE = RACINE_DEPOT / "data" / "mandats" / "docs" / "agence.json"

MESSAGE_SAUT = "fichiers d'Amine absents de la branche, test d'intégration sauté"

EXEMPLES = sorted(DOSSIER_EXEMPLES.glob("mandat-*.json")) if DOSSIER_EXEMPLES.is_dir() else []

if not MODELE_AMINE.is_file() or not AGENCE_AMINE.is_file() or not EXEMPLES:
    pytest.skip(MESSAGE_SAUT, allow_module_level=True)

DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
CHEMIN_MANDAT = Path(__file__).resolve().parents[1] / "mandat.py"
PRESQUE_VIDE = DOSSIER_FIXTURES / "presque-vide.json"


def lancer_subprocess(tmp_path, commande, arg_fiche):
    """Lance `mandat.py <commande> <arg_fiche>` en sous-processus, avec les vrais réglages."""
    environnement = dict(os.environ)
    environnement["MANDAT_WORKSPACE"] = str(tmp_path)
    return subprocess.run(
        [sys.executable, str(CHEMIN_MANDAT), commande, arg_fiche],
        cwd=tmp_path,
        env=environnement,
        capture_output=True,
        timeout=30,
    )


def copier_dans_mandats(tmp_path, source):
    dossier = tmp_path / "mandats"
    dossier.mkdir(exist_ok=True)
    cible = dossier / source.name
    shutil.copy(source, cible)
    return cible


def prefixe(chemin):
    """Les deux premiers segments du nom, par exemple 'mandat-01'."""
    return "-".join(chemin.stem.split("-")[:2])


# --- aperçu, un sous-processus par fiche -------------------------------------


@pytest.mark.parametrize(
    "fiche_source",
    EXEMPLES + [PRESQUE_VIDE],
    ids=lambda chemin: chemin.stem,
)
def test_apercu_rend_chaque_fiche_sans_planter(tmp_path, fiche_source):
    fiche = copier_dans_mandats(tmp_path, fiche_source)

    resultat = lancer_subprocess(tmp_path, "apercu", f"mandats/{fiche.name}")

    assert resultat.returncode == 0
    assert b"Traceback" not in resultat.stdout
    assert b"Traceback" not in resultat.stderr

    sortie = json.loads(resultat.stdout)
    assert sortie["ok"] is True

    brouillon = tmp_path / "mandats" / f"{fiche.stem}-brouillon.html"
    assert brouillon.exists()
    contenu = brouillon.read_text(encoding="utf-8")
    assert contenu.strip() != ""
    assert "None" not in contenu
    assert "Undefined" not in contenu


# --- assertions précises par mandat d'Amine ----------------------------------


def _apercu_json(tmp_path, fiche_source):
    fiche = copier_dans_mandats(tmp_path, fiche_source)
    resultat = lancer_subprocess(tmp_path, "apercu", f"mandats/{fiche.name}")
    assert resultat.returncode == 0
    return json.loads(resultat.stdout)


def _trouver_exemple(prefixe_attendu):
    for chemin in EXEMPLES:
        if prefixe(chemin) == prefixe_attendu:
            return chemin
    pytest.fail(f"mandat d'exemple {prefixe_attendu} introuvable dans {DOSSIER_EXEMPLES}")


def test_mandat_01_sans_manquant(tmp_path):
    sortie = _apercu_json(tmp_path, _trouver_exemple("mandat-01"))
    assert sortie["manquants"] == []


def test_mandat_02_surface_privative_manquante(tmp_path):
    sortie = _apercu_json(tmp_path, _trouver_exemple("mandat-02"))
    assert "feature.lots[0].surface_privative_m2" in sortie["manquants"]


def test_mandat_03_sans_manquant(tmp_path):
    sortie = _apercu_json(tmp_path, _trouver_exemple("mandat-03"))
    assert sortie["manquants"] == []


def test_mandat_04_copropriete_inconnue(tmp_path):
    sortie = _apercu_json(tmp_path, _trouver_exemple("mandat-04"))
    assert "feature.copropriete" in sortie["inconnus"]


def test_mandat_05_lot_sans_numero_et_alerte_estimation(tmp_path):
    sortie = _apercu_json(tmp_path, _trouver_exemple("mandat-05"))
    assert "feature.lots[0].numero" in sortie["manquants"]
    assert any("estimation" in alerte for alerte in sortie["alertes"])


# --- validation : PDF et registre --------------------------------------------


def test_valider_mandat_01_produit_le_pdf_et_le_registre(tmp_path):
    fiche = copier_dans_mandats(tmp_path, _trouver_exemple("mandat-01"))

    resultat = lancer_subprocess(tmp_path, "valider", f"mandats/{fiche.name}")

    assert resultat.returncode == 0
    assert b"Traceback" not in resultat.stdout
    sortie = json.loads(resultat.stdout)
    assert sortie["ok"] is True
    assert sortie["numero_mandat"] == 1

    pdf = tmp_path / "mandats" / "mandat-0001.pdf"
    assert pdf.is_file()
    assert pdf.read_bytes().startswith(b"%PDF")

    registre = tmp_path / "mandats" / "registre.csv"
    lignes = registre.read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 2


def test_modele_amine_emet_le_marqueur_manquant_de_reglages(tmp_path):
    """Le garde-fou de `valider` dépend de cette convention du modèle d'Amine."""
    reglages = json.loads((RACINE_DEPOT / "data" / "mandats" / "docs" / "reglages.json").read_text(encoding="utf-8"))
    marqueur = reglages["marqueur_manquant"]
    fiche = copier_dans_mandats(tmp_path, _trouver_exemple("mandat-02"))

    resultat = lancer_subprocess(tmp_path, "apercu", f"mandats/{fiche.name}")

    assert resultat.returncode == 0
    brouillon = tmp_path / "mandats" / f"{fiche.stem}-brouillon.html"
    assert marqueur in brouillon.read_text(encoding="utf-8")


# --- classe du DPE dans la désignation du bien -------------------------------


def _brouillon_avec_dpe(tmp_path, dpe):
    """Rend le mandat d'exemple 01 avec `bien.dpe` remplacé (ou retiré si None)."""
    fiche = copier_dans_mandats(tmp_path, _trouver_exemple("mandat-01"))
    donnees = json.loads(fiche.read_text(encoding="utf-8"))
    donnees["bien"].pop("dpe", None)
    if dpe is not None:
        donnees["bien"]["dpe"] = {"etat": "renseigne", "valeur": dpe}
    fiche.write_text(json.dumps(donnees, ensure_ascii=False), encoding="utf-8")

    resultat = lancer_subprocess(tmp_path, "apercu", f"mandats/{fiche.name}")

    assert resultat.returncode == 0
    return (tmp_path / "mandats" / f"{fiche.stem}-brouillon.html").read_text(encoding="utf-8")


def test_classe_dpe_connue_apparait_dans_le_mandat(tmp_path):
    contenu = _brouillon_avec_dpe(tmp_path, "D")
    assert "Diagnostic de performance énergétique : classe" in contenu
    assert '<span class="rempli">D</span>' in contenu


@pytest.mark.parametrize("dpe", [None, "non_realise"])
def test_classe_dpe_absente_ou_non_realisee_napparait_pas(tmp_path, dpe):
    contenu = _brouillon_avec_dpe(tmp_path, dpe)
    assert "Diagnostic de performance énergétique : classe" not in contenu


# --- photo de couverture du PDF ----------------------------------------------

PHOTO_COUVERTURE = MODELE_AMINE.parent / "couverture-photo.b64"


def test_photo_de_couverture_est_un_jpeg_valide():
    import base64

    octets = base64.b64decode(PHOTO_COUVERTURE.read_text(encoding="ascii"), validate=True)
    assert octets.startswith(b"\xff\xd8\xff")


def test_photo_de_couverture_est_dans_le_pdf_seulement(tmp_path):
    fiche = copier_dans_mandats(tmp_path, _trouver_exemple("mandat-01"))

    resultat = lancer_subprocess(tmp_path, "apercu", f"mandats/{fiche.name}")
    assert resultat.returncode == 0
    brouillon = (tmp_path / "mandats" / f"{fiche.stem}-brouillon.html").read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," not in brouillon

    resultat = lancer_subprocess(tmp_path, "valider", f"mandats/{fiche.name}")
    assert resultat.returncode == 0
    assert b"/Subtype /Image" in (tmp_path / "mandats" / "mandat-0001.pdf").read_bytes()


# --- gras du PDF : données dictées et coordonnées de l'agence ----------------


def test_donnees_dictees_et_coordonnees_agence_en_gras_dans_le_pdf(tmp_path):
    agence = json.loads(AGENCE_AMINE.read_text(encoding="utf-8"))
    fiche = copier_dans_mandats(tmp_path, _trouver_exemple("mandat-01"))

    resultat = lancer_subprocess(tmp_path, "apercu", f"mandats/{fiche.name}")

    assert resultat.returncode == 0
    contenu = (tmp_path / "mandats" / f"{fiche.stem}-brouillon.html").read_text(encoding="utf-8")
    assert ".definitif .rempli, .definitif .agence { font-weight: bold; }" in contenu
    assert f'<span class="agence">{agence["adresse_siege"]}</span>' in contenu
    assert f'<span class="agence">{agence["mediateur_nom"]}</span>' not in contenu
