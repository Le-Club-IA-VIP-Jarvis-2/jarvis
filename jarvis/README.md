# Jarvis avec Codex et Gradium

Cette version locale associe l’interface et l’orbe de Daniel à Codex pour traiter les demandes et à Gradium pour la voix. Le projet conserve les autres adaptateurs issus de la base commune.

## Préparer son poste

1. Installer Python 3.10 ou plus récent, Node.js et Codex CLI. Connecter Codex à son propre compte avec `codex login`.
2. Disposer d’une clé API Gradium personnelle et d’un navigateur récent. Le microphone est nécessaire pour la voix.
3. Dans le dossier `jarvis/`, lancer `start.bat` sous Windows ou `./start.sh` sous macOS et Linux. Au premier lancement, le script prépare l’environnement et crée `.env` depuis `.env.example`.
4. Dans `jarvis/.env`, renseigner `GRADIUM_API_KEY` et vérifier `JARVIS_AGENT=codex`. Laisser `JARVIS_MODEL` vide pour utiliser le modèle par défaut de Codex, ou indiquer un modèle accessible à son compte. Relancer le script.
5. Ouvrir `http://127.0.0.1:8000/`. Écrire dans le champ ou cliquer sur l’orbe et autoriser le microphone pour parler.

Chaque personne conserve son fichier `.env` et ses clés sur son ordinateur.

## Fonctionnement

Gradium transcrit la voix et synthétise les réponses. `main.py` relie le navigateur, la voix et l’agent. `agents/codex.py` lance Codex. `static/index.html` affiche l’interface et `static/vendor/ai-orb/living-orb.mjs` dessine l’orbe.

L’interface présente les états repos, voix, réflexion, recherche, travail et erreur. Les recherches, les actions et leurs états dépendent des outils et événements disponibles. L’adaptateur actuel lance Codex en lecture seule. Certaines ouvertures de fenêtres sont gérées séparément par l’application.

## Pour l’équipe

Le [guide graphique](docs/graphisme-orbe.md) indique les fichiers et les points d’intégration. La [racine du dépôt](../README.md) présente la branche et ses limites. Cette version est issue d’une base antérieure à la version actuelle de l’équipe. Une installation sur un autre ordinateur et l’intégration des fonctionnalités immobilières restent à vérifier.
