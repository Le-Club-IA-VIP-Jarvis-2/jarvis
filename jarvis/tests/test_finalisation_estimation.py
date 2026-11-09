import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pypdf import PdfReader

import main
from fiches import FicheError, FicheStore
from agents.base import AgentEvent


@pytest.fixture
def contexte(tmp_path):
    data = tmp_path / 'data'
    spec = data / 'estimations' / 'docs' / 'obligatoires.json'
    spec.parent.mkdir(parents=True)
    spec.write_text(json.dumps({'titre': 'Estimation', 'cartes': [
        {'titre': 'Propriétaire', 'champs': [{'cles': ['proprietaires.0.nom'], 'libelle': 'Nom'}]}
    ]}), encoding='utf-8')
    return tmp_path / 'workspace', data


def test_validation_exige_prix_et_renseignements(contexte):
    work, data = contexte
    store = FicheStore(work, data_dir=data)
    store.apply(json.dumps({'type': 'estimation', 'nouvelle': True}))
    with pytest.raises(FicheError, match='valeur de vente manquante'):
        store.apply(json.dumps({'type': 'estimation', 'statut': 'complete'}))
    with pytest.raises(FicheError, match='champs obligatoires'):
        store.apply(json.dumps({'type': 'estimation', 'statut': 'complete', 'champs': {'feature.prix': 1000000}}))
    store.apply(json.dumps({'type': 'estimation', 'statut': 'complete', 'champs': {
        'feature.prix': 1000000, 'proprietaires.0.nom': 'Exemple'}}))
    path = work / store.current
    assert json.loads(path.read_text('utf-8'))['statut_saisie'] == 'complete'
    store.apply(json.dumps({'type': 'estimation', 'champs': {'feature.prix': 1100000}}))
    assert json.loads(path.read_text('utf-8'))['statut_saisie'] == 'brouillon'


def test_pdf_et_carte_actualises_apres_enregistrement(contexte, monkeypatch, tmp_path):
    work, data = contexte
    work.mkdir()
    monkeypatch.setattr(main, 'WORKDIR', work)
    monkeypatch.setattr(main, 'DATA_DIR', data)
    monkeypatch.setattr(main, 'STATE_FILE', tmp_path / 'state.json')
    hub = main.Hub()
    hub.agent = SimpleNamespace(session_id=None)

    async def scenario():
        await hub._apply_block(json.dumps({'type': 'estimation', 'nouvelle': True, 'champs': {
            'proprietaires.0.nom': 'Exemple', 'feature.prix': 1000000}}))
        await hub._apply_block(json.dumps({'type': 'estimation', 'statut': 'complete'}))
        await asyncio.wait_for(hub._estimation_tache, timeout=60)
        fiche = work / hub.fiches.current
        assert json.loads(fiche.read_text('utf-8'))['statut_saisie'] == 'complete'
        card = work / 'estimations' / 'cartes' / (fiche.stem + '.html')
        assert 'Complète' in card.read_text('utf-8')
        pdf = work / 'estimations' / 'documents' / (fiche.stem + '-avis-de-valeur.pdf')
        assert pdf.is_file()
        texte = ' '.join(page.extract_text() for page in PdfReader(pdf).pages)
        assert 'Complète' in texte
        assert '1' in texte and '000' in texte
    asyncio.run(scenario())


def test_pas_de_fausse_confirmation_si_prix_absent(contexte, monkeypatch, tmp_path):
    work, data = contexte
    work.mkdir()
    monkeypatch.setattr(main, 'WORKDIR', work)
    monkeypatch.setattr(main, 'DATA_DIR', data)
    hub = main.Hub()
    hub.agent = SimpleNamespace(session_id=None)
    hub.fiches.apply(json.dumps({'type': 'estimation', 'nouvelle': True,
                                'champs': {'proprietaires.0.nom': 'Exemple'}}))
    messages = []
    async def dispatch(event):
        messages.append((event.kind, event.text))
    hub._dispatch = dispatch
    async def scenario():
        await hub._on_event(AgentEvent('turn_start', text='Je confirme'))
        reponse = 'C’est complet.<fiche>{"type":"estimation","statut":"complete"}</fiche>'
        await hub._on_event(AgentEvent('text_delta', text=reponse))
        await hub._on_event(AgentEvent('turn_done', text=reponse))
    asyncio.run(scenario())
    assert not any(kind == 'text_delta' and 'complet' in text for kind, text in messages)
    assert any(kind == 'turn_done' and 'pas pu être finalisée' in text for kind, text in messages)
