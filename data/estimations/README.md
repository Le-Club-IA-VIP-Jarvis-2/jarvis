# Estimations

Feature du CRM de l'agence : gérer les demandes d'estimation d'un bien, du premier contact jusqu'à l'avis de valeur, puis la conversion éventuelle en mandat.

## Où on en est

Une proposition de spécification et les fiches d'origine sont dans `docs/`, à faire valider. Un premier skill existe : `jarvis/workspace/.claude/skills/estimation/`.

## Ta branche

Chaque développeur travaille sur sa propre branche, créée depuis `feature/estimations` :

```bash
git fetch origin
git switch -c <prenom>/estimations origin/feature/estimations
```

- **Ne modifie que `data/estimations/` et le skill de ta feature (`jarvis/workspace/.claude/skills/estimation/`).** Pour toucher à autre chose (fichiers communs, `data/schema/`, une autre feature), demande d'abord l'accord.
- **Ne fais ni merge, ni rebase, ni pull request, et ne pousse ni sur `main` ni sur `feature/estimations`.** Le responsable des fusions s'en charge. Préviens-le quand ton travail est prêt.

Les règles complètes sont dans [CONTRIBUTING.md](../../CONTRIBUTING.md), qui fait référence.

## Ce que tu as à faire

1. **Écrire la spécification** dans `docs/spec.md`, en répondant aux questions ci-dessous. Si une question ne s'applique pas, écris pourquoi.
2. **La faire valider** par la direction de l'agence avant d'écrire la moindre ligne de code.
3. **Préparer 3 à 5 estimations fictives** dans `docs/exemples/`, pour pouvoir tester sans données réelles.
4. **Seulement ensuite**, écrire le skill à partir de `docs/modele-skill.md`, dans `jarvis/workspace/.claude/skills/estimation/`.

## Questions à trancher

**La demande**
- Qui demande une estimation, et par quel canal (téléphone, site, agence, portail) ?
- Quelles informations recueille-t-on au premier contact ?

**Le bien**
- Quelles caractéristiques sont obligatoires : adresse, type, surface, nombre de pièces, étage, état, DPE, extérieurs, stationnement ?

**La méthode**
- Sur quoi se base l'estimation : ventes comparables (par exemple les données publiques DVF), grille interne, expérience de l'agent ?
- Donne-t-on un prix unique ou une fourchette ?

**Le livrable**
- Que remet-on au propriétaire : avis de valeur écrit, oral, rapport détaillé ?
- Qui le rédige et qui le valide ?

**Le suivi**
- Quels statuts : demandée, visite planifiée, avis remis, relancée, convertie en mandat, perdue ?
- Quand et comment relancer un propriétaire qui n'a pas signé ?

## Lien avec les autres features

Une estimation réussie peut devenir un **mandat** (`../mandats/`). Note dans la spec quelles informations doivent passer de l'une à l'autre sans ressaisie.

## Règles pour les données

- **Aucune donnée réelle de client** dans ce dossier tant que le stockage et le chiffrement (SOPS) ne sont pas en place. Utilise des exemples fictifs.
- **Ne confie pas de données réelles à JARVIS** tant que Claude Code ne passe pas par EUrouter : aujourd'hui il utilise ton abonnement Claude, sans garantie d'inférence en Europe. Même ensuite, Claude Code garde les conversations en clair sur le disque.
- **Ne collecte que ce qui sert vraiment** (RGPD), et indique dans la spec combien de temps on garde chaque information.
