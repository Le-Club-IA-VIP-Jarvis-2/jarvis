# Travailler sur le projet Jarvis

**Ce document fait référence.** S'il contredit un autre fichier (README, `docs/`, `.serena/`, un ancien message), c'est lui qui s'applique. Si tu repères une contradiction, signale-la.

## Les deux Claude

| | Claude de développement | Jarvis |
|---|---|---|
| **Lancé depuis** | La racine du projet | `jarvis/workspace/`, par le serveur |
| **Sert à** | Construire le projet | Répondre à l'utilisateur, à la voix |
| **Configuration** | `CLAUDE.md`, et ce document | `jarvis/jarvis.md`, `jarvis/workspace/.claude/` |

Le code et les réglages de Jarvis se modifient avec le Claude de développement, jamais depuis la voix.

## Les branches

Chaque développeur travaille **sur sa propre branche**, créée depuis la branche de sa feature :

```bash
git fetch origin
git switch -c <prenom>/<feature> origin/feature/<feature>
```

| Tu peux | Tu ne fais jamais |
|---|---|
| Commiter sur ta branche | Travailler sur la branche d'un autre |
| Pousser ta branche : `git push -u origin <prenom>/<feature>` | Pousser sur `main` ou sur une branche `feature/` |
| Prévenir le responsable des fusions quand ton travail est prêt | Faire un merge, un rebase ou une pull request |
| | Utiliser `git push --force` |

**Les fusions et la mise à jour de ta branche sont faites par le responsable des fusions.** Avant de commiter, vérifie ta branche avec `git status`, et ajoute tes fichiers un par un, sans `git add .`.

## Les pull requests (responsable des fusions)

Les développeurs n'ouvrent pas de pull request : ils poussent leur branche et préviennent le responsable des fusions. Cette section s'adresse à lui.

### Quand ouvrir une pull request

| De | Vers | Quand |
|---|---|---|
| `<prenom>/<feature>` | `feature/<feature>` | Un développeur dit que son travail est prêt |
| `feature/<feature>` | `main` | La feature est testée et prête à être assemblée avec les autres |
| `<prenom>/socle` | `main` | Un changement des fichiers communs est prêt |

Jamais de pull request d'une branche de développeur directement vers `main`.

### L'ouvrir sur GitHub

1. Onglet **Pull requests**, puis **New pull request**.
2. Choisis **base** (la branche qui reçoit) et **compare** (la branche qui apporte le travail). GitHub propose `main` par défaut : vérifie toujours la base.
3. Le titre suit la forme `<Zone> : <ce que ça apporte, en une phrase>`, par exemple `Mandat : saisie vocale du mandat simple de vente`.
4. La description se préremplit avec le modèle `.github/pull_request_template.md` : remplis chaque section, et écris « Rien » si une section est vide.
5. Clique sur **Create pull request**.

Ignore les bandeaux jaunes « Compare & pull request » qui apparaissent après un push : ils proposent toujours `main` comme base, ce qui est souvent faux.

### Fusionner

- Coche d'abord toutes les cases « Avant de fusionner » du modèle.
- Choisis **Create a merge commit**. N'utilise pas « Squash and merge » : il effacerait l'historique de chaque développeur.
- Ne supprime pas la branche du développeur après la fusion, il continue souvent dessus. Le réglage GitHub « Automatically delete head branches » (Settings > General > Pull Requests) reste décoché.

### Après la fusion

Préviens sur Discord, dans le salon de la feature : ce qui est fusionné, dans quelle branche, et ce que chacun doit faire (par exemple relancer `start.sh` ou `start.bat` pour installer de nouvelles bibliothèques).

## Où ranger les fichiers

```
jarvis/                                      # Socle : voir « Les fichiers communs »
└── workspace/.claude/skills/<skill>/        # Le skill de ta feature
data/
├── schema/                                  # Le format commun
└── <feature>/docs/                          # Spec, obligatoires.json, modèles, exemples/
```

- **Noms des features :** `estimations`, `mandats`, `acquereurs`.
- **Noms des skills :** `estimation`, `mandat`, `acquereur`.
- **Fiches créées par Jarvis :** `jarvis/workspace/<feature>/`, non versionnées.
- Ne crée pas d'autre dossier, et n'en déplace ni n'en renomme aucun, sans accord de l'équipe.

