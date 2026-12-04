# Jarvis immobilier : les chiffres en 2 minutes

Le créneau « chiffres » de la finale : ce que ça coûte, les modèles choisis, ce qui ne marche pas encore. Le prix de vente est dans le business plan. Environ 280 mots, soit 2 minutes à un rythme posé. Entre crochets : ce qui est à l'écran.

---

**0:00 à 0:45 : ce que ça coûte** [Fiche technique, page 4 : le tableau des coûts]

> Combien coûte Jarvis à faire tourner pour une agence ? Deux lignes, pas plus.
> Un : le cerveau, Claude Code, sur l'abonnement Claude Max de l'agence : 108 euros TTC par mois, sans facturation au message. On a pris Max plutôt que Pro pour que Jarvis ne soit jamais bloqué en pleine journée.
> Deux : la voix, Gradium. Il compte en crédits : trois par seconde d'écoute, un par caractère lu. Dicter un mandat, c'est environ 1 500 crédits, moins de 10 centimes. Avec cinq conversations par jour, un agent tient dans la formule XS, à 13 dollars par mois.
> Total : environ 120 euros par mois et par agent. Les données de prix, DVF et notaires, sont gratuites.

**0:45 à 1:20 : les modèles choisis** [Page 2 : le tableau des choix]

> Pour la voix, Gradium, sur son serveur européen. Pour comprendre et agir, Claude Sonnet 5.5, d'Anthropic.
> On a d'abord essayé Haiku, le plus rapide sur le papier. Dans nos essais, il validait un mandat sans redemander confirmation. Pour un document qui engage l'agence, c'est non.
> Sonnet redemande à chaque fois, et il a même répondu plus vite : 3 à 12 secondes par phrase, contre 8 à 20.

**1:20 à 2:00 : ce qui ne marche pas encore** [Page 4 : la liste des limites]

> Ce qui ne marche pas encore, honnêtement.
> Sans casque, Jarvis s'entend parfois lui-même, et on a du mal à lui couper la parole. Le correctif est écrit, mais pas encore dans cette version.
> Certaines étapes restent lentes : le prix du mandat prend une quinzaine de secondes.
> L'envoi réel du mail est coupé pour la démo : il est simulé.
> La suite : brancher Jarvis sur le logiciel de l'agence.

---

## Si le jury pose une question

- **D'où viennent les 1 500 crédits ?** Environ 3 minutes de micro ouvert (540 crédits) et 800 caractères lus par Jarvis (800 crédits).
- **Et si l'agent laisse le micro ouvert ?** Une heure d'écoute coûte 10 800 crédits. Un clic sur l'orbe coupe le micro. Avec deux heures d'écoute par jour, il faut passer à la formule S (43 dollars par mois).
- **Pourquoi pas OpenAI Realtime ?** Gradium est la voix du hackathon. Séparer la voix du cerveau permet de choisir le modèle et de garder la voix en Europe.
- **Où vont les données ?** La voix passe par Gradium, en Europe. Le texte part chez Anthropic, via Claude Code. L'historique reste en clair sur la machine de l'agence.

## Sources des prix (à vérifier le jour J)

- Gradium : formule XS à 13 $ par mois pour 225 000 crédits, S à 43 $ pour 900 000 crédits ; 3 crédits par seconde d'écoute, 1 par caractère lu. Chiffres repris par des guides de gradium.ai, à confirmer sur gradium.ai/pricing.
- Claude Max 5x : 108 € TTC par mois (prix relevé par Brian, choix validé par Muriel le 10/11).
- Modèle : Claude Sonnet 5.5, à forcer avec `JARVIS_MODEL=claude-sonnet-5-5` dans `jarvis/.env` (l'alias `sonnet` donne `claude-sonnet-5` avec Claude Code 2.1.311). `claude-sonnet-5-5` vérifié accepté par Claude Code le 10/11. Les temps mesurés (3 à 12 s par phrase) datent des essais avec l'alias `sonnet`, pas avec 5.5.
