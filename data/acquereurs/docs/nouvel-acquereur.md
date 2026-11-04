# Nouvel acquéreur : documentation de la fonctionnalité

Feature **Acquéreurs**, skill `acquereur`. Rédigé par Sébastien pour l'équipe, à reprendre dans le document technique et la présentation. Les règles métier détaillées sont dans [spec.md](spec.md), proposition à valider par la direction.

## Ce que fait la fonctionnalité

> « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros. »

1. Jarvis dit « Je note, je cherche les biens. » et crée la fiche de l'acquéreur au format commun (`data/schema`).
2. Un script parcourt le **stock de l'agence**, lu dans son flux d'annonces au format **Poliris**, plus les **mandats de l'équipe**, mais seulement une fois **validés** : numéro de mandat attribué par `valider` et saisie « complète ». Un brouillon n'est jamais proposé, car on ne peut proposer un bien qu'avec un mandat signé. Le rapprochement est tolérant : budget à + 5 % avec une alerte, pistes proches jusqu'à + 10 % ou un critère manqué, critères obligatoires ou souhaités.
3. L'agence de démonstration travaille sur **deux secteurs**, le Haut-Rhin et le nord de Lyon. Sans secteur donné, Jarvis cherche sur les deux, le dit, et demande « Plutôt côté Lyon ou côté Haut-Rhin ? ».
4. Une **carte** s'affiche à l'écran : la fiche de l'acquéreur, les biens numérotés avec photo, origine (« Stock agence » ou « Nouveau mandat », et « Mandat du jour » s'il a été validé aujourd'hui) et prix au m².
   - **Secteur lyonnais :** prix du secteur DVF et tendance sur un an (« secteur 3 800 €/m², en hausse de 4 % sur un an, ventes de juillet 2025 à juin 2026 »).
   - **Haut-Rhin :** DVF n'existe pas en Alsace-Moselle. La carte donne le **repère des notaires d'Alsace-Moselle** (« appartements anciens, commune de Mulhouse : 1 160 €/m², en baisse de 4 % sur un an, ventes 2024 »), en précisant son échelle (commune, secteur ou département) et que ce n'est pas un prix du quartier.
5. Après le **« oui, envoie-la »** de l'agent, et seulement après, Jarvis envoie la sélection : en fichier `.eml` par défaut, ou par un vrai envoi Composio (Gmail) ou SMTP, toujours vers une **adresse de test**, jamais vers l'acquéreur.

Elle répond au test surprise du jury : « une maison avec piscine », « un studio près de la gare », « un loft », « un terrain non viabilisé », « une maison près de la frontière suisse »… Tout critère imprévu passe par une recherche dans le texte des annonces.

### Quels mandats sont proposés

Le skill mandat enregistre la fiche à chaque tour de parole, donc un brouillon peut déjà avoir un prix de vente. Le rapprochement ne retient un mandat de `jarvis/workspace/mandats/` (ou `biens/`) que si :

- `feature.numero_mandat` est à l'état `renseigne`, avec une valeur non vide. Ce numéro n'est attribué que par `valider`, le script du skill mandat (Brian), qui refuse un mandat incomplet et produit le PDF définitif ;
- `statut_saisie` vaut `complete`.

Tout autre mandat est ignoré sans bruit. Avec `DEBUG=true` dans `jarvis/.env`, une ligne « mandat ignoré : … » est écrite sur la sortie d'erreur. Les 5 mandats fictifs d'Amine (`data/mandats/docs/exemples/`) n'ont pas encore de numéro : aucun n'est proposé, et c'est voulu.

**Libellé :** « Nouveau mandat ». « Mandat du jour » s'affiche seulement si la fiche porte `feature.valide_le` (date de validation, AAAA-MM-JJ) égale à aujourd'hui. `valider` écrit ce champ dans la fiche, avec `feature.numero_mandat`, `feature.statut_mandat` (« valide ») et `statut_saisie` (« complete ») : c'est en place depuis le 2026-11-04 (confirmé par Brian, vérifié par Amine). `cree_le`, date du premier brouillon, n'est jamais utilisé. Le rapprochement lit la fiche et jamais le registre, qui sert à la numérotation légale et dont le format peut encore bouger.

