# Nouvel acquéreur : documentation de la fonctionnalité

Feature **Acquéreurs**, skill `acquereur`. Rédigé par Sébastien pour l'équipe, à reprendre dans le document technique et la présentation. Les règles métier détaillées sont dans [spec.md](spec.md), proposition à valider par la direction.

## Ce que fait la fonctionnalité

> « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros. »

### Le parcours vocal

1. Jarvis dit « Je note, je cherche les biens. » et range les critères dans une fiche d'acquéreur au format commun (`data/schema`).
2. Le script `rapprocher.py` parcourt le **stock de l'agence**, lu dans son flux d'annonces au format **Poliris**, et les **mandats validés de l'équipe**. Le rapprochement est tolérant : budget à + 5 % avec une alerte, pistes proches jusqu'à + 10 % ou un critère manqué, critères obligatoires ou souhaités. C'est toujours le script qui choisit et classe les biens, jamais le modèle.
3. L'agence de démonstration travaille sur **deux secteurs**, le Haut-Rhin et le nord de Lyon. Sans secteur donné, Jarvis cherche sur les deux, le dit, et demande « Plutôt côté Lyon ou côté Haut-Rhin ? ».
4. La **carte** s'affiche à l'écran (voir plus bas), et Jarvis résume en deux ou trois phrases le premier bien et le prix du secteur.
5. « Envoie-lui la sélection » : Jarvis montre d'abord l'**aperçu du mail**, puis demande « Je l'envoie ? ». Il n'envoie qu'après le « oui » de l'agent ou le bouton « Envoyer » de la carte.

Elle répond au test surprise du jury : « une maison avec piscine », « un studio près de la gare », « un loft », « un terrain non viabilisé », « une maison près de la frontière suisse »… Tout critère imprévu passe par une recherche dans le texte des annonces.

### Un même client, une seule fiche

Avant de créer une fiche, `rapprocher.py` cherche une fiche existante par téléphone, puis par mail, puis par nom et prénom (sans tenir compte des majuscules ni des accents). Il la reprend, met à jour les critères, garde les anciens dans `feature.historique_criteres` et ne touche pas à l'historique des envois. Jarvis commence alors par « Je retrouve la fiche de monsieur Dupont ». En cas de doute (deux homonymes, un même numéro sous un autre nom), rien n'est écrit et Jarvis pose la question. « Quels biens pour madame Exemple ? » passe aussi par cette recherche : `rapprocher.py --client "Exemple"` (un nom, un téléphone ou un mail).

### La carte

- **L'acquéreur sur une ligne compacte** : nom, téléphone, nombre de biens et de pistes, état de l'envoi, puis les critères en pastilles sur une ligne. Au téléphone, l'en-tête replié tient sur une ligne et « Détails » le déplie.
- **Les biens en carrousel** sur toute la largeur, avec flèches, clavier et compteur « 2 / 6 », puis les pistes proches dans une deuxième rangée, avec la raison de l'écart. Le prix et le titre du bien dominent, avec la photo, le lieu, les atouts en pastilles et un badge « Stock agence », « Nouveau mandat » ou « Mandat du jour ».
- **La fiche d'un bien** : un clic ou un toucher sur un bien l'ouvre dans la carte, avec seulement ce que dit sa fiche (photos, prix, lieu et quartier, type, pièces, surface, extérieur, stationnement, étage et ascenseur, DPE, description, prix au m², prix du secteur, référence). « ← Retour à la sélection », Échap ou le retour du téléphone ramènent au même bien.

Les couleurs, tailles et espacements sont des variables CSS en tête de `scripts/gabarit_carte.py`. La carte est une page isolée, sans ressource externe ni requête réseau.

### L'aperçu du mail et l'envoi

`envoyer_selection.py --apercu` dessine la carte du mail : objet, destinataire, biens, texte et sélection en PDF, dans un cadre « En attente de votre accord », avec les boutons « Envoyer » et « Modifier ». Le « oui » et le bouton « Envoyer » font exactement le même envoi, `envoyer_selection.py --confirme`, avec les biens de l'aperçu. Dans tous les cas, une copie `.eml` (PDF joint) et `.html` est gardée dans `jarvis/workspace/acquereurs/envois/`.

