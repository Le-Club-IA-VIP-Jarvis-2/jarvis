"""Tests de la commande `valider`, du registre et de l'idempotence (tâche 6).

Tout se passe en processus, dans `tmp_path`, avec le modèle et l'agence de
test (voir `test_apercu.py`) : jamais d'écriture dans le vrai
`jarvis/workspace/mandats/`.
"""

import datetime
import json
import shutil
from pathlib import Path

import pytest

DOSSIER_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DOSSIER_TESTS = Path(__file__).resolve().parent

MODELE_TEST = DOSSIER_TESTS / "modele-test.html.j2"
AGENCE_TEST = DOSSIER_TESTS / "agence-test.json"

REGLAGES_TEST = {
    "modele": str(MODELE_TEST),
    "agence": str(AGENCE_TEST),
    "base_pourcentage_honoraires": "prix_affiche",
    "seuil_alerte_estimation_pct": 15,
    "marqueur_manquant": 'class="manque"',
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
    assert set(lignes[0]) == {"numero_mandat", "valide_le", "fiche", "pdf", "empreinte"}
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

    empreinte = mandat.empreinte_fiche(lire_fiche(fiche))
    registre = tmp_path / "mandats" / "registre.csv"
    registre.write_text(
        "numero_mandat;valide_le;fiche;pdf;empreinte\n"
        f"7;2026-01-02;complet-appartement.json;mandat-0007.pdf;{empreinte}\n",
        encoding="utf-8",
    )

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat == {"ok": True, "numero_mandat": 7}

    lignes = mandat.lire_registre(registre)
    assert len(lignes) == 1

    fiche_ecrite = lire_fiche(fiche)
    assert fiche_ecrite["feature"]["numero_mandat"] == {"etat": "renseigne", "valeur": 7}
    assert fiche_ecrite["feature"]["valide_le"] == {"etat": "renseigne", "valeur": "2026-01-02"}
    assert (tmp_path / "mandats" / "mandat-0007.pdf").is_file()


def test_recuperation_ignore_une_ligne_perimee_apres_renommage(mandat, monkeypatch, tmp_path):
    """Reproduction de la collision (revue, Important) : `a.json` validé puis
    renommé en `a-ancien.json`, un nouveau `a.json` recrée. La ligne de
    registre qui désignait encore `a.json` est désormais périmée, puisque
    `a-ancien.json` porte déjà ce numéro : elle doit être ignorée, et le
    nouveau `a.json` doit recevoir le numéro suivant, sans toucher à
    `a-ancien.json` ni au premier PDF.
    """
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche_a = copier_fiche(tmp_path, "complet-appartement", "a")

    resultat_1 = mandat.valider(fiche_a, REGLAGES_TEST)
    assert resultat_1 == {"ok": True, "numero_mandat": 1}

    pdf_1 = tmp_path / "mandats" / "mandat-0001.pdf"
    contenu_pdf_1_avant = pdf_1.read_bytes()

    fiche_ancien = tmp_path / "mandats" / "a-ancien.json"
    fiche_a.rename(fiche_ancien)
    contenu_ancien_avant = fiche_ancien.read_bytes()

    nouvelle_fiche_a = copier_fiche(tmp_path, "complet-appartement", "a")

    resultat_2 = mandat.valider(nouvelle_fiche_a, REGLAGES_TEST)

    assert resultat_2 == {"ok": True, "numero_mandat": 2}
    assert pdf_1.read_bytes() == contenu_pdf_1_avant
    assert (tmp_path / "mandats" / "mandat-0002.pdf").is_file()
    assert fiche_ancien.read_bytes() == contenu_ancien_avant

    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert len(lignes) == 2


def test_crash_entre_pdf_et_registre_puis_reprise_normale(mandat, monkeypatch, tmp_path):
    """Plantage simulé après l'écriture du PDF mais avant celle du registre
    (ordre d'écriture : PDF, registre, fiche) : une validation normale
    ensuite doit retomber sur le même numéro, sans doublon au registre.
    """
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")

    ecrire_registre_original = mandat._ecrire_registre
    appels = {"nombre": 0}

    def ecrire_registre_qui_plante_une_fois(chemin, lignes):
        appels["nombre"] += 1
        if appels["nombre"] == 1:
            raise OSError("plantage simulé entre le PDF et le registre")
        return ecrire_registre_original(chemin, lignes)

    monkeypatch.setattr(mandat, "_ecrire_registre", ecrire_registre_qui_plante_une_fois)

    with pytest.raises(OSError):
        mandat.valider(fiche, REGLAGES_TEST)

    pdf = tmp_path / "mandats" / "mandat-0001.pdf"
    assert pdf.is_file()
    assert not (tmp_path / "mandats" / "registre.csv").exists()
    assert lire_fiche(fiche)["feature"]["numero_mandat"] == {"etat": "sans_objet"}

    resultat = mandat.valider(fiche, REGLAGES_TEST)

    assert resultat == {"ok": True, "numero_mandat": 1}
    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert len(lignes) == 1

    fiche_ecrite = lire_fiche(fiche)
    assert fiche_ecrite["feature"]["numero_mandat"] == {"etat": "renseigne", "valeur": 1}


# --- numéro invalide dans la fiche ----------------------------------------------


def test_main_valider_numero_mandat_non_entier_dans_la_fiche_est_refuse(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    donnees = lire_fiche(fiche)
    donnees["feature"]["numero_mandat"] = {"etat": "renseigne", "valeur": "12"}
    fiche.write_text(json.dumps(donnees, ensure_ascii=False), encoding="utf-8")

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    resultat = json.loads(capsys.readouterr().out)
    assert code == 1
    assert resultat == {"ok": False, "erreur": "Numéro de mandat invalide dans la fiche."}


# --- registre illisible ----------------------------------------------------------


def test_main_valider_registre_avec_numero_non_entier_est_illisible(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "complet-appartement")
    registre = tmp_path / "mandats" / "registre.csv"
    registre.write_text(
        "numero_mandat;valide_le;fiche;pdf\n"
        "abc;2026-01-01;autre.json;mandat-0001.pdf\n",
        encoding="utf-8",
    )

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    sortie = capsys.readouterr()
    resultat = json.loads(sortie.out)
    assert code == 1
    assert resultat["ok"] is False
    assert resultat["erreur"].startswith("Registre illisible")
    assert "Traceback" not in sortie.out


def test_main_valider_registre_avec_mauvais_delimiteur_est_illisible(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "complet-appartement")
    registre = tmp_path / "mandats" / "registre.csv"
    registre.write_text(
        "numero_mandat,valide_le,fiche,pdf\n"
        "1,2026-01-01,autre.json,mandat-0001.pdf\n",
        encoding="utf-8",
    )

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    sortie = capsys.readouterr()
    resultat = json.loads(sortie.out)
    assert code == 1
    assert resultat["ok"] is False
    assert resultat["erreur"].startswith("Registre illisible")
    assert "Traceback" not in sortie.out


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
    assert resultat["ok"] is True
    assert resultat["numero_mandat"] == 1
    assert resultat["rangement"]["range"] is True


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


# --- garde-fou : le modèle affiche encore un champ manquant ---------------------


def reglages_avec_faute_de_modele(tmp_path):
    """Copie du modèle de test avec une faute de frappe (`bien.viole`)."""
    modele = tmp_path / "modele-faute.html.j2"
    texte = MODELE_TEST.read_text(encoding="utf-8")
    assert "bien.voie" in texte
    modele.write_text(texte.replace("bien.voie", "bien.viole"), encoding="utf-8")
    return {**REGLAGES_TEST, "modele": str(modele)}


def test_modele_affichant_un_champ_manquant_refuse_sans_rien_ecrire(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    avant = fiche.read_bytes()

    with pytest.raises(mandat.ErreurMandat, match="^Le modèle affiche des champs manquants : adresse[.]$"):
        mandat.valider(fiche, reglages_avec_faute_de_modele(tmp_path))

    assert fiche.read_bytes() == avant
    assert not (tmp_path / "mandats" / "registre.csv").exists()
    assert not list((tmp_path / "mandats").glob("mandat-*.pdf"))


def test_main_valider_modele_avec_champ_manquant_renvoie_le_code_1(mandat, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    copier_fiche(tmp_path, "complet-appartement")

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=reglages_avec_faute_de_modele(tmp_path))

    resultat = json.loads(capsys.readouterr().out)
    assert code == 1
    assert resultat["erreur"] == "Le modèle affiche des champs manquants : adresse."


# --- empreinte : une fiche validée puis réécrite ne reprend pas son numéro -------

MESSAGE_DEJA_VALIDE = "Ce mandat a déjà été validé sous le numéro 1 : il ne peut plus être modifié."


def reecrire_sans_numero(fiche, nouveau_prix):
    """Ce que fait Jarvis quand il réécrit toute la fiche : il repart du
    contenu d'avant la validation, sans numero_mandat, et change le prix."""
    donnees = json.loads((DOSSIER_FIXTURES / "complet-appartement.json").read_text(encoding="utf-8"))
    donnees["bien"]["prix_vente_eur"] = {"etat": "renseigne", "valeur": nouveau_prix}
    fiche.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")


def etat_du_dossier(dossier):
    return {chemin.name: chemin.read_bytes() for chemin in sorted(dossier.iterdir())}


def test_registre_garde_l_empreinte_de_la_fiche_avant_numerotation(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    attendu = mandat.empreinte_fiche(lire_fiche(fiche))

    mandat.valider(fiche, REGLAGES_TEST)

    lignes = mandat.lire_registre(tmp_path / "mandats" / "registre.csv")
    assert lignes[0]["empreinte"] == attendu
    assert len(attendu) == 64


def test_empreinte_ne_depend_ni_de_l_ordre_des_cles_ni_de_la_mise_en_forme(mandat):
    assert mandat.empreinte_fiche({"a": 1, "b": {"c": "é"}}) == mandat.empreinte_fiche({"b": {"c": "é"}, "a": 1})
    assert mandat.empreinte_fiche({"a": 1}) != mandat.empreinte_fiche({"a": 2})


def test_fiche_validee_puis_reecrite_sans_numero_est_refusee(mandat, monkeypatch, tmp_path, capsys):
    """Scénario Morel : « change le prix du mandat » après la validation."""
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    assert mandat.valider(fiche, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}

    reecrire_sans_numero(fiche, 355000)
    avant = etat_du_dossier(tmp_path / "mandats")

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    assert code == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False, "erreur": MESSAGE_DEJA_VALIDE}
    assert etat_du_dossier(tmp_path / "mandats") == avant


def test_fiche_reecrite_refusee_meme_apres_d_autres_validations(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    assert mandat.valider(fiche, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}
    autre = copier_fiche(tmp_path, "maison-sans-estimation")
    assert mandat.valider(autre, REGLAGES_TEST) == {"ok": True, "numero_mandat": 2}

    reecrire_sans_numero(fiche, 355000)
    avant = etat_du_dossier(tmp_path / "mandats")

    with pytest.raises(mandat.ErreurMandat, match="^" + MESSAGE_DEJA_VALIDE.replace(".", "[.]") + "$"):
        mandat.valider(fiche, REGLAGES_TEST)

    assert etat_du_dossier(tmp_path / "mandats") == avant


def test_ligne_de_registre_sans_empreinte_ne_permet_pas_la_reprise(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    registre = tmp_path / "mandats" / "registre.csv"
    registre.write_text(
        "numero_mandat;valide_le;fiche;pdf\n"
        "1;2026-01-02;complet-appartement.json;mandat-0001.pdf\n",
        encoding="utf-8",
    )
    avant = etat_du_dossier(tmp_path / "mandats")

    with pytest.raises(mandat.ErreurMandat, match="déjà été validé sous le numéro 1"):
        mandat.valider(fiche, REGLAGES_TEST)

    assert etat_du_dossier(tmp_path / "mandats") == avant


def test_reprise_ne_reecrit_pas_un_pdf_existant(mandat, monkeypatch, tmp_path):
    """Plantage entre le registre et la fiche : le PDF du mandat existe déjà."""
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    empreinte = mandat.empreinte_fiche(lire_fiche(fiche))
    (tmp_path / "mandats" / "registre.csv").write_text(
        "numero_mandat;valide_le;fiche;pdf;empreinte\n"
        f"1;2026-01-02;complet-appartement.json;mandat-0001.pdf;{empreinte}\n",
        encoding="utf-8",
    )
    pdf = tmp_path / "mandats" / "mandat-0001.pdf"
    pdf.write_bytes(b"%PDF-deja-produit")

    assert mandat.valider(fiche, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}

    assert pdf.read_bytes() == b"%PDF-deja-produit"
    assert lire_fiche(fiche)["feature"]["numero_mandat"] == {"etat": "renseigne", "valeur": 1}


# --- empreinte : une fiche numérotée puis modifiée est refusée --------------------


def test_empreinte_ignore_les_champs_ecrits_par_la_validation(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    avant = mandat.empreinte_fiche(lire_fiche(fiche))

    mandat.valider(fiche, REGLAGES_TEST)

    assert mandat.empreinte_fiche(lire_fiche(fiche)) == avant


def test_fiche_numerotee_dont_le_prix_change_est_refusee(mandat, monkeypatch, tmp_path, capsys):
    """Jarvis change le prix en gardant numero_mandat : le mandat signé et le
    registre gardent l'ancien prix, la revalidation doit être refusée."""
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    assert mandat.valider(fiche, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}

    donnees = lire_fiche(fiche)
    donnees["bien"]["prix_vente_eur"] = {"etat": "renseigne", "valeur": 355000}
    fiche.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    avant = etat_du_dossier(tmp_path / "mandats")

    code = mandat.main(["valider", "mandats/complet-appartement.json"], reglages=REGLAGES_TEST)

    assert code == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False, "erreur": MESSAGE_DEJA_VALIDE}
    assert etat_du_dossier(tmp_path / "mandats") == avant


def test_fiche_numerotee_dont_seule_la_date_de_modification_change_reste_valide(mandat, monkeypatch, tmp_path):
    monkeypatch.setenv("MANDAT_WORKSPACE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fiche = copier_fiche(tmp_path, "complet-appartement")
    mandat.valider(fiche, REGLAGES_TEST)

    donnees = lire_fiche(fiche)
    donnees["modifie_le"] = "2030-01-01"
    fiche.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")

    assert mandat.valider(fiche, REGLAGES_TEST) == {"ok": True, "numero_mandat": 1}
