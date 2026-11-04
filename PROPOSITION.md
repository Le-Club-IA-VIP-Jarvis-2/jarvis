# Proposition : les écrans et les documents de Jarvis immobilier

Cette branche, `proposition/ecrans-et-documents`, part de `main`. Elle apporte la fonction Nouvel acquéreur, des cartes à l'écran pour les trois fonctions, les documents PDF et un aperçu du mail avant l'envoi. Elle réunit aussi les corrections trouvées pendant la démonstration en ligne (section 6). Tout est en commits séparés, à relire chacun par son responsable. Toutes les données montrées sont fictives.

L'enchaînement complet a été essayé de bout en bout le 4 novembre : estimation dictée, carte d'estimation, bouton « Préparer le mandat », mandat validé par le circuit d'Amine, puis nouvelle acquéreuse à qui le bien est proposé en « Mandat du jour ».

## 1. Nouvel acquéreur

Une phrase suffit : « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 € ». Jarvis crée la fiche, trouve les biens du stock et des mandats, puis affiche la carte.

![Carte acquéreur](docs/proposition/carte-acquereur.png)

La carte montre la photo du bien (ou un pictogramme), le prix en gros, la ville, les pièces et la surface, les critères respectés en pastilles, un badge « Nouveau mandat », « Mandat du jour » ou « Stock agence », et les pistes proches avec la raison de l'écart. Le classement ne change pas. La carte reste lisible sur un téléphone.

<img src="docs/proposition/carte-acquereur-telephone.png" alt="Carte acquéreur sur téléphone" width="260">

Avant, la même carte ressemblait à ceci :

![Ancienne carte](docs/proposition/avant-carte-acquereur.png)

## 2. L'aperçu du mail, avec un bouton « Envoyer »

« Envoie-lui la sélection » : Jarvis montre d'abord le mail (objet, destinataire, texte, biens et sélection en PDF), puis demande « Je l'envoie ? ». L'agent répond oui, ou touche « Envoyer ». Les deux font exactement le même envoi. En démonstration, rien ne part : le mail est enregistré en .eml, avec le PDF joint.

![Aperçu du mail](docs/proposition/apercu-mail.png)

