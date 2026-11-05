# Jarvis — branche Daniel

Cette branche présente le travail de Daniel sur l’orbe et l’interface de Jarvis, ainsi que l’adaptation locale à Codex et Gradium. Elle est basée sur une version antérieure du dépôt commun. Les fonctionnalités immobilières sont développées par l’équipe et leur intégration reste à vérifier.

## Retrouver le travail graphique

- [Moteur et animations de l’orbe](jarvis/static/vendor/ai-orb/living-orb.mjs)
- [Interface Jarvis](jarvis/static/index.html)
- [Effet lumineux de la saisie : styles](jarvis/static/pulse-inner.css) et [animation](jarvis/static/pulse-inner.mjs)
- [Guide d’intégration graphique](jarvis/docs/graphisme-orbe.md)
- [Instructions de travail pour Codex](AGENTS.md)

L’orbe présente six états : repos, voix, réflexion, recherche, travail et erreur. L’état voix sert à l’écoute active et à la réponse.

## Lancer Jarvis avec Codex et Gradium

Le [guide de démarrage](jarvis/README.md) explique les prérequis et les étapes. Pour le fonctionnement vocal, Gradium transcrit la voix, Codex traite la demande et Gradium lit la réponse. La saisie écrite est aussi disponible.

Le dossier `jarvis/` contient l’application. Les dossiers `data/`, `context/` et `memory/` appartiennent au socle commun. Les modifications graphiques devront être adaptées à la version actuelle de l’équipe avant intégration.

Ne pas publier de clé API, de fichier `.env` ni de données personnelles. Chaque personne renseigne ses propres accès localement.

Les licences sont disponibles dans [LICENSE](LICENSE), [jarvis/LICENSE](jarvis/LICENSE) et [jarvis/static/vendor/ai-orb/LICENSE](jarvis/static/vendor/ai-orb/LICENSE).
