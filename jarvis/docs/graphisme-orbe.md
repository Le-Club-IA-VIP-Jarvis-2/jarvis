# Graphisme de Jarvis

Le moteur graphique se trouve dans `static/vendor/ai-orb/living-orb.mjs`. L’interface `static/index.html` l’affiche et lui transmet les états de Jarvis et les niveaux sonores.

Les six états sont repos, voix, réflexion, recherche, travail et erreur. L’état voix est utilisé pour l’écoute et la réponse. Le repos reste affiché pendant l’écoute silencieuse.

La saisie et le déplacement de l’orbe vers le champ sont dans `static/index.html`. L’effet lumineux retenu pour le champ utilise `static/pulse-inner.css` et `static/pulse-inner.mjs` : conserver les deux fichiers et leurs mentions de licence. Un clic sur le petit orbe le ramène au centre et active la voix. Le bouton Stop coupe le micro et demande l’arrêt ; Nouvelle conversation peut être utilisée sans activer le micro.

L’interface choisit les états selon les événements reçus : une recherche web active affiche recherche, puis réflexion pendant le traitement, et voix pendant la réponse. L’état erreur dépend des erreurs effectivement transmises par le serveur. Pour retrouver ce comportement ailleurs, raccorder les événements de démarrage et de fin des outils, la réponse audio, le niveau du microphone et les erreurs au moteur. La recherche ne peut être visible que si l’agent émet les événements correspondants.

Dans cette adaptation locale, `agents/codex.py` émet les événements d’outil et ne lit que la réponse finale de Codex ; `main.py` gère les phases et les phrases d’attente ; `voice.py` écarte les phrases d’attente périmées. Ces adaptations concernent le fonctionnement vocal et doivent être examinées avec le responsable du socle avant intégration.

Pour intégrer ce travail à une version plus récente du projet, examiner son interface et adapter le branchement des états et des niveaux sonores. Il ne faut pas remplacer automatiquement son fichier `index.html` en entier. Tester les six états et leurs transitions dans la nouvelle version.

Les fonctionnalités immobilières et la détection des actions dépendent du reste du projet et doivent être vérifiées avec l’équipe.
