# Mandat de vente vocal avec Jarvis : spécification

**État : relue et approuvée par Brian le 2026-11-03, cadre légal encore à confirmer par la direction (section 9).** Les niveaux « obligatoire » ci-dessous sont une proposition, pas une règle de l'agence. Rédigée par Amine. Répartition du travail : section 12.

## 1. Le besoin

Préparer un mandat simple de vente avec Jarvis, 100 % à la voix :

1. L'agent demande le mandat pour un bien, avec ou sans estimation préalable.
2. Jarvis reprend tout ce qui est déjà connu du bien et du propriétaire, sans le redemander.
3. Il demande ce qui manque pour le mandat : état civil, lots, prix, honoraires.
4. Il récapitule, l'agent corrige si besoin, puis Jarvis affiche le mandat rempli à l'écran.
5. Il demande « Je génère le mandat définitif ? ». Sur un oui de l'agent, il produit le PDF et réserve le numéro du registre.

Exemple fictif :

> **Agent :** « Fais-moi le mandat pour l'appartement de monsieur Morel, 12 rue des Tilleuls à Lyon. »
> **Jarvis :** « J'ai son estimation du 20 octobre. Quel prix de vente a-t-il retenu ? »
> **Agent :** « 345 000, honoraires 15 000 à la charge du vendeur. »
> **Jarvis :** « C'est noté. Quels sont la date et le lieu de naissance de monsieur Morel ? »

Le mandat est signé hors de Jarvis : Jarvis prépare le document, il ne le fait pas signer.

## 2. Le document analysé

`Mandat simple de vente - exemple anonymise.pdf` (dans ce dossier), 12 pages et un certificat de signature électronique :

| Pages | Partie | Ce qui varie d'un mandat à l'autre |
|---|---|---|
| 1 à 2 | Information précontractuelle du consommateur | Agence, honoraires et prix, médiateur |
| 3 | Formulaire de rétractation | Coordonnées de l'agence |
| 4 et suivantes | Le mandat | Numéro, mandants, désignation des biens, prix, honoraires, durée, actions commerciales, compte rendu, lieu de signature |

