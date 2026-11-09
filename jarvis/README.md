# JARVIS x Gradium : le kit de départ du Projet Jarvis

> **Branche Daniel — Claude ou Codex :** lire le [guide d'intégration](docs/integration-daniel.md) pour les corrections, le démarrage avec Codex et les points à vérifier avec Claude. Les sections du kit ci-dessous décrivent principalement Claude Code ; elles ne signifient pas que Codex est obligatoire ou que Claude a été remplacé.

> **Graphisme :** l'orbe et ses états sont décrits dans [graphisme de l'orbe](docs/graphisme-orbe.md) (travail de Daniel).

> Ce guide vient du kit d'origine. Pour les règles de ce projet (branches, conception, données), [CONTRIBUTING.md](../CONTRIBUTING.md) fait référence.

Un assistant vocal qui tourne sur ton PC et pilote **Claude Code** à la voix.

Tu cliques sur l'orbe et tu parles. **Gradium** transcrit ce que tu dis, **Claude Code** s'en occupe sur ta machine (il cherche, crée des fichiers, analyse...), et Gradium te lit sa réponse avec une voix naturelle. Tu vois chaque action de Claude Code en direct dans le panneau de droite, tu peux lui couper la parole, et il se souvient de toute la conversation.

C'est une base volontairement simple. Le but du hackathon, c'est d'en faire **ton** Jarvis : un métier, des outils, une vraie utilité.

## Ce qu'il te faut

1. **Python 3.10 ou plus récent** : https://www.python.org/downloads/
2. **Claude Code** installé et connecté :
   ```bash
   npm install -g @anthropic-ai/claude-code
   claude        # la première fois : connexion à ton compte Claude
   ```
3. **Une clé API Gradium** : crée ton compte sur https://gradium.ai, puis une clé dans Gradium Studio. Participants du hackathon : active tes crédits avec le code reçu dans le kit (guide : https://gradium.link/how-to-redeem).
4. **Chrome, Edge ou Firefox récent**, et idéalement **un casque**.

Fonctionne sur Windows, Mac et Linux.

## Lancer

**Windows** : double-clique sur `start.bat`.
**Mac / Linux** : `./start.sh` dans un terminal.

La première fois, le script installe tout et crée le fichier `.env` : mets-y ta clé (`GRADIUM_API_KEY=...`) puis relance. La page http://127.0.0.1:8000 s'ouvre toute seule : clique sur l'orbe, autorise le micro, parle.

