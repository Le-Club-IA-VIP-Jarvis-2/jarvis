"""Carte du mandat à l'écran et contrôle de la ville (carte_mandat.py). Sans réseau."""

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))

import carte_mandat  # noqa: E402

FIXTURES = ICI.parent / "fixtures"


def fiche_complete() -> dict:
    return json.loads((FIXTURES / "complet-appartement.json").read_text(encoding="utf-8"))


def test_carte_brouillon_montre_prix_honoraires_et_manquants(tmp_path):
    (tmp_path / "mandats").mkdir()
    fiche = tmp_path / "mandats" / "2026-11-06-01.json"
    fiche.write_text(json.dumps(fiche_complete()), "utf-8")
    carte_mandat.ecrire_carte(fiche, {"honoraires_ttc_eur": 15000, "net_vendeur_eur": 230000,
                                      "manquants": ["proprietaires[0].telephone"], "alertes": ["Une alerte"]})
    html = (tmp_path / "lecture_mandats" / "cartes" / "mandat-2026-11-06-01.html").read_text("utf-8")
    assert "Brouillon en cours" in html
    assert "Téléphone" in html and "Une alerte" in html
    assert "Net vendeur" in html and "data:image/" in html
    assert "data-jarvis-document" not in html  # pas de PDF tant que le mandat n'est pas validé
    assert not (tmp_path / "mandats" / "cartes").exists()  # mandats/ ne reçoit rien


def test_carte_validee_ouvre_le_pdf(tmp_path):
    (tmp_path / "mandats").mkdir()
    fiche = tmp_path / "mandats" / "2026-11-06-01.json"
    fiche.write_text(json.dumps(fiche_complete()), "utf-8")
    (tmp_path / "mandats" / "mandat-0007.pdf").write_bytes(b"%PDF")
    carte_mandat.ecrire_carte(fiche, {"numero_mandat": 7})
    html = (tmp_path / "lecture_mandats" / "cartes" / "mandat-2026-11-06-01.html").read_text("utf-8")
    assert "n° 7" in html and 'data-jarvis-document="mandats/mandat-0007.pdf"' in html


def test_carte_ne_plante_jamais(tmp_path):
    carte_mandat.ecrire_carte(tmp_path / "absent.json", {})  # aucune exception


def test_alerte_ville_mal_ecrite(tmp_path, monkeypatch):
    monkeypatch.setattr(carte_mandat, "communes_du_code", lambda code, dossier: ["Blotzheim"])
    fiche = {"bien": {"code_postal": {"etat": "renseigne", "valeur": "68730"},
                      "ville": {"etat": "renseigne", "valeur": "Blotsheim"}}}
    alerte = carte_mandat.alerte_commune(fiche, tmp_path)
    assert "Blotsheim" in alerte and "Blotzheim" in alerte
    fiche["bien"]["ville"]["valeur"] = "blotzheim"
    assert carte_mandat.alerte_commune(fiche, tmp_path) is None


def test_alerte_ville_sans_reseau_ne_dit_rien(tmp_path, monkeypatch):
    monkeypatch.setattr(carte_mandat, "communes_du_code", lambda code, dossier: None)
    fiche = {"bien": {"code_postal": {"etat": "renseigne", "valeur": "68730"},
                      "ville": {"etat": "renseigne", "valeur": "Nimporte"}}}
    assert carte_mandat.alerte_commune(fiche, tmp_path) is None


def test_saint_et_st_sont_la_meme_ville(tmp_path, monkeypatch):
    monkeypatch.setattr(carte_mandat, "communes_du_code", lambda code, dossier: ["Saint-Louis"])
    fiche = {"bien": {"code_postal": {"etat": "renseigne", "valeur": "68300"},
                      "ville": {"etat": "renseigne", "valeur": "St Louis"}}}
    assert carte_mandat.alerte_commune(fiche, tmp_path) is None
