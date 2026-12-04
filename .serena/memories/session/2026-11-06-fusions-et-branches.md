> **Note historique.** Ces notes peuvent être dépassées. `CONTRIBUTING.md` et le code font référence.

# Session du 2026-11-05 et 2026-11-06 : fusions, modèle de PR, ménage des branches

## Fait
- PR6 et PR7 : conflits résolus fichier par fichier (Current = la branche reçue en HEAD, Incoming = celle qu'on fusionne). Piège rencontré : `main` réindenté, donc « Accept Current » partout cassait `index.html` ; utiliser `git checkout --ours` ou un choix conflit par conflit.
- Marqueurs de conflit restés dans le `README.md` racine, corrigés (commit 00da161). Vérifier `grep -rn '^<<<<<<<\|^=======$\|^>>>>>>>'` avant chaque fusion.
- Tests : `jarvis/.venv` créé, 73 passés, 1 ignoré.
- Branche `brian/pull-request` retirée : elle contenait des commits du dépôt d'infra (_111, déploiement GitHub Actions obsolète, compte equipe2) et faisait perdre le bit exécutable de `start.sh`.
- PR #9 : modèle `.github/pull_request_template.md` et section « Les pull requests (responsable des fusions) » dans `CONTRIBUTING.md` ; `pull-requests.md` supprimé (accord explicite).
- Ménage : branches locales fusionnées supprimées ; branches distantes `propositions/brian`, `brian/pull-request`, `brian/mandats` supprimées ; worktrees `jarvis-mandats`, `jarvis-fusion` et `jarvis-socle` retirés. `.superpowers/` ajouté à `.git/info/exclude`.
- État au 2026-11-06 : seule la branche `main` (b21a2e9, PR #16) existe, en local comme sur GitHub.

## Ménage du 2026-11-06 / 07 (vérifié)
- Branches locales `Daniel`, `brian/socle-vps`, `Muriel`, `brian/socle` supprimées avec `git branch -d` (toutes à 0 commit d'avance sur `origin/main`). Worktrees `jarvis-fusion`, `jarvis-socle` et `wt-muriel` (scratchpad d'une ancienne session) retirés avec `git worktree remove`.
- `brian/mandats` : son dernier commit `fa801e4` est dans `main` (via `feature/mandats`, `e1d6326`, puis PR #2). Rien de perdu.
- Tests du mandat : 123 passent avec `jarvis/.venv` depuis `jarvis/workspace/.claude/skills/mandat/`. Le venv `/home/brian/www-wsl/venv-mandats` (82 Mo) n'est plus utile.
- En attente, à lancer par Brian (le `rm -r` m'est refusé par les permissions) : `rm -r /home/brian/www-wsl/jarvis-mandats` (ne contient que `.claude/scheduled_tasks.lock`) et `rm -r /home/brian/www-wsl/venv-mandats`.

## Suites de la PR7 à traiter
- Vérifier que `carteClose` est bien branché.
- Mettre à jour les commentaires et docstrings qui disent « aucun script » (les cartes en ont désormais, iframe sandbox `allow-scripts` + CSP).
- README : contradictions sur python3 et le garde-fou Mac, et la phrase « Ne mets pas ce serveur sur internet ».
- Prévenir Daniel, Amine et Sébastien.

## Rappels
- Variable d'origine autorisée : `JARVIS_ALLOWED_ORIGIN_SUFFIX` (respecte la frontière du point), pas `JARVIS_ALLOWED_ORIGINS`.
- GitHub : « Automatically delete head branches » reste décoché ; fusion en « Create a merge commit ».
