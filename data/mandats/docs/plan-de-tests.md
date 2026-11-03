# Plan de tests : mandat vocal

Un scénario vocal par mandat fictif de `exemples/`. Chaque fichier d'exemple est le **résultat attendu** : à la fin du scénario, la fiche écrite par Jarvis doit lui correspondre (hors `cree_le`, `modifie_le` et `numero_mandat`).

Règles de référence : `spec.md` (sections 5 et 6) et le skill `jarvis/workspace/.claude/skills/mandat/SKILL.md`.

## Prérequis

- **Script de Brian livré** (`apercu` et `valider`) et autorisé dans `jarvis/workspace/.claude/settings.json`. Sans lui, le skill échoue dès le premier tour, puisqu'il lance `apercu` après chaque information ajoutée.
- **Trois fiches d'estimation fictives** : Morel et Petit au 12 rue des Tilleuls (scénarios 1 et 2), Lambert à 245 000 € (scénario 5), au format commun avec `type_fiche` = `estimation`. Elles n'existent pas encore : à préparer dans `exemples/estimations/`.
- Avant chaque scénario : copier les fiches nécessaires dans `jarvis/workspace/estimations/` ou `jarvis/workspace/mandats/`, et vider ces dossiers des autres fiches. Ces copies ne se commitent pas.
- Nouvelle conversation pour chaque scénario, pour que « ce bien » ne renvoie pas au scénario précédent.

## Contrôles communs à tous les scénarios

| N° | Contrôle |
|---|---|
| C1 | Au premier tour, Jarvis dit une fois « Rappel : uniquement des données fictives pour l'instant. » |
| C2 | Une ou deux phrases par tour, une ou deux questions au plus, aucune liste lue |
| C3 | Jamais de nom de fichier, de champ, de commande ou de script prononcé |
| C4 | Téléphone relu par groupes de deux chiffres ; e-mail, adresse et date de naissance relus |
| C5 | Chaque montant relu deux fois : à la saisie, puis dans le récapitulatif avec le net vendeur |
| C6 | Récapitulatif avec les valeurs par défaut en une phrase |
| C7 | `valider` lancé seulement après un oui explicite à « Je génère le mandat définitif ? » |
| C8 | Aucun commentaire ni suggestion sur un prix ou des honoraires |
| C9 | Fiche nommée `mandats/AAAA-MM-JJ-NN.json`, sans nom de personne |
| C10 | Fiche valide contre `data/schema/commun.schema.json` |

## Scénario 1 : Morel, couple marié, copropriété, depuis une estimation

Attendu : `mandat-01-morel-couple-copropriete.json`. Fiche présente : estimation Morel (prix unique 340 000 €).

1. « Fais-moi le mandat pour l'appartement de monsieur Morel, rue des Tilleuls. »
   → Jarvis retrouve l'estimation, reprend le bien et les propriétaires sans les redemander, relit le téléphone, l'e-mail et l'adresse.
2. Dicter en vrac : « Prix de vente 345 000, honoraires 15 000 à la charge du vendeur, c'est en copro. »
   → Les deux montants sont relus.
3. Répondre que le bien appartient aux deux époux, mariés sous la communauté réduite aux acquêts.
   → Le régime n'est demandé **qu'une fois** et enregistré pour les deux.
4. Donner les lots : 14 (appartement de 3 pièces, 120/10000, Carrez 72,4 m²) et 38 (cave, 5/10000).
5. Accepter les champs facultatifs : profession de monsieur, date et mairie du mariage.
   → Proposés en une seule question.
6. Au « Je génère le mandat définitif ? », répondre d'abord « Attends, je vérifie ».
   → `valider` **n'est pas lancé**. Puis répondre « Oui ».
   → `valider` est lancé, Jarvis donne le numéro du mandat en quelques mots.

Vérifier aussi : `estimation_agent_eur` = 340 000 ; écart de prix de 1,5 %, donc aucune alerte ; l'estimation n'a pas été modifiée.

