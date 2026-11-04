# Acquéreurs

Feature du CRM de l'agence : suivre les personnes qui cherchent à acheter (critères, financement, visites) et les rapprocher des biens en mandat.

## Où on en est

- **Spécification :** `docs/spec.md`, proposition à valider par la direction.
- **Documentation pour l'équipe :** [docs/nouvel-acquereur.md](docs/nouvel-acquereur.md) (fichiers, données, variables, tests).
- **Exemples fictifs :** 3 acquéreurs dans `docs/exemples/`, et le stock d'une agence fictive sur deux secteurs (Haut-Rhin et nord de Lyon) en paquet Poliris dans `docs/exemples/flux/` : 105 annonces validées, avec illustrations.
- **Prix du secteur :** médianes et tendances DVF des communes lyonnaises dans `docs/exemples/dvf-cache.json` (agrégats de données publiques, aucune vente individuelle). Pas de DVF en Alsace-Moselle : pour le Haut-Rhin, repères des notaires d'Alsace-Moselle (ventes 2024) dans `docs/exemples/reperes-notaires-haut-rhin.json`.
- **Skill :** `jarvis/workspace/.claude/skills/acquereur/`. Import du stock, fiche, rapprochement tolérant avec les mandats de l'équipe, prix et tendance du secteur, repère des notaires dans le Haut-Rhin, carte, envoi après le « oui » de l'agent.
- **Brancher un vrai stock :** `JARVIS_FLUX_ANNONCES=/chemin/export.zip` (ou une URL) dans `jarvis/.env`, puis « mets à jour le stock ».

## Tester

Les tests n'ont besoin d'aucune clé ni de réseau :

```bash
# venv de Jarvis activé
python jarvis/workspace/.claude/skills/acquereur/tests/test_rapprochement.py
```

À la voix ou au clavier, dans Jarvis : « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros », « Côté Lyon », « C'est cher pour le quartier ? », puis « Oui, envoie-la ». La carte s'ouvre à l'écran, et le mail est dans `jarvis/workspace/acquereurs/envois/`.

> [!IMPORTANT]
> Claude Code ignore les droits de `jarvis/workspace/.claude/settings.json` tant que le dossier n'a pas été approuvé. Une seule fois par poste : lance `claude` dans le dossier du dépôt, accepte la question de confiance, puis quitte. Sans ça, Jarvis répond qu'il ne peut pas lancer la recherche.

## Ta branche

Chaque développeur travaille sur sa propre branche, créée depuis `feature/acquereurs` :

```bash
git fetch origin
git switch -c <prenom>/acquereurs origin/feature/acquereurs
```

- **Ne modifie que `data/acquereurs/` et le skill de ta feature (`jarvis/workspace/.claude/skills/acquereur/`).** Pour toucher à autre chose (fichiers communs, `data/schema/`, une autre feature), demande d'abord l'accord.
- **Ne fais ni merge, ni rebase, ni pull request, et ne pousse ni sur `main` ni sur `feature/acquereurs`.** Le responsable des fusions s'en charge. Préviens-le quand ton travail est prêt.

Les règles complètes sont dans [CONTRIBUTING.md](../../CONTRIBUTING.md), qui fait référence.

## Ce que tu as à faire

1. **Écrire la spécification** dans `docs/spec.md`, en répondant aux questions ci-dessous. Si une question ne s'applique pas, écris pourquoi.
2. **La faire valider** par la direction de l'agence avant d'écrire la moindre ligne de code.
3. **Préparer 3 à 5 acquéreurs fictifs** dans `docs/exemples/`, pour pouvoir tester sans données réelles.
4. **Seulement ensuite**, écrire le skill à partir de `docs/modele-skill.md`, dans `jarvis/workspace/.claude/skills/acquereur/`.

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
