# Corrections Daniel — Jarvis 4

Cette livraison part de la version de l’équipe `cccc7741d69254c38a1adb63bf26fa915dcd85a2`. Elle conserve le projet complet et ajoute les corrections locales sur **Daniel**, sans mise à jour de `main`.

## Où trouver les corrections

| Sujet | Fichiers et comportement |
| --- | --- |
| Interface et orbe | [index.html](../static/index.html), [cartes.js](../static/cartes.js), [cartes.css](../static/cartes.css), [main.py](../main.py) : contour de saisie, superposition de l’orbe, fermeture des cartes, retour au mail après lecture d’un PDF, détection de voix et états d’activité. |
| Voix | [voice.py](../voice.py), [main.py](../main.py), [jarvis.md](../jarvis.md), [agents/codex.py](../agents/codex.py) : interruption, réduction des reprises de la propre voix de Jarvis, réponses directes et annonces limitées. À retester sur chaque microphone et haut-parleur. |
| Estimation | [fiches.py](../fiches.py), [skill](../workspace/.claude/skills/estimation/SKILL.md), [carte_estimation.py](../workspace/.claude/skills/estimation-carte/scripts/carte_estimation.py) : statut, génération après enregistrement, réouverture et classement du PDF. Proposition de prix indicative à faire valider ou corriger par l’agent immobilier. |
| Mandat | [main.py](../main.py), [mandat_progress.py](../mandat_progress.py), [skill](../workspace/.claude/skills/mandat/SKILL.md), [mandat.py](../workspace/.claude/skills/mandat/scripts/mandat.py) : suivi des champs par cartes, confirmation, validation et génération. Le brouillon reste distinct du définitif. |
| Classement des PDF | [classement_pdf.py](../classement_pdf.py), [mandat_classement.py](../mandat_classement.py), [fiche_pdf.py](../workspace/.claude/skills/acquereur/scripts/fiche_pdf.py) : dossier, sous-dossier et nom choisis. Les chemins techniques restent valables ; le classement utilise des liens vers les mêmes données. |
| Mails estimation et mandat | [envoyer_document.py](../workspace/.claude/skills/envoi-document/scripts/envoyer_document.py) : destinataire indépendant de la fiche, plusieurs PDF joints, aperçu avant accord. |
| Mails acquéreur | [envoyer_selection.py](../workspace/.claude/skills/acquereur/scripts/envoyer_selection.py), [carte_mail.py](../workspace/.claude/skills/acquereur/scripts/carte_mail.py), [skill](../workspace/.claude/skills/acquereur/SKILL.md) : destinataire propre au brouillon, sélection et fiche dans un même mail, deux PDF visibles et ouvrables. |
| Envoi et accord vocal | [envoi.py](../workspace/.claude/skills/acquereur/scripts/envoi.py), [main.py](../main.py) : destinataire choisi en mode réel explicite, contrôle de l’aperçu et des pièces, formulations naturelles de confirmation et attente de fin de préparation. |
| Codex | [agents/codex.py](../agents/codex.py), [codex_tools.py](../codex_tools.py) : outils métier autorisés, événements pour l’orbe et lecture des guides de la racine depuis le workspace. Les garde-fous restent protégés. |

## Configuration sur un autre ordinateur

Installer les dépendances de [requirements.txt](../requirements.txt), puis lancer [start.bat](../start.bat) sous Windows ou [start.sh](../start.sh) sous Linux/macOS. Créer son fichier personnel `jarvis/.env` depuis [.env.example](../.env.example), renseigner sa propre clé Gradium et redémarrer Jarvis après modification.

Pour Codex : installer le CLI, s’y connecter avec son propre compte, définir `JARVIS_AGENT=codex`, `JARVIS_MODEL=` et éventuellement `JARVIS_REASONING_EFFORT=low`. Choisir ensuite un modèle disponible sur son compte. Aucun modèle ni identifiant personnel de Daniel n’est nécessaire.

