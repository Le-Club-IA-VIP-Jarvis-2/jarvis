"""Le destinataire d'un brouillon ne doit jamais modifier la fiche d'origine."""
import json
import os
from pathlib import Path
import subprocess
import sys
import socketserver
import threading
from email import policy
from email.parser import BytesParser

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "workspace/.claude/skills/envoi-document/scripts/envoyer_document.py"
EXEMPLE = ROOT.parent / "data/estimations/docs/exemples/estimation-morel-complete.json"


def test_destinataire_temporaire_et_confirmation(tmp_path):
    dossier = tmp_path / "estimations"
    (dossier / "documents").mkdir(parents=True)
    fiche = json.loads(EXEMPLE.read_text(encoding="utf-8"))
    fiche["proprietaires"][0]["email"] = {"etat": "renseigne", "valeur": "proprietaire@demo.invalid"}
    chemin = dossier / "exemple.json"
    chemin.write_text(json.dumps(fiche), encoding="utf-8")
    original = chemin.read_bytes()
    (dossier / "documents/exemple-avis-de-valeur.pdf").write_bytes(b"%PDF-1.4\n%%EOF")
    (tmp_path / "mandats").mkdir()
    (tmp_path / "mandats/mandat-0001.pdf").write_bytes(b"%PDF-1.4\n%%EOF")
    env = {**os.environ, "JARVIS_ENVOI": "fichier", "JARVIS_DEMO_ENVOI_SIMULE": "true"}

    def run(*args):
        p = subprocess.run([sys.executable, str(SCRIPT), "estimations/exemple.json", *args,
                            "--workspace", str(tmp_path)], capture_output=True, text=True,
                           encoding="utf-8", env=env, check=True)
        return json.loads(p.stdout)

    apercu = run("--apercu", "--destinataire", "collegue@demo.invalid", "--joindre", "mandats/mandat-0001.pdf")
    assert apercu["destinataire"] == "collegue@demo.invalid"
    assert "mandat-0001.pdf" in (tmp_path / apercu["carte"]).read_text(encoding="utf-8")
    assert chemin.read_bytes() == original
    resultat = run("--confirme")
    assert "simulé" in resultat["resume_oral"]
    assert chemin.read_bytes() == original
    assert b"collegue@demo.invalid" in (tmp_path / resultat["fichier"]).read_bytes()
    import email
    from email import policy
    message = email.message_from_bytes((tmp_path / resultat["fichier"]).read_bytes(), policy=policy.default)
    assert len(list(message.iter_attachments())) == 2


class SMTPFictif(socketserver.StreamRequestHandler):
    messages = []
    def handle(self):
        self.wfile.write(b'220 local test\r\n')
        destinataire = None
        while True:
            ligne = self.rfile.readline()
            if not ligne:
                break
            commande = ligne.decode('utf8').rstrip('\r\n')
            upper = commande.upper()
            if upper.startswith('EHLO'):
                self.wfile.write(b'250-local\r\n250 AUTH PLAIN\r\n')
            elif upper.startswith('AUTH'):
                self.wfile.write(b'235 ok\r\n')
            elif upper.startswith('RCPT TO:'):
                destinataire = commande.split(':', 1)[1].strip()
                self.wfile.write(b'250 ok\r\n')
            elif upper == 'DATA':
                self.wfile.write(b'354 go\r\n')
                contenu = []
                while (partie := self.rfile.readline()) != b'.\r\n':
                    contenu.append(partie)
                self.messages.append((destinataire, BytesParser(policy=policy.default).parsebytes(b''.join(contenu))))
                self.wfile.write(b'250 ok\r\n')
            elif upper == 'QUIT':
                self.wfile.write(b'221 bye\r\n'); break
            else:
                self.wfile.write(b'250 ok\r\n')


