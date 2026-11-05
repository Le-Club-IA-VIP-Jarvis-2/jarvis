# Estimation vocale avec Jarvis : spécification

**État : proposition à valider par la direction.** Rien n'est codé. Les niveaux « obligatoire » ci-dessous sont une proposition, pas une règle de l'agence.

## 1. Le besoin

Créer une estimation avec Jarvis, 100 % à la voix :

1. L'agent dit les informations en vrac, dans l'ordre qu'il veut.
2. Jarvis range chaque information dans le bon champ.
3. Jarvis demande les champs obligatoires qui manquent.
4. Jarvis récapitule, l'agent corrige si besoin, puis Jarvis enregistre.

Exemple fictif :

> **Agent :** « Estimation pour madame Durand, 12 rue des Lilas à Lyon, un T3 de 68 mètres au deuxième avec ascenseur, elle veut vendre pour déménager. »
> **Jarvis :** « C'est noté. Quel est son numéro de téléphone ? »

## 2. Les documents analysés

| | `Fiche d'estimation v2.pdf` | `Fiche d'estimation.xls` |
|---|---|---|
| Titre | Avis de valeur | Fiche technique, onglet RECTO |
| Dernière modification | Juin 2024 (créé sous Canva) | Mai 2023 |
| Rôle retenu | **Référence pour l'estimation** (la plus récente) | Complément, surtout pour les maisons et le passage au mandat |
| Contenu caché | Aucun champ de formulaire, page 2 faite de lignes de notes | Aucun onglet, ligne ou colonne masqués, aucun commentaire |

Limites constatées :
- Le PDF n'a aucun champ libellé pour le prix, le type de bien ou la ville. Il est orienté appartement.
- Le PDF n'est pas un formulaire à remplir : le produire rempli demandera de le recréer ou d'écrire par-dessus.
- Trois icônes du PDF n'ont pas de libellé (cible, cœur, euro). Leur sens reste à confirmer.

## 3. Les champs

Légende des niveaux :
- **O** : obligatoire, Jarvis le demande s'il manque.
- **C** : obligatoire seulement dans le cas indiqué.
- **P** : proposé, Jarvis le demande une seule fois en fin de saisie, en bloc.
- **L** : libre, enregistré si l'agent le dit, jamais demandé.

### Propriétaire

| Champ | Source | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Nom | PDF, XLS | O | Texte | Quel est le nom du propriétaire ? |
| Téléphone | PDF, XLS | O | 10 chiffres | Quel est son numéro de téléphone ? |
| Projet | PDF | O | Texte (motif, délai) | Quel est son projet, et dans quel délai ? |
| Mode de rendu | PDF | O | Mail, RDV | Le rendu se fera par mail ou en rendez-vous ? |
| E-mail | PDF, XLS | C : rendu par mail | Adresse e-mail | Quelle est son adresse mail ? |
| Date du rendez-vous de rendu | PDF (ligne après RDV, à confirmer) | P | Date | |
| Source du contact | PDF | P | Texte | |
| Qualification | PDF | P | A+, A, B, C | |
| Historique | PDF | L | Texte | |
| Civilité ou SCI, adresse personnelle | XLS | L | Texte | |

### Le bien

| Champ | Source | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Adresse (numéro, rue) | PDF, XLS | O | Texte | Quelle est l'adresse du bien ? |
| Code postal et ville | XLS | O | Texte | Dans quelle ville ? |
| Type de bien | XLS | O | Appartement, maison, autre | C'est un appartement ou une maison ? |
| Surface habitable | PDF, XLS | O | m² | Quelle est la surface habitable ? |
| Nombre de pièces | PDF, XLS | O | Nombre | Combien de pièces ? |
| Nombre de chambres | PDF, XLS | O | Nombre | Combien de chambres ? |
| Année de construction | PDF, XLS | O | Année ou période | De quelle année date le bien ? |
| Étage et nombre d'étages | PDF, XLS | C : appartement | Deux nombres | À quel étage, sur combien ? |
| Surface du terrain | XLS | C : maison | m² | Quelle est la surface du terrain ? |
| Bureaux | PDF | L | Nombre | |
| Exposition | PDF, XLS (par pièce) | P | Points cardinaux | |
| Travaux récents | PDF | P | Texte | |
| Hauteur sous plafond | PDF | L | m | |
| Surfaces pièce par pièce | PDF, XLS (avec exposition et vue) | L | Liste pièce + m² | |
| Secteur, surface du séjour, nombre de niveaux | XLS | L | | |
| Surface Carrez (`feature.surface_carrez_m2`) | Vocabulaire métier | L | m², distincte de la surface habitable | |

