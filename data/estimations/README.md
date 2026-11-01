# Estimations

Feature du CRM de l'agence : gérer les demandes d'estimation d'un bien, du premier contact jusqu'à l'avis de valeur, puis la conversion éventuelle en mandat.

## Où on en est

Rien n'est spécifié ni codé. Ce dossier contient seulement ce README et un dossier `docs/` vide.

## Ta branche

Tout le travail sur cette feature se fait dans la branche **`feature/estimations`**, jamais directement sur `main`.

```bash
git fetch origin
git switch feature/estimations          # la première fois, git crée ta copie locale de la branche
git pull
# ... tu travailles dans data/estimations/ ...
git add data/estimations
git commit -m "estimations : ce que tu as fait"
git push
```

- **Ne modifie que `data/estimations/`.** Si tu dois toucher autre chose (README racine, `jarvis/`, une autre feature), préviens l'équipe avant.
- **Récupère régulièrement les nouveautés de `main`** : `git fetch origin && git merge origin/main`.
- **Quand la spec est prête**, ouvre une pull request de `feature/estimations` vers `main` et fais-la relire par quelqu'un d'autre.

## Ce que tu as à faire

1. **Écrire la spécification** dans `docs/spec.md`, en répondant aux questions ci-dessous. Si une question ne s'applique pas, écris pourquoi.
2. **La faire valider** par la direction de l'agence avant d'écrire la moindre ligne de code.
3. **Préparer 3 à 5 estimations fictives** dans `docs/exemples/`, pour pouvoir tester sans données réelles.
4. **Seulement ensuite**, choisir la forme technique (skill AI OS, outil JARVIS ou autre). Ce choix n'est pas encore fait.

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
