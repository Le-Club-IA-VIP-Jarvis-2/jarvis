# Ouvrir et remplir une pull request

Ce guide s'adresse au responsable des fusions. Les développeurs, eux, n'ouvrent pas de pull request (voir `CONTRIBUTING.md`) : ils poussent leur branche et préviennent le responsable.

## Quand ouvrir une pull request

| De | Vers | Quand |
|---|---|---|
| `<prenom>/<feature>` | `feature/<feature>` | Un développeur dit que son travail est prêt |
| `feature/<feature>` | `main` | La feature est testée et prête à être assemblée avec les autres |
| `<prenom>/socle` | `main` | Un changement des fichiers communs est prêt |

Jamais de pull request d'une branche de développeur directement vers `main`.

## Ouvrir la pull request sur GitHub

1. Onglet **Pull requests**, puis **New pull request**.
2. Choisis **base** (la branche qui reçoit) et **compare** (la branche qui apporte le travail). GitHub propose `main` par défaut : vérifie toujours la base.
3. Remplis le titre et la description avec le modèle ci-dessous.
4. Clique sur **Create pull request**.

Ignore les bandeaux jaunes « Compare & pull request » qui apparaissent après un push : ils proposent toujours `main` comme base, ce qui est souvent faux.

## Le titre

`<Zone> : <ce que ça apporte, en une phrase>`

Exemples :
- `Mandat : saisie vocale du mandat simple de vente`
- `Socle : droits des 3 skills, garde-fou Windows, bibliothèques du mandat`

## La description

Copie ce modèle et remplis chaque section. Si une section est vide, écris « Rien ».

```markdown
## Ce que fait la fonctionnalité
Ce que l'agent peut faire de plus, en deux ou trois phrases, sans jargon.

## Contenu
Ce qui change, par personne ou par commit, avec les dossiers touchés.

## Tests
Ce qui a été testé, comment le relancer, et le résultat.

## Ce qui n'est pas dans cette PR
Ce qui manque pour que ça marche de bout en bout, et où ce sera fait.

## Points ouverts
Les questions en attente (métier ou technique) et qui doit y répondre.

## Données
Fictives ou réelles. Aucune donnée réelle de client sans accord écrit.
```

## Avant de cliquer sur « Merge »

- [ ] **Base et compare** sont les bonnes branches.
- [ ] **Files changed** : les fichiers touchés sont uniquement ceux de la zone annoncée (la feature, ou les fichiers communs pour le socle).
- [ ] **Aucun fichier sensible** : pas de `.env`, pas de clé, pas de PDF ou de tableur avec des données réelles.
- [ ] **Tests** : ils passent, et la description dit comment les relancer.
- [ ] **Socle** : la cheffe d'équipe a donné son accord.
- [ ] **Windows** : si la PR touche au garde-fou, aux droits ou aux bibliothèques, un membre sous Windows l'a testée.

## Fusionner

- Choisis **Create a merge commit**. N'utilise pas « Squash and merge » : il effacerait l'historique de chaque développeur.
- Ne supprime pas la branche du développeur après la fusion, il continue souvent dessus.

## Après la fusion

Préviens sur Discord, dans le salon de la feature : ce qui est fusionné, dans quelle branche, et ce que chacun doit faire (par exemple relancer `start.sh` ou `start.bat` pour installer de nouvelles bibliothèques).