### Annexes

| Champ | Source | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Parking ou garage | PDF, XLS | O | Oui, non + précision | Y a-t-il un parking ou un garage ? |
| Extérieur | PDF | O | Oui, non + type, surface | Y a-t-il un extérieur ? |
| Ascenseur | PDF, XLS | C : appartement | Oui, non | Y a-t-il un ascenseur ? |
| Cave | PDF, XLS | C : appartement | Oui, non | Y a-t-il une cave ? |
| Grenier | PDF, XLS | L | Oui, non | |
| Sous-sol, combles, piscine, dépendances, clôture | XLS | L | | |

### Qualité et état

| Champ | Source | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| État général du bien | PDF | O | Neuf, rénové, à rénover | Le bien est neuf, rénové ou à rénover ? |
| Système de chauffage | PDF, XLS | O | Individuel ou collectif + énergie | Quel est le chauffage ? |
| DPE | PDF, XLS | O | A à G, ou non réalisé | Quelle est la classe DPE ? |
| État de la copropriété | PDF | C : appartement | Très bon, bon, mauvais | Quel est l'état de la copropriété ? |
| Matériaux et finitions | PDF | P | TB, B, M | |
| Isolation | PDF | P | TB, B, M | |
| Fenêtres, volets | PDF | P | Texte | |
| Cuisine, cheminée, couverture, assainissement, mitoyenneté | XLS | L | | |

### Finances

| Champ | Source | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Taxe foncière | PDF, XLS | O | € par an | Quel est le montant de la taxe foncière ? |
| Charges ALUR | PDF, XLS (charges) | C : appartement | € | Quel est le montant des charges ? |
| Travaux votés | XLS | P si appartement | Texte | |
| Frais de mutation, notaire, syndic, gardien | XLS | L | | |
| Prix ou estimation | XLS | Décision 1, section 6 | € | |

### Environnement

| Champ | Source | Niveau | Valeurs |
|---|---|---|---|
| Quartier | PDF | P | Résidentiel, commercial, mixte |
| Calme | PDF | P | Oui, non |
| Clair | PDF | P | Oui, non |
| Services à proximité | PDF, XLS (en minutes) | P | Commerces, écoles, transports |

### Commentaires

| Champ | Source | Niveau |
|---|---|---|
| Points positifs | PDF, XLS | P |
| Points négatifs | PDF, XLS | P |
| Commentaire et notes | PDF | L |

### Hors estimation : à passer à la feature Mandats

Présents dans le XLS, ces champs ne sont pas demandés à la création d'une estimation : numéro, type et dates du mandat, commercial, origine, moyens de visite, digicode, numéro de clé, diagnostics à commander.

Le digicode et le numéro de clé sont sensibles : ils ne devraient pas être dictés à Jarvis.

Les noms de champs communs à toutes les features (propriétaire, bien) sont définis dans `data/schema/README.md`. Les libellés ci-dessus décrivent le besoin, et c'est ce format qui fait référence pour l'enregistrement.

## 4. Ce qu'on demande, selon le type de bien

- **Dans tous les cas : 17 champs** (nom, téléphone, projet, mode de rendu, adresse, ville, type, surface, pièces, chambres, année, parking, extérieur, état, chauffage, DPE, taxe foncière).
- **Appartement : 5 de plus** (étage, ascenseur, cave, état de la copropriété, charges).
- **Maison : 1 de plus** (terrain).
- **Rendu par mail : 1 de plus** (e-mail).

Au maximum, une saisie compte donc 23 champs obligatoires pour un appartement et 19 pour une maison. Ce qui est dit dans le vrac n'est pas redemandé.

## 5. Règles de la conversation

**Comprendre le vrac**
- Une même phrase peut remplir plusieurs champs, dans n'importe quel ordre.
- Une déduction n'est faite que si elle est sûre : « T3 » donne 3 pièces, mais pas le nombre de chambres.
- Ne jamais inventer de valeur. Ce qui n'a pas été dit reste vide : l'absence de mention d'un ascenseur ne veut pas dire « non ».
- La dernière information donnée remplace la précédente (« non, 72 mètres »).

