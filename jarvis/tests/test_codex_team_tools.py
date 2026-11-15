"""Compatibilité Codex : les permissions de l'équipe restent la source de vérité."""
import asyncio
import json
from pathlib import Path
import shutil
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codex_tools import TeamTools
from agents.base import AgentConfig
from agents.codex import CodexAgent


@pytest.fixture
def tools(tmp_path):
    source = Path(__file__).resolve().parents[1] / 'workspace/.claude'
    workspace = tmp_path / 'project/jarvis/workspace'
    (workspace / '.claude/hooks').mkdir(parents=True)
    for relative in ['settings.json', 'hooks/rester_dans_le_projet.py']:
        shutil.copyfile(source / relative, workspace / '.claude' / relative)
    return TeamTools(workspace)


def test_ecriture_metier_pas_limitee_au_json(tools):
    asyncio.run(tools.call('write_file', {'path':'notes/visite.txt', 'content':'Visite fictive'}))
    assert asyncio.run(tools.call('read_file', {'path':'notes/visite.txt'}))['text'] == 'Visite fictive'


@pytest.mark.parametrize('name', ['CONTRIBUTING.md', 'AGENTS.md'])
def test_lecture_guides_racine_depuis_agent_vocal(tools, name):
    guide = tools.workspace.parent.parent / name
    guide.write_text('Guide de référence', encoding='utf8')
    result = asyncio.run(tools.call('read_file', {'path': name}))
    assert result['text'] == 'Guide de référence'
    local = tools.workspace / name
    local.write_text('Guide local', encoding='utf8')
    assert asyncio.run(tools.call('read_file', {'path': name}))['text'] == 'Guide local'


def test_lecture_absente_reste_une_erreur(tools):
    with pytest.raises(FileNotFoundError):
        asyncio.run(tools.call('read_file', {'path': 'absent.md'}))


@pytest.mark.parametrize('name,path', [
    ('read_file', '.env'), ('read_file', '../.env.local'),
    ('read_file', '../../../hors-projet.txt'),
    ('write_file', '.claude/settings.json'), ('write_file', '.claude/hooks/test.py'),
    ('write_file', '../main.py'), ('write_file', '../../data/agence/nouveau.txt'),
])
def test_garde_fou_et_permissions_originaux(tools, name, path):
    with pytest.raises(PermissionError):
        asyncio.run(tools.call(name, {'path':path, 'content':'interdit'}))


def test_edit_agence_autorise_par_settings(tools):
    path = tools.workspace / '../../data/agence/fiche.md'
    path.parent.mkdir(parents=True)
    path.write_text('ancienne information')
    asyncio.run(tools.call('edit_file', {'path':str(path), 'old_text':'ancienne', 'new_text':'nouvelle'}))
    assert path.read_text() == 'nouvelle information'


def test_tous_les_scripts_autorises_et_options_sans_restriction_ajoutee(tools):
    async def scenario():
        for rule in tools.settings()['allow']:
            if not rule.startswith('Bash(python '):
                continue
            script = rule[len('Bash(python '):-3]
            path = tools.workspace / script
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('import sys,json; print(json.dumps(sys.argv[1:]))')
            result = await tools.call('run_script', {'script':script, 'args':['--option-equipe', 'valeur']})
            assert result['exit_code'] == 0
            assert json.loads(result['stdout']) == ['--option-equipe', 'valeur']
        with pytest.raises(PermissionError):
            await tools.call('run_script', {'script':'inconnu.py'})
        with pytest.raises(PermissionError):
            await tools.call('run_script', {'script':script, 'args':['../../../hors-projet']})
    asyncio.run(scenario())


def test_evenements_mcp_pour_etats_orbe(tools):
    agent = CodexAgent(AgentConfig(workdir=tools.workspace, system_prompt=''))
    for tool, expected in [('read_file','Read'), ('write_file','Write'), ('run_script','Bash')]:
        agent.parse({'type':'item.started', 'item':{
            'type':'mcp_tool_call', 'id':tool, 'server':'jarvis', 'tool':tool,
            'arguments':{'script':'.claude/skills/acquereur/scripts/rapprocher.py','args':['acquereurs/test.json']}}})
        event = agent._events.get_nowait()
        assert event.tool_name == expected
        if expected == 'Bash':
            assert 'rapprocher.py' in event.data['input']['command']
    agent.parse({'type':'item.completed', 'item':{
        'type':'mcp_tool_call','server':'jarvis','tool':'write_file','result':{'isError':True}}})
    assert agent._events.get_nowait().data['is_error'] is True


def test_mandat_ne_peut_pas_etre_valide_sans_confirmation_par_l_interface(tools):
    script = '.claude/skills/mandat/scripts/mandat.py'
    path = tools.workspace / script
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('print("test")', encoding='utf8')
    with pytest.raises(PermissionError, match='confirmation explicite'):
        asyncio.run(tools.call('run_script', {'script':script, 'args':['valider','mandats/2026-11-08-01.json']}))


def test_catalogue_et_affichage_pdf_existant(tools):
    folder=tools.workspace/'estimations';(folder/'documents').mkdir(parents=True)
    (folder/'2026-11-08-01.json').write_text(json.dumps({'proprietaires':[{'nom':{'etat':'renseigne','valeur':'Exemple'}}]}),encoding='utf8')
    (folder/'documents'/'2026-11-08-01-avis-de-valeur.pdf').write_bytes(b'%PDF-exemple')
    result=asyncio.run(tools.call('list_documents',{'query':'Exemple'}))
    path=result['documents'][0]['chemin']
    assert result['documents'][0]['client']=='Exemple'
    assert asyncio.run(tools.call('show_document',{'path':path}))['affiche']
    for interdit in ['../secret.pdf','.env','notes/autre.pdf']:
        with pytest.raises(PermissionError):
            asyncio.run(tools.call('show_document',{'path':interdit}))


def test_protocole_mcp_stdio(tools):
    async def scenario():
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(Path(__file__).resolve().parents[1] / 'codex_tools.py'),
            '--workspace', str(tools.workspace),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        async def request(number, method, params):
            proc.stdin.write((json.dumps({'jsonrpc':'2.0', 'id':number, 'method':method,'params':params})+'\n').encode())
            await proc.stdin.drain()
            return json.loads(await asyncio.wait_for(proc.stdout.readline(), 5))['result']
        try:
            result = await request(1,'initialize',{'protocolVersion':'2025-03-26'})
            assert result['protocolVersion'] == '2025-03-26'
            assert len((await request(2,'tools/list',{}))['tools']) == 8
            result = await request(3,'tools/call',{'name':'read_file','arguments':{'path':'.env'}})
            assert result['isError'] is True
        finally:
            proc.stdin.close()
            await asyncio.wait_for(proc.wait(), 5)
    asyncio.run(scenario())