- **Démo du hackathon** (`JARVIS_DEMO_ENVOI_SIMULE=true`, réglé ainsi dans `jarvis/.env.example`) : l'envoi est simulé. Rien ne part, la fiche note l'envoi comme fait (`simule: true`), Jarvis dit « C'est envoyé à monsieur Dupont » et la carte affiche « Envoyé à 20 h 41 » avec un lien « Voir le mail », qui déplie le mail tel que le client le reçoit.
- **Sans ce réglage** (`JARVIS_ENVOI=fichier`, le défaut du code) : rien ne part et Jarvis dit honnêtement que le mail est enregistré.
- **Vrai envoi** (`JARVIS_ENVOI=composio` ou `smtp`), désactivé par défaut : toujours vers `JARVIS_ENVOI_DESTINATAIRE_TEST`, jamais vers l'acquéreur, avec un sujet « [TEST Jarvis] ». En cas d'échec, le mail reste en fichier et Jarvis le dit.

### Les PDF

La sélection jointe au mail et la fiche acquéreur imprimable (« imprime sa fiche », `fiche_pdf.py`) sont rendues par le même moteur que le mandat d'Amine (Jinja2 et xhtml2pdf, `scripts/documents_pdf.py`). Les modèles sont dans `data/acquereurs/docs/modeles/` (`selection.html.j2`, `fiche-acquereur.html.j2` et leur style commun `_style.html.j2`), déclarés dans `data/acquereurs/docs/reglages.json`. Les PDF vont dans `jarvis/workspace/acquereurs/documents/`.

### Le dossier de l'agence et la mémoire

À la fin de `rapprocher.py` et de `envoyer_selection.py`, le skill `agence` du socle recopie la fiche, la sélection en PDF et le `.eml` dans `data/agence/<année>/<type>/`, avec un index lisible (`data/agence/index.md`), et note un fait par client dans `memory/clients.md`, par exemple « 04/11 Mme Sophie Bernard cherche : appartement, 3 pièces et plus, jusqu'à 250 000 €, balcon ». Rien de tout cela n'est versionné. Voir `data/agence/README.md`.

### Quels mandats sont proposés

Le skill mandat enregistre la fiche à chaque tour de parole, donc un brouillon peut déjà avoir un prix de vente. Le rapprochement ne retient un mandat de `jarvis/workspace/mandats/` (ou `biens/`) que si :

- `feature.numero_mandat` est à l'état `renseigne`, avec une valeur non vide. Ce numéro n'est attribué que par `valider`, le script du skill mandat, qui refuse un mandat incomplet et produit le PDF définitif.
- `statut_saisie` vaut `complete`.

Tout autre mandat est ignoré sans bruit. Avec `DEBUG=true` dans `jarvis/.env`, une ligne « mandat ignoré : … » est écrite sur la sortie d'erreur.

**Libellé :** « Nouveau mandat ». « Mandat du jour » s'affiche seulement si la fiche porte `feature.valide_le` égale à aujourd'hui, champ écrit par `valider` avec le numéro et le statut. Le rapprochement lit la fiche, jamais le registre.