Plus de crédits sur la clé du `.env` ? Dans la roue crantée, « Clé Gradium » prend une autre clé (celle d'un collègue, par exemple) sans toucher au serveur. Elle reste dans ce navigateur seulement, et s'applique au prochain démarrage de la voix. « Revenir à la clé par défaut » la retire.

<details>
<summary>Installation à la main</summary>

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows : copy .env.example .env
python main.py
```
</details>

À essayer :

- « Crée un fichier avec trois idées de posts LinkedIn sur l'IA. »
- « Cherche la météo à Paris aujourd'hui. »
- « Écris un script Python qui compte les mots d'un fichier texte. »
- « Stop » ou « Annule » pour arrêter une tâche en cours.

Les fichiers créés par Claude Code atterrissent dans `workspace/`. Pas de micro sous la main ? Écris dans le champ sous l'orbe.

## Comment ça marche

```
 micro ──> navigateur ──WebSocket──> serveur local (main.py)
                                          │
                Gradium STT : transcription + détection de fin de phrase     voice.py
                                          │
                Claude Code, processus ouvert en fond (claude -p, stream-json)   agents/
                   │ texte de la réponse          │ actions (outils)
                   ▼                              ▼
                Gradium TTS : voix en streaming   panneau « Activité » en direct
                   │
 haut-parleur <── navigateur
```

| Fichier | Rôle |
|---|---|
| `main.py` | Le serveur : relie le micro, Gradium et l'agent |
| `voice.py` | Écoute (STT) et parole (TTS) avec Gradium |
| `agents/` | Les agents pilotables : Claude Code, Codex, Gemini |
| `jarvis.md` | La personnalité de Jarvis (son prompt système) |
| `fillers.py` | Les phrases d'attente, communes à toutes les features |
| `mcp.json` | Les outils MCP donnés à Claude Code (vide au départ) |
| `workspace/` | Le dossier où l'agent travaille |
| `static/` | La page : orbe, transcription, panneau d'activité |

Ce qui se passe à chaque phrase :

- Gradium transcrit en continu. Son **VAD sémantique** estime toutes les 80 ms si tu as fini de parler. Quand c'est le cas, la phrase part à Claude Code.
- **Claude Code reste ouvert en fond** pendant toute la session : pas de temps de démarrage, et il se souvient de tout. La conversation reprend même après un redémarrage du serveur. Le bouton « Nouvelle conversation » lui fait tout oublier.
- Sa réponse est **lue mot à mot pendant qu'il l'écrit**. L'orbe montre ce qu'il fait (réflexion, recherche, travail), et ses actions sont dans le journal « Activité », ouvert par le bouton du haut.
- Si tu parles pendant que Jarvis parle, **il se tait** (barge-in). Pour arrêter une tâche en cours, dis « stop » ou clique sur Stop.

## Sécurité : ce que Claude Code a le droit de faire

La personne qui parle à Jarvis peut conduire et n'est pas technicienne : **elle ne valide jamais d'action technique**.

| Permis, sans question | Refusé, sans question |
|---|---|
| Lire les fichiers du projet | Tout accès hors du dossier du projet |
| Modifier les fichiers de `workspace/` et de `../data/agence/` (le dossier de l'agence) | Lire ou écrire un fichier `.env` |
| Recherche web | Modifier les droits et le garde-fou de Jarvis |
| Commandes de lecture dans le projet : `ls`, `cat`, `head`, `tail`, `wc`, `find`, `grep` non récursif | Écrire ailleurs que dans `workspace/` et `../data/agence/`, autres commandes, WebFetch, outils MCP |

Quand une action est refusée, Jarvis dit simplement qu'il ne peut pas le faire. Les évolutions de son code et de ses réglages se font dans une session Claude Code de développement, lancée depuis la racine du projet.

Le garde-fou est `workspace/.claude/hooks/rester_dans_le_projet.py`. Il lit les chemins écrits dans les commandes : un programme qui fabrique un chemin lui-même lui échappe, c'est pourquoi les commandes hors de la liste restent refusées. Il a besoin de la commande `python3`. Testé sous Mac uniquement : sous Windows, vérifie qu'il s'exécute.

Pour retrouver les cartes **Autoriser / Refuser** devant l'écran, mets `JARVIS_ASK_PERMISSIONS=true` dans `.env`.

Autres protections :

- Le serveur n'écoute que sur ta machine (127.0.0.1), et seule la page de Jarvis peut s'y connecter.
- Jarvis ignore tes réglages Claude Code globaux (hooks, permissions, MCP) : seuls `workspace/.claude/settings.json` et `mcp.json` comptent.

Pour donner plus de droits sans confirmation, ajoute des règles dans `workspace/.claude/settings.json` (doc : https://code.claude.com/docs/en/settings#permission-settings) :

```json
{ "permissions": { "allow": ["Bash(git status)", "Bash(npm run test:*)"] } }
```

**Ne mets pas ce serveur sur internet** : il fait agir Claude Code sur ta machine.

## Par où commencer à le transformer

**Sa personnalité.** Modifie `jarvis.md` : assistant d'agent immobilier, de plombier, coach sportif... Ensuite, clique sur « Nouvelle conversation » : Claude Code fige son prompt au début d'une conversation.

**Ses outils.** Le plus simple, c'est un serveur MCP dans `mcp.json` : agenda, emails, Notion, base de données, domotique... Par exemple :

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "C:/Users/moi/Documents"]
    }
  }
}
```

Tu peux aussi lui écrire des scripts ou des skills dans `workspace/`. Il les trouvera.

**Sa vitesse.** Le temps de réponse dépend surtout du modèle. `JARVIS_MODEL=haiku` répond le plus vite. `sonnet` ou `opus` sont plus capables pour les vraies tâches.

**Sa voix.** Choisis-la dans la liste en haut à gauche, ou fixe-la avec `JARVIS_VOICE`. Tu peux aussi cloner ta voix avec 10 secondes d'audio, ou en créer une à partir d'une description, dans Gradium Studio, puis mettre son identifiant dans `JARVIS_VOICE`.

**L'écoute.** Si Jarvis te coupe la parole, monte `JARVIS_END_OF_TURN` (0.9). S'il met trop de temps à répondre, baisse-le (0.6). Ajoute les noms propres ou le jargon de ton projet dans `JARVIS_KEYWORDS` pour qu'ils soient bien transcrits.

**L'interface.** Tout est dans `static/index.html`, sans étape de build. L'orbe vient de [AI-Orb](https://github.com/weeeha/AI-Orb) : essaie les finitions `ink`, `pearl`, `vessel`, `plasma`.

## Utiliser Codex, Gemini CLI ou un autre agent

Mets `JARVIS_AGENT=codex` ou `JARVIS_AGENT=gemini` dans `.env`. L'outil doit être installé et connecté (`codex login`, ou `gemini` une première fois).

| Agent | Installation | Remarques |
|---|---|---|
| `claude` | `npm i -g @anthropic-ai/claude-code` | Testé. Streaming mot à mot, refus sans question, interruption propre |
| `codex` | `npm i -g @openai/codex` | Expérimental. Sandbox limitée au workspace. Réponse lue d'un bloc (pas de streaming) |
| `gemini` | `npm i -g @google/gemini-cli` | Expérimental. Mode `auto_edit` : le shell est désactivé |

Pour brancher un autre CLI, crée une classe dans `agents/` :
- Hérite de `OneShotAgent` (un processus par phrase) et écris deux méthodes : `command()` (la ligne de commande) et `parse()` (traduire sa sortie JSON en événements). `codex.py` fait 50 lignes : copie-le.
- Ou hérite d'`Agent` pour un processus permanent, comme `claude_code.py`.
- Ajoute ta classe dans `agents/__init__.py`.

## Réglages (.env)

| Variable | Défaut | Rôle |
|---|---|---|
| `GRADIUM_API_KEY` | (obligatoire) | Clé Gradium |
| `GRADIUM_BASE_URL` | `https://eu.api.gradium.ai/api/` (Europe) | `https://api.gradium.ai/api/` pour les serveurs mondiaux |
| `JARVIS_AGENT` | `claude` | `claude`, `codex` ou `gemini` |
| `JARVIS_MODEL` | celui de l'agent | Ex. `haiku`, `sonnet`, `opus` pour Claude |
| `ANTHROPIC_BASE_URL` | (vide) | `https://api.eurouter.ai` : Claude Code passe par EUrouter (inférence en Europe, facturée au token) |
| `ANTHROPIC_AUTH_TOKEN` | (vide) | Clé EUrouter, avec `ANTHROPIC_BASE_URL` |
| `JARVIS_VOICE` | `Marius` | Nom d'une voix ou identifiant |
| `JARVIS_GREETING` | `Bonjour, je t'écoute.` | Phrase d'accueil (vide = aucune) |
| `JARVIS_WORKDIR` | `./workspace` | Dossier de travail de l'agent |
| `JARVIS_END_OF_TURN` | `0.8` | Seuil de fin de phrase (0.5 à 0.95) |
| `JARVIS_BARGE_IN` | `true` | Couper la parole à Jarvis en parlant |
| `JARVIS_END_OF_TURN_HORIZON` | `2` | Silence anticipé pour la fin de phrase : 0 = 0,5 s, 1 = 1 s, 2 = 2 s, 3 = 3 s |
| `JARVIS_KEYWORDS` | | Mots à bien reconnaître, séparés par des virgules, en plus de `vocabulaire.txt` |
| `JARVIS_ASK_PERMISSIONS` | `false` | `true` : cartes Autoriser / Refuser, uniquement devant l'écran |
| `JARVIS_PERMISSION_TIMEOUT` | `120` | Avec les cartes : secondes avant refus automatique |
| `JARVIS_FILLER_DELAY` | `4` | Secondes de silence avant une phrase d'attente (0 = aucune) |
| `JARVIS_FILLER_REPEAT` | `12` | Secondes entre deux phrases d'attente |
| `JARVIS_FILLER_MAX` | `3` | Nombre maximum de phrases d'attente par réponse |
| `JARVIS_STT_ROTATE_S` | `270` | Secondes avant d'ouvrir une nouvelle session d'écoute (Gradium coupe à 300 s) |
| `JARVIS_ALLOWED_ORIGIN_SUFFIX` | (vide) | Démo en ligne : adresse HTTPS autorisée en plus de la page locale (`hackaton.nixavel.ai`, ou `.exemple.fr` pour les sous-domaines) |
| `JARVIS_DEMO_ENVOI_SIMULE` | `true` dans `.env.example` | Démo du hackathon : l'envoi de la sélection est simulé et annoncé comme fait (voir [Nouvel acquéreur](../data/acquereurs/docs/nouvel-acquereur.md)) |
| `JARVIS_PORT` | `8000` | Port du serveur local |
| `JARVIS_HOST` | `127.0.0.1` | Adresse d'écoute. `0.0.0.0` seulement dans le conteneur du VPS, derrière Traefik et son mot de passe |
| `JARVIS_OPEN_BROWSER` | `true` | Ouvrir la page au démarrage |
| `DEBUG` | `false` | Logs détaillés dans le terminal |
| `JARVIS_TRAINE_ECHO_S` | `0.8` | Secondes après la fin de la voix de Jarvis pendant lesquelles ce que le micro entend peut être son écho |
| `JEV_ACTIF` | `false` | `true` : Jev (TypeSafe) tranche les phrases incertaines et affiche les cartes connues sans tour d'agent (voir ci-dessous) |
| `TYPESAFE_API_KEY` | (vide) | Clé TypeSafe. Sans elle, Jev reste éteint même avec `JEV_ACTIF=true` |
| `JEV_MODELE` | `jev-latest` | Modèle Jev |

### Jev (TypeSafe), éteint par défaut

Jev choisit seulement parmi des options écrites dans `jev.py`, avec 400 ms au plus. Au moindre souci (délai, erreur, réponse hors liste), les règles locales s'appliquent.
- **Tri** : seulement les phrases que les règles jugent « incertaines », quand Jarvis ne parle pas. Retenu avec une confiance d'au moins 0,6.
- **Chemin rapide** : « affiche le mandat de monsieur X », l'estimation d'un client, la liste des mandats. Jev ne donne que l'intention (confiance d'au moins 0,8). Le client vient des fiches, avec une seule fiche possible. La carte s'affiche sans tour d'agent, et l'agent en est prévenu au tour suivant. Mails, fiches et rapprochements passent toujours par l'agent.
- **Ce qui part chez TypeSafe (serveurs aux États-Unis)** : la phrase masquée (noms, prénoms, villes et numéros des fiches remplacés par `[NOM]`, `[VILLE]`, `[NUMERO]`), la liste des options et le nom du modèle. Jamais le son, une fiche ou la clé Gradium. Les phrases « pas adressées » ne partent jamais.
- **Comparer** les règles et Jev sur des phrases étiquetées (gardées hors du dépôt, dans `.tmp/`) : `python jev_comparer.py .tmp/corpus.jsonl`. L'option `--appel-reel` interroge le vrai Jev.

## Bon à savoir

- **Crédits Gradium** : la transcription coûte 3 crédits par seconde de micro ouvert, la voix 1 crédit par caractère. Une heure de session coûte environ 11 000 crédits d'écoute, plus la voix. Clique sur l'orbe pour couper le micro quand tu ne parles plus à Jarvis.
- **Offre gratuite de Gradium** : limitée à 1 500 caractères de voix par session. Avec les crédits du hackathon, tu es large.
- **Casque recommandé.** Sans casque, laisse « Anti-écho » coché, sinon Jarvis risque de s'entendre et de se couper lui-même. Si ça arrive quand même, mets `JARVIS_BARGE_IN=false`.
- **Une seule page à la fois** : un deuxième onglet ne coupe pas le premier. Il propose « Reprendre ici », et c'est seulement après ce clic que le premier est déconnecté. Claude Code, lui, continue son travail.
- **Si Claude Code s'arrête en pleine demande**, il est relancé tout seul et Jarvis le dit à l'oral. La demande est à répéter.
- **Sans clé Gradium**, tu peux déjà écrire à Jarvis dans le champ du bas : il répond par écrit et affiche ses cartes.
- **Ne commite jamais ton `.env`.** Il est déjà dans le `.gitignore`.

## Sur le VPS (jarvis.ipo.ovh)

Jarvis tourne aussi sur le VPS de l'équipe, dans un conteneur, derrière Traefik et un mot de passe. Ce dépôt y est cloné dans `/home/deploy/jarvis`, à côté de la configuration du serveur (`/home/deploy/stack`, dépôt de l'infra). Le `Dockerfile` de ce dossier ne contient que Python, Node et Claude Code : le dépôt entier est monté dans le conteneur, et le VPS récupère les nouveautés par un `git pull` de `main`.