**Lecture seule :** une fiche validée ne peut plus être modifiée (`valider` refuse si son contenu a changé). Le skill acquéreur ne fait que lire les fiches de mandat, il n'écrit jamais dans `mandats/` ni dans `biens/`.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `jarvis/workspace/.claude/skills/acquereur/SKILL.md` | Le skill : règles de conversation, traduction des phrases en critères |
| `…/scripts/rapprocher.py` | Crée ou met à jour la fiche, rapproche, écrit la carte |
| `…/scripts/envoyer_selection.py` | Envoie la sélection, seulement avec `--confirme` (le « oui » de l'agent) |
| `…/scripts/importer_flux.py` | Importe le stock depuis le flux Poliris (dossier, archive .zip ou URL) |
| `…/scripts/rapprochement.py`, `carte.py`, `poliris.py`, `dvf.py`, `reperes.py`, `envoi.py`, `commun.py` | Modules : règles de rapprochement, carte et mail, lecture Poliris, prix du secteur DVF, repères des notaires, envoi, outils |
| `…/tests/test_rapprochement.py` | 42 tests, sans clé ni réseau |
| `…/tests/fixtures/mandats-amine/` | Copie des 5 mandats fictifs d'Amine (`origin/amine/mandats`), pour tester le filtre des mandats |
| `…/tests/validation_poliris/lancer.ts` | Lance le validateur Poliris d'origine sur le flux |
| `data/acquereurs/docs/spec.md` | Règles métier et sources |
| `data/acquereurs/docs/exemples/` | Acquéreurs fictifs, flux Poliris de démonstration, cache DVF, repères des notaires, outil de génération du flux |

Fichiers du socle modifiés, dans des commits séparés marqués « Socle, à valider » : `jarvis/workspace/.claude/settings.json` (droits des skills et des scripts, garde-fou compatible Windows), `jarvis/fillers.py` (phrases d'attente), `jarvis/main.py` et `jarvis/static/index.html` (affichage des cartes des features), `jarvis/.env.example` (variables ci-dessous, en commentaire).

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
| Mails de sélection (copies .eml et .html) | `jarvis/workspace/acquereurs/envois/` | Non | |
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

### Les repères des notaires, pour le Haut-Rhin

- **Pourquoi :** la notice officielle de DVF exclut le Bas-Rhin, le Haut-Rhin et la Moselle, dont les ventes relèvent du livre foncier. Aucune base ouverte équivalente n'existe.
- **Source :** notaires d'Alsace-Moselle (Conseil interrégional des notaires des cours d'appel de Colmar et de Metz), dossier de presse [« Les marchés immobiliers Alsace-Moselle, mars 2025 »](https://cir-colmar-metz.notaires.fr/storage/file_manager_files/news/alsace-moselle-mars-2025.pdf), publié le 6 mars 2025, sur les ventes du 1er janvier au 31 décembre 2024 (base PERVAL). C'est le dernier dossier publié pour l'Alsace-Moselle au 3 novembre 2026. Les chiffres ont été relevés à la main sur les pages 3 à 7, aucun ne vient d'un site privé.
- **Ce qui est repris :** appartements anciens (prix au m² médian) pour le Haut-Rhin, le secteur de Mulhouse et les communes de Saint-Louis, Mulhouse et Illzach. Maisons anciennes (prix de vente médian, pas au m²) pour le Haut-Rhin, les secteurs de Saint-Louis, Mulhouse et Dannemarie-Altkirch, et les communes de Mulhouse, Wittenheim et Kingersheim. Terrains à bâtir pour le Haut-Rhin. Chaque chiffre a son évolution sur un an.
- **Choix du repère :** la commune si elle est publiée, sinon son secteur, sinon la commune qui donne son nom au secteur (annoncée « commune voisine »), sinon le département. Le rattachement des communes aux secteurs est fait par l'équipe, car le dossier ne publie pas la liste des communes de chaque secteur : à confirmer avec la chambre.
- **Ce que dit Jarvis :** « Repère des notaires pour les appartements anciens de la commune de Mulhouse : autour de 1 200 euros le mètre carré en 2024, en baisse de 4 pour cent sur un an. » La carte précise toujours l'échelle et ajoute « pas un prix du quartier ».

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
# 42 tests, sans clé ni réseau, venv de Jarvis activé
python jarvis/workspace/.claude/skills/acquereur/tests/test_rapprochement.py

# Le validateur Poliris d'origine, hors ligne (Node 22 ou Docker)
git clone --depth 1 https://github.com/fabricevilhon/validateur-poliris /tmp/vp
cp jarvis/workspace/.claude/skills/acquereur/tests/validation_poliris/lancer.ts /tmp/vp/app/utils/
sed -i "s#from './poliris-schema'#from './poliris-schema.ts'#" /tmp/vp/app/utils/validator.ts
node --experimental-strip-types /tmp/vp/app/utils/lancer.ts data/acquereurs/docs/exemples/flux/Annonces.csv
```

Dans Jarvis, après avoir approuvé le dossier une fois (`claude` lancé dans le dépôt, question de confiance acceptée) :

- « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros. » Jarvis répond pour les deux secteurs et demande lequel. « Côté Lyon. »
- « C'est cher pour le quartier ? » Côté Lyon, le prix au m², celui du secteur et la tendance. Côté Haut-Rhin, le repère des notaires.
- « Oui, envoie-la, son mail c'est … » Le mail est préparé, ou part vers l'adresse de test si l'envoi réel est réglé.
- Test surprise : « une maison avec piscine », « un studio près de la gare », « un loft », « un acheteur cherche un terrain non viabilisé ».

## Dépendances

Aucune à l'exécution : bibliothèque standard de Python seulement. Le skill n'a donc pas de `requirements.txt` à ajouter au démarrage, contrairement au skill mandat. Les commandes sont toujours en `python`, jamais `python3` (règle de Brian) : Jarvis tourne dans son venv, lancé par `start.sh` ou `start.bat`, où `python` existe partout. Pillow sert uniquement à l'outil de génération du flux de démonstration (illustrations), déjà passé. Le validateur Poliris demande Node 22, seulement pour le contrôle du flux.
