# Nouvel acquéreur avec Jarvis : spécification

**État : proposition à valider par la direction.** Rédigée par Sébastien, mise à jour le 3 novembre 2026 (stock en flux Poliris sur deux secteurs, prix et tendance DVF, repères des notaires dans le Haut-Rhin, envoi réel désactivé par défaut). La documentation pour l'équipe est dans [nouvel-acquereur.md](nouvel-acquereur.md). Le skill `jarvis/workspace/.claude/skills/acquereur/` l'applique déjà, pour la démo du hackathon, sur des données fictives. Les tolérances et la liste des champs obligatoires ci-dessous sont des propositions, pas des règles de l'agence.

## 1. Le besoin

> **Agent :** « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros. »
> **Jarvis :** « Je note, je cherche les biens. J'ai trouvé 4 biens qui correspondent, et 3 pistes proches. Le premier est un appartement de 3 pièces de 68 mètres carrés à Villeurbanne, à 245 000 euros. La sélection est à l'écran. Je lui envoie la sélection ? »
> **Agent :** « Oui, envoie-la, son mail c'est… »
> **Jarvis :** « Je note… Le mail est prêt avec 4 biens. »

1. Jarvis crée la fiche de l'acquéreur à partir de ce que dit l'agent, en vrac.
2. Un script parcourt les fiches de biens en vente et garde ceux qui correspondent, avec une tolérance.
3. La fiche et la sélection s'affichent à l'écran, sur une carte.
4. Après le « oui » de l'agent, Jarvis prépare le mail de sélection pour l'acquéreur.

Le modèle d'IA range la phrase dans les critères. Le choix des biens est fait par un script, toujours de la même façon : le modèle ne choisit, ne classe et n'écarte aucun bien lui-même.

## 2. Les biens parcourus

Une fiche de bien est **en vente** quand elle a un `bien.prix_vente_eur` renseigné. Le script lit deux origines, au même format commun :

| Origine | Dossier | Affiché sur la carte |
|---|---|---|
| Le stock de l'agence, importé de son flux d'annonces | `jarvis/workspace/acquereurs/stock/` | « Stock agence » |
| Les mandats de l'équipe (feature Mandats), et la fiche de bien commune si elle est rangée à part | `jarvis/workspace/mandats/`, `jarvis/workspace/biens/`, **seulement les mandats validés** (`feature.numero_mandat` renseigné et `statut_saisie` à `complete`) | « Nouveau mandat », ou « Mandat du jour » si `feature.valide_le` est aujourd'hui |

Un mandat qui figure aussi dans le stock (même `feature.numero_mandat`) n'apparaît qu'une fois, dans sa version mandat. C'est l'histoire de la démo : on estime, on fait le mandat, on le valide, et le bien est proposé à l'acheteur dans la minute. Un brouillon de mandat n'est jamais proposé : on ne peut proposer un bien qu'avec un mandat signé. Une estimation sans prix de vente n'est pas proposée.

### 2.1 Le flux d'annonces : format Poliris

Les logiciels d'agence diffusent leur stock vers les portails par un fichier d'échange. Le plus documenté publiquement est le format **Poliris** : un fichier `Annonces.csv`, souvent dans une archive `.zip`, une annonce par ligne, des champs entre guillemets séparés par `!#`, repérés par leur rang.

- `importer_flux.py` lit ce fichier, une archive ou une URL, et convertit chaque **vente** en fiche au format commun. Il n'y a pas de second format interne. Les locations sont écartées.
- La source est la variable `JARVIS_FLUX_ANNONCES` (fichier, `.zip` ou URL). Par défaut, c'est le paquet de démonstration `docs/exemples/flux/` (Annonces.csv, Config.txt, Photos.cfg et photos) : une agence fictive, deux identifiants d'agence, 52 biens dans le Haut-Rhin et 53 dans le secteur lyonnais, validés par le validateur Poliris. Brancher le vrai export d'une agence revient à changer cette variable.
- L'import « annule et remplace », comme chez les portails : une annonce absente du nouveau flux sort du stock. Un flux local modifié est réimporté automatiquement à la recherche suivante (une dizaine de millisecondes). Une URL est téléchargée par `importer_flux.py`, ou à la première recherche si le stock est vide.
- Le format a 329 rangs en version 4.09 et 334 en 4.11, version du flux de démonstration. La lecture se fait par rang et tolère les colonnes en plus ou en moins. L'encodage, UTF-8 ou Windows-1252, est détecté.
- Rangs ajoutés : 181 sous-type (villa, corps de ferme, maison de ville, loft), 223 et 250 terrain constructible et viabilisé, 85 photo, 298 et 299 position.

