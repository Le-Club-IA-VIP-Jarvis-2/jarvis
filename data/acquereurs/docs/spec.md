# Nouvel acquéreur avec Jarvis : spécification

**État : proposition à valider par la direction.** Rédigée par Sébastien. Le skill `jarvis/workspace/.claude/skills/acquereur/` l'applique déjà, pour la démo du hackathon, sur des données fictives. Les tolérances et la liste des champs obligatoires ci-dessous sont des propositions, pas des règles de l'agence.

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

Une fiche de bien est **en vente** quand elle a un `bien.prix_vente_eur` renseigné, quel que soit son type de fiche. Le script lit :

| Dossier | Contenu |
|---|---|
| `data/acquereurs/docs/exemples/biens/` | 15 biens fictifs de démonstration, au format commun, en fiches `mandat` |
| `jarvis/workspace/mandats/` | Les mandats créés par Jarvis (feature Mandats) |
| `jarvis/workspace/biens/` | La fiche de bien commune, si l'équipe la range à part (proposition d'Amine) |

Une estimation sans prix de vente n'est pas proposée : le bien n'est pas encore en vente. Les biens de démonstration utilisent aussi trois champs de `feature` déjà définis par la spec Estimations : `secteur`, `services_proximite` et `points_positifs`, qui servent à chercher « près de la gare » ou « piscine ».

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

Écrite par le script dans `jarvis/workspace/acquereurs/cartes/<fiche>.html`, page autonome sans script : la fiche de l'acquéreur (nom, coordonnées, critères en étiquettes, les souhaités en pointillés), les biens numérotés avec prix, atouts et alertes, les pistes proches avec ce qui ne va pas, et l'état de l'envoi. Les numéros permettent de dire « sans le deuxième ».

## 6. L'envoi

- Seulement après un « oui » de l'agent à la question « Je lui envoie la sélection ? ». Le script refuse de tourner sans l'option `--confirme`.
- **Pour la démo**, rien ne part sur internet : le mail est enregistré en `.eml` (il s'ouvre dans n'importe quelle messagerie) et en `.html` dans `jarvis/workspace/acquereurs/envois/`, et l'envoi est noté dans la fiche (`feature.envois`). Jarvis le dit honnêtement.
- Le mail ne montre que les biens retenus, sans les alertes internes.
- Le vrai envoi passera par un connecteur de messagerie (Composio ou Gmail), à décider avec l'équipe (décision 3).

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
- **Rapprochement :** tolérant, voir la section 4. C'est l'agent qui est prévenu, à l'écran et à la voix, et l'acquéreur seulement après son accord.

## 9. Décisions à prendre

1. **Ajouter au format commun** les critères `exterieur`, `parking`, `ascenseur`, `cave`, `etage_minimum`, `dpe_maximum`, `etats_general`, `proximite`, `mots_cles`, et un champ texte `secteur` au bien (aujourd'hui dans `feature` de l'estimation). Le README du format le prévoit sur proposition de cette feature.
2. **Les tolérances** (5 % et 10 % sur le budget, 10 % et 20 % sur la surface) : à faire valider par la direction.
3. **Le vrai envoi :** quel connecteur, et depuis quelle adresse de l'agence.
4. **La durée de conservation** des fiches acquéreurs (RGPD).

## 10. Données réelles : pas encore

Cette feature contient le plus de données personnelles. Les règles de `data/acquereurs/README.md` s'appliquent : aucune donnée réelle tant que le stockage, le chiffrement (SOPS) et l'inférence en Europe (EUrouter) ne sont pas en place. Les adresses mail de test finissent en `.invalid`, un domaine qui ne peut recevoir aucun mail.
