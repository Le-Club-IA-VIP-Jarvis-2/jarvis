# Jarvis : l'assistant vocal de l'agence

> **Branche Daniel :** version complète basée sur `cccc774`, avec les corrections de voix, interface, validation des estimations et mandats, classement des PDF et mails à plusieurs pièces jointes avec destinataire indépendant. Le [guide d'intégration pour l'équipe et Claude](jarvis/docs/integration-daniel.md) donne les fichiers, la configuration Codex/Claude et les tests. Les modèles et biens de référence sont conservés ; les secrets et documents de nos essais sont exclus.

> **Nouveau :** les écrans des trois fonctions, les documents PDF au format de l'agence, l'orbe de Daniel et le dossier de l'agence sont présentés dans [PROPOSITION.md](PROPOSITION.md). L'orbe et ses états sont décrits dans [graphisme de l'orbe](jarvis/docs/graphisme-orbe.md).

> Un assistant vocal qui tourne sur ton PC. Tu lui parles, il agit avec Claude Code et te répond à voix haute. Il est en cours d'adaptation pour notre agence immobilière : estimations, mandats et acquéreurs.

Tu cliques sur l'orbe et tu parles, ou tu écris. **Gradium** transcrit ce que tu dis, **Claude Code** s'en occupe sur ta machine (recherches, fichiers, analyses), puis Gradium te lit sa réponse avec une voix naturelle. L'orbe montre ce que fait Jarvis (écoute, réflexion, recherche, travail), les cartes affichent le résultat, et le bouton « Activité » ouvre le journal de chaque action. Tu peux lui couper la parole, et tu valides à l'écran tout ce qui est sensible.

> [!NOTE]
> Ce projet part de deux kits conçus par **Thomas Berton** (agence **Azuro AI**) : le kit **Jarvis x Gradium** du hackathon Projet Jarvis, et l'**AI OS, Édition Locale**, qui sert de socle. Ses liens sont en bas de ce guide, section [Crédits](#crédits).

---

> [!IMPORTANT]
> Tu travailles sur le projet ? Lis d'abord [CONTRIBUTING.md](CONTRIBUTING.md) : il fait référence pour les branches, le rangement et les règles de conception.

## Sommaire

- [Ce que contient ce dépôt](#ce-que-contient-ce-dépôt)
- [Lancer Jarvis](#lancer-jarvis)
- [Les 3 features métier](#les-3-features-métier)
- [Où en sont nos choix techniques](#où-en-sont-nos-choix-techniques)
- [Le socle : AI OS](#le-socle--ai-os)
- [Structure du projet](#structure-du-projet)
- [Crédits](#crédits)
- [Licence](#licence)

---

## Ce que contient ce dépôt

Le tableau ci-dessous dit ce qui est **réellement présent aujourd'hui**.

| Élément | Où | État |
|---------|----|------|
| **Jarvis**, l'assistant vocal, avec l'orbe de Daniel | `jarvis/` | Fonctionne (Gradium + Claude Code), à configurer. Voir [PROPOSITION.md](PROPOSITION.md) |
| Feature **Estimations** : skill `estimation`, carte et avis de valeur en PDF (`estimation-carte`) | `data/estimations/`, `jarvis/workspace/.claude/skills/` | Carte et PDF proposés à Nicolas et Muriel |
| Feature **Mandats** : skill `mandat` (PDF au format de l'agence), lecture à l'écran (`lecture-mandats`) | `data/mandats/`, `jarvis/workspace/.claude/skills/` | Fonctionne, à relire par Amine |
| Feature **Acquéreurs** : skill `acquereur` | `data/acquereurs/`, `jarvis/workspace/.claude/skills/acquereur/` | Fonctionne, voir [Nouvel acquéreur](data/acquereurs/docs/nouvel-acquereur.md) |
| Dossier de l'agence : skill `agence` | `data/agence/`, `memory/clients.md` | Fonctionne, rien n'y est versionné |
| Socle AI OS : réglages (langue, fuseau, modèles) | `config/preferences.yaml` | Prêt |
| Socle AI OS : profil du business et ton de voix | `context/` | À remplir |
| Socle AI OS : mémoire (faits importants, journaux) | `memory/` | Prêt |
| Guides du socle | `docs/` | Prêts |

---

## Lancer Jarvis

Pour les mails fictifs ou la connexion d'une messagerie réelle avec Claude ou Codex, consulter le [guide de configuration des mails](jarvis/docs/configurer-mails.md). Aucun compte personnel n'est fourni ; la configuration exemple reste en simulation.

### Ce qu'il te faut

1. **Python 3.10 ou plus récent** : [python.org/downloads](https://www.python.org/downloads/)
2. **Claude Code**, installé et connecté à ton compte Claude :
   ```bash
   npm install -g @anthropic-ai/claude-code
   claude        # la première fois : connexion à ton compte Claude
   ```
3. **Une clé API Gradium** : crée ton compte sur [gradium.ai](https://gradium.ai), puis une clé dans Gradium Studio. Pour un usage commercial, il faut au minimum la formule XS.
4. **Chrome, Edge ou Firefox récent**, et idéalement **un casque**.

Fonctionne sous Windows, Mac et Linux.

### Démarrer

Le dépôt est privé : demande d'abord un accès à l'organisation `Le-Club-IA-VIP-Jarvis-2` sur GitHub.

```bash
git clone https://github.com/Le-Club-IA-VIP-Jarvis-2/jarvis.git
cd jarvis/jarvis       # le dépôt s'appelle jarvis, et l'assistant est dans son sous-dossier jarvis/
./start.sh             # Windows : start.bat
```

La première fois, le script installe tout et crée le fichier `jarvis/.env` : mets-y ta clé (`GRADIUM_API_KEY=...`), puis relance. La page http://127.0.0.1:8000 s'ouvre toute seule : clique sur l'orbe, autorise le micro et parle. Sans clé Gradium, tu peux déjà écrire à Jarvis dans le champ du bas : il répond par écrit et affiche ses cartes.

Pour essayer les trois fonctions avec des données fictives : « Nouvel acheteur, madame Exemple, elle cherche un T3 avec balcon à 250 000 euros », puis « Envoie-lui la sélection », « Quels mandats aujourd'hui ? ». Le détail est dans [PROPOSITION.md](PROPOSITION.md).

### Les clés

| Variable | Obligatoire ? | Où l'obtenir |
|----------|---------------|--------------|
| `GRADIUM_API_KEY` | **Oui** | Gradium Studio |
| `GRADIUM_BASE_URL` | Déjà réglée sur le serveur européen | Rien à faire |
| `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` | Seulement pour faire passer Claude Code par EUrouter | Tableau de bord [eurouter.ai](https://www.eurouter.ai) |

Ces clés vont dans **`jarvis/.env`** (modèle : `jarvis/.env.example`), **pas** dans le `.env` de la racine : celui-là ne sert qu'aux skills de l'AI OS et Jarvis ne le lit pas.

Les réglages utiles pour la démo, tous dans `jarvis/.env` :

| Variable | Défaut | Rôle |
|----------|--------|------|
| `JARVIS_DEMO_ENVOI_SIMULE` | `true` dans `.env.example` | Démo du hackathon : l'envoi de la sélection est simulé. Le mail et son PDF sont enregistrés, rien ne part, et Jarvis dit « C'est envoyé à monsieur Dupont ». `false` : il dit que le mail est enregistré |
| `JARVIS_STT_ROTATE_S` | `270` | Gradium coupe une session d'écoute à 300 s : Jarvis ouvre la suivante un peu avant, sans perdre de mot |
| `JARVIS_ALLOWED_ORIGIN_SUFFIX` | vide | Démo en ligne : autorise une adresse HTTPS précise (`hackaton.nixavel.ai`) ou les sous-domaines d'un nom (`.exemple.fr`). Vide, seule la page de la machine parle à Jarvis |

Tous les autres réglages (voix, modèle, seuil de fin de phrase, envoi réel…) sont décrits dans [jarvis/README.md](jarvis/README.md) et [Nouvel acquéreur](data/acquereurs/docs/nouvel-acquereur.md).

Ce que Jarvis gère tout seul :

- **« Reprendre ici »** : une 2e page ouverte ne coupe pas celle qui parle. Elle propose un bouton « Reprendre ici », et c'est seulement après ce clic que l'ancienne page est fermée.
- **La relance de l'agent** : si Claude Code s'arrête en pleine demande, il est relancé tout seul et Jarvis le dit (« j'ai eu un souci technique, peux-tu répéter ? »).
- **Un même client, une seule fiche** : un acquéreur déjà connu (même téléphone, mail ou nom) est repris au lieu d'être recréé.
- **Un bien ne sort qu'une fois** : un bien du stock devenu mandat n'apparaît qu'une fois, sous le mandat.

Le détail et les captures sont dans [PROPOSITION.md](PROPOSITION.md).

> [!WARNING]
> Ne commite jamais un `.env`. Il est déjà ignoré par git.

### Ce que Claude Code a le droit de faire

La personne qui parle à Jarvis ne valide jamais d'action technique. Jarvis lit le dossier du projet et n'écrit que dans `jarvis/workspace/` (son dossier de travail) et `data/agence/` (le dossier de l'agence, sans aucun `.env`). Tout le reste est refusé sans question, et il ne sort jamais du dossier du projet. Il ne peut lire ni les fichiers `.env` ni modifier son code. Le détail est dans [jarvis/README.md](jarvis/README.md).

> [!WARNING]
> Claude Code garde tes conversations **en clair** sur le disque (`~/.claude/projects/`). Tout ce que tu dis à Jarvis, y compris des données clients, y reste.

---

## Les 3 features métier

Chaque feature a son dossier dans `data/`, avec un `README.md` qui explique **quoi faire**, et un dossier `docs/` pour sa spécification. La première étape est d'écrire la spécification et de la faire valider.

Elles sont liées : une **estimation** peut déboucher sur un **mandat**, et les mandats sont rapprochés des **acquéreurs** dont les critères correspondent.

**Une branche par développeur** : chacun crée sa branche `<prenom>/<feature>` depuis la branche de sa feature, et n'y fait ni merge ni pull request. Les règles complètes sont dans [CONTRIBUTING.md](CONTRIBUTING.md), qui fait référence.

### Nouvel acquéreur

« Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros » : Jarvis crée la fiche, cherche dans le stock de l'agence (flux Poliris) et dans les mandats de l'équipe, affiche les biens en carrousel avec le prix du secteur (DVF à Lyon, notaires dans le Haut-Rhin), montre le mail avant l'envoi, puis l'envoie après le « oui » ou le bouton « Envoyer ». Documentation complète : [data/acquereurs/docs/nouvel-acquereur.md](data/acquereurs/docs/nouvel-acquereur.md).

### Estimation et mandat

La carte d'estimation montre la valeur dite par l'agent et les champs manquants, et produit l'avis de valeur au format de la fiche de l'agence. Le bouton « Préparer le mandat » lance le skill mandat, dont le PDF suit la mise en page du mandat de l'agence. « Quels mandats aujourd'hui ? » affiche les mandats validés.

### Le dossier de l'agence

Chaque document produit (fiches, PDF, mails) est aussi rangé dans `data/agence/<année>/<type>/`, avec un index lisible, et un fait par client est noté dans `memory/clients.md`. Rien de ce dossier n'est versionné. Voir [data/agence/README.md](data/agence/README.md).

---

## Où en sont nos choix techniques

| Sujet | État | Reste à faire |
|-------|------|---------------|
| Voix | **Gradium**, en place. Serveur européen par défaut | Tester la qualité du français, choisir la formule (XS minimum pour un usage commercial) |
| Inférence de Claude Code | Prévu : passer par **EUrouter** pour une inférence en Europe (2 variables dans `jarvis/.env`) | Créer la clé, tester de bout en bout, vérifier où tournent les modèles Claude (page DPA d'EUrouter) |
| Secrets | Prévu : **SOPS** + `age`, plus de `.env` en clair | Installer `age`, générer la clé, la sauvegarder hors de la machine |

À savoir :
- **Coût de Jarvis** : ton abonnement Claude, plus les crédits Gradium. La transcription coûte 3 crédits par seconde de micro ouvert, la voix 1 crédit par caractère.
- Avec EUrouter, Claude Code **sort de l'abonnement Claude** : il est facturé au token.
- SOPS chiffre les fichiers **sur le disque**. Il ne protège ni les données envoyées aux modèles, ni l'historique des conversations de Claude Code.

---

## Le socle : AI OS

Le dépôt contient aussi l'**AI OS, Édition Locale**. Il transforme Claude Code dans VS Code en assistant pour ton business : il connaît ton activité, écrit avec ta voix, fait tes recherches et apprend au fil du temps. **Il n'est pas nécessaire pour faire tourner Jarvis.**

> [!IMPORTANT]
> Les skills, agents et hooks décrits ci-dessous **ne sont pas dans ce dépôt** : le dossier `.claude/` ne contient que des réglages locaux. Le fichier `plugin.json` les déclare, mais ils s'installent à part. Tant qu'ils ne sont pas installés, des demandes comme `Configure mon business` ne trouveront pas leur skill.

### Ce dont tu as besoin

| Outil | À quoi ça sert | Lien |
|-------|----------------|------|
| **Python 3.9 ou plus** | Fait tourner les scripts internes | [python.org/downloads](https://www.python.org/downloads/) |
| **Claude Code** | Le cerveau, connecté à ton abonnement Claude | [Installer Claude Code](https://docs.anthropic.com/en/docs/claude-code) |
| **VS Code** | L'éditeur dans lequel tu ouvres le dossier | [code.visualstudio.com](https://code.visualstudio.com/) |

> [!IMPORTANT]
> Sous **Windows**, pendant l'installation de Python, coche bien la case **"Add python.exe to PATH"** (ajouter Python au PATH). C'est important pour que tout fonctionne.

> [!NOTE]
> **Combien coûte le socle ?** Rien de plus que ton abonnement Claude (Pro, Max ou Team). Il utilise ton compte Claude, il n'y a **aucune clé API Anthropic** à payer ou à coller. Jarvis, lui, ajoute les crédits Gradium (voir plus haut).

### Installation pas à pas

1. **Récupérer le dossier** : clone le dépôt (voir [Démarrer](#démarrer)), ou télécharge-le en ZIP depuis GitHub (bouton vert **`Code`**, puis **`Download ZIP`**).
2. **Ouvrir le dossier dans VS Code** : menu **`Fichier`** > **`Ouvrir le dossier`**, puis sélectionne le dossier du dépôt.
3. **Lancer Claude Code** : ouvre le panneau Claude Code, ou un terminal **dans le dossier du projet**, puis tape `claude`. La première fois, il te demandera de te connecter à ton compte Claude.
4. **C'est prêt** : Claude Code charge automatiquement le fichier `CLAUDE.md`.

### Ta première utilisation

Pour commencer, dis-lui simplement, dans le chat :

```
Configure mon business
```

Cela lance l'assistant `business-setup` : il te pose quelques questions, puis remplit ton profil (ton business, ta voix, tes préférences) pour que tous les skills te connaissent. Tu peux aussi sauter cette étape et la faire plus tard.

Quelques exemples à taper :

- `Recherche mes 3 principaux concurrents dans [ton secteur]`
- `Écris un post LinkedIn sur [ton sujet]`
- `Prépare-moi pour mon rendez-vous avec [personne ou entreprise]`
- `Ajoute une tâche : rappeler le client vendredi`
- `Fais ma revue hebdomadaire`
- `Crée un skill pour [une tâche que tu répètes souvent]`

### Ce qu'il y a dedans

**Skills de base (aucune clé) :**

| Skill | Ce qu'il fait |
|-------|---------------|
| `business-setup` | Assistant de configuration de ton business |
| `research` | Recherche approfondie sur n'importe quel sujet (recherche web) |
| `content-writer` | Crée du contenu avec ta voix (LinkedIn, email, blog) |
| `meeting-prep` | Recherche + points de discussion pour tes rendez-vous |
| `email-assistant` | Trie tes emails, rédige des réponses, résume les fils |
| `weekly-review` | Revue hebdo structurée et plan de la semaine suivante |
| `task-manager` | Gestion de tâches et projets (base de données locale) |
| `scrum-master` | Stand-up quotidien, planning, suivi de projet |
| `analyst` | Audit du système et rapports |
| `skill-creator` | Crée tes propres skills sur mesure |
| `plugin-builder` | Empaquette tes skills en plugins distribuables |
| `build-website` | Méthode PRISM : sites web statiques premium |
| `build-app` | Méthode ATLAS : applications full-stack |

<details>
<summary><strong>Skills avancés (nécessitent une clé API, optionnels)</strong></summary>

| Skill | Ce qu'il fait | Clés nécessaires |
|-------|---------------|------------------|
| `research-lead` | URL LinkedIn vers dossier de recherche + message d'approche | Perplexity, OpenAI, Airtable |
| `content-pipeline` | Transcription YouTube vers posts LinkedIn + carrousels | variable |
| `email-digest` | Boîte mail vers analyse de sentiment + brief Slack | Gmail, Slack |
| `gamma-slides` | Markdown vers présentation pro | Gamma |
| `memory` | Mémoire sémantique, capture auto, déduplication | OpenAI, Pinecone |
| `scheduler` | Rappels et tâches récurrentes | variable |

Les clés se mettent dans le fichier `.env` à la racine (voir [Connecter Gmail, Agenda, etc.](#connecter-gmail-agenda-etc-optionnel)).

</details>

**Les agents :**

| Agent | Modèle | Rôle |
|-------|--------|------|
| `researcher` | Sonnet | Recherche (lecture seule) |
| `content-writer` | Sonnet | Rédaction avec ta voix |
| `code-reviewer` | Opus | Analyse de qualité du code |

**Les hooks**, trois gardes automatiques que l'IA ne peut pas contourner :

- **Avant action** : bloque les commandes dangereuses (`rm -rf`, etc.)
- **En fin de réponse** : tient à jour ton journal quotidien
- **Après un script** : vérifie que la sortie est correcte

### Connecter Gmail, Agenda, etc. (optionnel)

**Pour Gmail, Google Agenda et Google Drive**, le plus simple est d'utiliser les **connecteurs Claude** :

1. Va sur [claude.ai/settings/connectors](https://claude.ai/settings/connectors)
2. Connecte le service souhaité et autorise l'accès
3. Reviens dans Claude Code : les outils sont disponibles dès ton prochain message

**Pour les autres services** (Perplexity, Slack, Gamma, etc.) :

1. Copie le fichier `.env.example` de la racine et renomme la copie en `.env`
2. Décommente (retire le `#`) et remplis seulement la clé dont tu as besoin (chaque clé indique le skill qu'elle débloque)

La clé Gradium et les clés EUrouter de Jarvis ne vont pas ici, mais dans `jarvis/.env` (voir [Les clés](#les-clés)).

> [!WARNING]
> Ne mets jamais de mot de passe dans ces fichiers, seulement des clés API. Et ne partage jamais ton fichier `.env` (il est déjà ignoré par git).

### La mémoire

Le socle se souvient des choses d'une session à l'autre, le tout en local, sans cloud :

1. **Mémoire native** : la mémoire de projet de Claude Code, chargée automatiquement à chaque session.
2. **Journaux quotidiens** : `memory/logs/` et l'index `memory/MEMORY.md` (les faits importants, toujours sous les yeux de l'IA). Jarvis y ajoute `memory/clients.md`, un fait par client de l'agence (non versionné).
3. **Mémoire vectorielle** (optionnelle, pour utilisateurs avancés) : recherche sémantique via le skill `memory`. Désactivée par défaut.

### En cas de souci

<details>
<summary><strong>Les hooks ne se déclenchent pas (surtout sous Windows)</strong></summary>

Les hooks sont appelés avec `python3`. Sous Windows, la commande est souvent `python` (et `python3` peut ouvrir le Microsoft Store par erreur). Si tu remarques que les hooks ne tournent pas :

- Solution la plus simple : réinstalle Python depuis [python.org](https://www.python.org/downloads/) en cochant **"Add python.exe to PATH"**. Le lanceur Python (`py`) est alors installé et `python3` fonctionne.
- Ou bien : ouvre `.claude/settings.json` et remplace les trois `python3` par `python`.

Bon à savoir : même si les hooks ne tournent pas, le reste du système fonctionne. Les hooks ne sont qu'un filet de sécurité.

</details>

<details>
<summary><strong>"claude : commande introuvable"</strong></summary>

Claude Code n'est pas installé ou pas dans le PATH. Reprends l'étape d'installation de [Claude Code](https://docs.anthropic.com/en/docs/claude-code) et relance VS Code après l'installation.

</details>

<details>
<summary><strong>"python : commande introuvable"</strong></summary>

Python n'est pas installé ou pas dans le PATH. Réinstalle-le depuis [python.org](https://www.python.org/downloads/) en cochant **"Add python.exe to PATH"** (Windows), puis relance VS Code.

</details>

<details>
<summary><strong>Un skill avancé renvoie une erreur de clé manquante</strong></summary>

C'est normal : ce skill a besoin d'une clé API. Soit tu l'ajoutes dans `.env` (voir la section connexion), soit tu utilises un skill de base qui ne demande aucune clé.

</details>

### Pour aller plus loin

- **Créer un skill sur mesure** : dis *"Crée un skill pour [ton process]"*. Voir [docs/SKILLS-GUIDE.md](docs/SKILLS-GUIDE.md).
- **Ajouter des serveurs MCP** (Notion, Perplexity, Slack...) : voir [docs/MCP-SERVERS.md](docs/MCP-SERVERS.md).
- **Activer la mémoire vectorielle** : voir [docs/MEMORY-UPGRADE.md](docs/MEMORY-UPGRADE.md).
- **Comprendre l'architecture** : voir [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- **Guide de démarrage détaillé** : voir [docs/SETUP.md](docs/SETUP.md).

---

## Structure du projet

```
./
├── jarvis/                # L'assistant vocal (Gradium + Claude Code)
│   ├── main.py            # Le serveur : relie le micro, Gradium et l'agent
│   ├── voice.py           # Écoute (STT) et parole (TTS) avec Gradium
│   ├── agents/            # Les agents pilotables : Claude Code, Codex, Gemini
│   ├── jarvis.md          # La personnalité de Jarvis (son prompt système)
│   ├── fillers.py         # Les phrases d'attente, communes à toutes les features
│   ├── workspace/         # Le dossier où l'agent travaille
│   │   └── .claude/       # Ses droits, son garde-fou et les skills des features
│   └── static/            # La page : orbe, transcription, panneau d'activité
├── data/                  # Données locales et features métier
│   ├── schema/            # Le format commun : propriétaire, bien, critères
│   ├── estimations/       # Feature Estimations (README + docs/)
│   ├── mandats/           # Feature Mandats (README + docs/)
│   └── acquereurs/        # Feature Acquéreurs (README + docs/)
├── CLAUDE.md              # Instructions pour Claude Code dans ce dépôt
├── CONTRIBUTING.md        # Les règles de l'équipe, qui font référence
├── config/                # Socle AI OS : préférences (langue, fuseau horaire...)
├── context/               # Socle AI OS : ton business + ta voix
├── memory/                # Socle AI OS : MEMORY.md + journaux quotidiens
├── docs/                  # Guides du socle AI OS
└── plugin.json            # Déclaration du plugin ai-os-local
```

---

## Crédits

Ce projet part de deux kits conçus par **Thomas Berton**, fondateur de l'agence **Azuro AI** : le kit **Jarvis x Gradium** (hackathon Projet Jarvis) et l'**AI OS, Édition Locale**. Il forme et accompagne sur l'IA et Claude Code, sur sa chaîne YouTube et dans ses communautés.

- **Sa chaîne YouTube** (tutos Claude Code + AIOS) : [youtube.com/@thomasbssh](https://youtube.com/@thomasbssh)
- **LinkedIn** : [Thomas Berton](https://www.linkedin.com/in/thomas-berton-563894196/)
- **Le Club IA, gratuit** (la communauté pour débuter) : [skool.com/le-club-ia](https://skool.com/le-club-ia)
- **Le Club IA VIP** (hackathons, programme de certification, accompagnements) : [skool.com/le-club-ia-vip](https://skool.com/le-club-ia-vip)
- **Son agence, Azuro AI** : [azuro-ai.com](https://azuro-ai.com), et la version hébergée de l'AIOS : [azuro-ai.com/aios](https://azuro-ai.com/aios)

L'orbe de Jarvis vient d'[AI-Orb](https://github.com/weeeha/AI-Orb), de Nick Vyhouski.

---

## Licence

Licence MIT : libre d'utilisation, de modification et de distribution. Voir [LICENSE](LICENSE) (socle AI OS), [jarvis/LICENSE](jarvis/LICENSE) (kit Jarvis x Gradium) et [jarvis/static/vendor/ai-orb/LICENSE](jarvis/static/vendor/ai-orb/LICENSE) (orbe).