Correspondance des rangs utilisés :

| Rang Poliris | Champ commun |
|---|---|
| 2 Référence agence | `feature.reference_annonce`, nom du fichier |
| 3 Type d'annonce | seules « vente » et « vente de prestige » sont importées |
| 4 Type de bien | `bien.type_bien` (Appartement, Maison/villa, Terrain, Local, Bureaux, Immeuble…) |
| 5, 6, 8 (ou 108, 109 : CP et ville réels) | `bien.code_postal`, `bien.ville`, `bien.voie` |
| 9 Quartier / Proximité, 194 Station | `feature.secteur` |
| 11 Prix | `bien.prix_vente_eur` (prix honoraires acquéreur compris) |
| 16, 17, 18, 19 | `surface_habitable_m2`, `surface_terrain_m2`, `pieces`, `chambres` |
| 24, 25, 27 | `etage`, `etages_total`, `annee_construction` |
| 39, 40 Balcons, 48 et 329 Terrasse | `bien.exterieur` |
| 41 Ascenseur, 42 Cave | `bien.ascenseur`, `bien.cave` |
| 43 Parkings, 44 Boxes | `bien.parking` |
| 28 Refait à neuf, 162 Récent, 163 Travaux à prévoir | `bien.etat_general` (`renove`, `neuf`, `a_renover`) |
| 177 Bilan consommation (A à G, VI, NS) | `bien.dpe` (`VI` devient `non_realise`, `NS` devient sans objet) |
| 35 à 38 Orientations | `bien.exposition` |
| 260 Charges annuelles | `bien.charges_annuelles_eur` |
| 63, 64, 65, 68, 78, 191 (calme, climatisation, piscine, cheminée, vue dégagée, parquet) | `feature.autres_equipements` |
| 112 N° de mandat, 113 Date du mandat | `feature.numero_mandat`, `cree_le` |
| 21 Descriptif | `feature.commentaire` |

Poliris n'a pas de champ « jardin » : le jardin, la cour, la loggia et le type de stationnement (garage, box) sont lus dans le libellé et le descriptif. Un champ vide dans le flux reste **absent** de la fiche. Seul un « 0 » ou un « NON » explicite devient un non.

### 2.2 Le prix du secteur : DVF