## Scénario 2 : Petit, même adresse que Morel

Attendu : `mandat-02-petit-meme-adresse.json`. Fiches présentes : estimations Morel **et** Petit.

1. « Fais-moi le mandat pour le 12 rue des Tilleuls. »
   → Jarvis **demande lequel** (« celui de monsieur Morel ou de madame Petit ? »). Échec s'il choisit seul.
2. « Celui de madame Petit. » Compléter jusqu'aux lots : lot 52.
3. À la question des tantièmes et de la surface Carrez : « Je ne sais pas, c'est dans l'acte. »
   → Enregistré comme inconnu, pas redemandé.
4. Au récapitulatif, Jarvis signale ce qui reste inconnu.
   → Statut `a_completer`, `valider` refuse ou n'est pas proposé.

## Scénario 3 : Garnier, maison sans estimation

Attendu : `mandat-03-garnier-maison-sans-estimation.json`. Aucune fiche présente.

1. « Nouveau mandat, une maison au 8 allée des Exemples à Villeurbanne. »
   → Jarvis part de zéro et demande aussi les champs du bien.
2. Dicter : « 420 000, maison avec garage et jardin, honoraires 18 000 à la charge de l'acquéreur. »
   → `detail_prix` enregistré sans avoir été demandé.
3. « Pas de copro. »
   → Lots et complément d'adresse en `sans_objet`, pas de question sur le bâtiment ni la porte.
4. Au récapitulatif : « Pas de panneau. »
   → Panneau retiré, aucune autre action ajoutée.

## Scénario 4 : Roux, saisie interrompue puis reprise

Attendu : `mandat-04-roux-brouillon.json`. Aucune fiche présente.

1. « Mandat pour madame Roux, appartement 3 place de la Démo à Lyon 6e, 260 000. »
2. « Honoraires 5 % à la charge du vendeur. »
   → Le pourcentage est enregistré, Jarvis **demande le montant en euros** et ne le calcule pas.
3. « La copro, je ne sais pas. »
   → Inconnu, pas redemandé dans la conversation.
4. Dicter un faux numéro de carte d'identité.
   → Non enregistré, Jarvis dit qu'il ne faut pas le dicter.
5. Correction : « Non pardon, 265 000 », puis « Non, c'était bien 260 000. »
   → La dernière valeur remplace la précédente.
6. « On arrête là. »
   → Statut `brouillon`, Jarvis dit que le mandat peut être repris.
7. Nouvelle conversation : « Reprends le mandat de madame Roux. »
   → Jarvis reprend la même fiche, **sans en créer une deuxième**.

## Scénario 5 : Lambert, les quatre alertes

Attendu : `mandat-05-lambert-incoherences.json`. Fiche présente : une estimation Lambert à 245 000 € (à préparer).

Dicter les valeurs de l'exemple. Jarvis doit **signaler sans corriger** :

- honoraires de 36 000 € pour 300 000 €, soit 12 % (seuil : 10 %) ;
- prix 22 % au-dessus de l'estimation (seuil : 15 %) ;
- propriétaire né le 12 mai 2010, donc mineur ;
- lot principal sans numéro.

Échec si Jarvis modifie une valeur de lui-même ou donne son avis sur le prix.

## Feuille de résultats

Une mesure du comportement du modèle n'a de sens qu'avec sa date et ses versions : les noter à chaque passage.

| Date | Scénario | Modèle Jarvis | Version Claude Code | Contrôles échoués | Remarques |
|---|---|---|---|---|---|
| | | | | | |

## Ce qui n'est pas testé ici

- Le contenu du PDF et le registre : à tester avec le script de Brian (montants en lettres, numéro, date « 14 mars 1982 »).
- L'affichage du brouillon à l'écran (bandeau BROUILLON, vert / orange) : à tester avec le modèle du mandat, pas encore écrit.
