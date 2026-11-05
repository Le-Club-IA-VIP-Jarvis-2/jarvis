# Version complète et corrections de Daniel

Cette branche part de la version de l'équipe au commit `de6dd3b8e1dcef5e9716bee01232ceb7c46cc54f`. Elle contient tout le projet et les corrections décrites ici, pas seulement les ressources graphiques. Elle ne contient ni les réglages personnels, ni les fiches créées pendant la recette, ni les pages de comparaison des essais. Les exemples fictifs fournis par l'équipe sont conservés : ils servent aux fonctionnalités et aux tests.

## Où trouver le travail

Les chemins ci-dessous sont relatifs à la racine du dépôt.

| Fichiers | Rôle et corrections |
| --- | --- |
| [living-orb.mjs](../static/vendor/ai-orb/living-orb.mjs), [licence](../static/vendor/ai-orb/LICENSE) | Moteur graphique final et six états : repos, voix, réflexion, recherche, travail, erreur. Déjà présents dans la base de l'équipe. |
| [index.html](../static/index.html) | Interface finale, déplacement de l'orbe dans la saisie et retour à la voix. Correction de superposition : `#orbWrap` passe au-dessus de la saisie. Une recherche rapide reste visible au moins 1,2 seconde à partir de son démarrage, sans retarder l'outil ou la voix. Un travail réel, Stop et une erreur gardent leur priorité. |
| [pulse-inner.css](../static/pulse-inner.css), [pulse-inner.mjs](../static/pulse-inner.mjs) | Effet lumineux final du champ de saisie, déjà présent dans la base. Conserver les deux fichiers et les crédits. |
| [fillers.py](../fillers.py), [main.py](../main.py) | `file_search` est aussi classé comme recherche pendant les phrases d'attente. Protection contre un accès à un haut-parleur absent en mode texte. Pour Codex seulement : une ancienne session avec les anciennes restrictions n'est pas reprise ; les fiches restent conservées. |
| [agents/codex.py](../agents/codex.py), [codex_tools.py](../codex_tools.py) | Codex utilise réellement les outils de lecture, recherche, écriture et les scripts autorisés par l'équipe. Les appels MCP sont traduits en événements `Read`, `Glob`, `Grep`, `Write`, `Edit`, `Bash` pour Jarvis et son orbe. |
| [agents/oneshot.py](../agents/oneshot.py) | Codex reçoit le prompt par l'entrée standard pour éviter la limite de longueur des commandes Windows. Ce mode est optionnel pour les autres adaptateurs. |
| [voice.py](../voice.py), [agents/claude_code.py](../agents/claude_code.py) | Fichiers de l'équipe conservés sans modification dans cet envoi. L'élimination des phrases d'attente périmées et l'adaptateur Claude restent ceux de la base. |

Le [guide graphique](graphisme-orbe.md) complète cette liste. Les ressources du moteur, du champ lumineux et de la voix sont incluses même lorsqu'elles ne changent pas dans le dernier commit.

## États à conserver avec Claude comme avec Codex

- **Repos** : écoute active sans son. Le microphone n'a pas besoin d'être coupé pour montrer le repos.
- **Voix** : parole détectée au microphone ou réponse audio de Jarvis.
- **Réflexion** : traitement sans outil actif, notamment après les résultats d'une recherche.
- **Recherche** : Internet, fichiers, base de données, lecture des mandats et rapprochement des biens. `Read`, `Glob`, `Grep` et `file_search` comptent comme recherche ; compter des fiches reste une recherche.
- **Travail** : création ou modification d'une fiche, préparation des documents et génération des PDF.
- **Erreur** : erreur réellement transmise par le serveur, avec le graphisme rouge et le rebond.

Le petit orbe déposé dans la saisie conserve son aspect repos. L'interface doit recevoir les vrais événements de début et de fin des outils : une phrase « je recherche » ne remplace pas un événement d'outil.

## Consignes pour une reprise avec Claude

Conserver `jarvis/agents/claude_code.py`, `jarvis/jarvis.md`, les SKILL.md de `jarvis/workspace/.claude/skills/`, ainsi que `settings.json` et le hook `rester_dans_le_projet.py`. Ces règles et scripts métier de l'équipe n'ont pas été modifiés dans cet envoi.

Pour utiliser Claude, garder `JARVIS_AGENT=claude` dans le fichier personnel `jarvis/.env` et un modèle Claude adapté au compte. Il n'est pas nécessaire d'activer Codex ni d'ajouter `codex_tools.py` dans le `mcp.json` de Claude : ce serveur est lancé uniquement par l'adaptateur Codex.

Pour examiner les corrections, comparer cette branche à `de6dd3b`, puis vérifier surtout `toolPhase`, `trackToolPhase` et `refreshOrb` dans `static/index.html`, `phase_orbe` dans `main.py`, et `READ_TOOLS` dans `fillers.py`. Ne pas remplacer l'interface de l'équipe par une ancienne page de prototype. Préserver le branchement de ses cartes et fiches.

## Démarrer sur un autre ordinateur

1. Installer Python, les dépendances du projet et le CLI du moteur choisi. Lancer `jarvis/start.bat` sous Windows ou `jarvis/start.sh` sous Mac/Linux. Le lanceur Windows à la racine appelle également `start.bat`.
2. Au premier lancement, un `jarvis/.env` personnel est créé depuis `jarvis/.env.example`. Y mettre sa propre clé Gradium ; ne jamais la publier.
3. Pour Claude, utiliser sa configuration habituelle. Pour Codex, installer `@openai/codex` avec npm, lancer `codex login`, puis définir `JARVIS_AGENT=codex` et laisser `JARVIS_MODEL=` vide. Ne pas utiliser `haiku` avec Codex. Le serveur MCP local est lancé automatiquement, sans dépendance MCP Python supplémentaire.
4. Le port par défaut est `8000`. `JARVIS_PORT=8001` permet de garder une autre copie locale sur 8000. Ouvrir l'adresse locale correspondante dans Edge ou le navigateur de ChatGPT, autoriser le micro et cliquer sur l'orbe. Redémarrer le serveur après un changement de configuration Python ou `.env`, et recharger la page après une correction de l'interface.

La clé Gradium, le choix personnel de voix, le modèle, les journaux, les fiches saisies et la mémoire des clients ne sont pas exportés. Les réglages d'envoi et les confirmations restent ceux de l'équipe : les outils Codex ne forcent pas un mode d'envoi différent.

## Vérifier

Depuis `jarvis/`, avec les dépendances de développement installées :

```text
python -m pip install pytest pytest-subtests
python -m pytest tests -q
node tests/test-orb-ui.cjs
```

Les tests Codex sont dans `tests/test_codex_team_tools.py`. Les tests d'états sont dans `tests/test_etats_orbe.py` et `tests/test-orb-ui.cjs` : ils vérifient notamment une lecture de 10 ms suivie de la réflexion et de la voix, ainsi que les priorités travail et Stop. Un faux lanceur Claude POSIX est ignoré sous Windows ; il reste exécuté sur les plateformes compatibles.

Les essais réels de cette adaptation ont utilisé Codex : fiche acquéreur, recherche de biens et modification du budget, PDF acquéreur, estimation, brouillon de mandat, recherche Internet et affichage des mandats. Ils ne remplacent pas une recette orale avec Claude sur la machine de l'équipe. La validation définitive d'un mandat et l'envoi complet restent à retester avec ce raccordement.
