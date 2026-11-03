# Données communes

Le format partagé par les features Estimations, Mandats et Acquéreurs. Il permet à une estimation de devenir un mandat sans ressaisie, et de rapprocher les mandats des acquéreurs.

**État : version 1.** Elle vient des deux fiches d'estimation et de la structure du mandat. Tout changement se propose à l'équipe avant d'être fait ici.

La référence technique est `commun.schema.json`. Un exemple fictif est dans `exemples/`. Le vocabulaire métier est dans `glossaire.md`.

## Les règles

- Utilise ces noms tels quels. N'en crée pas de variante, comme `tel` pour `telephone`.
- Un champ utile à une seule feature va dans `feature` et se décrit dans sa spec.
- Un champ utile à plusieurs features s'ajoute ici, pour tout le monde.
- Pas de donnée réelle de client ici ni dans les exemples.

## La structure d'une fiche

| Clé | Contenu |
|---|---|
| `version_schema` | Version du format, 1 pour l'instant |
| `type_fiche` | `estimation`, `mandat` ou `acquereur` |
| `statut_saisie` | `brouillon`, `a_completer` ou `complete` |
| `cree_le`, `modifie_le` | Dates au format AAAA-MM-JJ |
| `proprietaires` | Liste de personnes, car un bien peut en avoir plusieurs |
| `contact` | La personne, pour un acquéreur |
| `bien` | Le bien à estimer ou à vendre |
| `criteres` | Ce que cherche un acquéreur |
| `feature` | Les champs propres à la feature |

Le suivi commercial (avis remis, relancé, vendu...) reste propre à chaque feature : `statut_saisie` indique seulement si la fiche est remplie.

## Le format d'un champ

Chaque champ a un état, et une valeur s'il est renseigné :

```json
{ "etat": "renseigne", "valeur": 72 }
{ "etat": "inconnu" }
{ "etat": "sans_objet" }
```

| État | Sens |
|---|---|
| `renseigne` | La valeur est connue |
| `inconnu` | La personne a dit qu'elle ne savait pas |
| `sans_objet` | Le champ ne s'applique pas, par exemple l'étage d'une maison |
| Champ absent | Le sujet n'a jamais été abordé |

La valeur n'est jamais inventée : si un ascenseur n'est pas mentionné, le champ reste absent et ne vaut pas « non ».

## Une personne

| Champ | Valeur |
|---|---|
| `civilite` | `monsieur`, `madame`, `societe` |
| `nom`, `prenom` | Texte |
| `telephone` | 10 chiffres sans espace |
| `email` | Adresse e-mail |
| `adresse_personnelle` | Texte |

## Le bien

| Champ | Valeur |
|---|---|
| `voie` | Numéro et rue |
| `code_postal` | 5 chiffres |
| `ville` | Texte |
| `type_bien` | `appartement`, `maison`, `terrain`, `local_commercial`, `immeuble`, `autre` |
| `surface_habitable_m2`, `surface_terrain_m2` | Nombre, en m² |
| `pieces`, `chambres` | Nombre entier |
| `etage`, `etages_total` | Nombre entier, rez-de-chaussée = 0 |
| `annee_construction` | Année, sur 4 chiffres. « Années 70 » s'enregistre 1970 |
| `annee_approximative` | Oui si l'année est une estimation |
| `exposition` | Texte |
| `parking`, `exterieur`, `cave`, `grenier` | `present` (oui ou non) et `detail` en texte |
| `ascenseur` | Oui ou non |
| `etat_general` | `neuf`, `renove`, `a_renover` |
| `etat_copropriete` | `tres_bon`, `bon`, `mauvais` |
| `chauffage_mode` | `individuel`, `collectif` |
| `chauffage_energie` | Texte |
| `dpe` | `A` à `G`, ou `non_realise` |
| `taxe_fonciere_annuelle_eur` | Montant annuel, en euros |
| `charges_annuelles_eur` | Charges courantes de copropriété, montant annuel en euros. Un montant donné au mois est multiplié par 12 et confirmé |

`prix_vente_eur` est le prix de mise en vente du mandat. Une estimation ne le remplit pas : son prix estimé reste dans `feature`.

## Les critères d'un acquéreur

Ils reprennent les valeurs du bien pour que le rapprochement compare les mêmes champs. Une fourchette peut n'avoir qu'un minimum ou qu'un maximum.

| Critère | Valeur | Comparé à |
|---|---|---|
| `types_bien` | Liste de types | `type_bien` |
| `villes` | Liste de villes | `ville` |
| `surface_habitable_m2` | `minimum`, `maximum` | `surface_habitable_m2` |
| `pieces` | `minimum`, `maximum` | `pieces` |
| `chambres` | `minimum`, `maximum` | `chambres` |
| `budget_eur` | `minimum`, `maximum` | `prix_vente_eur` |

D'autres critères (parking, extérieur, étage) pourront s'ajouter sur proposition de la feature Acquéreurs.

## Ce qui reste propre à une feature

- **Estimations :** projet, mode de rendu, qualification, prix estimé, points positifs et négatifs
- **Mandats :** numéro, type, honoraires, dates, état civil, lots et cadastre
- **Acquéreurs :** délai, financement

Ces listes sont indicatives : chaque spec les précise.
