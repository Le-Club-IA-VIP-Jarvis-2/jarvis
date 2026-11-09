import importlib.util
import os
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / 'workspace/.claude/skills/estimation-carte/scripts/carte_estimation.py'
spec = importlib.util.spec_from_file_location('carte_rangement', SCRIPT)
carte = importlib.util.module_from_spec(spec)
spec.loader.exec_module(carte)


def test_rangement_lisible_sans_dupliquer_le_document(tmp_path):
    pdf = tmp_path / 'technique.pdf'
    pdf.write_bytes(b'%PDF-1.4\nexemple')
    fiche = {'proprietaires': [{'nom': {'etat': 'renseigne', 'valeur': 'Vogel'}}]}
    result = carte.ranger_pdf_client(fiche, pdf, tmp_path)
    cible = tmp_path / result['chemin']
    assert cible.parent.name == 'Vogel'
    assert cible.parent.parent.name == 'Estimation'
    assert cible.name.startswith('Vogel ')
    assert os.path.samefile(pdf, cible)
    assert carte.ranger_pdf_client(fiche, pdf, tmp_path)['chemin'] == result['chemin']
    nouveau = tmp_path / 'nouveau.pdf'
    nouveau.write_bytes(b'%PDF-1.4\nversion corrigee')
    os.replace(nouveau, pdf)
    assert carte.ranger_pdf_client(fiche, pdf, tmp_path)['chemin'] == result['chemin']
    assert cible.read_bytes() == b'%PDF-1.4\nversion corrigee'
    assert os.path.samefile(pdf, cible)


def test_refuse_nom_inconnu_et_empeche_chemin_exterieur(tmp_path):
    pdf = tmp_path / 'technique.pdf'
    pdf.write_bytes(b'%PDF-1.4\nexemple')
    assert not carte.ranger_pdf_client({}, pdf, tmp_path)['range']
    fiche = {'proprietaires': [{'nom': {'etat': 'renseigne', 'valeur': '../Exemple'}}]}
    result = carte.ranger_pdf_client(fiche, pdf, tmp_path)
    assert (tmp_path / result['chemin']).resolve().is_relative_to(tmp_path.resolve())