**Un bien du stock devenu mandat ne sort qu'une fois.** Quand un mandat validé reprend un bien déjà en vente dans le flux de l'agence (même référence d'annonce), la carte, la sélection et le mail ne le montrent qu'une fois, sous le mandat, et la référence d'annonce reste reconnue.

**Lecture seule :** le skill acquéreur ne fait que lire les fiches de mandat, il n'écrit jamais dans `mandats/` ni dans `biens/`. « Quels mandats aujourd'hui ? » passe par un autre petit skill de lecture, `lecture-mandats`.

### Le prix du secteur

Pour chaque bien, la carte donne son prix au m² et celui du secteur, simplement : « Secteur : 3 170 €/m², +9 % sur un an », avec la source en petit sur une ligne. À l'oral : « Il est à 3 200 euros le mètre carré, et le secteur se vend autour de 3 200, en hausse de 9 pour cent sur un an. » Côté Lyon, c'est la médiane DVF. Dans le Haut-Rhin, ce sont les chiffres des notaires d'Alsace-Moselle (détails plus bas). Jarvis ne qualifie jamais un bien de bonne ou de mauvaise affaire et ne cite jamais une vente précise.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `jarvis/workspace/.claude/skills/acquereur/SKILL.md` | Le skill : règles de conversation, traduction des phrases en critères |
| `…/scripts/rapprocher.py` | Crée ou reprend la fiche, rapproche, écrit la carte |
| `…/scripts/envoyer_selection.py` | Aperçu du mail (`--apercu`), puis envoi seulement avec `--confirme` (le « oui » de l'agent) |
| `…/scripts/fiche_pdf.py` | La fiche acquéreur imprimable, en PDF |
| `…/scripts/importer_flux.py` | Importe le stock depuis le flux Poliris (dossier, archive .zip ou URL) |
| `…/scripts/rapprochement.py`, `clients.py` | Règles de rapprochement, reprise d'un même client |
| `…/scripts/carte.py`, `carte_mail.py`, `gabarit_carte.py` | La carte acquéreur, la carte du mail, le gabarit commun des cartes |
| `…/scripts/documents_pdf.py` | Rendu des PDF avec les modèles de `data/acquereurs/docs/modeles/` |
| `…/scripts/poliris.py`, `dvf.py`, `reperes.py`, `envoi.py`, `commun.py` | Lecture Poliris, prix du secteur DVF, chiffres des notaires, envoi, outils |
| `…/tests/` | 74 tests, sans clé ni réseau (voir « Tester ») |
| `…/tests/fixtures/mandats-amine/` | Copie des 5 mandats fictifs d'Amine, pour tester le filtre des mandats |
| `…/tests/validation_poliris/lancer.ts` | Lance le validateur Poliris d'origine sur le flux |
| `data/acquereurs/docs/spec.md` | Règles métier et sources |
| `data/acquereurs/docs/modeles/`, `reglages.json` | Modèles des PDF et leur déclaration |
| `data/acquereurs/docs/exemples/` | Acquéreurs fictifs, flux Poliris de démonstration, cache DVF, chiffres des notaires, outil de génération du flux |

Fichiers du socle modifiés, dans des commits séparés marqués « Socle » : `jarvis/workspace/.claude/settings.json` (droits des skills et des scripts, garde-fou compatible Windows), `jarvis/fillers.py` (phrases d'attente), `jarvis/main.py` et `jarvis/static/` (cartes, pont des boutons, page), `jarvis/.env.example` (variables ci-dessous).

## Les données, et où elles sont

| Donnée | Emplacement | Versionné dans Git ? | Poids |
|---|---|---|---|
| Flux Poliris de démonstration : `Annonces.csv` (105 annonces, 334 colonnes, version 4.11), `Config.txt`, `Photos.cfg`, 105 illustrations | `data/acquereurs/docs/exemples/flux/` | Oui | 1,3 Mo |
| Outil qui génère ce flux | `data/acquereurs/docs/exemples/flux/generer_flux_demo.py` | Oui | |
| Cache DVF de démonstration (médianes et tendances, 7 communes lyonnaises) | `data/acquereurs/docs/exemples/dvf-cache.json` | Oui | 16,5 Ko |
| Repères des notaires d'Alsace-Moselle pour le Haut-Rhin (ventes 2024), avec source et URL | `data/acquereurs/docs/exemples/reperes-notaires-haut-rhin.json` | Oui | 3 Ko |
| Acquéreurs fictifs d'exemple | `data/acquereurs/docs/exemples/acquereur-0*.json` | Oui | |
| Stock importé (une fiche au format commun par annonce, et les photos) | `jarvis/workspace/acquereurs/stock/` | Non, recréé à chaque import | |
| Fiches des acquéreurs créées par Jarvis | `jarvis/workspace/acquereurs/AAAA-MM-JJ-NN.json` | Non | |
| Cartes affichées | `jarvis/workspace/acquereurs/cartes/` | Non | |
| Mails de sélection (copies .eml avec le PDF, et .html) | `jarvis/workspace/acquereurs/envois/` | Non | |
| Sélections et fiches en PDF | `jarvis/workspace/acquereurs/documents/` | Non | |
| Copies rangées et index de l'agence, fait par client | `data/agence/`, `memory/clients.md` | Non | |
| Cache DVF du poste (communes calculées en plus) | `jarvis/workspace/acquereurs/cache/dvf.json` | Non | |

Tout `jarvis/workspace/` est ignoré par Git sauf `.claude/` (voir `jarvis/.gitignore`). Le stock, les fiches et les envois restent donc sur le poste.

### Le flux Poliris

Format CSV de diffusion des logiciels d'agence vers les portails : une annonce par ligne, champs entre guillemets séparés par `!#`, repérés par leur rang. **Une seule agence fictive, deux identifiants d'agence** (rang 1 : `demo-hautrhin` et `demo-lyon`), comme le prévoit la spécification pour les envois groupés. 52 biens dans le Haut-Rhin (Saint-Louis, Huningue, Village-Neuf, Hégenheim, Blotzheim, Bartenheim, Sierentz, Kembs, Mulhouse, Riedisheim, Rixheim, Illzach, Kingersheim, Wittenheim, Altkirch) et 53 dans le secteur lyonnais (Caluire-et-Cuire, Lyon 4e et 6e, Rillieux-la-Pape, Sathonay-Camp, Sathonay-Village, Fontaines-sur-Saône) : studios, T2 à T5, maisons, maisons de ville, villas haut de gamme, terrains viabilisés et non viabilisés, loft, corps de ferme, immeuble de rapport, duplex, DPE de A à G.

- **Validation :** le flux passe le validateur [fabricevilhon/validateur-poliris](https://github.com/fabricevilhon/validateur-poliris) (son code `app/utils/validator.ts`, lancé hors ligne) avec **0 erreur et 0 avertissement**. Commande dans la section « Tester ».
- **Prix, secteur lyonnais :** chaque prix suit la médiane DVF de sa commune et de sa taille, à plus ou moins 12 %.
- **Prix, Haut-Rhin :** ils suivent les repères des notaires. Les appartements sont à plus ou moins 13 % du prix au m² du repère, et les maisons courantes (140 m² au plus) à plus ou moins 25 % du prix de vente médian. Les grandes maisons et les biens atypiques (villas, corps de ferme) sont hors du profil médian, à proportion de leur surface. Les tests le vérifient.
- **Latitude et longitude :** rangs 298 et 299, conformes au format, au centre approximatif d'un quartier réel, jamais une adresse. Jarvis ne s'en sert pas aujourd'hui.
- **Brancher un vrai stock :** `JARVIS_FLUX_ANNONCES=/chemin/export.zip` (ou un dossier, ou une URL), puis « mets à jour le stock ». Rien d'autre ne change.

### DVF, le prix du secteur lyonnais

- **Source :** « Demandes de valeurs foncières géolocalisées », DGFiP et Etalab, data.gouv.fr, Licence Ouverte 2.0. La livraison d'octobre 2026 va jusqu'au **30 juin 2026** (premier semestre 2026 compris), en fichiers nationaux annuels.
- **Méthode :** médiane du prix au m² des ventes d'un seul logement, sur les 36 derniers mois (juillet 2023 à juin 2026), par commune (arrondissement à Lyon), type de bien et nombre de pièces. Tendance : les 12 derniers mois contre les 12 précédents, publiée seulement avec au moins 30 ventes de chaque côté. Sinon, la carte écrit « pas assez de ventes récentes pour une tendance ».
- **Poids :** pour construire le cache, 4 fichiers nationaux lus en flux, **392,7 Mo** téléchargés (2023 : 117,4 Mo, 2024 : 107,4 Mo, 2025 : 116,3 Mo, 2026 S1 : 51,7 Mo), 106 secondes et 52 Mo de mémoire. Rien n'est écrit sur le disque, ni ligne ni adresse : seules les médianes sont gardées, soit **16,5 Ko** pour 7 communes (6 026 ventes retenues). Une commune absente du cache est calculée en arrière-plan à partir des fichiers par commune, de 55 Ko à 1,7 Mo par commune, archivés jusqu'à fin 2025.
- **Fluidité :** la recherche lit seulement le cache, en quelques millisecondes. Elle ne touche jamais au réseau.

### Les chiffres des notaires, pour le Haut-Rhin

- **Pourquoi :** la notice officielle de DVF exclut le Bas-Rhin, le Haut-Rhin et la Moselle, dont les ventes relèvent du livre foncier. Aucune base ouverte équivalente n'existe.
- **Source :** notaires d'Alsace-Moselle (Conseil interrégional des notaires des cours d'appel de Colmar et de Metz), dossier de presse [« Les marchés immobiliers Alsace-Moselle, mars 2025 »](https://cir-colmar-metz.notaires.fr/storage/file_manager_files/news/alsace-moselle-mars-2025.pdf), publié le 6 mars 2025, sur les ventes du 1er janvier au 31 décembre 2024 (base PERVAL). C'est le dernier dossier publié pour l'Alsace-Moselle au 3 novembre 2026. Les chiffres ont été relevés à la main sur les pages 3 à 7, aucun ne vient d'un site privé.
- **Ce qui est repris :** appartements anciens (prix au m² médian) pour le Haut-Rhin, le secteur de Mulhouse et les communes de Saint-Louis, Mulhouse et Illzach. Maisons anciennes (prix de vente médian, pas au m²) pour le Haut-Rhin, les secteurs de Saint-Louis, Mulhouse et Dannemarie-Altkirch, et les communes de Mulhouse, Wittenheim et Kingersheim. Terrains à bâtir pour le Haut-Rhin. Chaque chiffre a son évolution sur un an.
- **Choix du repère :** la commune si elle est publiée, sinon son secteur, sinon la commune qui donne son nom au secteur (annoncée « commune voisine »), sinon le département. Le rattachement des communes aux secteurs est fait par l'équipe, car le dossier ne publie pas la liste des communes de chaque secteur : à confirmer avec la chambre.
- **Ce que dit Jarvis :** « Le secteur se vend autour de 1 200 euros le mètre carré, en baisse de 4 pour cent sur un an. » La carte affiche « Secteur : 1 160 €/m², -4 % sur un an », avec « notaires d'Alsace-Moselle, ventes 2024 » en petit.

## Les variables du .env

Toutes facultatives. Elles vont dans `jarvis/.env` (modèle en commentaire dans `jarvis/.env.example`).

| Variable | Défaut | Rôle |
|---|---|---|
| `JARVIS_FLUX_ANNONCES` | le flux de démonstration | Dossier, archive .zip ou URL du flux Poliris de l'agence |
| `JARVIS_HORS_LIGNE` | vide | `1` : aucun accès réseau (prix DVF depuis le cache, aucun calcul en arrière-plan) |
| `JARVIS_DEMO_ENVOI_SIMULE` | `true` dans `.env.example` | Démo du hackathon : en mode `fichier`, l'envoi est simulé. Le `.eml` et son PDF sont enregistrés, rien ne part, l'envoi est noté comme fait (`simule: true`) et Jarvis dit « C'est envoyé à monsieur Dupont » |
| `JARVIS_ENVOI` | `fichier` | `fichier`, `composio` ou `smtp` |
| `JARVIS_ENVOI_DESTINATAIRE_TEST` | vide | **Obligatoire pour un vrai envoi.** Tout mail part vers cette adresse, jamais vers l'acquéreur |
| `COMPOSIO_API_KEY` | vide | Clé du projet Composio (mode `composio`) |
| `JARVIS_COMPOSIO_USER_ID` | vide | L'utilisateur Composio qui a connecté son Gmail |
| `JARVIS_COMPOSIO_COMPTE` | vide | Facultatif : l'identifiant du compte connecté (connected_account_id) |
| `JARVIS_SMTP_HOTE`, `JARVIS_SMTP_PORT`, `JARVIS_SMTP_UTILISATEUR`, `JARVIS_SMTP_MOT_DE_PASSE`, `JARVIS_SMTP_EXPEDITEUR` | vide, port 587 | Mode `smtp` : n'importe quelle messagerie |

### Activer le vrai envoi par Composio (recommandé au lancement du hackathon)

L'envoi réel est **désactivé par défaut** et ne part jamais sans le « oui » de l'agent. Pour l'activer :

1. Une personne de l'équipe crée un compte sur composio.dev, puis un projet. Elle y récupère la **clé API du projet**. Nixavel ne fournit aucune clé.
2. Dans Composio, elle connecte le **Gmail de l'agence de démonstration** (une boîte de test, jamais une boîte de client) par la fenêtre OAuth de la boîte à outils Gmail. Elle note l'identifiant d'utilisateur choisi (`user_id`).
3. Dans `jarvis/.env` : `JARVIS_ENVOI=composio`, `COMPOSIO_API_KEY=…`, `JARVIS_COMPOSIO_USER_ID=…`, `JARVIS_ENVOI_DESTINATAIRE_TEST=adresse-de-test@…`.
4. Relancer Jarvis. Le script appelle `POST https://backend.composio.dev/api/v3.1/tools/execute/GMAIL_SEND_EMAIL` (en-tête `x-api-key`, arguments `recipient_email`, `subject`, `body`, `is_html`). Le sujet commence par « [TEST Jarvis] » et le mail rappelle le destinataire prévu.

En cas d'échec (clé refusée, réseau), le mail reste en fichier et Jarvis le dit. Le fichier `jarvis/mcp.json` du socle reste vide : l'envoi passe par un script, ce qui évite une autorisation MCP de plus.

## Tester

```bash
# 74 tests (73 passent, 1 est ignoré sans les bibliothèques PDF), sans clé ni réseau, venv de Jarvis activé
cd jarvis/workspace/.claude/skills
python -m pytest -q acquereur/tests
```

| Fichier | Tests | Ce qu'il vérifie |
|---|---|---|
| `test_rapprochement.py` | 42 | Rapprochement, secteurs, prix du secteur, flux Poliris, envoi Composio et SMTP simulés |
| `test_affichage.py` | 17 | Carte et carrousel, fiche d'un bien, aperçu du mail, PDF, carte des mandats et de l'estimation |
| `test_meme_client.py` | 7 | Reprise d'une fiche par téléphone, mail ou nom, et les cas de doute |
| `test_doublons_stock_mandat.py` | 5 | Un bien du stock devenu mandat ne sort qu'une fois |
| `test_envoi_simule.py` | 2 | L'envoi simulé de la démo, et le défaut sans réglage |
| `test_agence_acquereur.py` | 1 | Le rangement dans le dossier de l'agence et le fait du client |

Le validateur Poliris d'origine, hors ligne (Node 22 ou Docker) :

```bash
git clone --depth 1 https://github.com/fabricevilhon/validateur-poliris /tmp/vp
cp jarvis/workspace/.claude/skills/acquereur/tests/validation_poliris/lancer.ts /tmp/vp/app/utils/
sed -i "s#from './poliris-schema'#from './poliris-schema.ts'#" /tmp/vp/app/utils/validator.ts
node --experimental-strip-types /tmp/vp/app/utils/lancer.ts data/acquereurs/docs/exemples/flux/Annonces.csv
```

Dans Jarvis (à la voix, ou par écrit dans le champ du bas) :

- « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros. » Jarvis répond pour les deux secteurs et demande lequel. « Côté Lyon. »
- Un clic sur un bien de la carte ouvre sa fiche, « ← Retour à la sélection » y ramène.
- « C'est cher pour le quartier ? » Le prix au m², celui du secteur et la tendance.
- « Envoie-lui la sélection. » L'aperçu du mail, puis « oui » ou le bouton « Envoyer ».
- « Quels biens pour monsieur Dupont ? » Jarvis retrouve sa fiche.
- Test surprise : « une maison avec piscine », « un studio près de la gare », « un loft », « un acheteur cherche un terrain non viabilisé ».

## Dépendances

Pour le rapprochement, la carte et l'envoi : bibliothèque standard de Python seulement. Les PDF utilisent les bibliothèques du skill mandat (Jinja2, xhtml2pdf), déjà dans `jarvis/requirements.txt` : rien à ajouter. Les commandes sont toujours en `python`, jamais `python3` (règle de Brian) : Jarvis tourne dans son venv, lancé par `start.sh` ou `start.bat`, où `python` existe partout. Pillow sert uniquement à l'outil de génération du flux de démonstration (illustrations), déjà passé. Le validateur Poliris demande Node 22, seulement pour le contrôle du flux.
