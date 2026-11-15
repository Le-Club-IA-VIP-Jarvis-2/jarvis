"""Outils Codex locaux, contrôlés par les permissions et le hook Claude de l'équipe.

Transport MCP stdio JSON-RPC, sans port réseau ni dépendance supplémentaire.
Le sandbox natif de Codex reste en lecture seule ; les actions passent ici.
"""
import argparse
import asyncio
import contextlib
import fnmatch
import importlib.util
import io
import json
import os
import re
import csv
from pathlib import Path
import shlex
import sys


class TeamTools:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()
        self.settings_path = self.workspace / '.claude/settings.json'
        hook = self.workspace / '.claude/hooks/rester_dans_le_projet.py'
        spec = importlib.util.spec_from_file_location('jarvis_team_guard', hook)
        self.guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.guard)

    def settings(self):
        return json.loads(self.settings_path.read_text('utf-8')).get('permissions', {})

    def check(self, tool, path):
        raw = str(path)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                self.guard.check_path(raw, self.workspace, write=tool in {'Write', 'Edit'})
            except SystemExit:
                raise PermissionError(err.getvalue().strip()) from None
        resolved = self.guard.resolve(raw, self.workspace)
        settings = self.settings()
        for rule in settings.get('deny', []):
            if rule.startswith(tool+'(') and rule.endswith(')'):
                pattern = rule[len(tool)+1:-1]
                target = str(self.guard.resolve(pattern, self.workspace)).replace('\\', '/')
                if fnmatch.fnmatch(str(resolved).replace('\\', '/'), target):
                    raise PermissionError('Refusé par les permissions de l’équipe.')
        if tool in {'Write', 'Edit'} and not self.guard.inside(resolved, self.workspace):
            allowed = False
            for rule in settings.get('allow', []):
                if rule.startswith(tool+'(') and rule.endswith(')'):
                    pattern = rule[len(tool)+1:-1]
                    target = str(self.guard.resolve(pattern, self.workspace)).replace('\\', '/')
                    allowed |= fnmatch.fnmatch(str(resolved).replace('\\', '/'), target)
            if not allowed:
                raise PermissionError('Écriture hors des emplacements autorisés par l’équipe.')
        return resolved

    async def call(self, name, args):
        if name == 'show_document':
            path = args['path']
            if not re.fullmatch(r'(?:estimations/documents|mandats|acquereurs/documents)/[A-Za-z0-9_.-]+\.pdf', path):
                raise PermissionError('Seuls les PDF produits par Jarvis sont affichables.')
            p = self.check('Read', path)
            if not p.is_file():
                raise FileNotFoundError('PDF introuvable.')
            return {'affiche': True, 'chemin': path}
        if name == 'list_documents':
            documents=[]
            registre=self.workspace/'mandats/registre.csv'
            correspondance={}
            if registre.is_file():
                with self.check('Read', registre).open(encoding='utf8') as f:
                    correspondance={x.get('pdf'):x.get('fiche') for x in csv.DictReader(f,delimiter=';')}
            for genre,dossier in [('estimation','estimations/documents'),('mandat','mandats'),('acquereur','acquereurs/documents')]:
                for p in (self.workspace/dossier).glob('*.pdf'):
                    try:
                        self.check('Read',p)
                        ident=re.match(r'\d{4}-\d{2}-\d{2}-\d{2}',p.stem)
                        fiche=(p.parent.parent if genre!='mandat' else p.parent)/(ident[0]+'.json') if ident else p.parent/str(correspondance.get(p.name,''))
                        data=json.loads(self.check('Read',fiche).read_text('utf8')) if fiche.is_file() else {}
                        personnes=data.get('proprietaires') or [data.get('contact') or {}]
                        noms=[]
                        for personne in personnes:
                            noms.append(' '.join(str(personne.get(k,{}).get('valeur','')) for k in ['prenom','nom'] if isinstance(personne.get(k),dict)).strip())
                        titre=' et '.join(filter(None,noms))
                        q=args.get('query','').casefold()
                        if q and q not in (titre+' '+p.name+' '+genre).casefold():continue
                        documents.append({'type':genre,'client':titre,'chemin':p.relative_to(self.workspace).as_posix(),'date':p.stat().st_mtime})
                    except (OSError,ValueError,PermissionError):continue
            return {'documents': sorted(documents,key=lambda x:x['date'],reverse=True)[:100]}
        if name == 'read_file':
            path = self.check('Read', args['path'])
            # Les instructions héritées de la racine citent ces guides sans
            # chemin, alors que l'agent vocal démarre dans jarvis/workspace.
            if not path.exists() and args['path'] in {'CONTRIBUTING.md', 'AGENTS.md'}:
                path = self.check('Read', '../../' + args['path'])
            return {'text': path.read_text('utf-8')}
        if name == 'list_files':
            folder = self.check('Glob', args.get('path', '.'))
            pattern = args.get('pattern', '*')
            # Un motif est relatif au dossier déjà contrôlé.
            if Path(pattern).is_absolute() or '..' in Path(pattern).parts:
                raise PermissionError('Motif hors du dossier demandé.')
            paths = []
            for p in sorted(folder.glob(pattern)):
                try:
                    self.check('Read', p)
                except PermissionError:
                    continue
                paths.append(os.path.relpath(p, self.workspace).replace('\\', '/') + ('/' if p.is_dir() else ''))
            return {'files': paths[:500]}
        if name == 'search_files':
            folder = self.check('Grep', args.get('path', '.'))
            matches = []
            for p in sorted(folder.rglob('*')) if folder.is_dir() else [folder]:
                if not p.is_file():
                    continue
                try:
                    self.check('Read', p)
                    text = p.read_text('utf-8')
                except (PermissionError, UnicodeError, OSError):
                    continue
                for line, content in enumerate(text.splitlines(), 1):
                    if args['query'].casefold() in content.casefold():
                        matches.append({'path': os.path.relpath(p, self.workspace).replace('\\', '/'), 'line': line, 'text': content[:1000]})
                        if len(matches) >= 50:
                            return {'matches': matches, 'truncated': True}
            return {'matches': matches}
        if name in {'write_file', 'edit_file'}:
            p = self.check('Write' if name == 'write_file' else 'Edit', args['path'])
            if name == 'write_file':
                text = args['content']
            else:
                text = p.read_text('utf-8')
                old = args['old_text']
                if not old or (not args.get('replace_all') and text.count(old) != 1):
                    raise ValueError('Le texte à remplacer doit être non vide et unique.')
                text = text.replace(old, args['new_text'], -1 if args.get('replace_all') else 1)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8')
            return {'ok': True, 'path': os.path.relpath(p, self.workspace).replace('\\', '/')}
        if name == 'run_script':
            script = args['script']
            argv = args.get('args', [])
            if not isinstance(argv, list) or any(not isinstance(x, str) or '\x00' in x for x in [script]+argv):
                raise ValueError('Arguments invalides.')
            allowed = []
            for rule in self.settings().get('allow', []):
                if rule.startswith('Bash(python ') and rule.endswith(':*)'):
                    allowed.append(self.guard.resolve(rule[len('Bash(python '):-3], self.workspace))
            p = self.check('Read', script)
            if p not in allowed:
                raise PermissionError('Ce script n’est pas autorisé par les permissions de l’équipe.')
            if p.name == 'mandat.py' and p.parent.name == 'scripts' and p.parent.parent.name == 'mandat' and argv[:1] == ['valider']:
                raise PermissionError('La validation du mandat est déclenchée par Jarvis après la confirmation explicite, pas par cet outil.')
            if (p.name in {'envoyer_document.py', 'envoyer_selection.py'} and '--confirme' in argv
                    and os.environ.get('JARVIS_ENVOI_DESTINATAIRES_REELS', '').lower() in {'1', 'true', 'oui', 'yes'}):
                raise PermissionError('L’envoi réel est déclenché par Jarvis uniquement après confirmation du mail affiché.')
            command = shlex.join(['python', script]+argv)
            with contextlib.redirect_stderr(io.StringIO()) as err:
                try:
                    self.guard.check_bash(command, self.workspace)
                except SystemExit:
                    raise PermissionError(err.getvalue().strip()) from None
            proc = await asyncio.create_subprocess_exec(
                sys.executable, str(p), *argv, cwd=self.workspace,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env={**os.environ, 'PYTHONIOENCODING':'utf-8'})
            try:
                out, err = await asyncio.wait_for(proc.communicate(), 120)
            except BaseException:
                if proc.returncode is None:
                    proc.kill()
                await proc.wait()
                raise
            return {'exit_code': proc.returncode, 'stdout': out.decode('utf-8', errors='replace'), 'stderr': err.decode('utf-8', errors='replace')}
        raise ValueError('Outil inconnu.')