Constats :
- Le texte juridique (rétractation, révocation après 3 mois avec préavis de 15 jours, clauses d'interdiction, DPE, non-discrimination, données personnelles, démarchage) est **fixe**. Jarvis ne le modifie jamais, et le modèle d'IA ne le réécrit pas.
- Plusieurs paragraphes sont **conditionnels** : régime matrimonial (couple marié seulement), copropriété et lots, estimation de l'agent, détail du prix.
- Les montants apparaissent **en chiffres et en lettres** (« deux cent mille euros (200 000) »).
- Les données des clients sont anonymisées, mais **pas la partie agence** : elle n'est pas reprise. Jarvis utilise une agence fictive (section 3.4).
- Une des actions commerciales cite le réseau de l'agence d'origine : elle est retirée du modèle (aucune marque de réseau réel).

## 3. Les champs

Légende des niveaux (identique à la spec Estimations) :
- **O** : obligatoire, Jarvis le demande s'il manque.
- **C** : obligatoire seulement dans le cas indiqué.
- **P** : proposé, Jarvis le demande une seule fois en fin de saisie, en bloc.
- **L** : libre, enregistré si l'agent le dit, jamais demandé.
- **D** : valeur par défaut, annoncée dans le récapitulatif et modifiable à la voix.
- **A** : calculé ou lu par le code, jamais dicté.

Colonne « Clé » : les champs communs gardent les noms de `data/schema/README.md`. Les champs propres au mandat vont dans `feature`, avec le même format `{ "etat", "valeur" }`.

### 3.1 En-tête

| Champ | Clé | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Numéro du mandat | `feature.numero_mandat` | A | Dernier numéro du registre + 1, attribué à la production du PDF | |
| Type de mandat | `feature.type_mandat` | A | `simple` (seul type en v1) | |
| Lieu de signature | `feature.lieu_signature` | D | Ville de l'agence | |

La date de signature reste vide : elle est portée à la signature, hors de Jarvis.

### 3.2 Les mandants

Un bloc par propriétaire : un bien peut en avoir plusieurs.

| Champ | Clé | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Civilité | `proprietaires[].civilite` | O | monsieur, madame, société | C'est monsieur ou madame ? |
| Nom | `proprietaires[].nom` | O | Texte | Quel est son nom ? |
| Prénom(s) | `proprietaires[].prenom` | O | Tous les prénoms de l'état civil | Quels sont ses prénoms ? |
| Téléphone | `proprietaires[].telephone` | O | 10 chiffres | Quel est son numéro de téléphone ? |
| E-mail | `proprietaires[].email` | O | Adresse e-mail | Quelle est son adresse mail ? |
| Adresse du domicile | `proprietaires[].adresse_personnelle` | O | Texte | Où habite-t-il ? |
| Date de naissance | `feature.etat_civil` | O | AAAA-MM-JJ | Quelle est sa date de naissance ? |
| Lieu de naissance | `feature.etat_civil` | O | Ville | Où est-il né ? |
| Nationalité | `feature.etat_civil` | D | « française » | |
| Profession | `feature.etat_civil` | P | Texte | |
| Situation | `feature.situation_familiale` | O | Célibataire, marié, pacsé, divorcé, veuf | Il est marié, pacsé ou seul ? |
| Régime matrimonial | `feature.situation_familiale` | C : marié | Texte | Sous quel régime sont-ils mariés ? |
| Date et mairie du mariage | `feature.situation_familiale` | P si marié | Date, ville | |
| Résidence fiscale | `feature.residence_fiscale` | D | « France » | |

`feature.etat_civil` contient une liste, dans le même ordre que `proprietaires`. L'e-mail est obligatoire ici, contrairement à l'estimation, car le mandat y envoie les offres d'achat par lettre recommandée électronique.

### 3.3 Le bien

Repris de l'estimation quand elle existe : `voie`, `code_postal`, `ville`, `type_bien`, `etage`. Ne sont demandés que les champs propres au mandat :

| Champ | Clé | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Adresse, code postal, ville | `bien.voie`, `bien.code_postal`, `bien.ville` | O | Texte, 5 chiffres | Quelle est l'adresse du bien ? |
| Complément d'adresse | à ajouter au format commun (décision 2) | C : appartement | Bâtiment, étage, porte | Quel bâtiment et quelle porte ? |
| Type de bien | `bien.type_bien` | O | Liste du format commun | C'est un appartement ou une maison ? |
| En copropriété | `feature.copropriete` | O | Oui, non | Le bien est-il en copropriété ? |
| Lots | `feature.lots` | C : copropriété | Liste : numéro (obligatoire), description et tantièmes (facultatifs) | Quel est le numéro de lot de l'appartement ? |
| Surface privative (loi Carrez) | `feature.lots[].surface_privative_m2` | C : lot principal en copropriété | m² | Quelle est la surface Carrez ? |
| Date de l'attestation de surface | `feature.lots[].date_attestation_surface` | P | Date | |
| État d'occupation | `feature.occupation` | D | « libre » | |

- Les tantièmes et la description d'un lot sont repris du titre de propriété : Jarvis les demande une fois, mais l'agent peut répondre « je ne sais pas ». Ils ne sont **pas obligatoires** (section 4) : le mandat peut être complet sans eux, et ils n'apparaissent alors pas dans le mandat définitif (décision d'Amine, 2026-11-04).
- La surface Carrez n'est pas `bien.surface_habitable_m2` : les deux peuvent différer. Jarvis ne recopie pas l'une dans l'autre.
- **Hors v1 :** les références cadastrales (section, numéro, contenance). Voir la décision 5.

### 3.4 Le mandataire : l'agence

Tous ces champs sont lus dans `agence.json` (agence fictive), jamais dictés : nom commercial, société, forme, capital, siège, RCS, carte professionnelle, TVA, assurance RCP, garantie financière, compte séquestre, ORIAS, représentant, coordonnées, médiateur de la consommation. Ils servent aussi pour l'information précontractuelle et le formulaire de rétractation.

### 3.5 Prix et honoraires

