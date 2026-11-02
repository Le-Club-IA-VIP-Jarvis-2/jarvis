> **Note historique.** Ces notes peuvent être dépassées. `CONTRIBUTING.md` et le code font référence.

# Projet Jarvis (agence immobilière)

Repo : https://github.com/Le-Club-IA-VIP-Jarvis-2/jarvis (privé, user = ADMIN). Racine locale : /home/brian/www-wsl/_107_jarvis_tberton (WSL).

## Ce que c'est
Assistant vocal **Jarvis** pour une agence immobilière, construit sur deux kits de Thomas Berton (MIT) :
- `jarvis/` : kit "Jarvis x Gradium" (repo d'origine Le-Club-IA-VIP-Jarvis-2/tberton-jarvis-gradium-starter, intégré sans son historique git).
- Socle "AI OS, Édition Locale" à la racine (config/, context/, memory/, docs/, plugin.json, CLAUDE.md). Optionnel pour Jarvis. Les skills/agents/hooks de plugin.json ne sont PAS dans le repo (`.claude/` ne contient que settings.local.json).

## Architecture Jarvis (jarvis/)
micro -> WebSocket /ws (main.py) -> Gradium STT (voice.py, VAD sémantique) -> UN processus Claude Code permanent (`claude -p --input-format stream-json --output-format stream-json`, agents/claude_code.py) -> texte lu mot à mot par Gradium TTS. Pas de LLM intermédiaire : Claude Code = cerveau + exécutant.
- Lancer : `cd jarvis && ./start.sh` (ou start.bat), page http://127.0.0.1:8000. Python 3.10+. Pas de tests ni linter.
- Config : `.env` via python-dotenv sans écraser l'env existant (compatible `sops exec-env`). Le process Claude hérite de l'env.
- Sécurité : acceptEdits (écriture libre seulement dans workspace/), autres outils via carte Autoriser/Refuser (`--permission-prompt-tool stdio`, refus auto après 120 s), `--setting-sources project` + `--strict-mcp-config`, serveur sur 127.0.0.1, WS limité à l'origine de la page.
- Ajouter un agent : hériter OneShotAgent (command()+parse()) ou Agent, enregistrer dans agents/__init__.py.

## Features métier (data/)
data/estimations, data/mandats, data/acquereurs : README de cadrage + docs/ (spec à écrire dans docs/spec.md). Rien n'est codé. Liens : estimation -> mandat ; mandats <-> acquéreurs (rapprochement).

Voir `mem:project/decisions`, `mem:workflow/conventions`, `mem:session/state-and-next`.