def schema(description, properties, required=()):
    return {'description':description, 'inputSchema':{'type':'object','properties':properties,'required':list(required),'additionalProperties':False}}


S = {'type':'string'}
TOOLS = {
    'list_documents': schema('Retrouver les PDF déjà créés, y compris après une nouvelle conversation. query peut être le nom du client.', {'query':S}),
    'show_document': schema('Afficher directement dans Jarvis un PDF existant trouvé avec list_documents. Chemin technique du PDF, jamais un chemin système.', {'path':S}, ['path']),
    'read_file': schema('Lire un fichier du projet avec le garde-fou de l’équipe.', {'path':S}, ['path']),
    'list_files': schema('Lister les fichiers du projet, chemins relatifs au workspace.', {'path':S,'pattern':S}),
    'search_files': schema('Chercher une information dans les fichiers du projet (Grep).', {'path':S,'query':S}, ['query']),
    'write_file': schema('Créer ou réécrire un fichier dans les emplacements autorisés. Pour les fiches acquéreur et mandat, utiliser le format JSON des skills.', {'path':S,'content':S}, ['path','content']),
    'edit_file': schema('Remplacer un texte exact dans un fichier autorisé (Edit).', {'path':S,'old_text':S,'new_text':S,'replace_all':{'type':'boolean'}}, ['path','old_text','new_text']),
    'run_script': schema('Exécuter un script Python explicitement autorisé dans .claude/settings.json. Passer son chemin .claude/skills/... et la liste des arguments exactement comme dans le skill. Toutes les options des scripts de l’équipe sont disponibles.', {'script':S,'args':{'type':'array','items':S}}, ['script']),
}


