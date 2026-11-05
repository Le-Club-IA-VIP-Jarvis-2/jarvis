# Proposition : les écrans et les documents de Jarvis immobilier

Cette branche, `proposition/ecrans-et-documents`, part de `main`. Elle apporte la fonction Nouvel acquéreur, des cartes à l'écran pour les trois fonctions, les documents PDF au format de l'agence, un aperçu du mail avant l'envoi, l'orbe de Daniel branchée sur notre socle, et le dossier de l'agence dans l'AI OS. Elle réunit aussi les corrections trouvées pendant la démonstration en ligne (section 8). Tout est en commits séparés, en français, le socle à part des fonctions, à relire chacun par son responsable. Toutes les données montrées sont fictives.

L'enchaînement complet a été essayé le 4 novembre, en texte et sur la démonstration en ligne : nouvelle acquéreuse, carrousel des biens, fiche d'un bien, aperçu du mail, bouton « Envoyer », mandats du jour, carte d'estimation et avis de valeur.

## 1. L'accueil et l'orbe de Daniel

La page s'ouvre sur l'orbe, sans carte : une carte n'apparaît que lorsqu'une demande de la conversation la produit, et « Masquer » la ferme. Le journal des actions de Claude Code est rangé dans un tiroir, fermé par défaut, ouvert par le bouton « Activité ».

![Accueil](docs/proposition/accueil.png)

![Le journal ouvert](docs/proposition/journal-activite.png)

L'orbe de Daniel (branche `Daniel`, c5dd7f3) entre telle quelle : son moteur `static/vendor/ai-orb/living-orb.mjs` n'est pas modifié. Ses 7 états sont branchés sur les vrais événements du socle : repos et écoute selon le micro, parole pendant la voix de Jarvis, réflexion pendant que Claude réfléchit, recherche pendant une lecture ou un script de recherche des skills (rapprochement, lecture des mandats, DVF), travail pendant Write, Edit ou une commande, erreur quand l'agent échoue ou que Claude Code est relancé.

<img src="docs/proposition/orbe-etats.png" alt="Les états de l'orbe" width="520">

Au téléphone (390 et 360 px), la page tient en une colonne, les boutons font 44 px, le champ de saisie reste au-dessus du clavier et une carte s'ouvre en plein écran. Sur ordinateur, la carte prend la hauteur de son contenu et la page défile normalement, sans barre grise.

## 2. Nouvel acquéreur

Une phrase suffit : « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 € ». Jarvis crée la fiche, trouve les biens du stock et des mandats, puis affiche la carte : l'acquéreur sur une ligne compacte (nom, téléphone, compteurs, critères, dépliable au téléphone), puis les biens en carrousel horizontal sur toute la largeur, avec flèches, clavier et compteur « 2 / 6 », et les pistes proches dans une deuxième rangée. Le prix et le titre du bien dominent, le badge dit « Nouveau mandat », « Mandat du jour » ou « Stock agence », et le prix du secteur s'affiche simplement (« Secteur : 3 170 €/m², +9 % sur un an »). Le classement ne change pas.

![Carte acquéreur](docs/proposition/carte-acquereur.png)

Un clic sur un bien ouvre sa fiche complète, dans la carte, avec seulement ce que dit la fiche du bien : photos, prix, lieu et quartier, type, pièces, surface, extérieur, stationnement, étage et ascenseur, DPE, description, prix au m², secteur et référence. « ← Retour à la sélection », Échap ou le retour du téléphone ramènent au même bien.

