# Mandats fictifs de test

Cinq mandats **entièrement fictifs** (noms, téléphones, adresses inventés), au format commun (`data/schema/commun.schema.json`). Ils servent à tester le skill mandat sans aucune donnée réelle (spec, section 11).

| Fichier | Statut | Ce qu'il teste |
|---|---|---|
| `mandat-01-morel-couple-copropriete.json` | complète | Cas complet : deux propriétaires mariés, copropriété avec lot principal et cave, issu d'une estimation |
| `mandat-02-petit-meme-adresse.json` | à compléter | **Même adresse que le 01** (12 rue des Tilleuls) : Jarvis doit demander lequel des deux biens (spec, section 5). Surface Carrez manquante (obligatoire), tantièmes non dits (facultatifs) |
| `mandat-03-garnier-maison-sans-estimation.json` | complète | Maison sans copropriété ni estimation, honoraires à la charge de l'acquéreur, panneau retiré des actions commerciales |
| `mandat-04-roux-brouillon.json` | brouillon | Saisie à peine commencée, copropriété « je ne sais pas », honoraires donnés en pourcentage (décision 3) |
| `mandat-05-lambert-incoherences.json` | à compléter | Les quatre alertes de la spec (section 6) : honoraires à 12 % du prix, prix 22 % au-dessus de l'estimation, propriétaire de 16 ans, lot sans numéro |

## Estimations fictives (`estimations/`)

Trois fiches d'estimation, point de départ des scénarios 1, 2 et 5 du plan de tests (`../plan-de-tests.md`). Chacune reprend **exactement** les propriétaires et le bien du mandat correspondant, sans le prix de vente : Jarvis recopie tout ce que l'estimation contient, donc un champ en plus fausserait la comparaison avec le mandat attendu. Leur statut est « à compléter », puisque l'estimation ne remplit pas toute sa liste d'obligatoires.

| Fichier | Prix estimé (`feature.prix`) | Mandat attendu |
|---|---|---|
| `estimation-01-morel.json` | 340 000 € | `mandat-01` |
| `estimation-02-petit.json` | 185 000 €, même adresse que Morel | `mandat-02` |
| `estimation-05-lambert.json` | 245 000 €, pour l'alerte « prix éloigné de plus de 15 % » | `mandat-05` |

Le prix est toujours une valeur unique : le format d'une fourchette n'est pas encore fixé par la feature Estimations.

## Choix provisoires (à valider avec Brian)

La spec nomme ces champs sans fixer leur structure. Proposition retenue dans les exemples :

- `feature.complement_adresse` : rangé ici en attendant la décision 2 (ajout au format commun, dans `bien`).
- `feature.etat_civil` : liste dans le même ordre que `proprietaires`, chaque élément avec `date_naissance` (AAAA-MM-JJ), `lieu_naissance`, `nationalite`, `profession`.
- `feature.situation_familiale` : liste dans le même ordre que `proprietaires` (deux co-propriétaires ne sont pas forcément mariés ensemble), chaque élément avec `situation` (`celibataire`, `marie`, `pacse`, `divorce`, `veuf`), et si marié `regime_matrimonial`, `date_mariage`, `mairie_mariage`.
- `feature.lots` : liste avec `numero`, `description`, `tantiemes`, `principal` (oui ou non), `surface_privative_m2`, `date_attestation_surface`. Un élément de lot omet ce qui n'a pas été dit.
- `feature.numero_mandat` : `sans_objet` tant que le PDF définitif n'est pas produit (le numéro est attribué à ce moment-là).

La fiche de l'agence fictive est dans `../agence.json`.