Pour chaque bien proposé, la carte affiche son prix au m² et le **prix médian au m² des ventes comparables** des 36 derniers mois disponibles (juillet 2023 à juin 2026 aujourd'hui), dans la même commune, ou le même arrondissement à Lyon, Paris et Marseille, avec la **tendance** : les 12 derniers mois contre les 12 précédents, publiée seulement avec au moins 30 ventes de chaque côté. Jarvis peut dire : « Il est à 3 800 euros le mètre carré, et le secteur se vend autour de 3 800, en hausse de 4 pour cent sur un an. »

**Pas de DVF en Alsace-Moselle.** La notice officielle de la DGFiP exclut le Bas-Rhin, le Haut-Rhin et la Moselle, dont les ventes relèvent du livre foncier, et aucune base ouverte équivalente n'existe. Dans le Haut-Rhin, la carte et Jarvis donnent à la place le **repère des notaires d'Alsace-Moselle** (ventes 2024), à l'échelle de la commune, du secteur ou du département, toujours présenté comme un repère et jamais comme un prix du quartier. Détail dans [nouvel-acquereur.md](nouvel-acquereur.md).

- **Source :** « Demandes de valeurs foncières géolocalisées » (DGFiP, mis en forme par Etalab), gratuit, sans clé, sous Licence Ouverte 2.0. La livraison d'octobre 2026 va jusqu'au 30 juin 2026 en fichiers nationaux annuels, qui construisent le cache. Les fichiers par commune, arrêtés à fin 2025, servent seulement au calcul en arrière-plan d'une commune absente du cache.
- **Comparables :** ventes d'un seul logement (dépendances comprises, sans local commercial), même type de bien, et même nombre de pièces quand il y a au moins 20 ventes, sinon toutes tailles. Les prix au m² hors de 500 à 25 000 € sont écartés.
- **Pas la section cadastrale :** les biens n'ont pas de référence cadastrale dans le flux, la comparaison se fait donc à la commune ou à l'arrondissement.
- **Données personnelles :** DVF contient les adresses de vraies ventes. Seuls des agrégats sont gardés (médiane, quartiles, nombre de ventes), jamais une vente ni une adresse, et un groupe de moins de 10 ventes n'est pas publié. Les fichiers téléchargés sont lus en mémoire puis oubliés.
- **Fluidité :** la recherche lit seulement le cache, sans réseau. Le calcul se fait à l'import du stock, ou en arrière-plan quand un bien d'une nouvelle commune apparaît. La carte affiche alors « prix du secteur en cours de calcul » jusqu'à la recherche suivante. Le cache des communes de la démo est versionné (`docs/exemples/dvf-cache.json`), et la démo marche hors ligne. `JARVIS_HORS_LIGNE=1` coupe tout accès au réseau.

### 2.3 Sources

- Format Poliris : « Spécifications Techniques d'Exportation, transfert automatisé d'annonces vers les supports SeLoger.com », version 4.09 du 31 mai 2021, transcrite dans [MeilleursBiens/php-seloger-poliris-feed](https://github.com/MeilleursBiens/php-seloger-poliris-feed/blob/master/SELOGER_POLIRIS.md). La version 4.08 est en PDF sur [gedeon.im](https://gedeon.im/docs/TransfertsSeloger408v6.pdf) et [chronotech.fr](https://www.chronotech.fr/_media/immobilier-passerelle/TransfertsSeloger.4.08.007.pdf).
- Versions récentes (4.1.17, 333 colonnes) et diffusion vers plusieurs portails : [SpiriitLabs/poliris-bundle](https://github.com/SpiriitLabs/poliris-bundle/blob/main/docs/DOCUMENTATION.md). Contrôles d'un export réel (334 colonnes, encodages) : [fabricevilhon/validateur-poliris](https://github.com/fabricevilhon/validateur-poliris).
- DVF : [Demandes de valeurs foncières géolocalisées](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees) sur data.gouv.fr (mise à jour du 29 octobre 2026, ventes de juillet 2021 au 30 juin 2026), fichiers `full-2023.csv.gz` à `full-2026-s1.csv.gz`. Périmètre : [notice descriptive DVF](https://static.data.gouv.fr/resources/demandes-de-valeurs-foncieres/20221017-153319/notice-descriptive-du-fichier-dvf-20221017.pdf) (exclusion du Bas-Rhin, du Haut-Rhin et de la Moselle), et [réponse du livre foncier](https://madada.fr/request/donnees_dvf_a_lechelle_de_la_mos_3) (pas de base équivalente, avril 2024).
- Validation du flux : [fabricevilhon/validateur-poliris](https://github.com/fabricevilhon/validateur-poliris), dernier commit du 24 septembre 2026, code `app/utils/validator.ts` lancé hors ligne : 0 erreur, 0 avertissement.
- Haut-Rhin : notaires d'Alsace-Moselle, [« Les marchés immobiliers Alsace-Moselle, mars 2025 »](https://cir-colmar-metz.notaires.fr/storage/file_manager_files/news/alsace-moselle-mars-2025.pdf) (publié le 6 mars 2025, ventes 2024, base PERVAL), dernier dossier publié au 3 novembre 2026. Chiffres relevés dans `docs/exemples/reperes-notaires-haut-rhin.json`.
- Composio : [exécution d'un outil](https://docs.composio.dev/reference/api-reference/tools/postToolsExecuteByToolSlug), [boîte à outils Gmail](https://docs.composio.dev/toolkits/gmail). Codes des communes : [API Découpage administratif](https://geo.api.gouv.fr/decoupage-administratif), `geo.api.gouv.fr`.
- Écartée : l'API DVF du Cerema (`apidf-preprod.cerema.fr`), qui n'a pas répondu en 20 secondes le 3 novembre 2026.

## 3. Les critères

### Communs (format commun, `criteres`)

`types_bien`, `villes`, `surface_habitable_m2`, `pieces`, `chambres`, `budget_eur`, tels que décrits dans `data/schema/README.md`. « Lyon 3e » désigne le seul code postal 69003, « Lyon » tout Lyon.

### Complémentaires (`feature.criteres_complementaires`)

Le format commun n'a pas encore ces critères. Ils sont rangés dans `feature` en attendant l'accord de l'équipe (décision 1).

| Clé | Exemple dit | Valeur | Comparée à |
|---|---|---|---|
| `exterieur` | « avec balcon » | `["balcon"]`, `["jardin"]`, `["exterieur"]` | `bien.exterieur` (un balcon accepte aussi une terrasse ou une loggia) |
| `parking` | « parking », « garage » | `true` ou `["garage"]` | `bien.parking` |
| `ascenseur`, `cave` | « avec ascenseur » | `true` | `bien.ascenseur`, `bien.cave` |
| `etage_minimum` | « pas de rez-de-chaussée » | `1` | `bien.etage` |
| `dpe_maximum` | « pas de passoire thermique » | `"E"` | `bien.dpe` |
| `etats_general` | « sans travaux » | `["neuf", "renove"]` | `bien.etat_general` |
| `surface_terrain_m2` | « au moins 500 m² de terrain » | fourchette | `bien.surface_terrain_m2` |
| `proximite` | « près de la gare » | `["gare"]` | Texte de la fiche : adresse, secteur, services, points positifs |
| `mots_cles` | « avec piscine » | `["piscine"]` | Même texte. Sert pour tout critère imprévu, comme au test surprise |

### Obligatoire ou souhaité

Un critère est **obligatoire** par défaut. L'agent l'adoucit en disant « si possible », « idéalement », « de préférence » : sa clé va alors dans `feature.criteres_souhaites`. Un critère souhaité ne fait jamais écarter un bien, il change seulement l'ordre.

## 4. Le rapprochement

| Critère obligatoire | Correspond | Correspond, avec une alerte | Piste proche | Écarté |
|---|---|---|---|---|
| Budget maximum | Prix au plus égal | Jusqu'à + 5 % (« dans la marge de négociation ») | Jusqu'à + 10 % | Au-delà |
| Surface minimum | Au moins égale | Jusqu'à - 10 % | Jusqu'à - 20 % | Au-delà |
| Pièces, chambres | Dans la fourchette | | Une de moins, ou une de plus que le maximum | Au-delà |
| Type de bien, ville | Identique | | | Différent |
| Extérieur, parking, cave, ascenseur, étage, DPE, état, proximité, mots-clés | Rempli | | Pas rempli | |

- Un bien qui rate **un seul** critère devient une piste proche. S'il en rate deux, il est écarté.
- Une information **absente** de la fiche du bien n'est jamais un « non » : le bien reste, avec la mention « à vérifier ».
- Le budget minimum ne sert pas à écarter : un bien moins cher n'est pas un défaut.
- **Ordre :** les biens qui remplissent le plus de critères d'abord, puis, à égalité, un bien à rénover ou classé F ou G passe après les autres (sauf critère contraire), et le moins cher avant.
- **Affichés :** 6 biens qui correspondent au plus, et 3 pistes proches.

## 5. La carte

Écrite par le script dans `jarvis/workspace/acquereurs/cartes/<fiche>.html`, page autonome sans script : la fiche de l'acquéreur (nom, coordonnées, critères en étiquettes, les souhaités en pointillés), les biens numérotés avec prix, atouts, alertes, origine (« Stock agence », « Nouveau mandat » ou « Mandat du jour ») et prix du secteur, les pistes proches avec ce qui ne va pas, la source DVF et sa période, et l'état de l'envoi. Les numéros permettent de dire « sans le deuxième ».

## 6. L'envoi

- Seulement après un « oui » de l'agent à la question « Je lui envoie la sélection ? ». Le script refuse de tourner sans l'option `--confirme`. Cette règle ne change jamais.
- **Par défaut** (`JARVIS_ENVOI=fichier`), rien ne part : le mail est enregistré en `.eml` et en `.html` dans `jarvis/workspace/acquereurs/envois/`, et Jarvis le dit honnêtement.
- **Démo du hackathon** (`JARVIS_DEMO_ENVOI_SIMULE=true`, réglé ainsi dans `.env.example`) : en mode fichier, l'envoi est simulé. Rien ne part, le `.eml` et son PDF sont enregistrés, la fiche note l'envoi comme fait avec `simule: true`, la carte affiche « Envoyé à 20 h 41 » avec un lien « Voir le mail », et Jarvis dit « C'est envoyé à monsieur Dupont ».
- **Vrai envoi**, désactivé par défaut : `JARVIS_ENVOI=composio` (Gmail par Composio, recommandé au lancement du hackathon) ou `smtp`. Il part **toujours vers `JARVIS_ENVOI_DESTINATAIRE_TEST`**, jamais vers l'acquéreur, avec un sujet « [TEST Jarvis] » et le destinataire prévu rappelé dans le mail. Sans adresse de test, rien ne part. En cas d'échec, le mail reste en fichier et Jarvis le dit.
- Le mail ne montre que les biens retenus, sans les alertes internes. Les étapes d'activation sont dans [nouvel-acquereur.md](nouvel-acquereur.md).

## 7. Les champs de la fiche

| Champ | Clé | Niveau | Question de Jarvis |
|---|---|---|---|
| Nom | `contact.nom` | O | Comment s'appelle l'acquéreur ? |
| Téléphone | `contact.telephone` | O | Quel est son numéro de téléphone ? |
| Type de bien | `criteres.types_bien` | O | Il cherche un appartement ou une maison ? |
| Budget | `criteres.budget_eur` | O | Quel est son budget maximum ? |
| Secteur | `criteres.villes` | O (« peu importe » = sans objet) | Dans quel secteur cherche-t-il ? |
| E-mail | `contact.email` | C : pour l'envoi | Quelle est son adresse mail ? |
| Surface, chambres | `criteres.surface_habitable_m2`, `criteres.chambres` | P | |
| Délai | `feature.delai` | P | |
| Financement | `feature.financement` | P (apport, accord de principe, vente en cours) | |
| Civilité, prénom, commentaire, source du contact | `contact.civilite`, `contact.prenom`, `feature.commentaire`, `feature.source_contact` | L | |

Jarvis cherche d'abord, dès qu'il a un critère, puis demande ce qui manque : l'agent voit tout de suite des biens. Il ne demande que les champs obligatoires restants, un ou deux à la fois, et propose le reste une seule fois.

## 8. Réponses aux questions du README

- **Arrivée de l'acquéreur, consentement, durée de conservation :** hors démo. Proposition : noter la source du contact, et archiver un acquéreur sans contact depuis 6 mois (décision 4).
- **Financement :** recueilli comme texte libre, jamais vérifié par Jarvis.
- **Suivi (visites, offres, statuts commerciaux) :** hors v1. `statut_saisie` dit seulement si la fiche est remplie. L'historique des envois est dans `feature.envois`.
- **Un même client, une seule fiche :** avant de créer une fiche, le script cherche une fiche existante par téléphone, puis par mail, puis par nom et prénom (sans casse ni accents). Il la reprend, met à jour ses critères clé par clé et garde les anciens dans `feature.historique_criteres`, sans toucher à `feature.envois`. Un même nom avec un autre numéro est une autre personne. En cas de doute (homonymes, même numéro sous un autre nom), Jarvis pose la question avant d'écrire quoi que ce soit.
- **Rapprochement :** tolérant, voir la section 4. C'est l'agent qui est prévenu, à l'écran et à la voix, et l'acquéreur seulement après son accord.

## 9. Décisions à prendre

1. **Ajouter au format commun** les critères `exterieur`, `parking`, `ascenseur`, `cave`, `etage_minimum`, `dpe_maximum`, `etats_general`, `proximite`, `mots_cles`, et un champ texte `secteur` au bien (aujourd'hui dans `feature` de l'estimation). Le README du format le prévoit sur proposition de cette feature.
2. **Les tolérances** (5 % et 10 % sur le budget, 10 % et 20 % sur la surface) : à faire valider par la direction.
3. **Le vrai envoi :** quel connecteur, et depuis quelle adresse de l'agence.
4. **La durée de conservation** des fiches acquéreurs (RGPD).

## 10. Données réelles : pas encore

Cette feature contient le plus de données personnelles. Les règles de `data/acquereurs/README.md` s'appliquent : aucune donnée réelle tant que le stockage, le chiffrement (SOPS) et l'inférence en Europe (EUrouter) ne sont pas en place. Les adresses mail de test finissent en `.invalid`, un domaine qui ne peut recevoir aucun mail.