| Champ | Clé | Niveau | Valeurs | Question de Jarvis |
|---|---|---|---|---|
| Prix de présentation | `bien.prix_vente_eur` | O | € | À quel prix le bien est-il mis en vente ? |
| Estimation de l'agent | `feature.estimation_agent_eur` | A | Lue dans l'estimation | |
| Honoraires TTC | `feature.honoraires_ttc_eur` | O | € | Quel est le montant des honoraires ? |
| Honoraires en pourcentage | `feature.honoraires_pourcentage` | L : si l'agent les dit ainsi | % | |
| Charge des honoraires | `feature.honoraires_charge` | D | « vendeur » ou « acquéreur » | |
| Détail du prix | `feature.detail_prix` | L | Texte (ex. appartement et garage) | |

- **Jarvis ne propose jamais de prix ni d'honoraires.** Il enregistre ce que dit l'agent.
- Sans estimation, le paragraphe « le mandataire a estimé que le prix devait être de… » disparaît du mandat.
- Si l'agent donne les honoraires en pourcentage, le script calcule leur montant (jamais le modèle). La base du calcul reste à confirmer : voir la décision 3.
- Affichés **à l'écran seulement**, jamais dans le mandat : le net vendeur et l'écart entre le prix et l'estimation.

### 3.6 Durée, actions commerciales, compte rendu

| Champ | Clé | Niveau | Valeur par défaut |
|---|---|---|---|
| Durée initiale | `feature.duree_initiale_mois` | D | 3 mois, reconduite par périodes de 3 mois |
| Durée maximale | `feature.duree_maximale_mois` | D | 24 mois |
| Actions commerciales | `feature.actions_commerciales` | D | Dossier de présentation, photos, vidéo, vitrine, panneau, site de l'agence, sites immobiliers, réseaux sociaux |
| Durée minimale en vitrine | `feature.duree_vitrine_jours` | D si vitrine | 45 jours |
| Fréquence du compte rendu | `feature.frequence_compte_rendu` | D | Une fois par semaine |

L'agent peut retirer une action à la voix (« pas de panneau »). Jarvis n'en invente pas d'autre.

## 4. Ce qu'on demande, selon le cas

Dans le meilleur cas (estimation complète existante), Jarvis ne demande que l'état civil, les lots, le prix et les honoraires.

- **Dans tous les cas : 15 champs par propriétaire et pour le bien** (civilité, nom, prénoms, téléphone, e-mail, domicile, date et lieu de naissance, situation familiale, adresse du bien, ville, type, copropriété, prix, honoraires).
- **Appartement : 1 de plus** (complément d'adresse).
- **Copropriété : 2 de plus par lot principal** (numéro de lot, surface Carrez), et 1 de plus par lot annexe (numéro).
- **Couple marié : 1 de plus** (régime matrimonial).
- **Second propriétaire : 9 de plus** (ses informations personnelles).

Ce qui a été dit dans le vrac ou repris de l'estimation n'est pas redemandé.

## 5. Retrouver le bien

- « Ce bien » désigne la dernière fiche dont on vient de parler. Sinon Jarvis cherche dans les fiches d'estimation.
- Un bien se reconnaît à **l'adresse, au nom et au prénom du propriétaire et au complément d'adresse**, jamais à l'adresse seule : un immeuble compte plusieurs appartements.
- Si plusieurs fiches correspondent, ou s'il a un doute, Jarvis demande (« J'ai deux biens au 12 rue des Tilleuls, celui de monsieur Morel ou de madame Petit ? »). Il ne choisit jamais seul.
- **Sans estimation**, Jarvis crée le mandat de zéro et demande aussi les champs du bien : c'est un cas réel fréquent.
- L'estimation n'est jamais modifiée par le mandat. Si l'agent corrige une information, la correction vaut pour le mandat seulement.

## 6. Règles de la conversation

Les règles communes de `CONTRIBUTING.md` et de la spec Estimations s'appliquent (vrac, une ou deux questions à la fois, « je ne sais pas », dernière information prioritaire, relecture du téléphone, de l'e-mail et de l'adresse). En plus, pour le mandat :

