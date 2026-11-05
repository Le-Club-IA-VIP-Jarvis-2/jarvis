<!--
Titre : « <Zone> : <ce que ça apporte, en une phrase> »
Exemples : « Mandat : saisie vocale du mandat simple de vente »,
« Socle : droits des 3 skills, garde-fou Windows, bibliothèques du mandat ».
Vérifie la base (la branche qui reçoit) : ce n'est pas toujours main, voir CONTRIBUTING.md.
Remplis chaque section. Si une section est vide, écris « Rien ».
-->

## Ce que fait la fonctionnalité
<!-- Ce que l'agent peut faire de plus, en deux ou trois phrases, sans jargon. -->

## Contenu
<!-- Ce qui change, par personne ou par commit, avec les dossiers touchés. -->

## Tests
<!-- Ce qui a été testé, comment le relancer, et le résultat. -->

## Ce qui n'est pas dans cette PR
<!-- Ce qui manque pour que ça marche de bout en bout, et où ce sera fait. -->

## Points ouverts
<!-- Les questions en attente (métier ou technique) et qui doit y répondre. -->

## Données
<!-- Fictives ou réelles. Aucune donnée réelle de client sans accord écrit. -->

## Avant de fusionner
- [ ] Base et compare sont les bonnes branches
- [ ] Files changed : uniquement la zone annoncée (la feature, ou les fichiers communs pour le socle)
- [ ] Aucun fichier sensible : pas de `.env`, pas de clé, pas de PDF ou de tableur avec des données réelles
- [ ] Aucun marqueur de conflit restant (`<<<<<<<`, `=======`, `>>>>>>>`)
- [ ] Tests : ils passent, et la description dit comment les relancer
- [ ] Socle : la cheffe d'équipe a donné son accord (sinon, cocher et écrire « sans objet »)
- [ ] Windows : testé sous Windows si la PR touche au garde-fou, aux droits ou aux bibliothèques
