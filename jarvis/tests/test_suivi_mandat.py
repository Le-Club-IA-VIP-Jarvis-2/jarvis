import asyncio
import json
import os
from pathlib import Path
from types import SimpleNamespace

import main
from fiches import FicheStore
from mandat_progress import checklist_mandat, moteur


RACINE = Path(__file__).resolve().parents[2]
DATA = RACINE / 'data'
REGLES = json.loads((DATA / 'mandats/docs/obligatoires.json').read_text(encoding='utf8'))


def exemple(nom):
    p = DATA / 'mandats/docs/exemples' / nom
    return json.loads(p.read_text(encoding='utf8'))


def test_cartes_utilisent_les_memes_regles_que_validation():
    for nom in ('mandat-01-morel-couple-copropriete.json', 'mandat-04-roux-brouillon.json'):
        fiche = exemple(nom)
        vue = checklist_mandat(fiche, REGLES)
        elements = [x for carte in vue['cartes'] for x in carte['champs']]
        manquants, inconnus = moteur().controler(fiche, REGLES)
        assert {x['cle'] for x in elements if x['etat'] == 'manquant'} == set(manquants)
        assert {x['cle'] for x in elements if x['etat'] == 'inconnu'} == set(inconnus)
        assert vue['faits'] == sum(x['etat'] == 'fait' for x in elements)
        assert vue['total'] == len(elements)


def test_vue_mandat_est_mise_a_jour(tmp_path):
    store = FicheStore(tmp_path)
    store.apply(json.dumps({'type':'mandat', 'nouvelle':True}))
    avant = store.view(DATA)
    store.apply(json.dumps({'type':'mandat', 'champs': {'proprietaires.0.nom':'Exemple'}}))
    apres = store.view(DATA)
    assert apres['titre'] == 'Mandat'
    assert any(item['libelle'] == 'Nom' and item['etat'] == 'fait'
               for carte in apres['cartes'] for item in carte['champs'])
    assert avant['cartes'] and apres['cartes']


def test_confirmation_cree_pdf_et_classement(tmp_path, monkeypatch):
    work = tmp_path / 'workspace'
    folder = work / 'mandats'
    folder.mkdir(parents=True)
    fiche = exemple('mandat-01-morel-couple-copropriete.json')
    fiche['statut_saisie'] = 'brouillon'
    fiche.setdefault('feature', {})['numero_mandat'] = {'etat':'sans_objet'}
    chemin = 'mandats/2026-11-08-01.json'
    (work / chemin).write_text(json.dumps(fiche, ensure_ascii=False), encoding='utf8')
    monkeypatch.setattr(main, 'WORKDIR', work)
    monkeypatch.setattr(main, 'DATA_DIR', DATA)
    monkeypatch.setattr(main, 'STATE_FILE', tmp_path / 'state.json')
    hub = main.Hub()
    hub.fiches = FicheStore(work, chemin, data_dir=DATA)
    hub.agent = SimpleNamespace(session_id=None, busy=False)
    hub.activity = [{'reply':'Je génère le mandat définitif ?', 'status':'done'},
                    {'prompt':'Oui, je confirme', 'reply':'', 'status':'running', 'steps':[]}]
    async def scenario():
        assert await hub._apply_block(json.dumps({'type':'mandat','statut':'complete'}))
        await asyncio.wait_for(hub._finalisation_mandat_tache, timeout=60)
        resultat = json.loads((work / chemin).read_text(encoding='utf8'))
        assert resultat['statut_saisie'] == 'complete'
        numero = resultat['feature']['numero_mandat']['valeur']
        pdf = folder / f'mandat-{numero:04d}.pdf'
        assert pdf.is_file()
        ranges = list((work / 'Mandat' / 'Monsieur et Madame Morel').glob('*.pdf'))
        assert len(ranges) == 1 and os.path.samefile(pdf, ranges[0])
    asyncio.run(scenario())


def test_refus_sans_confirmation(tmp_path, monkeypatch):
    work = tmp_path / 'workspace'
    work.mkdir()
    monkeypatch.setattr(main, 'WORKDIR', work)
    monkeypatch.setattr(main, 'DATA_DIR', DATA)
    hub = main.Hub()
    hub.agent = SimpleNamespace(session_id=None, busy=False)
    hub.activity = [{'prompt':'Je veux un mandat', 'reply':'', 'status':'running', 'steps':[]}]
    assert not asyncio.run(hub._apply_block(json.dumps({'type':'mandat','statut':'complete'})))
    assert not list(work.rglob('*.pdf'))