Pour Claude : conserver `JARVIS_AGENT=claude`, son adaptateur et un modèle compatible avec ce compte. Les changements métier sont dans les scripts et SKILL.md communs : conserver ces corrections lors d’une reprise avec Claude.

## Envoi des mails

Voir le [guide de configuration des mails](configurer-mails.md) pour la simulation sans envoi, le premier test SMTP et la connexion de son propre compte, avec Claude ou Codex, en local ou sur un serveur.

Par défaut, conserver le mode fichier/simulation. Pour SMTP, renseigner son propre compte et ses propres identifiants dans `.env` ; aucun compte personnel n’est livré.

- Mode test : `JARVIS_ENVOI_DESTINATAIRES_REELS=false` et `JARVIS_ENVOI_DESTINATAIRE_TEST` ; tout part vers l’adresse de test.
- Destinataire de l’aperçu : `JARVIS_ENVOI=smtp`, `JARVIS_DEMO_ENVOI_SIMULE=false`, `JARVIS_ENVOI_DESTINATAIRES_REELS=true`. Le compte SMTP reste l’expéditeur.
- Préparer le brouillon avec `--apercu`, éventuellement `--destinataire` et `--joindre` suivi des PDF supplémentaires. Pour un acquéreur, la sélection est jointe automatiquement ; ajouter sa fiche avec `--joindre acquereurs/documents/IDENTIFIANT-fiche.pdf`.
- En mode réel, laisser le serveur traiter l’accord vocal ou le bouton Envoyer : l’adaptateur Codex empêche le modèle de lancer lui-même `--confirme`.
- Le destinataire, le contenu et les pièces sont couverts par l’empreinte de l’aperçu. Après changement, montrer un nouvel aperçu et demander l’accord. Une réussite SMTP indique une acceptation par le serveur mail, pas une garantie de réception finale.

## Indications pour l’équipe avec Claude

Comparer aux fichiers de la base `cccc774`. Examiner surtout `VoiceSession.on_user_turn`, le suivi de validation dans `Hub`, et les nouvelles options des scripts. Une phrase « je l’envoie » ne vaut pas une exécution : attendre le résultat du serveur. Pour un mandat, réutiliser la validation serveur après récapitulatif et accord, en conservant les contrôles de champs et d’empreinte.

Préserver les événements d’outils : lecture de fichiers, fiches, rapprochement et Internet = recherche ; écritures et génération = travail. La parole détectée déclenche voix ; l’écoute silencieuse revient au repos. Les erreurs réelles gardent l’orbe rouge.

## Références conservées, essais exclus

Les [modèles d’estimation](../../data/estimations/docs/), [modèles acquéreur](../../data/acquereurs/docs/modeles/), [références de mandat](../../data/mandats/docs/), schémas et exemples de l’équipe restent inclus. Les 105 annonces de biens (106 fichiers JSON avec les métadonnées d'import) peuvent être réimportées depuis le [flux fourni](../../data/acquereurs/docs/exemples/flux/). Les cinq mandats de départ restent dans `data/mandats/docs/portefeuille/`.

Les fiches saisies, PDF générés, mails, classements personnels, mémoire clients, journaux, captures, secrets et pages d’étapes sont exclus. Les tests automatisés sont inclus : ils servent à vérifier les corrections avec des données fictives et une messagerie locale simulée.

## Vérifier

Depuis `jarvis/`, installer `pytest` et `pytest-subtests`, puis :

```text
python -m pytest tests test_fiches.py workspace/.claude/skills/acquereur/tests workspace/.claude/skills/mandat/scripts/tests -q
node tests/test-orb-ui.cjs
node tests/test-mic-activity.cjs
```

[conftest.py](../conftest.py) retire les paramètres de messagerie hérités pendant les tests. Les vérifications couvrent notamment le destinataire SMTP, les pièces jointes, l’accord et l’absence d’envoi après modification non confirmée. La voix et la réception distante restent à tester avec les propres comptes de l’équipe.