async def serve(workspace):
    tools = TeamTools(workspace)
    while line := await asyncio.to_thread(sys.stdin.buffer.readline):
        request = {}
        try:
            request = json.loads(line)
            method = request.get('method')
            if 'id' not in request:
                continue
            if method == 'initialize':
                requested = request.get('params', {}).get('protocolVersion')
                version = requested if requested in {'2024-11-05','2025-03-26','2025-06-18'} else '2024-11-05'
                result = {'protocolVersion':version, 'capabilities':{'tools':{}}, 'serverInfo':{'name':'jarvis-team-tools','version':'1.0'}}
            elif method == 'ping':
                result = {}
            elif method == 'tools/list':
                result = {'tools':[{'name':n,**definition,'annotations':{'readOnlyHint':n in {'read_file','list_files','search_files'}}} for n,definition in TOOLS.items()]}
            elif method == 'tools/call':
                try:
                    params = request['params']
                    value = await tools.call(params['name'], params.get('arguments') or {})
                    result = {'content':[{'type':'text','text':json.dumps(value,ensure_ascii=False)}],
                              'isError': bool(value.get('exit_code'))}
                except Exception as exc:
                    result = {'isError':True,'content':[{'type':'text','text':str(exc)}]}
            else:
                response = {'jsonrpc':'2.0','id':request['id'],'error':{'code':-32601,'message':'Method not found'}}
                print(json.dumps(response),flush=True)
                continue
            print(json.dumps({'jsonrpc':'2.0','id':request['id'],'result':result},ensure_ascii=True),flush=True)
        except Exception as exc:
            if 'id' in request:
                print(json.dumps({'jsonrpc':'2.0','id':request['id'],'error':{'code':-32603,'message':str(exc)}}),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    asyncio.run(serve(parser.parse_args().workspace))