def test_envoi_reel_vers_destinataire_de_l_apercu(tmp_path):
    dossier = tmp_path / 'estimations'
    (dossier / 'documents').mkdir(parents=True)
    fiche = json.loads(EXEMPLE.read_text(encoding='utf-8'))
    fiche['proprietaires'][0]['email'] = {'etat': 'renseigne', 'valeur': 'client@demo.invalid'}
    (dossier / 'exemple.json').write_text(json.dumps(fiche), encoding='utf-8')
    pdf = dossier / 'documents/exemple-avis-de-valeur.pdf'
    pdf.write_bytes(b'%PDF-1.4\n%%EOF')
    (tmp_path / 'mandats').mkdir()
    (tmp_path / 'mandats/mandat-0001.pdf').write_bytes(b'%PDF-1.4\n%%EOF')
    SMTPFictif.messages = []
    with socketserver.ThreadingTCPServer(('127.0.0.1', 0), SMTPFictif) as serveur:
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        env = {**os.environ, 'JARVIS_ENVOI': 'smtp', 'JARVIS_ENVOI_DESTINATAIRES_REELS': 'true',
               'JARVIS_ENVOI_DESTINATAIRE_TEST': 'ancien-test@demo.invalid', 'JARVIS_SMTP_HOTE': '127.0.0.1',
               'JARVIS_SMTP_PORT': str(serveur.server_address[1]), 'JARVIS_SMTP_UTILISATEUR': 'expediteur@demo.invalid',
               'JARVIS_SMTP_MOT_DE_PASSE': 'fictif'}
        def run(*args):
            p = subprocess.run([sys.executable, str(SCRIPT), 'estimations/exemple.json', *args, '--workspace', str(tmp_path)],
                               env=env, capture_output=True, text=True, encoding='utf8')
            return p.returncode, json.loads(p.stdout)
        assert run('--confirme')[0] != 0
        assert not SMTPFictif.messages
        assert run('--apercu', '--destinataire', 'collegue@demo.invalid', '--joindre', 'mandats/mandat-0001.pdf')[0] == 0
        pdf.write_bytes(b'%PDF-1.4\nmodifie\n%%EOF')
        assert run('--confirme')[0] != 0
        assert not SMTPFictif.messages
        assert run('--apercu')[0] == 0
        code, resultat = run('--confirme')
        assert code == 0 and resultat['envoye']
        assert len(SMTPFictif.messages) == 1
        rcpt, message = SMTPFictif.messages[0]
        assert rcpt == '<collegue@demo.invalid>'
        assert message['To'] == 'collegue@demo.invalid'
        assert not str(message['Subject']).startswith('[TEST')
        assert len(list(message.iter_attachments())) == 2
        assert run('--confirme')[0] != 0
        assert len(SMTPFictif.messages) == 1
        serveur.shutdown()


def test_confirmation_vocale_mandat_jusqu_au_smtp(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    import main

    dossier = tmp_path / 'mandats'
    dossier.mkdir()
    fiche = json.loads(EXEMPLE.read_text(encoding='utf8'))
    fiche['type_fiche'] = 'mandat'
    fiche.setdefault('feature', {})['numero_mandat'] = {'etat': 'renseigne', 'valeur': 1}
    (dossier / '2026-11-09-01.json').write_text(json.dumps(fiche), encoding='utf8')
    (dossier / 'mandat-0001.pdf').write_bytes(b'%PDF-1.4\n%%EOF')
    wrapper = tmp_path / '.claude/skills/envoi-document/scripts/envoyer_document.py'
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text('import runpy,sys\nsys.argv += ["--workspace", ' + repr(str(tmp_path)) + ']\nrunpy.run_path(' + repr(str(SCRIPT)) + ',run_name="__main__")\n', encoding='utf8')
    SMTPFictif.messages = []
    with socketserver.ThreadingTCPServer(('127.0.0.1', 0), SMTPFictif) as serveur:
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        settings = {'JARVIS_ENVOI': 'smtp', 'JARVIS_ENVOI_DESTINATAIRES_REELS': 'true',
                    'JARVIS_ENVOI_DESTINATAIRE_TEST': 'ancien@demo.invalid',
                    'JARVIS_SMTP_HOTE': '127.0.0.1', 'JARVIS_SMTP_PORT': str(serveur.server_address[1]),
                    'JARVIS_SMTP_UTILISATEUR': 'expediteur@demo.invalid',
                    'JARVIS_SMTP_EXPEDITEUR': 'expediteur@demo.invalid', 'JARVIS_SMTP_MOT_DE_PASSE': 'fictif'}
        for cle, valeur in settings.items(): monkeypatch.setenv(cle, valeur)
        preview = subprocess.run([sys.executable, str(wrapper), 'mandats/2026-11-09-01.json', '--apercu',
                                  '--destinataire', 'collegue@demo.invalid'], capture_output=True, encoding='utf8')
        assert preview.returncode == 0, preview.stdout + preview.stderr
        hub = main.Hub()
        hub.agent = SimpleNamespace(busy=False, send=AsyncMock())
        hub.fiches.current = 'mandats/2026-11-09-01.json'
        hub.carte = None
        hub.activity = [{'reply': "Le mail est prêt. Confirmez-vous l'envoi ?"}]
        hub._dispatch = AsyncMock()
        monkeypatch.setattr(main, 'HUB', hub)
        monkeypatch.setattr(main, 'WORKDIR', tmp_path)
        session = main.VoiceSession(AsyncMock(), 'fictive', text_only=True)
        async def scenario():
            await session.on_user_turn("ok est-ce que tu peux l'envoyer s'il te plaît")
            assert hub._mail_tache is not None
            await hub._mail_tache
        asyncio.run(scenario())
        hub.agent.send.assert_not_awaited()
        assert len(SMTPFictif.messages) == 1
        rcpt, message = SMTPFictif.messages[0]
        assert rcpt == '<collegue@demo.invalid>'
        assert message['From'] == 'expediteur@demo.invalid'
        assert message['To'] == 'collegue@demo.invalid'
        assert len(list(message.iter_attachments())) == 1
        assert any(ev.args[0].kind == 'turn_done' and 'parti' in ev.args[0].text for ev in hub._dispatch.await_args_list)
        serveur.shutdown()
