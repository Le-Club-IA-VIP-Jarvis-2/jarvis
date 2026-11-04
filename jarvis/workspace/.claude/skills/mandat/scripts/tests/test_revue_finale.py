"""Tests des corrections de la revue finale de la branche (moteur du mandat).

Tout se passe dans `tmp_path`, avec le modèle et l'agence de test : jamais
d'écriture dans le vrai `jarvis/workspace/mandats/`.
"""

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DOSSIER_TESTS = Path(__file__).resolve().parent
CHEMIN_MANDAT = Path(__file__).resolve().parents[1] / "mandat.py"

REGLAGES_TEST = {
    "modele": str(DOSSIER_TESTS / "modele-test.html.j2"),
    "agence": str(DOSSIER_TESTS / "agence-test.json"),
    "base_pourcentage_honoraires": "prix_affiche",
    "seuil_alerte_estimation_pct": 15,
}


@pytest.fixture
def espace(monkeypatch, tmp_path):
    """Workspace de test : MANDAT_WORKSPACE et dossier courant sur tmp_path."""
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "mandats").mkdir()
    return tmp_path


def copier_fiche(tmp_path, nom_fixture, nom_cible=None, sous_dossier="mandats"):
    dossier = tmp_path / sous_dossier
    dossier.mkdir(parents=True, exist_ok=True)
    cible = dossier / f"{nom_cible or nom_fixture}.json"
    shutil.copy(DOSSIER_FIXTURES / f"{nom_fixture}.json", cible)
    return cible


def lire_fiche(chemin):
    return json.loads(chemin.read_text(encoding="utf-8"))


def ecrire_fiche(chemin, donnees):
    chemin.write_text(json.dumps(donnees, ensure_ascii=False), encoding="utf-8")


def lancer_main(mandat, capsys, argv, reglages=REGLAGES_TEST):
    code = mandat.main(argv, reglages=reglages)
    sortie = capsys.readouterr()
    return code, json.loads(sortie.out)


def aucun_ecrit(dossier):
    """Vrai si ni registre ni PDF n'existent dans `dossier`."""
    return not (dossier / "registre.csv").exists() and not list(dossier.glob("mandat-*.pdf"))


# --- 1. fiche dans un sous-dossier de mandats/ -----------------------------------


def test_fiche_dans_un_sous_dossier_est_refusee(mandat, espace, capsys):
    copier_fiche(espace, "complet-appartement", "b", sous_dossier="mandats/archives")

    code, resultat = lancer_main(mandat, capsys, ["valider", "mandats/archives/b.json"])

    assert code == 1
    assert resultat == {"ok": False, "erreur": "La fiche doit être directement dans mandats/."}
    assert aucun_ecrit(espace / "mandats" / "archives")
    assert aucun_ecrit(espace / "mandats")


# --- 2. reprise après plantage : seulement pour un contenu identique -------------


def test_reprise_d_une_ligne_ancienne_si_le_contenu_est_identique(mandat, espace):
    """Avec l'empreinte, la reprise n'a plus besoin d'être la dernière ligne :
    une fiche au contenu identique est le même mandat, elle garde son numéro
    et son PDF existant n'est pas réécrit.
    """
    fiche_a = copier_fiche(espace, "complet-appartement", "a")
    assert mandat.valider(fiche_a, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}
    pdf_1 = espace / "mandats" / "mandat-0001.pdf"
    contenu_pdf_1 = pdf_1.read_bytes()

    ailleurs = espace / "ailleurs"
    ailleurs.mkdir()
    fiche_a.rename(ailleurs / "a.json")

    fiche_b = copier_fiche(espace, "complet-appartement", "b")
    assert mandat.valider(fiche_b, REGLAGES_TEST) == {"ok": True, "numero_mandat": 2}

    nouvelle_a = copier_fiche(espace, "complet-appartement", "a")
    assert mandat.valider(nouvelle_a, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}

    assert pdf_1.read_bytes() == contenu_pdf_1
    lignes = mandat.lire_registre(espace / "mandats" / "registre.csv")
    assert [ligne["numero_mandat"] for ligne in lignes] == ["1", "2"]


# --- 3. fiche déjà numérotée : le registre doit la connaître ----------------------


