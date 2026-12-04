# 2026-11-10 : fiche technique et script « chiffres » pour la finale

## Contexte (tiré de discord.har, canal jarvis_2)
- Finale en live mardi 17h30, environ 10 min par équipe : 2 min business (Cindy), 5 min démo (Sébastien), 2 min chiffres (Brian), puis questions du jury et instruction surprise.
- Rendu : dossier Drive (code ZIP, business model, fiche technique, assets), lien envoyé par Muriel à Thomas avant mardi 14h.
- Version gelée par Muriel : `main` (pas la PR #19).
- Créneau de Brian, consigne de Muriel : ce que ça coûte (pas le prix de vente, qui est dans le business plan), le modèle choisi, ce qui ne marche pas encore.

## Fait
- `docs/livrables/fiche-technique.html` + `.pdf` (4 pages, couleurs de l'orbe, Chrome sans écran pour le PDF) : métier, architecture, 3 fonctionnalités, choix, fluidité, sécurité, coûts, limites, équipe.
- `docs/livrables/script-technique-2min.md` : 257 mots, coût puis modèle puis limites, réponses au jury, sources des prix.
- Non commités. Sur `main`, 279 tests passent (socle 77, acquéreur 73 + 1 ignoré, mandat 129), via le worktree `main-test` du scratchpad (non supprimé).

## Décisions
- Claude Max 5x : 108 € TTC par mois (validé par Muriel). Gradium XS : 13 $ par mois. Total annoncé : environ 120 € par mois et par agent.
- Modèle annoncé : Claude Sonnet 5.5 (choix de Brian). `claude-sonnet-5-5` accepté par Claude Code 2.1.311 ; l'alias `sonnet` donne `claude-sonnet-5`.

## Reste
1. `JARVIS_MODEL=claude-sonnet-5-5` dans le `jarvis/.env` de la machine de démo, puis rejouer le mandat (jamais testé en 5.5 ; les 3 à 12 s par phrase ont été mesurés avec Sonnet 5). Prévenir Muriel et Sébastien (changement après le gel).
2. Business plan : à 120 € de coût, la formule à 89 € par mois est à perte, celle à 129 € laisse environ 9 €. À signaler à Muriel et Cindy.
3. Prix Gradium tirés de guides, à confirmer sur gradium.ai/pricing.
4. La fiche avait aussi été confiée à Cindy et Amine : éviter deux versions.
- `discord.har` contenait le jeton Discord de Brian (message gateway op 2) ; Brian l'a retiré du dossier.
