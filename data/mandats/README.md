# Mandats

Feature du CRM de l'agence : gérer les mandats de vente confiés par les propriétaires, de la signature jusqu'à la vente ou la fin du mandat.

## Où on en est

Rien n'est spécifié ni codé. Ce dossier contient seulement ce README et un dossier `docs/` vide.

## Ta branche

Chaque développeur travaille sur sa propre branche, créée depuis `feature/mandats` :

```bash
git fetch origin
git switch -c <prenom>/mandats origin/feature/mandats
```

- **Ne modifie que `data/mandats/` et le skill de ta feature (`jarvis/workspace/.claude/skills/mandat/`).** Pour toucher à autre chose (fichiers communs, `data/schema/`, une autre feature), demande d'abord l'accord.
- **Ne fais ni merge, ni rebase, ni pull request, et ne pousse ni sur `main` ni sur `feature/mandats`.** Le responsable des fusions s'en charge. Préviens-le quand ton travail est prêt.

Les règles complètes sont dans [CONTRIBUTING.md](../../CONTRIBUTING.md), qui fait référence.

## Ce que tu as à faire

1. **Écrire la spécification** dans `docs/spec.md`, en répondant aux questions ci-dessous. Si une question ne s'applique pas, écris pourquoi.
2. **Faire valider le cadre légal** (voir plus bas) puis la spec complète par la direction de l'agence, avant d'écrire la moindre ligne de code.
3. **Préparer 3 à 5 mandats fictifs** dans `docs/exemples/`, pour pouvoir tester sans données réelles.
4. **Seulement ensuite**, écrire le skill à partir de `docs/modele-skill.md`, dans `jarvis/workspace/.claude/skills/mandat/`.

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
