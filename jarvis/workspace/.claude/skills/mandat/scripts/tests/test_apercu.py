"""Tests de l'interface en ligne de commande et de la commande `apercu` (tâche 5).

Les tests en processus appellent `mandat.main` directement, avec un
`reglages` de test (modèle et agence de test, chemins absolus). Les tests
par sous-processus lancent le script tel qu'un utilisateur le ferait, pour
vérifier le code de sortie, le JSON produit et l'absence de trace Python,
sans dépendre du modèle ou de l'agence réels d'Amine (pas encore sur cette
branche). Tout se passe dans `tmp_path` : jamais d'écriture dans le vrai
`jarvis/workspace/mandats/`.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DOSSIER_TESTS = Path(__file__).resolve().parent
CHEMIN_MANDAT = Path(__file__).resolve().parents[1] / "mandat.py"
RACINE_DEPOT = Path(__file__).resolve().parents[7]

MODELE_TEST = DOSSIER_TESTS / "modele-test.html.j2"
AGENCE_TEST = DOSSIER_TESTS / "agence-test.json"

REGLAGES_TEST = {
    "modele": str(MODELE_TEST),
    "agence": str(AGENCE_TEST),
    "base_pourcentage_honoraires": "prix_affiche",
    "seuil_alerte_estimation_pct": 15,
}

CLES_APERCU = {
    "ok", "manquants", "inconnus",
    "honoraires_ttc_eur", "net_vendeur_eur", "ecart_estimation_pct", "alertes",
}


def copier_fiche(tmp_path, nom):
    """Copie une fixture dans tmp_path/mandats/ et renvoie son chemin."""
    dossier = tmp_path / "mandats"
    dossier.mkdir(exist_ok=True)
    cible = dossier / f"{nom}.json"
    shutil.copy(DOSSIER_FIXTURES / f"{nom}.json", cible)
    return cible


def lancer_subprocess(tmp_path, arg_fiche, env_supplementaire=None):
    """Lance `mandat.py apercu <arg_fiche>` en sous-processus, depuis tmp_path."""
    environnement = dict(os.environ)
    environnement["MANDAT_WORKSPACE"] = str(tmp_path)
    if env_supplementaire:
        environnement.update(env_supplementaire)
    return subprocess.run(
        [sys.executable, str(CHEMIN_MANDAT), "apercu", arg_fiche],
        cwd=tmp_path,
        env=environnement,
        capture_output=True,
        timeout=30,
    )


# --- aperçu complet, en processus -------------------------------------------


def test_apercu_complet_en_processus_renvoie_les_sept_cles(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    avant = fiche.read_bytes()

    code = mandat.main(["apercu", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    assert code == 0
    resultat = json.loads(capsys.readouterr().out)
    assert set(resultat) == CLES_APERCU
    assert resultat["ok"] is True

    brouillon = tmp_path / "mandats" / "complet-appartement-brouillon.html"
    assert brouillon.exists()
    assert fiche.read_bytes() == avant


# --- séparation entre racine du dépôt et workspace ---------------------------


def test_racine_et_reglages_ignorent_le_workspace(mandat, monkeypatch, tmp_path):
    racine_sans = mandat.racine_depot()
    reglages_sans = mandat.charger_reglages()

    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)

    racine_avec = mandat.racine_depot()
    reglages_avec = mandat.charger_reglages()

    assert racine_sans == racine_avec == RACINE_DEPOT
    assert reglages_sans == reglages_avec
    assert reglages_avec["modele"] == "data/mandats/docs/modeles/mandat.html.j2"
    assert not (tmp_path / "data").exists()
    assert not (tmp_path / "reglages.json").exists()
    assert mandat.dossier_workspace() == tmp_path


# --- modèle introuvable, testé en processus (pas par sous-processus) --------


def test_modele_introuvable_en_processus(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "complet-appartement")
    reglages = dict(REGLAGES_TEST)
    reglages["modele"] = str(DOSSIER_TESTS / "modele-qui-n-existe-pas.html.j2")

    code = mandat.main(["apercu", "mandats/complet-appartement.json"], reglages=reglages)

    sortie = capsys.readouterr()
    resultat = json.loads(sortie.out)
    assert code == 1
    assert resultat["ok"] is False
    assert "Modèle introuvable" in resultat["erreur"]
    assert "Traceback" not in sortie.out
    assert "Traceback" not in sortie.err


# --- refus par sous-processus ------------------------------------------------


def test_fiche_hors_de_mandats_est_refusee(tmp_path):
    (tmp_path / "hors.json").write_text('{"type_fiche": "mandat"}', encoding="utf-8")

    resultat = lancer_subprocess(tmp_path, "hors.json")

    assert resultat.returncode == 1
    assert json.loads(resultat.stdout)["ok"] is False
    assert b"Traceback" not in resultat.stdout
    assert b"Traceback" not in resultat.stderr


def test_chemin_qui_remonte_du_dossier_mandats_est_refuse(tmp_path):
    (tmp_path / "mandats").mkdir()

    resultat = lancer_subprocess(tmp_path, "mandats/../x.json")

    assert resultat.returncode == 1
    assert json.loads(resultat.stdout)["ok"] is False
    assert b"Traceback" not in resultat.stdout
    assert b"Traceback" not in resultat.stderr


def test_lien_symbolique_vers_l_exterieur_est_refuse(tmp_path):
    (tmp_path / "mandats").mkdir()
    cible = tmp_path / "dehors.json"
    cible.write_text('{"type_fiche": "mandat"}', encoding="utf-8")
    lien = tmp_path / "mandats" / "lien.json"
    try:
        os.symlink(cible, lien)
    except OSError:
        pytest.skip("liens symboliques indisponibles sur cette plateforme")

    resultat = lancer_subprocess(tmp_path, "mandats/lien.json")

    assert resultat.returncode == 1
    assert json.loads(resultat.stdout)["ok"] is False
    assert b"Traceback" not in resultat.stdout
    assert b"Traceback" not in resultat.stderr


def test_json_invalide_est_refuse(tmp_path):
    (tmp_path / "mandats").mkdir()
    (tmp_path / "mandats" / "invalide.json").write_text("{pas du json", encoding="utf-8")

    resultat = lancer_subprocess(tmp_path, "mandats/invalide.json")

    assert resultat.returncode == 1
    assert json.loads(resultat.stdout)["ok"] is False
    assert b"Traceback" not in resultat.stdout
    assert b"Traceback" not in resultat.stderr


def test_type_fiche_estimation_est_refuse(tmp_path):
    (tmp_path / "mandats").mkdir()
    (tmp_path / "mandats" / "estimation.json").write_text(
        json.dumps({"type_fiche": "estimation"}), encoding="utf-8"
    )

    resultat = lancer_subprocess(tmp_path, "mandats/estimation.json")

    assert resultat.returncode == 1
    assert json.loads(resultat.stdout)["ok"] is False
    assert b"Traceback" not in resultat.stdout
    assert b"Traceback" not in resultat.stderr


# --- encodage, avec PYTHONIOENCODING=ascii -----------------------------------


def test_stdout_reste_utf8_meme_avec_pythonioencoding_ascii(tmp_path):
    (tmp_path / "hors.json").write_text('{"type_fiche": "mandat"}', encoding="utf-8")

    resultat = lancer_subprocess(tmp_path, "hors.json", {"PYTHONIOENCODING": "ascii"})

    assert resultat.returncode == 1
    texte = resultat.stdout.decode("utf-8")
    assert any(ord(caractere) > 127 for caractere in texte)
