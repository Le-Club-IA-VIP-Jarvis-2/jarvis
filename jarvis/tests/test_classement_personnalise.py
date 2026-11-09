import json
import os
import subprocess
import sys
from pathlib import Path
import pytest
from classement_pdf import ranger


def test_noms_dictes_et_preferences_conservees(tmp_path):
    pdf=tmp_path/'technique.pdf'
    pdf.write_bytes(b'%PDF-exemple')
    f={'type_fiche':'mandat'}
    choix={'dossier':'Mandat','sous_dossier':'Monsieur et Madame Vogel','nom_pdf':'Monsieur et Madame Vogel 2026-11-08.pdf'}
    cible=ranger(tmp_path,f,pdf,'mandat-test',choix)
    assert cible==tmp_path/'Mandat'/'Monsieur et Madame Vogel'/'Monsieur et Madame Vogel 2026-11-08.pdf'
    assert os.path.samefile(pdf,cible)
    nouveau=tmp_path/'nouveau.pdf'
    nouveau.write_bytes(b'%PDF-mise-a-jour')
    os.replace(nouveau,pdf)
    assert ranger(tmp_path,f,pdf,'mandat-test')==cible
    assert cible.read_bytes()==b'%PDF-mise-a-jour'


@pytest.mark.parametrize('nom',['../ailleurs','C:\\externe','NUL','a/b'])
def test_refuse_sortie_et_noms_invalides(tmp_path,nom):
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'%PDF')
    with pytest.raises(ValueError):
        ranger(tmp_path,{},pdf,'test',{'dossier':nom})


def test_ne_remplace_pas_autre_document(tmp_path):
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'%PDF')
    options={'dossier':'D','sous_dossier':'S','nom_pdf':'client.pdf'}
    cible=tmp_path/'D'/'S'/'client.pdf';cible.parent.mkdir(parents=True);cible.write_bytes(b'autre document')
    with pytest.raises(FileExistsError):
        ranger(tmp_path,{},pdf,'test',options)
    assert cible.read_bytes()==b'autre document'


def test_commande_estimation_personnalisee(tmp_path):
    dossier=tmp_path/'estimations';(dossier/'documents').mkdir(parents=True)
    fiche={'type_fiche':'estimation','statut_saisie':'brouillon','proprietaires':[{'nom':{'etat':'renseigne','valeur':'Exemple'}}]}
    (dossier/'2026-11-08-01.json').write_text(json.dumps(fiche),encoding='utf8')
    pdf=dossier/'documents'/'2026-11-08-01-avis-de-valeur.pdf';pdf.write_bytes(b'%PDF-exemple')
    script=Path(__file__).parents[1]/'workspace/.claude/skills/estimation-carte/scripts/carte_estimation.py'
    proc=subprocess.run([sys.executable,str(script),'estimations/2026-11-08-01.json','--workspace',str(tmp_path),'--ranger',
       '--dossier','Mes estimations','--sous-dossier','Client Exemple','--nom-pdf','Avis Exemple 2026-11-08.pdf'],capture_output=True,text=True,encoding='utf8')
    assert proc.returncode==0,proc.stdout+proc.stderr
    result=json.loads(proc.stdout)
    assert result['dossier_client']['range']
    cible=tmp_path/'Mes estimations'/'Client Exemple'/'Avis Exemple 2026-11-08.pdf'
    assert cible.samefile(pdf)