**Demander ce qui manque**
- Jarvis pose une ou deux questions à la fois, courtes, jamais toute la liste.
- Il ne repose jamais une question déjà répondue, et regroupe les questions proches (« Combien de pièces et de chambres ? »).
- L'ordre suit la fiche : propriétaire, bien, annexes, état, finances.
- L'agent peut interrompre, ajouter une autre information ou revenir en arrière à tout moment.

**Accepter « je ne sais pas »**

Chaque champ a l'un de ces états : renseigné, inconnu (dit par l'agent), sans objet, ou manquant (jamais abordé). Un champ obligatoire inconnu ne bloque pas l'enregistrement, mais l'estimation reste « à compléter ». Jarvis ne redemande pas un champ inconnu pendant la même saisie.

**Fiabiliser la voix**

La transcription peut se tromper, surtout sur les chiffres et les noms propres :
- Le téléphone, l'adresse et l'e-mail sont relus. Le téléphone se relit par groupes de deux chiffres, et l'e-mail peut être épelé.
- Les valeurs incohérentes sont signalées, sans être corrigées d'office : plus de chambres que de pièces, surface ou année improbable, étage supérieur au nombre d'étages, DPE hors A à G.

**Terminer**
- Quand les obligatoires sont traités, Jarvis propose les champs P en une seule question.
- Il récapitule oralement l'essentiel, puis demande une confirmation avant d'enregistrer.
- Une saisie interrompue est conservée en brouillon et peut être reprise.

Statuts proposés : brouillon, à compléter, complète. Le suivi commercial (avis remis, relancée, convertie, perdue) reste à définir.

**Voir ce qui est récupéré**

Une checklist visible à l'écran montre les champs obligatoires, cochés au fur et à mesure, avec une barre de progression. Elle s'adapte au type de bien et au mode de rendu.

La fiche `avis-de-valeur.html` contient déjà cette checklist, qui réagit à la saisie manuelle. Il reste à la relier à Jarvis, pour qu'elle se coche pendant que l'agent parle. Elle n'apparaît pas dans le PDF.

## 6. Décisions à prendre

1. **Le prix.** Aucune fiche ne dit comment il est calculé. Proposition : Jarvis enregistre la valeur ou la fourchette dite par l'agent, sans jamais la calculer ni la suggérer. Si l'agent précise « net vendeur » ou « FAI », cette précision est gardée dans `feature.prix_base`. La méthode (DVF, grille interne, expérience) reste à trancher.
2. **La liste des obligatoires** (sections 3 et 4), à valider.
3. **Le livrable.** Fiche enregistrée seule, ou aussi le PDF « Avis de valeur » rempli ? Si oui, le PDF devra être complété, car il n'a ni prix, ni type de bien, ni ville.
4. **Le rôle du XLS.** Remplacé par le PDF, ou encore utilisé ?
5. **Les trois icônes du PDF** : que veulent dire la cible, le cœur et l'euro ?
6. **La durée de conservation** de chaque donnée (RGPD).

## 7. Contraintes techniques constatées dans Jarvis

- **Le « 100 % vocal ».** L'utilisateur ne valide jamais d'action technique : ce qui n'est pas permis est refusé sans question. Démarrer demande encore un clic sur l'orbe.
- **Où enregistrer.** Jarvis écrit uniquement dans `jarvis/workspace/`, que git ignore : les fiches vont dans `jarvis/workspace/estimations/`. Le stockage définitif des données réelles reste à décider.
- **Contrôle des champs.** Le contrôle des obligatoires doit idéalement être fait par un script plutôt que laissé au modèle. Ce script devra être ajouté à la liste des commandes permises dans `jarvis/workspace/.claude/settings.json`.
- **Vocabulaire.** Ajouter les termes métier à `JARVIS_KEYWORDS` (DPE, ALUR, copropriété, T3...) pour améliorer la transcription.
- **Skill.** Le skill de cette feature est dans `jarvis/workspace/.claude/skills/estimation/`.

## 8. Données réelles : pas encore

Une estimation contient des données personnelles (nom, téléphone, e-mail, adresse). D'après le README de la feature :
- Aucune donnée réelle dans ce dossier tant que le stockage et le chiffrement (SOPS) ne sont pas en place.
- Aucune donnée réelle confiée à Jarvis tant que Claude Code ne passe pas par EUrouter.

Claude Code garde en plus les conversations en clair dans `~/.claude/projects/`, ce que SOPS ne couvre pas. **Les premiers tests se font donc avec des estimations fictives**, à préparer dans `docs/exemples/`.
