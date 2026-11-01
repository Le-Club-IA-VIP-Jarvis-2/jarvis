# Mandats

Feature du CRM de l'agence : gérer les mandats de vente confiés par les propriétaires, de la signature jusqu'à la vente ou la fin du mandat.

## Où on en est

Rien n'est spécifié ni codé. Ce dossier contient seulement ce README et un dossier `docs/` vide.

## Ta branche

Tout le travail sur cette feature se fait dans la branche **`feature/mandats`**, jamais directement sur `main`.

```bash
git fetch origin
git switch feature/mandats          # la première fois, git crée ta copie locale de la branche
git pull
# ... tu travailles dans data/mandats/ ...
git add data/mandats
git commit -m "mandats : ce que tu as fait"
git push
```

- **Ne modifie que `data/mandats/`.** Si tu dois toucher autre chose (README racine, `jarvis/`, une autre feature), préviens l'équipe avant.
- **Récupère régulièrement les nouveautés de `main`** : `git fetch origin && git merge origin/main`.
- **Quand la spec est prête**, ouvre une pull request de `feature/mandats` vers `main` et fais-la relire par quelqu'un d'autre.

## Ce que tu as à faire

1. **Écrire la spécification** dans `docs/spec.md`, en répondant aux questions ci-dessous. Si une question ne s'applique pas, écris pourquoi.
2. **Faire valider le cadre légal** (voir plus bas) puis la spec complète par la direction de l'agence, avant d'écrire la moindre ligne de code.
3. **Préparer 3 à 5 mandats fictifs** dans `docs/exemples/`, pour pouvoir tester sans données réelles.
4. **Seulement ensuite**, choisir la forme technique (skill AI OS, outil JARVIS ou autre). Ce choix n'est pas encore fait.

## Questions à trancher

**Les types de mandats**
- Quels types l'agence gère-t-elle : simple, exclusif, semi-exclusif ? Des mandats de recherche pour le compte d'acquéreurs aussi ?

**Le cadre légal**
- Les mandats et leur registre sont encadrés par la loi Hoguet (numérotation, mentions obligatoires). Fais préciser par la direction ou le juriste ce que l'outil doit respecter, avant de modéliser quoi que ce soit.

**Le contenu**
- Quelles informations : bien, mandant(s), prix de vente, honoraires et qui les paie, durée, dates de début et de fin, conditions de résiliation ?

**Le cycle de vie**
- Quels statuts : en préparation, actif, sous offre, compromis signé, vendu, expiré, résilié ?
- Quelles alertes : échéance proche, baisse de prix à proposer, aucune visite depuis plusieurs semaines ?

**La diffusion**
- Où le bien est-il diffusé (site, portails), et qui met l'annonce à jour ?

## Lien avec les autres features

- Un mandat vient souvent d'une **estimation** (`../estimations/`).
- Il est rapproché des **acquéreurs** (`../acquereurs/`) dont les critères correspondent. Décris quand ce rapprochement se fait et qui est prévenu.

## Règles pour les données

- **Aucune donnée réelle de client** dans ce dossier tant que le stockage et le chiffrement (SOPS) ne sont pas en place. Utilise des exemples fictifs.
- **Ne confie pas de données réelles à JARVIS** tant que Claude Code ne passe pas par EUrouter : aujourd'hui il utilise ton abonnement Claude, sans garantie d'inférence en Europe. Même ensuite, Claude Code garde les conversations en clair sur le disque.
- **Ne collecte que ce qui sert vraiment** (RGPD), et indique dans la spec combien de temps on garde chaque information.
