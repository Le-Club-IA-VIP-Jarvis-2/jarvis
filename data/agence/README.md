# Le dossier de l'agence

Les documents produits par Jarvis pour les trois fonctions, rangés par année puis par type, au sein du socle AI OS :

```
data/agence/
├── index.md          liste lisible : date, document, client, fichier
├── index.json        la même liste, pour les scripts
└── <année>/
    ├── acquereurs/        fiches acquéreur (.json)
    ├── selections/        sélections envoyées (PDF)
    ├── fiches-acquereur/  fiches acquéreur imprimables (PDF)
    ├── mails/             mails de sélection (.eml)
    ├── mandats/           fiches et PDF des mandats validés
    ├── estimations/       fiches d'estimation (.json)
    └── avis-de-valeur/    avis de valeur (PDF)
```

- **Qui l'écrit.** Le skill `agence` (`jarvis/workspace/.claude/skills/agence/`), appelé à la fin des scripts des fonctions : `rapprocher.py` et `envoyer_selection.py` (acquéreurs), `carte_estimation.py` (estimation), `voir_mandats.py` (mandats validés par le skill d'Amine). Il recopie, il ne déplace rien : `jarvis/workspace/` reste le dossier de travail de Jarvis.
- **La mémoire.** Le même skill tient un fait utile par client dans `memory/clients.md`, par exemple « 04/11 Mme Sophie Bernard cherche : appartement, 3 pièces et plus, jusqu'à 250 000 €, balcon ».
- **Les droits.** Dans `jarvis/workspace/.claude/settings.json`, ce dossier est le seul ouvert en écriture à Jarvis (`Edit(../../data/agence/**)`), sans aucun fichier `.env`.
- **Rien n'est versionné ici** sauf ce README et `.gitkeep` : tout le reste est ignoré par git (`.gitignore` à la racine), comme `memory/clients.md`. Les données sont fictives tant que le stockage chiffré (SOPS) n'est pas en place.
