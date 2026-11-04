# Graphisme de Jarvis

Le moteur graphique se trouve dans `static/vendor/ai-orb/living-orb.mjs`. L’interface `static/index.html` l’affiche et lui transmet les états de Jarvis et les niveaux sonores.

Les six états sont repos, voix, réflexion, recherche, travail et erreur. L’état voix est utilisé pour l’écoute et la réponse. Le repos reste affiché pendant l’écoute silencieuse.

Pour intégrer ce travail à une version plus récente du projet, examiner son interface et adapter le branchement des états et des niveaux sonores. Il ne faut pas remplacer automatiquement son fichier `index.html` en entier. Tester les six états et leurs transitions dans la nouvelle version.

Les fonctionnalités immobilières et la détection des actions dépendent du reste du projet et doivent être vérifiées avec l’équipe.
