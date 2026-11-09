"""Une correction repart d'une copie et préserve le mandat déjà validé."""
import json
from pathlib import Path
from fiches import FicheStore
from fiches import FicheError
import pytest


def test_copie_mandat_fige(tmp_path):
    folder = tmp_path / "mandats"
    folder.mkdir()
    source = folder / "2026-01-01-01.json"
    original = {"type_fiche": "mandat", "statut_saisie": "complete",
                "bien": {"ville": {"etat": "renseigne", "valeur": "Lyon"}},
                "feature": {"numero_mandat": {"etat": "renseigne", "valeur": 12},
                            "statut_mandat": {"etat": "renseigne", "valeur": "valide"},
                            "valide_le": {"etat": "renseigne", "valeur": "2026-01-01"}}}
    source.write_text(json.dumps(original), encoding="utf-8")
    avant = source.read_bytes()
    store = FicheStore(tmp_path)
    nouveau = store.apply(json.dumps({"type": "mandat", "copie_de": "2026-01-01-01",
                                     "champs": {"bien.ville": "Paris"}}))
    copie = json.loads((tmp_path / nouveau).read_text(encoding="utf-8"))
    assert source.read_bytes() == avant
    assert copie["bien"]["ville"]["valeur"] == "Paris"
    assert copie["statut_saisie"] == "brouillon"
    assert copie["feature"]["numero_mandat"]["etat"] == "sans_objet"
    assert "valide_le" not in copie["feature"]
    assert "statut_mandat" not in copie["feature"]


def test_refuse_modification_original_valide(tmp_path):
    folder = tmp_path / "mandats"
    folder.mkdir()
    source = folder / "2026-01-01-01.json"
    source.write_text(json.dumps({"type_fiche": "mandat", "feature": {
        "numero_mandat": {"etat": "renseigne", "valeur": 12}}}), encoding="utf-8")
    avant = source.read_bytes()
    with pytest.raises(FicheError):
        FicheStore(tmp_path).apply(json.dumps({"type": "mandat", "reprendre": "2026-01-01-01",
                                             "champs": {"bien.ville": "Paris"}}))
    assert source.read_bytes() == avant