## Les étapes d'une feature

1. Écrire `data/<feature>/docs/spec.md`, sur le modèle de `data/estimations/docs/spec.md`.
2. La faire valider par la direction de l'agence, avant de coder.
3. Lister les champs obligatoires dans `data/<feature>/docs/obligatoires.json`, sur le modèle de celui des estimations. La page de Jarvis en fait des cartes, cochées au fil de la dictée.
4. Préparer 3 à 5 exemples fictifs dans `data/<feature>/docs/exemples/`.
5. Écrire le skill à partir de `docs/modele-skill.md`. Le skill `estimation` sert d'exemple complet.
6. Tester à la voix avec les exemples fictifs.

La forme technique est décidée : chaque feature est un skill de Jarvis.

## Les fichiers communs

Ne les modifie pas sans l'accord du responsable du socle :

- `jarvis/main.py`, `voice.py`, `fiches.py`, `agents/`, `static/`
- `jarvis/jarvis.md` : personnalité et ton
- `jarvis/fillers.py` : phrases d'attente. Une feature ne crée pas les siennes, elle demande à y ajouter son sujet si besoin
- `jarvis/workspace/.claude/settings.json` et `hooks/` : droits et garde-fou
- `data/schema/` : format commun et glossaire
- `jarvis/vocabulaire.txt` : mots que l'écoute doit bien reconnaître, un par ligne, sans espace. Une feature demande à y ajouter les siens
- Les dossiers des autres features

## Le format commun des données

Lis `data/schema/README.md` avant toute conception.

- Utilise les noms de champs tels quels, sans variante.
- Un champ propre à ta feature va dans `feature`, et se décrit dans ta spec.
- Si un champ utile à plusieurs features manque, propose-le au lieu de l'inventer.

## Les règles de conception de Jarvis

**À l'oral**
- Tout est lu à voix haute : une ou deux phrases courtes, sans liste, sans markdown et sans jargon.
- Une ou deux questions à la fois, jamais toute la liste.

**Avec l'utilisateur**
- Il peut conduire et n'est pas technicien : Jarvis ne lui demande jamais de valider une action technique. Il ne pose que des questions métier.
- Ce qui est permis se fait sans question, et le reste est refusé. Jarvis le dit en une phrase, sans chercher à le contourner.

**Dans la saisie**
- Les informations peuvent arriver en vrac : Jarvis les range et ne redemande pas ce qui a été dit.
- Il demande les champs obligatoires manquants, et propose le reste une seule fois.
- Il répond d'abord, sans outil : le bloc `<fiche>` de son message enregistre aussitôt la fiche (`jarvis/fiches.py`, voir `docs/modele-skill.md`).
- Il n'invente jamais de valeur : ce qui n'a pas été dit reste vide.
- La dernière information donnée remplace la précédente.
- Il relit le téléphone, l'e-mail et l'adresse, signale les incohérences sans les corriger, et récapitule avant d'enregistrer.
- Il ne calcule et ne suggère aucun prix, sauf si la spec validée de la feature le prévoit.

**Ses limites**
- Il écrit uniquement dans `jarvis/workspace/` et ne sort jamais du dossier du projet.

## La sécurité des données

- **Aucune donnée réelle de client** dans le dépôt ou dans Jarvis, tant que le stockage, le chiffrement (SOPS) et l'inférence en Europe (EUrouter) ne sont pas en place. Utilise uniquement des exemples fictifs.
- Si un fichier semble contenir des données réelles, ne le copie pas dans le projet et préviens l'équipe. Une donnée poussée reste dans l'historique git.
- Ne lis, n'affiche et ne commite jamais un `.env` ou une clé. Les clés de Jarvis vont dans `jarvis/.env`.

## Démarrer

```bash
cd jarvis
./start.sh     # Windows : start.bat
```

La première fois, mets ta clé Gradium dans `jarvis/.env` et relance. Le garde-fou de Jarvis n'est testé que sur Mac : sous Windows, vérifie qu'il s'exécute avant de t'en servir.

## Le socle AI OS

`config/`, `context/`, `memory/`, `plugin.json` et les guides de `docs/` viennent du socle AI OS. Jarvis n'en a pas besoin. Ses skills et ses hooks ne sont pas dans ce dépôt : ne pars pas du principe qu'ils existent.
