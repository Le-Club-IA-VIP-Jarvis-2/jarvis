# 2026-11-09 : chantiers A à D sur brian/some-ideas (PR #19)

Plan complet : `~/.claude/plans/proud-spinning-river.md`.

## État
- Branche `brian/some-ideas`, poussée. PR #19 ouverte vers `main`, titre « Jarvis : page plus vivante, anti-écho, à qui tu parles, cartes anticipées, Jev derrière un drapeau », description remplie selon le modèle du projet.
- **Ne pas fusionner ni approuver** : l'équipe n'a pas dit oui (consigne de Brian, 2026-11-09).
- 6 commits : `1b8c31a` page, `de3bfda` latence, `e20938d` anti-écho, `2a24821` à qui tu parles, `1345df9` anticipation, `7dcd78c` Jev.
- Tests : `cd jarvis && ./.venv/bin/python -m pytest -q tests test_fiches.py` : 159 passés.

## Ce qui reste
1. `jarvis/.env.example` : ajouter `JEV_ACTIF=false`, `TYPESAFE_API_KEY=`, `JEV_MODELE=jev-latest`. Claude n'a pas le droit de lire ou d'écrire ce fichier : commande donnée à Brian, pas encore lancée.
2. Test à la voix sans casque (écho, baisse de volume, phrases grises, pastille) : jamais fait.
3. Tableau `latence_rapport.py` sur les 5 tours types (point de départ pour mesurer Jev).
4. Jev réel : clé + accord de Brian ; demander à TypeSafe région UE, DPA, conservation, débit.
5. Non codé : « 400 ms de parole coupent Jarvis » (casque : 3 mots nouveaux) ; `autoGainControl` non étudié.
6. Notes `.serena/` non commitées (choix de Brian).

## 2026-11-10 : relecture de la PR #20 (Daniel) et ménage
- PR #20 : branche `Daniel` vers `main`, 52 fichiers, 2 commits poussés le 2026-11-09 à 13:12 et 13:16 (Paris), PR ouverte par le compte de Brian le 2026-11-10 à 04:14. Titre « NE PAS MERGER ». 360 tests passent. Conflit avec la PR #19 dans `main.py`, `index.html`, `voice.py`.
- Bloquants vérifiés : mail réel envoyé sur le seul mot « envoie » (`main.py:219`) ; sous Claude, `--confirme` autorisé sans garde-fou (`settings.json:8,11`) alors que l'envoi part vers le vrai client ; prix calculé et suggéré (`carte_estimation.py:224`) contre `data/estimations/docs/spec.md:184` ; classement d'un mandat validé refusé par `fiches.py:171-175`.
- Aussi : mandat validé annoncé raté si le classement échoue (`mandat.py:1061-1069`), README racine avec encart personnel et hash, tirets cadratins, aucune description, hors `CONTRIBUTING.md` (branche, base, périmètre).
- Rien publié sur la PR #20 : un commentaire « changements demandés » est proposé, pas encore validé par Brian.
- Copie de travail de la branche Daniel dans le scratchpad (`git worktree` `pr20`), non supprimée.
- Branche `brian/reglages-orbe-gradium` supprimée en local avec l'accord de Brian (déjà fusionnée, PR #18 ; déjà absente de GitHub depuis le 2026-11-07, supprimée 30 s après la fusion).
- Format attendu des bilans : puces courtes, numérotées par partie (voir mémoire `digest-court-puces`).

## Repères techniques
- `adresse.py` : `classer()`, `est_echo()`, `coupe_jarvis()`, `FENETRE_CONVERSATION_S=8`, règles pures sans modèle.
- `anticipation.py` : index des fiches, `deviner()` (seuil 0,8), rendus dans `workspace/.anticipe/` via `rendu_anticipe.py` (mandat, estimation, liste), sans `agence.apres()` ; `LISTE_MANDATS`.
- `jev.py` : `depuis_env()` (None sans drapeau ou clé), `trier()`, `intention()`, `masquer()`, 400 ms puis repli. Chemin rapide dans `VoiceSession.chemin_rapide()` ; `on_user_turn(..., rapide=False)` pour les clics de carte ; `note_agent` prévient l'agent au tour suivant ; message page `dit`.
- Tests de page : Chrome sans écran + faux serveur aiohttp (pas le vrai serveur : il écraserait `.jarvis-state.json`).
- `gh pr edit` échoue (Projects classic) : passer par `gh api -X PATCH repos/Le-Club-IA-VIP-Jarvis-2/jarvis/pulls/<n>`.
- Garde-fou GateGuard : première écriture de chaque fichier bloquée tant que les faits (appelants, recherche, consigne citée) ne sont pas donnés.