def test_numero_saisi_a_la_main_sans_ligne_de_registre_est_refuse(mandat, espace, capsys):
    fiche = copier_fiche(espace, "presque-vide")
    donnees = lire_fiche(fiche)
    donnees["feature"]["numero_mandat"] = {"etat": "renseigne", "valeur": 42}
    ecrire_fiche(fiche, donnees)

    code, resultat = lancer_main(mandat, capsys, ["valider", "mandats/presque-vide.json"])

    assert code == 1
    assert resultat == {"ok": False, "erreur": "Numéro de mandat absent du registre : fiche refusée."}
    assert aucun_ecrit(espace / "mandats")


@pytest.mark.parametrize("numero", [0, -3])
def test_numero_nul_ou_negatif_est_refuse(mandat, espace, capsys, numero):
    fiche = copier_fiche(espace, "complet-appartement")
    donnees = lire_fiche(fiche)
    donnees["feature"]["numero_mandat"] = {"etat": "renseigne", "valeur": numero}
    ecrire_fiche(fiche, donnees)

    code, resultat = lancer_main(mandat, capsys, ["valider", "mandats/complet-appartement.json"])

    assert code == 1
    assert resultat == {"ok": False, "erreur": "Numéro de mandat invalide dans la fiche."}
    assert aucun_ecrit(espace / "mandats")


# --- 4. valeurs renseignées mais vides ou inutilisables ---------------------------


def test_prix_renseigne_mais_nul_est_manquant(mandat, espace):
    fiche = copier_fiche(espace, "complet-appartement")
    donnees = lire_fiche(fiche)
    donnees["bien"]["prix_vente_eur"] = {"etat": "renseigne", "valeur": None}
    ecrire_fiche(fiche, donnees)
    avant = fiche.read_bytes()

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat["ok"] is False
    assert "bien.prix_vente_eur" in resultat["manquants"]
    assert len(resultat["manquants"]) == len(set(resultat["manquants"]))
    assert fiche.read_bytes() == avant
    assert aucun_ecrit(espace / "mandats")


def test_honoraires_non_numeriques_sont_manquants(mandat, espace):
    fiche = copier_fiche(espace, "complet-appartement")
    donnees = lire_fiche(fiche)
    donnees["feature"]["honoraires_ttc_eur"] = {"etat": "renseigne", "valeur": "beaucoup"}
    ecrire_fiche(fiche, donnees)
    avant = fiche.read_bytes()

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat["ok"] is False
    assert "feature.honoraires_ttc_eur" in resultat["manquants"]
    assert fiche.read_bytes() == avant
    assert aucun_ecrit(espace / "mandats")


def test_controler_compte_une_chaine_vide_renseignee_comme_manquante(mandat):
    regles = {"champs": [{"chemin": "bien.ville"}]}
    fiche = {"bien": {"ville": {"etat": "renseigne", "valeur": ""}}}

    assert mandat.controler(fiche, regles) == (["bien.ville"], [])


# --- 5. dépendances absentes -------------------------------------------------------


def test_dependance_absente_donne_une_ligne_de_json(tmp_path):
    code_python = (
        "import importlib.abc, runpy, sys\n"
        "class Bloqueur(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, nom, chemin=None, cible=None):\n"
        "        if nom == 'num2words' or nom.startswith('num2words.'):\n"
        "            raise ModuleNotFoundError(f'No module named {nom!r}', name=nom)\n"
        "        return None\n"
        "sys.meta_path.insert(0, Bloqueur())\n"
        f"sys.argv = [{str(CHEMIN_MANDAT)!r}, 'apercu', 'mandats/x.json']\n"
        f"runpy.run_path({str(CHEMIN_MANDAT)!r}, run_name='__main__')\n"
    )
    environnement = dict(os.environ)
    environnement["MANDAT_WORKSPACE"] = str(tmp_path)

    resultat = subprocess.run(
        [sys.executable, "-c", code_python],
        cwd=tmp_path, env=environnement, capture_output=True, timeout=30,
    )

    assert resultat.returncode == 1
    assert resultat.stderr == b""
    assert b"Traceback" not in resultat.stdout
    lignes = resultat.stdout.decode("utf-8").strip().splitlines()
    assert len(lignes) == 1
    assert json.loads(lignes[0]) == {
        "ok": False,
        "erreur": "Dépendances du mandat absentes : num2words. Installer requirements.txt du skill.",
    }


# --- 6. messages d'erreur en français ------------------------------------------------