def test_confirmation_avec_rangement_apres_recapitulatif(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock
    work = tmp_path / 'workspace'
    (work / 'mandats').mkdir(parents=True)
    fiche = exemple('mandat-01-morel-couple-copropriete.json')
    fiche['statut_saisie'] = 'brouillon'
    fiche['feature']['numero_mandat'] = {'etat': 'sans_objet'}
    chemin = 'mandats/2026-11-09-01.json'
    (work / chemin).write_text(json.dumps(fiche), encoding='utf8')
    monkeypatch.setattr(main, 'WORKDIR', work)
    monkeypatch.setattr(main, 'DATA_DIR', DATA)
    monkeypatch.setattr(main, 'STATE_FILE', tmp_path / 'state.json')
    hub = main.Hub()
    hub.broadcast = AsyncMock()
    hub.fiches = FicheStore(work, chemin, data_dir=DATA)
    hub.agent = SimpleNamespace(session_id=None, busy=False)
    hub.activity = [{'reply': 'Confirmez-vous ce récapitulatif ?', 'status': 'done'},
                    {'prompt': 'Oui, je confirme. Génère le mandat, affiche et range le PDF.', 'reply': '', 'status': 'running', 'steps': []}]
    async def scenario():
        bloc = {'type': 'mandat', 'statut': 'complete', 'champs': {
            'feature.classement_pdf': {'dossier': 'Mandat', 'sous_dossier': 'Essai', 'nom_pdf': 'Mandat essai.pdf'}}}
        assert await hub._apply_block(json.dumps(bloc))
        await asyncio.wait_for(hub._finalisation_mandat_tache, 60)
        assert (work / 'Mandat' / 'Essai' / 'Mandat essai.pdf').is_file()
        assert json.loads((work / chemin).read_text('utf8'))['statut_saisie'] == 'complete'
        assert any(call.args[0].get('type') == 'document_afficher' for call in hub.broadcast.await_args_list)
    asyncio.run(scenario())


def test_confirmation_combinee_ne_perd_pas_la_demande(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock
    hub = main.Hub()
    hub.fiches = SimpleNamespace(current='mandats/2026-11-09-01.json')
    hub._mandat_confirmation = hub.fiches.current
    hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
    monkeypatch.setattr(main, 'HUB', hub)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    phrase = 'Oui je confirme, affiche le PDF et range-le dans Mandat'
    asyncio.run(session.on_user_turn(phrase))
    hub.agent.send.assert_awaited_once_with(phrase)
    assert hub._finalisation_mandat_tache is None


def test_oui_declenche_validation_sans_bloc_du_modele(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock
    work=tmp_path/'workspace'
    (work/'mandats').mkdir(parents=True)
    fiche=exemple('mandat-01-morel-couple-copropriete.json')
    fiche['statut_saisie']='brouillon'
    fiche['feature']['numero_mandat']={'etat':'sans_objet'}
    chemin='mandats/2026-11-08-01.json'
    (work/chemin).write_text(json.dumps(fiche),encoding='utf8')
    monkeypatch.setattr(main,'WORKDIR',work)
    monkeypatch.setattr(main,'DATA_DIR',DATA)
    hub=main.Hub()
    hub.fiches=FicheStore(work,chemin,data_dir=DATA)
    hub.agent=SimpleNamespace(busy=False,session_id=None)
    hub._mandat_confirmation=chemin
    monkeypatch.setattr(main,'HUB',hub)
    session=main.VoiceSession(AsyncMock(),'fictive',text_only=True)
    async def scenario():
        await session.on_user_turn('Oui, s’il te plaît')
        await asyncio.wait_for(hub._finalisation_mandat_tache,60)
        resultat=json.loads((work/chemin).read_text('utf8'))
        assert resultat['statut_saisie']=='complete'
        assert (work/'mandats'/'mandat-0001.pdf').is_file()
        assert hub._mandat_confirmation is None
    asyncio.run(scenario())


def test_confirmation_incomplet_ne_genere_pas_pdf(tmp_path, monkeypatch):
    work = tmp_path / 'workspace'
    work.mkdir()
    monkeypatch.setattr(main, 'WORKDIR', work)
    monkeypatch.setattr(main, 'DATA_DIR', DATA)
    monkeypatch.setattr(main, 'STATE_FILE', tmp_path / 'state.json')
    hub = main.Hub()
    hub.fiches = FicheStore(work, data_dir=DATA)
    hub.fiches.apply(json.dumps({'type':'mandat', 'nouvelle':True, 'champs':{'proprietaires.0.nom':'Exemple'}}))
    hub.agent = SimpleNamespace(session_id=None, busy=False)
    hub.activity = [{'reply':'Je génère le mandat définitif ?', 'status':'done'},
                    {'prompt':'Oui', 'reply':'', 'status':'running', 'steps':[]}]
    async def scenario():
        assert await hub._apply_block(json.dumps({'type':'mandat','statut':'complete'}))
        await asyncio.wait_for(hub._finalisation_mandat_tache, timeout=60)
        assert json.loads((work / hub.fiches.current).read_text('utf8'))['statut_saisie'] == 'brouillon'
        assert not list(work.rglob('*.pdf'))
    asyncio.run(scenario())


def test_export_pdf_incomplet_reste_brouillon(tmp_path, monkeypatch, capsys):
    from pypdf import PdfReader
    work = tmp_path / 'workspace'
    folder = work / 'mandats'
    folder.mkdir(parents=True)
    fiche = exemple('mandat-04-roux-brouillon.json')
    cible = folder / '2026-11-08-01.json'
    cible.write_text(json.dumps(fiche), encoding='utf8')
    avant = cible.read_bytes()
    monkeypatch.chdir(work)
    monkeypatch.setenv('MANDAT_WORKSPACE', str(work))
    assert moteur().main(['apercu', 'mandats/2026-11-08-01.json', '--pdf']) == 0
    pdf = folder / '2026-11-08-01-brouillon.pdf'
    assert pdf.is_file()
    assert 'BROUILLON' in ' '.join(p.extract_text() for p in PdfReader(pdf).pages)
    assert cible.read_bytes() == avant
    assert not (folder / 'registre.csv').exists()
    carte = work / 'lecture_mandats' / 'cartes' / 'mandat-2026-11-08-01.html'
    assert 'Voir le brouillon PDF' in carte.read_text('utf8')