![Aperçu dans l'interface](docs/proposition/interface-apercu-mail.png)

![Mail enregistré](docs/proposition/mail-enregistre.png)

## 3. Les mandats à l'écran

« Quels mandats aujourd'hui ? » ou « Montre-moi le mandat de monsieur Morel » : numéro, bien, prix, honoraires, net vendeur, statut, date de validation et lien vers le PDF du mandat. C'est un petit skill de lecture seule, `lecture-mandats`. Il ne modifie aucun fichier du skill mandat.

![Carte mandats](docs/proposition/carte-mandats.png)

## 4. La carte d'estimation, proposée à Nicolas et Muriel

Un script à part lit la fiche d'estimation, sans la modifier, et dessine sa carte : le bien, la valeur dite par l'agent avec son prix au m², un repère public du secteur (jamais un avis de valeur), les champs manquants en orange, le statut et la date. Le bouton « Préparer le mandat » lance le skill mandat d'Amine. Le SKILL estimation n'est pas modifié : les 3 lignes à y ajouter sont dans `jarvis/workspace/.claude/skills/estimation-carte/PROPOSITION.md`.

![Carte d'estimation](docs/proposition/carte-estimation.png)

Après la validation du mandat, le bien sort chez le prochain acquéreur :

![Mandat du jour](docs/proposition/mandat-du-jour.png)

## 5. Les documents PDF

La sélection (jointe au mail), la fiche acquéreur imprimable et l'avis de valeur sont rendus par le même moteur que le mandat d'Amine (Jinja2 et xhtml2pdf), sans nouvelle dépendance. Les modèles sont rangés comme celui du mandat : `data/acquereurs/docs/modeles/`, déclarés dans `data/acquereurs/docs/reglages.json`. L'avis de valeur part de `data/estimations/docs/avis-de-valeur.html`, resté intact, avec sa version `avis-de-valeur.html.j2` à côté.

<img src="docs/proposition/pdf-selection.png" alt="PDF de la sélection" width="320"> <img src="docs/proposition/pdf-avis-de-valeur.png" alt="Avis de valeur" width="320">

## 6. Les corrections trouvées pendant la démonstration

Ces corrections viennent de la branche `corrections-fonctionnelles`, essayée en ligne avant la fusion. Chacune a son commit et ses tests.

### Le socle (pour Brian)

- **La voix tient plus de 5 minutes.** Gradium ferme une session d'écoute au bout de 300 secondes. Jarvis ouvre maintenant la suivante un peu avant (270 secondes par défaut, réglable avec `JARVIS_STT_ROTATE_S`), sans perdre de mot au passage. Fichiers : `jarvis/voice.py`, `jarvis/main.py`. Test : `test_voix_session_longue.py`.
- **La démonstration en ligne est possible.** Par défaut, seule la page servie sur la machine peut parler à Jarvis. `JARVIS_ALLOWED_ORIGIN_SUFFIX` autorise en plus une adresse HTTPS précise (par exemple `hackaton.nixavel.ai`) ou tous les sous-domaines d'un nom (`.exemple.fr`). Vide, rien ne change. C'est documenté dans `jarvis/.env.example`. Test : `test_origine_websocket.py`.
- **Claude Code reçoit les droits du projet.** Jarvis lui passe `workspace/.claude/settings.json` avec `--settings`, pour que les droits des skills s'appliquent aussi quand Jarvis tourne comme un service. Fichier : `jarvis/agents/claude_code.py`. Test : `test_reglages_claude.py`.
- **« Reprendre ici ».** Une deuxième page ouverte ne coupe plus en silence celle qui parle. Elle est refusée et propose un bouton « Reprendre ici ». Ce n'est qu'après ce clic que l'ancienne page est fermée, et elle reçoit à son tour le même bouton. Le pont des boutons de carte n'est pas touché. Fichiers : `jarvis/main.py`, `jarvis/static/index.html`. Test : `test_page_unique.py`.
- **Claude Code se relance après un plantage.** Si Claude Code s'arrête en pleine demande, il est relancé tout seul, les phrases d'attente s'arrêtent et Jarvis le dit à l'oral : « j'ai eu un souci technique, peux-tu répéter ? ». Si l'assistant est injoignable, Jarvis le dit aussi au lieu de se taire. Fichiers : `jarvis/agents/claude_code.py`, `jarvis/main.py`. Test : `test_robustesse_agent.py`.
- **Les skills trouvent Python même sans `start.sh`.** Lancé par pm2 ou un service, Jarvis met son propre Python en tête du chemin, sinon la commande `python` des skills n'existe pas sur beaucoup de Linux. Fichier : `jarvis/main.py`. Test : `test_python_des_skills.py`.
- **Un faux serveur Gradium pour les essais.** `jarvis/tests/fake_gradium.py` imite l'écoute et la parole sans consommer de crédit. Il sert aux tests, et à un essai complet avec `GRADIUM_BASE_URL=http://127.0.0.1:<port>/api/`.

### Les acquéreurs

- **Un même client garde une seule fiche.** Avant de créer une fiche, le script cherche une fiche existante par téléphone, puis par mail, puis par nom et prénom (sans tenir compte des majuscules ni des accents). Il la reprend, met à jour les critères et garde les anciens dans `feature.historique_criteres`, sans toucher à l'historique des envois. Jarvis commence alors par « Je retrouve la fiche de monsieur Dupont ». En cas de doute (deux homonymes, un même numéro sous un autre nom), rien n'est écrit et Jarvis pose la question. « Quels biens pour madame Exemple ? » passe aussi par cette recherche (`rapprocher.py --client`). Fichiers : `acquereur/scripts/clients.py`, `rapprocher.py`, le SKILL et la spec. Test : `test_meme_client.py`.
- **Un bien du stock devenu mandat ne sort qu'une fois.** Quand un mandat validé reprend un bien déjà en vente dans le flux de l'agence, la carte, la sélection et le mail ne le montrent qu'une fois, sous le mandat, et la référence d'annonce reste reconnue. Fichiers : `rapprochement.py`, `envoyer_selection.py`. Test : `test_doublons_stock_mandat.py`.

### Le mandat (pour Amine)

Deux correctifs d'Amine, déjà sur la démonstration, entrent avec cette branche : le modèle de mandat sûr pour le PDF avec des tantièmes facultatifs (c976dac), et le lieu de signature pris dans la ville de l'agence (f67fa09). Un troisième commit, « Mandat, à proposer à Amine », corrige le défaut 2 ci-dessous.

## Deux défauts à signaler

1. **Le prix de l'estimation est rangé sous un nom inattendu.** Pendant l'essai, Jarvis a écrit la valeur dans `feature.prix` sous la forme `{"estimation_agent_eur": 175000}`, au lieu d'un nombre ou d'une fourchette. La carte d'estimation le lit quand même. Le skill mandat, lui, ne recopie `feature.prix` que s'il s'agit d'un seul montant : le paragraphe d'estimation peut donc disparaître du mandat. À trancher par Nicolas et Muriel, avec une ligne dans le SKILL estimation (voir `estimation-carte/PROPOSITION.md`).
2. **Le skill mandat annonçait le brouillon « à l'écran », sans carte.** La commande `apercu` écrit le brouillon dans un fichier à côté de la fiche, et rien ne s'affiche. Jarvis pouvait donc dire « c'est à l'écran » devant un écran vide. Corrigé dans le SKILL mandat (deux lignes de texte, aucun code), dans un commit séparé, à proposer à Amine.

## Ce que chacun doit relire

- **Brian, le socle** : les commits « Socle, à proposer à Brian » et les corrections du socle de la section 6. Les cartes peuvent avoir un bouton. Un clic poste un message fixe, la page et le serveur le revérifient, puis Jarvis reçoit une phrase fixe, jamais un texte venu de la carte. Les cartes restent isolées (origine opaque, aucune requête réseau). Le commit ajoute aussi une route `/documents/` pour ouvrir les PDF et quatre droits dans `settings.json`. Fichiers touchés : `jarvis/main.py`, `jarvis/static/index.html` (le pont seulement, ni l'orbe ni le thème), `jarvis/workspace/.claude/settings.json`, et un nouveau test, `jarvis/tests/test_pont_carte.py`. Pour les corrections : `jarvis/voice.py`, `jarvis/agents/claude_code.py`, `jarvis/.env.example` et les tests de `jarvis/tests`.
- **Amine, le mandat** : `mandat.py` n'est pas modifié. Nos PDF l'importent pour son rendu, et la carte mandat lit `mandats/` sans y écrire. Merci de vérifier que cet usage vous convient. Trois changements du skill mandat sont à relire : vos deux correctifs (c976dac, f67fa09), et le commit « Mandat, à proposer à Amine » sur le brouillon annoncé à l'écran (défaut 2).
- **Nicolas et Muriel, l'estimation** : `estimation-carte/PROPOSITION.md`, le script `carte_estimation.py` et `avis-de-valeur.html.j2`. À décider : le format de `feature.prix` (un nombre ou une fourchette, voir le défaut 1), et l'ajout des 3 lignes à votre SKILL.
- **Daniel, le style** : toutes les couleurs, polices, tailles et espacements des cartes sont des variables CSS en tête de `acquereur/scripts/gabarit_carte.py`, avec le commentaire « À reprendre par Daniel ». Les PDF ont le même repère dans leurs modèles. L'apparition des cartes est légère et coupée si l'appareil demande moins d'animations.

## Pour essayer

```
cd jarvis/workspace
python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json
python .claude/skills/acquereur/scripts/rapprocher.py --client "Dupont"
python .claude/skills/acquereur/scripts/envoyer_selection.py acquereurs/<fiche>.json --apercu
python .claude/skills/lecture-mandats/scripts/voir_mandats.py --jour
python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/<fiche>.json --pdf
```

Tests, tous verts après la fusion : `jarvis/tests` (socle, 20, dont 7 pour le pont et 13 pour les corrections), `acquereur/tests` (70 et 1 ignoré, dont 17 pour l'affichage et 12 pour la fiche unique et le dédoublonnage), `mandat` (117).

Essai en texte du 4 novembre sur une instance de test, avec le faux serveur Gradium : la phrase du T3, la carte, l'aperçu du mail, le bouton « Envoyer », « Quels mandats aujourd'hui ? » avec les mandats Morel et Garnier, puis une deuxième demande pour monsieur Dupont, qui reprend sa fiche au lieu d'en créer une autre.