- **Les montants sont relus deux fois** : à la saisie, puis dans le récapitulatif, avec le net vendeur. Une erreur de prix dans un mandat engage l'agence.
- **Les incohérences sont signalées**, jamais corrigées d'office : honoraires supérieurs à 10 % du prix, prix éloigné de plus de 15 % de l'estimation, propriétaire né il y a moins de 18 ans, lot sans numéro.
- **Les valeurs par défaut sont annoncées** dans le récapitulatif en une phrase (« Mandat de 3 mois, honoraires à la charge du vendeur, compte rendu chaque semaine »), pour que l'agent puisse les changer.
- **Les montants et les dates sont mis en forme par le code**, jamais par le modèle : chiffres et lettres (« 345 000 € (trois cent quarante-cinq mille euros) »), date affichée « 14 mars 1982 ».

**Statuts de la saisie :** brouillon, à compléter, complète (format commun). Le mandat n'est produit en PDF que s'il est « complète ».

## 7. Le livrable

1. **À l'écran :** le brouillon du mandat, avec un bandeau « BROUILLON », les champs remplis en vert et les champs manquants en orange, et les montants affichés seulement à l'écran (net vendeur, écart avec l'estimation).
2. **En PDF**, après confirmation à la voix : Jarvis récapitule, demande « Je génère le mandat définitif ? », et ne produit le PDF que sur un oui explicite de l'agent. C'est une action définitive. Il n'y a pas de carte Autoriser / Refuser : elle est désactivée par défaut dans Jarvis (`JARVIS_ASK_PERMISSIONS=false`, voir `jarvis/README.md`).
3. **Au registre des mandats :** le numéro n'est attribué qu'à cette étape, pour qu'un brouillon abandonné ne laisse pas de trou dans la numérotation.

Fiches enregistrées dans `jarvis/workspace/mandats/`, non versionnées.

## 8. Réponses aux questions du README

Les questions de `data/mandats/README.md`, une par une :

| Question du README | Réponse |
|---|---|
| Types de mandats : simple, exclusif, semi-exclusif ? | **Simple seulement.** Exclusif et semi-exclusif : **hors V1** (un seul modèle, plus fiable en démonstration) |
| Mandats de recherche pour des acquéreurs ? | **Hors V1** |
| Cadre légal (loi Hoguet) | Mentions obligatoires reprises du mandat analysé (section 2), texte juridique fixe. Registre : numéro attribué au PDF définitif (section 7). **À confirmer par la direction** (décision 1) |
| Contenu : bien, mandants, prix, honoraires et qui les paie | Sections 3.2, 3.3 et 3.5 |
| Durée, dates de début et de fin | Section 3.6 : 3 mois reconduits, 24 mois maximum. Date de signature portée hors de Jarvis (section 3.1) |
| Conditions de résiliation | Texte fixe du mandat : révocation après 3 mois avec préavis de 15 jours (section 2) |
| Statuts : en préparation, actif, sous offre, compromis, vendu, expiré, résilié | V1 : seulement le statut de saisie (brouillon, à compléter, complète). Cycle de vie commercial : **hors V1** |
| Alertes : échéance, baisse de prix, absence de visites | **Hors V1** |
| Diffusion : où, et qui met l'annonce à jour | **Hors V1.** Le mandat liste les actions commerciales promises, il ne publie rien |
| Rapprochement avec les acquéreurs : quand, et qui est prévenu | **Hors V1** pour le déclenchement. Le mandat remplit déjà `bien.prix_vente_eur` et les champs du bien au format commun, ce qui permettra à la feature Acquéreurs de comparer. Le moment et la personne prévenue sont à décider avec elle |
| Durée de conservation des données (RGPD) | À décider (décision 6) |

## 9. Décisions à prendre

1. **Le cadre légal (loi Hoguet).** Faire confirmer par la direction ou un juriste : les mentions obligatoires, la tenue et la numérotation du registre, et l'absence du cadastre (décision 5). Prérequis du README avant de coder.
2. **Le complément d'adresse** (bâtiment, étage, porte) : utile aux trois features pour reconnaître un bien. À ajouter au format commun, avec l'accord de l'équipe.
3. **Les honoraires en pourcentage.** Le calcul est accepté (Brian, 2026-11-03) : il est fait par le script, jamais par le modèle. **Tranché (agente, via Daniel, 2026-11-04) :** le pourcentage s'applique au **net vendeur**. Exemple : bien à 300 000 €, 5 % TTC ajoutés, soit 15 000 € d'honoraires et 315 000 € affichés. L'agence a un barème dégressif de 10 % à 3 % du prix : c'est l'agent qui dicte le taux, Jarvis ne le propose jamais. Réglage du script : `base_pourcentage_honoraires` à `net_vendeur` dans `reglages.json` (fichier de Brian).
4. **La liste des obligatoires** (sections 3 et 4), à valider.
5. **Le cadastre.** Retiré en v1 parce que l'agent le connaît rarement de tête. Le mandat reste-t-il valable sans ?
6. **La durée de conservation** de chaque donnée (RGPD). L'état civil et le régime matrimonial sont plus sensibles que les données d'une estimation.

## 10. Contraintes techniques constatées dans Jarvis

- **Le « 100 % vocal ».** L'agent ne valide jamais d'action technique. La seule confirmation est le oui à « Je génère le mandat définitif ? », qui est une décision métier.
- **Où enregistrer.** Jarvis écrit uniquement dans `jarvis/workspace/`. Les fiches vont dans `jarvis/workspace/mandats/`, et le registre dans un fichier du même dossier.
- **Lire les estimations.** Le skill mandat doit pouvoir lire `jarvis/workspace/estimations/` sans le modifier.
- **Script de remplissage.** Le remplissage du modèle, les montants en lettres, le calcul des honoraires, le numéro du registre et le contrôle des obligatoires sont faits par un script (écrit par Brian), pas par le modèle d'IA. Deux commandes :
  - `apercu <fiche>` : remplit le modèle, affiche le brouillon à l'écran et renvoie la liste des champs manquants.
  - `valider <fiche>` : refuse s'il manque un champ obligatoire. Sinon, attribue le numéro, ajoute la ligne au registre et crée le PDF.
  Le script devra être ajouté aux commandes permises dans `jarvis/workspace/.claude/settings.json` (fichier commun : accord du responsable du socle).
- **Le modèle du mandat.** Texte du mandat à trous, en syntaxe Jinja2 : `{{ champ }}` pour un trou, `{% if %}` pour un paragraphe conditionnel (régime matrimonial, copropriété, estimation), `{% for %}` pour les propriétaires et les lots.
- **Vocabulaire.** Ajouter à `JARVIS_KEYWORDS` : mandat, mandant, tantièmes, Carrez, copropriété, régime matrimonial, acquêts, honoraires.
- **Skill.** Le skill de cette feature sera dans `jarvis/workspace/.claude/skills/mandat/`.

## 11. Données réelles : pas encore

Un mandat contient plus de données personnelles qu'une estimation : date et lieu de naissance, nationalité, régime matrimonial. Les règles de `data/mandats/README.md` s'appliquent : aucune donnée réelle tant que le stockage, le chiffrement (SOPS) et l'inférence en Europe (EUrouter) ne sont pas en place. **Les premiers tests se font avec 3 à 5 mandats fictifs**, à préparer dans `docs/exemples/`, dont deux biens à la même adresse pour tester la section 5.

## 12. Répartition du travail

Décidée avec Brian le 2026-11-03.

| Qui | Quoi |
|---|---|
| Amine | Le modèle du mandat à trous (Jinja2) et sa mise en page à l'écran (bandeau BROUILLON, champs remplis en vert, manquants en orange) |
| Amine | Les données fictives : agence (`agence.json`), propriétaires et biens (`exemples/`) |
| Amine | Le skill `jarvis/workspace/.claude/skills/mandat/SKILL.md` : ce que Jarvis demande, dans quel ordre, et quand il appelle le script |
| Amine | Les tests |
| Brian | Le script `apercu` / `valider` (section 10), avec un modèle d'exemple pour montrer la syntaxe. Livraison prévue le 2026-11-04 au soir au plus tard |