def test_fiche_avec_nan_est_illisible(mandat, espace, capsys):
    fiche = espace / "mandats" / "nan.json"
    texte = (DOSSIER_FIXTURES / "complet-appartement.json").read_text(encoding="utf-8")
    fiche.write_text(texte.replace('"valeur": 345000', '"valeur": NaN'), encoding="utf-8")
    assert "NaN" in fiche.read_text(encoding="utf-8")

    code, resultat = lancer_main(mandat, capsys, ["apercu", "mandats/nan.json"])

    assert code == 1
    assert resultat == {"ok": False, "erreur": "Fiche illisible : le JSON est invalide."}


def test_fiche_en_latin_1_est_illisible(mandat, espace, capsys):
    (espace / "mandats" / "lat.json").write_bytes(
        '{"type_fiche": "mandat", "x": "é"}'.encode("latin-1")
    )

    code, resultat = lancer_main(mandat, capsys, ["apercu", "mandats/lat.json"])

    assert code == 1
    assert resultat == {"ok": False, "erreur": "Fiche illisible : encodage non UTF-8."}


@pytest.mark.parametrize("contenu", [
    "[1, 2]",
    '{"type_fiche": "mandat", "feature": "x"}',
    '{"type_fiche": "mandat", "bien": [1]}',
])
def test_fiche_au_format_inattendu_est_illisible(mandat, espace, capsys, contenu):
    (espace / "mandats" / "bizarre.json").write_text(contenu, encoding="utf-8")

    code, resultat = lancer_main(mandat, capsys, ["valider", "mandats/bizarre.json"])

    assert code == 1
    assert resultat == {"ok": False, "erreur": "Fiche illisible : format inattendu."}


def test_registre_avec_chiffre_exposant_est_illisible(mandat, espace, capsys):
    copier_fiche(espace, "complet-appartement")
    (espace / "mandats" / "registre.csv").write_text(
        "numero_mandat;valide_le;fiche;pdf\n²;2026-01-01;autre.json;mandat-0001.pdf\n",
        encoding="utf-8",
    )

    code, resultat = lancer_main(mandat, capsys, ["valider", "mandats/complet-appartement.json"])

    assert code == 1
    assert resultat["erreur"].startswith("Registre illisible")


def test_agence_illisible_donne_configuration_illisible(mandat, espace, capsys):
    copier_fiche(espace, "complet-appartement")
    agence = espace / "agence-cassee.json"
    agence.write_text("{pas du json", encoding="utf-8")
    reglages = dict(REGLAGES_TEST, agence=str(agence))

    code, resultat = lancer_main(
        mandat, capsys, ["apercu", "mandats/complet-appartement.json"], reglages=reglages
    )

    assert code == 1
    assert resultat == {"ok": False, "erreur": "Configuration illisible : agence-cassee.json."}


# --- 7. droits des fichiers écrits ----------------------------------------------------


@pytest.mark.skipif(os.name == "nt", reason="droits POSIX")
def test_ecrire_atomique_donne_des_droits_lisibles_a_un_nouveau_fichier(mandat, tmp_path):
    cible = tmp_path / "nouveau.txt"

    mandat.ecrire_atomique(cible, b"contenu")

    assert cible.read_bytes() == b"contenu"
    assert stat.S_IMODE(cible.stat().st_mode) & 0o044 != 0


@pytest.mark.skipif(os.name == "nt", reason="droits POSIX")
def test_ecrire_atomique_garde_les_droits_d_un_fichier_existant(mandat, tmp_path):
    cible = tmp_path / "existant.txt"
    cible.write_bytes(b"ancien")
    os.chmod(cible, 0o640)

    mandat.ecrire_atomique(cible, b"nouveau")

    assert cible.read_bytes() == b"nouveau"
    assert stat.S_IMODE(cible.stat().st_mode) == 0o640


def test_ecrire_atomique_ne_masque_pas_l_erreur_d_origine(mandat, monkeypatch, tmp_path):
    def remplacement_qui_plante(source, cible):
        raise OSError("remplacement impossible")

    def suppression_qui_plante(self, *args, **kwargs):
        raise PermissionError("suppression impossible")

    monkeypatch.setattr(mandat.os, "replace", remplacement_qui_plante)
    monkeypatch.setattr(Path, "unlink", suppression_qui_plante)

    with pytest.raises(OSError, match="remplacement impossible"):
        mandat.ecrire_atomique(tmp_path / "x.txt", b"contenu")
