# Acquéreurs

Feature du CRM de l'agence : suivre les personnes qui cherchent à acheter (critères, financement, visites) et les rapprocher des biens en mandat.

## Où on en est

Rien n'est spécifié ni codé. Ce dossier contient seulement ce README et un dossier `docs/` vide.

## Ta branche

Tout le travail sur cette feature se fait dans la branche **`feature/acquereurs`**, jamais directement sur `main`.

```bash
git fetch origin
git switch feature/acquereurs          # la première fois, git crée ta copie locale de la branche
git pull
# ... tu travailles dans data/acquereurs/ ...
git add data/acquereurs
git commit -m "acquereurs : ce que tu as fait"
git push
```

- **Ne modifie que `data/acquereurs/`.** Si tu dois toucher autre chose (README racine, `jarvis/`, une autre feature), préviens l'équipe avant.
- **Récupère régulièrement les nouveautés de `main`** : `git fetch origin && git merge origin/main`.
- **Quand la spec est prête**, ouvre une pull request de `feature/acquereurs` vers `main` et fais-la relire par quelqu'un d'autre.

## Ce que tu as à faire

1. **Écrire la spécification** dans `docs/spec.md`, en répondant aux questions ci-dessous. Si une question ne s'applique pas, écris pourquoi.
2. **La faire valider** par la direction de l'agence avant d'écrire la moindre ligne de code.
3. **Préparer 3 à 5 acquéreurs fictifs** dans `docs/exemples/`, pour pouvoir tester sans données réelles.
4. **Seulement ensuite**, choisir la forme technique (skill AI OS, outil JARVIS ou autre). Ce choix n'est pas encore fait.

## Questions à trancher

**Le contact**
- Comment un acquéreur arrive-t-il : appel, portail, visite, recommandation ?
- Quel consentement recueille-t-on pour garder ses données et le recontacter ?

**Les critères de recherche**
- Lesquels : budget, secteurs, type de bien, surface, nombre de pièces ?
- Lesquels sont indispensables, et lesquels seulement souhaitables ?

**Le financement**
- Que vérifie-t-on : apport, accord de principe bancaire, vente d'un autre bien en cours ?

**Le suivi**
- Quels statuts : nouveau, qualifié, en visites, offre faite, acheté, perdu, inactif ?
- Comment garde-t-on l'historique des visites et des retours ?
- Au bout de combien de temps sans contact archive-t-on ou supprime-t-on un acquéreur ?

**Le rapprochement avec les mandats**
- Comment décide-t-on qu'un bien correspond : critères stricts, ou avec une tolérance (par exemple un budget dépassé de 5 %) ?
- Qui est prévenu, l'agent ou l'acquéreur, et comment ?

## Lien avec les autres features

Les acquéreurs sont rapprochés des **mandats** (`../mandats/`). La spec du rapprochement doit être cohérente des deux côtés : mettez-vous d'accord avec la personne chargée des mandats.

## Règles pour les données

Cette feature est celle qui contient **le plus de données personnelles**. Ces règles s'appliquent donc encore plus strictement ici :

- **Aucune donnée réelle de client** dans ce dossier tant que le stockage et le chiffrement (SOPS) ne sont pas en place. Utilise des exemples fictifs.
- **Ne confie pas de données réelles à JARVIS** tant que Claude Code ne passe pas par EUrouter : aujourd'hui il utilise ton abonnement Claude, sans garantie d'inférence en Europe. Même ensuite, Claude Code garde les conversations en clair sur le disque.
- **Ne collecte que ce qui sert vraiment** (RGPD), et indique dans la spec combien de temps on garde chaque information.
