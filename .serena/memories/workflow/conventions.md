> **Note historique.** Ces notes peuvent être dépassées. `CONTRIBUTING.md` et le code font référence.

# Conventions de travail

## Git
- Chaque développeur travaille sur sa branche `<prenom>/<feature>`, sans merge, rebase ou pull request : voir `CONTRIBUTING.md`.
- Toujours vérifier l'index (pas de .env, settings.local.json, .jarvis-state.json) avant commit. Jamais de force-push.

## Environnement / outils
- Les commandes `rm` sont refusées par les permissions de la session : donner la commande à l'utilisateur.
- Toute commande lisant ou nommant `.env` est refusée par une règle de permission : ne pas lire les .env ; réécrire .env.example via heredoc fonctionne.
- Un hook GateGuard bloque la première édition/création de chaque fichier : donner les faits (appelants, API touchée, schémas, consigne verbatim) puis relancer.
- Le proxy `rtk` réécrit les commandes shell.

## Style
- Répondre en français, style "Bref - v3" (fin de réponse : bloc "Dis-moi ce que tu privilégies" + recommandation).
- Tiret long (U+2014) interdit dans tous les fichiers et réponses (règle CLAUDE.md).
- Textes utilisateur en français ; commentaires de code en anglais côté AI OS, en français dans jarvis/ (convention du kit).
