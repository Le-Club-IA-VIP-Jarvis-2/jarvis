import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / 'workspace/.claude/skills/acquereur/scripts/fiche_pdf.py'


@pytest.mark.parametrize('selection', [False, True])
def test_classe_pdf_acquereur_sans_regeneration(tmp_path, selection):
    dossier = tmp_path / 'acquereurs'
    (dossier / 'documents').mkdir(parents=True)
    ident = '2026-11-09-01'
    fiche = dossier / f'{ident}.json'
    contenu = json.dumps({'type_fiche': 'acquereur', 'contact': {
        'prenom': {'etat': 'renseigne', 'valeur': 'Lucas'},
        'nom': {'etat': 'renseigne', 'valeur': 'Martin'}}})
    fiche.write_text(contenu, encoding='utf8')
    source = dossier / 'documents' / f"{ident}-{'selection' if selection else 'fiche'}.pdf"
    source.write_bytes(b'%PDF-test-classement')
    args = [sys.executable, str(SCRIPT), f'acquereurs/{ident}.json', '--workspace', str(tmp_path),
            '--ranger', '--dossier', 'Mes acquéreurs', '--sous-dossier', 'Lucas Martin',
            '--nom-pdf', 'Monsieur Lucas Martin 2026-11-09.pdf']
    if selection:
        args.append('--selection')
    result = subprocess.run(args, capture_output=True, encoding='utf8')
    assert result.returncode == 0, result.stdout + result.stderr
    sortie = json.loads(result.stdout)
    destination = tmp_path / sortie['rangement']['chemin']
    assert destination == tmp_path / 'Mes acquéreurs/Lucas Martin/Monsieur Lucas Martin 2026-11-09.pdf'
    assert destination.samefile(source)
    assert fiche.read_text(encoding='utf8') == contenu
    assert destination.read_bytes() == b'%PDF-test-classement'
