# Instructions pour travailler sur Jarvis

Consulter `CONTRIBUTING.md` pour les règles communes du projet. Cette branche contient le travail graphique de Daniel et une adaptation locale de Jarvis à Codex et Gradium.

Le moteur de l’orbe est dans `jarvis/static/vendor/ai-orb/living-orb.mjs`. Son intégration dans l’interface est dans `jarvis/static/index.html`. Le guide `jarvis/docs/graphisme-orbe.md` décrit les six états et les points à vérifier avant intégration dans une version plus récente.

Préserver les modifications de l’équipe et vérifier les compatibilités avant de porter le graphisme. Ne pas ajouter de clés, de fichiers `.env` personnels ou de données confidentielles au dépôt. Les fonctionnalités immobilières relèvent du travail de l’équipe.

L’agent vocal utilise `jarvis/agents/codex.py`. Ses outils métier passent par `jarvis/codex_tools.py`, qui consulte les permissions et le garde-fou d’origine dans `jarvis/workspace/.claude/`. Le shell natif reste désactivé ; les écritures métier autorisées passent par ces outils. Certaines ouvertures de fenêtres sont traitées séparément par l’application. Ne pas lui attribuer des capacités qui n’ont pas été vérifiées.
