> **Note historique.** Ces notes peuvent être dépassées. `CONTRIBUTING.md` et le code font référence.

# État au 2026-11-01 et suite

> **Dépassé** : Jarvis tourne en prod sur le VPS depuis le 2026-11-06. État récent : `mem:session/2026-11-10-fiche-technique-script-chiffres` (avant : `mem:session/2026-11-09-chantiers-voix-anticipation-jev`) (avant : `mem:session/2026-11-07-cle-gradium-orbe-fiche`).

## Fait cette session
- /init : CLAUDE.md racine complété (sous-projet jarvis/, état réel du checkout, features data/).
- Arborescence features dans data/ + README de cadrage (questions à trancher, règles données RGPD, section "Ta branche").
- Analyse de Jarvis x Gradium, choix Gradium EU + Claude Code + EUrouter + SOPS.
- README racine recentré sur Jarvis (AI OS = socle), crédits Thomas Berton, licences.
- Correctifs sécurité jarvis/ : WebFetch soumis à autorisation ; carte d'autorisation avec action complète.
- Commits sur main : 1a699fa (structure, via PR #1), ca69cb9 (carte d'autorisation), a144722 (README + branches). Branches feature/* poussées.

## Rien de testé en exécution
Jarvis n'a jamais été lancé (pas de clé Gradium). EUrouter non testé.

## Prochaines étapes (ordre recommandé)
1. L'utilisateur crée sa clé Gradium -> premier test de bout en bout de Jarvis (dans WSL, sur l'abonnement Claude). Vérifier micro navigateur Windows -> WSL 127.0.0.1:8000.
2. L'utilisateur installe age (`sudo apt install -y age`) et réinstalle sops v3.10.2 depuis GitHub releases (vérif sha256) -> ensuite : générer clé age (~/.config/sops/age/keys.txt), écrire jarvis/.sops.yaml, `sops edit jarvis/secrets.enc.env`.
3. Clé EUrouter -> tester Claude Code via EUrouter ; vérifier que ANTHROPIC_AUTH_TOKEN prend le pas sur la connexion abonnement.
4. Option : protéger main sur GitHub (PR obligatoire).
5. Les équipes écrivent les specs dans data/<feature>/docs/spec.md sur leur branche.
