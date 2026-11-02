> **Note historique.** Ces notes peuvent être dépassées. `CONTRIBUTING.md` et le code font référence.

# Décisions techniques (au 2026-11-01)

| Sujet | Décision | État |
|---|---|---|
| Voix | Gradium (SDK Python), serveur EU `https://eu.api.gradium.ai/api/` | En place : défaut dans jarvis/main.py et explicite dans jarvis/.env.example |
| Agent | Uniquement le harnais Claude Code (pas de Gradbot, pas de LLM conversationnel séparé) | En place |
| Inférence Claude en Europe | Via **EUrouter** : `ANTHROPIC_BASE_URL=https://api.eurouter.ai` (sans /v1) + `ANTHROPIC_AUTH_TOKEN` | Documenté (commenté) dans .env.example, NON testé. Activer les deux ensemble. Facturé au token, hors abonnement Claude. Vérifier page DPA EUrouter (où tournent les modèles Claude). Scaleway écarté : pas d'API format Anthropic, nécessite proxy y-router. |
| Secrets | SOPS + age, fichier `jarvis/secrets.enc.env`, lancement `sops exec-env secrets.enc.env ./start.sh` | NON fait : /usr/local/bin/sops est corrompu (ELF invalide, segfault) et age non installé ; sudo demande un mot de passe -> l'utilisateur doit installer |
| WebFetch | Retiré de AUTO_ALLOWED_TOOLS (agents/claude_code.py) : risque d'exfiltration après injection de prompt | En place |
| Carte d'autorisation | Affiche l'entrée complète de l'outil (main.py envoie data.input pour permission_request ; index.html l'affiche en JSON) | En place, non testé navigateur |

## Clés nécessaires
- GRADIUM_API_KEY : obligatoire (Gradium Studio ; formule XS min pour usage commercial).
- ANTHROPIC_AUTH_TOKEN : seulement pour EUrouter.
- Inutiles : OPENAI_API_KEY, clé Anthropic (Claude Code utilise la connexion `claude` de l'abonnement).

## Limites connues
- Claude Code stocke les conversations en clair dans ~/.claude/projects/ ; SOPS ne couvre pas ça.
- SOPS ne protège pas les données envoyées aux modèles.
- Ne pas mettre de données clients réelles avant EUrouter + SOPS.

## Écarté
- Ancien jarvis/ (OpenAI Realtime, Windows-only, bypassPermissions) : supprimé.
- Jev/Kev (modèles de décision) : non pertinents pour le coeur de Jarvis ; éventuellement pour le rapprochement acquéreurs/mandats plus tard.
