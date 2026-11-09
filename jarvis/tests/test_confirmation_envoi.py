import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import main
from codex_tools import TeamTools


def test_le_modele_ne_peut_pas_confirmer_un_envoi_reel(monkeypatch):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    tools = TeamTools(Path(main.ROOT) / 'workspace')
    async def scenario():
        with pytest.raises(PermissionError, match='confirmation'):
            await tools.call('run_script', {'script': '.claude/skills/envoi-document/scripts/envoyer_document.py',
                                            'args': ['mandats/2026-11-09-01.json', '--confirme']})
    asyncio.run(scenario())


def test_confirmation_sur_le_mail_affiche_declenche_un_seul_envoi(monkeypatch):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub = main.Hub()
    hub.agent = agent
    hub.carte = {'chemin': 'mandats/cartes/2026-11-09-01-mail.html'}
    hub.activity = [{'reply': "Voici le mail. Je l'envoie ?"}]
    hub._dispatch = AsyncMock()
    monkeypatch.setattr(main, 'HUB', hub)
    proc = SimpleNamespace(communicate=AsyncMock(return_value=(b'{"success": true, "envoye": true, "resume_oral": "Mail envoye."}', b'')), returncode=0)
    lancer = AsyncMock(return_value=proc)
    monkeypatch.setattr(main.asyncio, 'create_subprocess_exec', lancer)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    async def scenario():
        await session.on_user_turn('Oui')
        await hub._mail_tache
        assert lancer.await_count == 1
        assert lancer.await_args.args[-2:] == ('mandats/2026-11-09-01.json', '--confirme')
        agent.send.assert_not_awaited()
    asyncio.run(scenario())


def test_ordre_explicite_sur_apercu_declenche_envoi(monkeypatch):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    hub = main.Hub()
    hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub.carte = {'chemin': 'mandats/cartes/2026-11-09-01-mail.html'}
    hub.activity = [{'reply': "L'aperçu est affiché. Aucun mail n'a été envoyé."}]
    hub._dispatch = AsyncMock()
    monkeypatch.setattr(main, 'HUB', hub)
    proc = SimpleNamespace(communicate=AsyncMock(return_value=(b'{"success": true, "envoye": true}', b'')), returncode=0)
    lancer = AsyncMock(return_value=proc)
    monkeypatch.setattr(main.asyncio, 'create_subprocess_exec', lancer)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    async def scenario():
        await session.on_user_turn('Oui envoie le mail')
        await hub._mail_tache
        assert lancer.await_count == 1
    asyncio.run(scenario())


def test_oui_sans_question_envoi_ne_declenche_rien(monkeypatch):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub = main.Hub()
    hub.agent = agent
    hub.carte = {'chemin': 'mandats/cartes/2026-11-09-01-mail.html'}
    hub.activity = [{'reply': 'Voulez-vous modifier le document ?'}]
    monkeypatch.setattr(main, 'HUB', hub)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    asyncio.run(session.on_user_turn('Oui'))
    assert hub._mail_tache is None
    agent.send.assert_awaited_once_with('Oui')


@pytest.mark.parametrize('phrase', [
    "Oui, je confirme l'envoi.",
    'Oui, envoie-le, vas-y, envoie-le.',
    "Recommence, envoie ce mail à l'adresse indiquée.",
    "Ouais le destinataire est bon je l'ai changé donc maintenant je voudrais que tu envoies le mail",
])
def test_paroles_de_confirmation_naturelles(monkeypatch, phrase):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    hub = main.Hub()
    hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub.carte = {'chemin': 'acquereurs/cartes/2026-11-09-01-mail.html'}
    hub.activity = [{'reply': "Voulez-vous confirmer l'envoi ?"}]
    hub._dispatch = AsyncMock()
    monkeypatch.setattr(main, 'HUB', hub)
    proc = SimpleNamespace(communicate=AsyncMock(return_value=(b'{"success":true,"envoye":true}', b'')), returncode=0)
    lancer = AsyncMock(return_value=proc)
    monkeypatch.setattr(main.asyncio, 'create_subprocess_exec', lancer)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    async def scenario():
        await session.on_user_turn(phrase)
        assert hub._mail_tache is not None
        await hub._mail_tache
        assert lancer.await_args.args[-2:] == ('acquereurs/2026-11-09-01.json', '--confirme')
    asyncio.run(scenario())


@pytest.mark.parametrize('phrase', ["Non, n'envoie pas", "Oui, attends, ne l'envoie pas", "Change le destinataire et envoie le mail", "Je veux changer le destinataire et que tu envoies le mail"])
def test_aucun_envoi_si_refus_ou_modification(monkeypatch, phrase):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    hub = main.Hub()
    hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub.carte = {'chemin': 'acquereurs/cartes/2026-11-09-01-mail.html'}
    hub.activity = [{'reply': "Voulez-vous confirmer l'envoi ?"}]
    monkeypatch.setattr(main, 'HUB', hub)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    asyncio.run(session.on_user_turn(phrase))
    assert hub._mail_tache is None


