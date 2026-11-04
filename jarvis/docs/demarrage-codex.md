# Repères locaux : Jarvis, Codex et Gradium

Ce guide décrit la configuration de cette copie locale ; il ne garantit pas une installation complète de l'AI OS avec Codex. Les fonctions immobilières et les éventuelles intégrations avec le socle doivent être vérifiées séparément avec l'équipe.

## Où sont les éléments

- Le dossier parent contient le socle AI OS ; son guide principal est [README.md](../../README.md).
- Le dossier contenant `main.py` est l'application Jarvis. Son interface est dans `static/`.
- Le [guide graphique](graphisme-orbe.md) décrit l'orbe et les états.
- Le dossier `workspace/` est le dossier de travail de l'agent vocal. Le fichier local `workspace/AGENTS.md` est ignoré par Git et ne serait pas automatiquement transmis lors d'un partage.

## Configuration à préparer sur chaque ordinateur

Il faut Python, Node.js, Codex CLI installé et connecté au compte approprié, un navigateur récent, un microphone et une clé Gradium personnelle. Sous Windows, le script `start.bat`, dans le dossier de l'application, crée si nécessaire un environnement Python et un fichier `.env` à partir de `.env.example`.

L'exemple fourni vient du kit d'origine et contient des valeurs destinées à Claude. Dans son propre fichier `jarvis/.env`, chaque personne doit renseigner sa clé Gradium et sélectionner explicitement Codex avec `JARVIS_AGENT=codex`. Si `JARVIS_MODEL` est défini, choisir un modèle Codex auquel son compte a accès ; la valeur historique `haiku` de l'exemple est destinée à Claude. Ne pas partager le fichier `.env`, les clés, ni les données personnelles.

Relancer ensuite `start.bat` et ouvrir l'adresse affichée par le serveur, normalement `http://127.0.0.1:8000/`. Le script et l'installation sur un autre ordinateur n'ont pas été testés dans le cadre de ce rangement ; les permissions, dépendances et accès devront être vérifiés sur une installation propre.

## Limites

La configuration Codex de cette copie utilise l'adaptateur `agents/codex.py`. Certains fichiers historiques, dont `jarvis.md`, mentionnent encore Claude ; une harmonisation complète nécessite un travail distinct et des tests. Les conversations de Jarvis et du chat de développement ne sont pas automatiquement synchronisées.

Le travail est partagé sur la branche Daniel. La branche `main` est réservée au travail commun de l’équipe.
