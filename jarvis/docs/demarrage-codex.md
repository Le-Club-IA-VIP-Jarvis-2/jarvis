# Démarrer Jarvis avec Codex et Gradium

Suivre les étapes du [guide Jarvis](../README.md) pour installer les prérequis, renseigner sa clé Gradium dans son fichier local et lancer l’application.

Le fichier `jarvis/.env.example` sélectionne Codex. Le modèle est laissé vide pour utiliser le choix par défaut de Codex. Le serveur lit le fichier local `jarvis/.env` au démarrage. Ne jamais le transmettre.

L’adaptateur `agents/codex.py` lance Codex en lecture seule. L’application gère séparément certaines ouvertures de fenêtres. Les actions, les recherches et les états visuels dépendent des capacités réellement disponibles.

Les échanges avec Jarvis et ceux du chat de développement Codex ne sont pas synchronisés en direct. L’installation sur une autre machine et l’intégration au travail immobilier de l’équipe restent à vérifier.