def test_reouvre_le_brouillon_du_bon_acquereur(monkeypatch, tmp_path):
    import json
    cartes = tmp_path / 'acquereurs' / 'cartes'
    cartes.mkdir(parents=True)
    (cartes / '2026-11-09-01-mail.html').write_text('aperçu', encoding='utf-8')
    (tmp_path / 'acquereurs' / '2026-11-09-01.json').write_text(json.dumps({'contact': {
        'prenom': {'valeur': 'Lucas'}, 'nom': {'valeur': 'Martin'}}}), encoding='utf-8')
    hub = main.Hub()
    hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub.broadcast = AsyncMock()
    hub._dispatch = AsyncMock()
    monkeypatch.setattr(main, 'HUB', hub)
    monkeypatch.setattr(main, 'WORKDIR', tmp_path)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    asyncio.run(session.on_user_turn("Ouvre-moi le brouillon du mail pour Lucas Martin"))
    assert hub.carte['chemin'] == 'acquereurs/cartes/2026-11-09-01-mail.html'
    hub.broadcast.assert_awaited_once()
    hub.agent.send.assert_not_awaited()


@pytest.mark.parametrize('occupe', [False, True])
@pytest.mark.parametrize('phrase', [
    "Je confirme l'envoi",
    "ok est-ce que tu peux l'envoyer s'il te plaît",
    "mais moi je te confirme que le mail est bon à être envoyé et je te confirme que tu peux l'envoyer",
    "Peux-tu envoyer le mail maintenant ?",
    "Je voudrais que tu envoies le mail",
    "Je vous confirme l'envoi du mandat",
    "J'autorise l'envoi du mail",
])
def test_confirmation_mandat_apres_perte_carte(monkeypatch, tmp_path, occupe, phrase):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    hub = main.Hub()
    hub.agent = SimpleNamespace(busy=occupe, send=AsyncMock())
    hub.fiches.current = 'mandats/2026-11-09-01.json'
    hub.carte = None
    hub.activity = [{'reply': 'Le document est prêt.'}]
    hub._dispatch = AsyncMock()
    cartes = tmp_path / 'mandats/cartes'
    cartes.mkdir(parents=True)
    (cartes / '2026-11-09-01-mail.html').write_text('<button data-jarvis-action="envoyer">Envoyer</button>', encoding='utf8')
    monkeypatch.setattr(main, 'HUB', hub)
    monkeypatch.setattr(main, 'WORKDIR', tmp_path)
    proc = SimpleNamespace(communicate=AsyncMock(return_value=(b'{"success":true,"envoye":true}', b'')), returncode=0)
    lancer = AsyncMock(return_value=proc)
    monkeypatch.setattr(main.asyncio, 'create_subprocess_exec', lancer)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    async def scenario():
        await session.on_user_turn(phrase)
        assert hub._mail_tache is not None
        if occupe:
            await asyncio.sleep(.01)
            lancer.assert_not_awaited()
            hub.agent.busy = False
        await hub._mail_tache
        assert lancer.await_args.args[-2:] == ('mandats/2026-11-09-01.json', '--confirme')
        hub.agent.send.assert_not_awaited()
    asyncio.run(scenario())


@pytest.mark.parametrize('phrase', [
    "Je voudrais savoir si tu peux l'envoyer",
    "Quand je te dirai envoie le mail, tu le feras",
    "Je te confirme qu'il ne faut pas l'envoyer",
    "Je te confirme si le destinataire répond",
    "Change le destinataire avant de l'envoyer",
    "Pourquoi tu ne peux pas l'envoyer ?",
])
def test_accord_envoi_refuse_negations_et_hypotheses(phrase):
    assert not main.accord_envoi_mail(main.normalize(phrase), main.normalize("Confirmez-vous l'envoi ?"))


def test_ne_reprend_pas_un_mail_deja_envoye(monkeypatch, tmp_path):
    monkeypatch.setenv('JARVIS_ENVOI_DESTINATAIRES_REELS', 'true')
    hub = main.Hub()
    hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
    hub.fiches.current = 'mandats/2026-11-09-01.json'
    hub.carte = None
    hub.activity = []
    cartes = tmp_path / 'mandats/cartes'
    cartes.mkdir(parents=True)
    (cartes / '2026-11-09-01-mail.html').write_text('Mail envoyé', encoding='utf8')
    monkeypatch.setattr(main, 'HUB', hub)
    monkeypatch.setattr(main, 'WORKDIR', tmp_path)
    session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
    asyncio.run(session.on_user_turn("Je confirme l'envoi"))
    assert hub._mail_tache is None