![Fiche d'un bien](docs/proposition/fiche-bien.png)

<img src="docs/proposition/carte-acquereur-telephone.png" alt="Carte acquéreur sur téléphone" width="260">

Avant, la même carte ressemblait à ceci :

![Ancienne carte](docs/proposition/avant-carte-acquereur.png)

## 3. L'aperçu du mail, avec un bouton « Envoyer »

« Envoie-lui la sélection » : Jarvis montre d'abord le mail (objet, destinataire, biens, texte et sélection en PDF), dans un cadre « En attente de votre accord », puis demande « Je l'envoie ? ». L'agent répond oui, ou touche « Envoyer ». Les deux font exactement le même envoi. Pour la démo du hackathon (`JARVIS_DEMO_ENVOI_SIMULE=true`, réglé ainsi dans `jarvis/.env.example`), l'envoi est simulé : rien ne part, le mail est enregistré en .eml avec le PDF joint, la fiche note l'envoi (`simule: true`), Jarvis dit « C'est envoyé à monsieur Dupont » et la carte affiche « Envoyé à 20 h 41 » avec un lien « Voir le mail ». Sans ce réglage, Jarvis dit honnêtement que le mail est enregistré sans partir.

![Aperçu du mail](docs/proposition/apercu-mail.png)

![Aperçu dans l'interface](docs/proposition/interface-apercu-mail.png)

## 4. Les mandats et l'estimation à l'écran

« Quels mandats aujourd'hui ? » ou « Montre-moi le mandat de monsieur Morel » : numéro, bien, prix, honoraires, net vendeur, statut, date de validation et lien vers le PDF. C'est un petit skill de lecture, `lecture-mandats`, qui ne modifie aucun fichier du skill mandat.

![Carte mandats](docs/proposition/carte-mandats.png)

La carte d'estimation, proposée à Nicolas et Muriel, montre le bien, la valeur dite par l'agent avec son prix au m², le prix du secteur, les champs manquants en orange, le statut et la date. Le bouton « Préparer le mandat » lance le skill mandat d'Amine. Le SKILL estimation n'est pas modifié : les 3 lignes à y ajouter sont dans `jarvis/workspace/.claude/skills/estimation-carte/PROPOSITION.md`.

![Carte d'estimation](docs/proposition/carte-estimation.png)

Après la validation du mandat, le bien sort chez le prochain acquéreur en « Mandat du jour » :

![Mandat du jour](docs/proposition/mandat-du-jour.png)

## 5. Les documents PDF, au format de l'agence

Les PDF ont été comparés page à page avec les documents de l'agence (`data/mandats/docs/Mandat simple de vente - exemple anonymise.pdf` et `data/estimations/docs/Fiche d'estimation v2.pdf`).

- **Le mandat** (commit « Mandat, à proposer à Amine »). Le texte et l'ordre des sections étaient déjà fidèles. Seule la présentation change : une couverture à l'identité de l'agence, une ligne d'en-tête et un pied de page avec la marque et « Page n sur N », un corps sans empattement, les titres en bandeau gris et texte bleu, les intertitres bleus soulignés, le titre « Mandat de vente sans exclusivité N° » sur une ligne, les clauses d'indemnité encadrées et des cadres de signature. L'agence reste l'agence fictive d'`agence.json` : ni le logo ni les pages commerciales du réseau d'origine ne sont repris, et le tableau cadastral reste hors de la première version (spec du mandat, décision 5).

![Mandat : référence, avant, après](docs/proposition/pdf-mandat-comparaison.png)

- **L'avis de valeur** reprend la fiche de l'agence : en-tête « Avis de valeur » avec l'adresse, bandeaux marine, Propriétaire (Nom, Tél., E-mail, Rendu Mail ou RDV, Projet, Sources, Qualification, Historique), deux colonnes (Le bien, Aspect financier, Qualité et état, Annexes, Environnement, Surfaces pièce par pièce), Commentaires + et -, et une page 2 de notes. Le choix retenu est en gras souligné, comme une option entourée. Seul ajout : la valeur dite par l'agent, jamais calculée.

![Avis de valeur : référence, avant, après](docs/proposition/pdf-avis-de-valeur-comparaison.png)

- **La sélection** jointe au mail et la fiche acquéreur imprimable sont rendues par le même moteur que le mandat d'Amine (Jinja2 et xhtml2pdf), sans nouvelle dépendance. Leurs modèles sont rangés dans `data/acquereurs/docs/modeles/`.

<img src="docs/proposition/pdf-selection.png" alt="PDF de la sélection" width="320">

## 6. Le dossier de l'agence dans l'AI OS

Chaque document produit par les trois fonctions (fiches, PDF de mandat, d'avis de valeur et de sélection, mails .eml) est aussi rangé dans `data/agence/<année>/<type>/`, avec un index lisible (`index.md`) et un `index.json`. Le dossier de travail de Jarvis, `jarvis/workspace/`, reste la source : rien n'y est déplacé. Un fait utile par client est noté dans `memory/clients.md`, au format de la mémoire de l'AI OS, par exemple « 04/11 Mme Sophie Bernard cherche : appartement, 3 pièces et plus, jusqu'à 250 000 €, balcon ». Il aide à retrouver un client (« Quels biens pour madame Bernard ? »).

- C'est le skill `agence` du socle (`jarvis/workspace/.claude/skills/agence/`), appelé à la fin des scripts des fonctions. Une erreur de rangement ne fait jamais échouer la fonction.
- Dans `settings.json`, `data/agence/` est le seul dossier ajouté en écriture (`Edit(../../data/agence/**)`), sans `.env`.
- `data/agence/` (sauf son README et `.gitkeep`) et `memory/clients.md` sont ignorés par git : aucune donnée client n'est versionnée.
- Tests : `jarvis/tests/test_agence.py` et `acquereur/tests/test_agence_acquereur.py`. Documentation : `data/agence/README.md`.

## 7. Le design des cartes

Les cartes reprennent l'univers de l'orbe de Daniel (nuit, cyan, violet, halo) par des variables CSS en tête de `acquereur/scripts/gabarit_carte.py`, avec le commentaire « À reprendre par Daniel ». Le texte fait 17 px, les titres 32 px, les prix 36 px, pour une lecture à distance en vidéo 1080p. Les espacements suivent une seule échelle (4 à 48 px). Les badges et pastilles sont fins, et « En attente de votre accord » a un point ambré qui respire. Les cartes apparaissent en douceur, sans animation si l'appareil demande moins de mouvement.

## 8. Les corrections trouvées pendant la démonstration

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

- **Brian, le socle** : les commits « Socle, à proposer à Brian ».
  - Le pont des boutons de carte : un clic poste un message fixe, la page et le serveur le revérifient, puis Jarvis reçoit une phrase fixe, jamais un texte venu de la carte. Les cartes restent isolées (origine opaque, aucune requête réseau). Une carte peut aussi dire sa hauteur (un nombre borné).
  - L'accueil sans carte rejouée, le journal en tiroir et la vue téléphone : `jarvis/main.py`, `jarvis/static/index.html` (branchement seulement), `static/cartes.js`, `static/cartes.css`, `static/page.js` et `static/page.css`. Les cartes et le pont sont déjà isolés dans `cartes.js` et `cartes.css`, pour la PR de découpage d'`index.html`.
  - Le dossier de l'agence et la mémoire (skill `agence`), et le seul droit d'écriture ajouté dans `settings.json`.
  - Les corrections de la section 8 : `jarvis/voice.py`, `jarvis/agents/claude_code.py`, `jarvis/.env.example` et les tests de `jarvis/tests`.
- **Daniel, l'orbe et le style** : la fusion de ta branche `Daniel` (c5dd7f3). `living-orb.mjs`, `audio-worklet.js`, ton thème et tes guides sont intacts. Seul le branchement des états est adapté dans `index.html` (`toolPhase`) et `main.py` (`phase_orbe`). Les README et `.env.example` de l'équipe restent sur Claude par défaut, ta bascule sur Codex étant une configuration locale. Les variables CSS des cartes sont en tête de `acquereur/scripts/gabarit_carte.py`, avec le commentaire « À reprendre par Daniel ».
- **Amine, le mandat** : `mandat.py` n'est pas modifié. Nos PDF l'importent pour son rendu, et les cartes lisent `mandats/` sans y écrire. Quatre changements sont à relire : tes deux correctifs (c976dac, f67fa09), le brouillon annoncé à l'écran (défaut 2) et la mise en page du mandat de l'agence (section 5). Une ligne « TODO » de ton SKILL (droits partagés) est restée telle quelle.
- **Nicolas et Muriel, l'estimation** : `estimation-carte/PROPOSITION.md`, `carte_estimation.py` et `avis-de-valeur.html.j2`, au format de la fiche de l'agence. À décider : le format de `feature.prix` (défaut 1) et l'ajout des 3 lignes à votre SKILL.
- **Muriel et Cindy, pour le tournage** : les mandats fictifs Morel et Garnier, et l'estimation fictive complète `data/estimations/docs/exemples/estimation-morel-complete.json`.

## Pour essayer

```
cd jarvis
./start.sh                      # Windows : start.bat, puis http://127.0.0.1:8000
```

Sans clé Gradium, écris à Jarvis dans le champ du bas. En ligne de commande, depuis `jarvis/workspace` :

```
python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json
python .claude/skills/acquereur/scripts/rapprocher.py --client "Dupont"
python .claude/skills/acquereur/scripts/envoyer_selection.py acquereurs/<fiche>.json --apercu
python .claude/skills/lecture-mandats/scripts/voir_mandats.py --jour
python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/<fiche>.json --pdf
python .claude/skills/agence/scripts/agence.py ranger
```

Tests, tous verts : `jarvis/tests` (socle, 30), `acquereur/tests` (73 et 1 ignoré), `mandat` (117).

Essais du 4 novembre : en texte sur une instance de test, puis sur la démonstration en ligne. La phrase du T3, le carrousel et la fiche d'un bien, l'aperçu du mail et le bouton « Envoyer », « Quels mandats aujourd'hui ? » avec les mandats Morel et Garnier, la carte d'estimation et son avis de valeur, une deuxième demande pour un même client qui reprend sa fiche, et Claude Code arrêté en pleine demande puis relancé.