- **Mettre à jour le VPS** après une fusion sur `main` : « Run pipeline » sur `main` dans le CI du dépôt de l'infra (`vps-ovh-3`). Le pipeline déploie le serveur puis Jarvis, tout seul.
- **Les fichiers de travail du VPS** (`workspace/`, `data/agence/`, `memory/`) restent sur le VPS : ils sont ignorés par git.
- **Une nouvelle bibliothèque** dans `requirements.txt` est installée au déploiement suivant, sans autre action.
- **Une nouvelle version de Claude Code** : changer `CLAUDE_CODE_VERSION` dans le `Dockerfile`.
- Mise en place et règles de sécurité : README du dépôt de l'infra, section « Jarvis ».

## Dépannage

| Problème | Solution |
|---|---|
| « Clé Gradium manquante » | Mets `GRADIUM_API_KEY` dans `.env` et relance |
| « Commande claude introuvable » | `npm install -g @anthropic-ai/claude-code`, puis rouvre le terminal |
| Claude Code répond « Not logged in » | Lance `claude` une fois dans un terminal pour te connecter |
| Micro refusé | Autorise le micro pour 127.0.0.1 dans les réglages du navigateur |
| Jarvis se coupe tout seul | Casque, ou « Anti-écho » coché, ou `JARVIS_BARGE_IN=false` |
| Il répond avant que tu aies fini | `JARVIS_END_OF_TURN=0.9` |
| Le détail d'une erreur | `DEBUG=true` dans `.env`, puis regarde le terminal |

## La doc

- Gradium : https://docs.gradium.ai (toute la doc en un fichier, à donner à ton agent : https://docs.gradium.ai/llms.txt)
- Transcription temps réel et fin de tour : https://docs.gradium.ai/guides/recipes/turn-taking
- Voix en streaming : https://docs.gradium.ai/guides/recipes/llm-to-tts
- Voix : https://docs.gradium.ai/guides/voices/flagship-voices, clonage : https://docs.gradium.ai/guides/voices/custom-voices
- Mots-clés (noms propres, jargon) : https://docs.gradium.ai/guides/recipes/keyword-boosting
- Claude Code en mode headless : https://code.claude.com/docs/en/headless
- MCP dans Claude Code : https://code.claude.com/docs/en/mcp

## Licence

MIT. L'orbe vient de [AI-Orb](https://github.com/weeeha/AI-Orb) de Nick Vyhouski (MIT, licence dans `static/vendor/ai-orb/`).
