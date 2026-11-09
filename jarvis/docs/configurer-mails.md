# Configurer les mails — Claude ou Codex, ordinateur ou serveur

Le dépôt ne contient aucun compte personnel de Daniel : ni son fichier `.env`, ni son mot de passe Gmail, ni ses mails. Installer la branche Daniel ne donne donc pas accès à sa messagerie.

L'envoi dépend du compte **SMTP configuré sur la machine qui fait tourner Jarvis**, et non du compte Claude ou Codex. Chaque installation doit utiliser ses propres identifiants. Le code d'envoi est commun aux deux moteurs.

## 1. Démonstration fictive : aucun mail ne part

Dans le fichier personnel `jarvis/.env`, mettre ces lignes actives (sans `#`) :

```dotenv
JARVIS_ENVOI=fichier
JARVIS_DEMO_ENVOI_SIMULE=true
JARVIS_ENVOI_DESTINATAIRES_REELS=false
JARVIS_ENVOI_DESTINATAIRE_TEST=
```

Aucun compte de messagerie n'est nécessaire. Jarvis prépare le brouillon, les pièces jointes et une copie `.eml` locale. Après confirmation, le résultat est annoncé comme simulé ; aucun message n'est transmis. Les fichiers restent sous `workspace/<fonction>/envois/` et les PDF dans leurs dossiers techniques.

Pour enregistrer seulement le mail sans simuler un succès, garder `JARVIS_ENVOI=fichier` et mettre `JARVIS_DEMO_ENVOI_SIMULE=false`.

Le fichier [.env.example](../.env.example) fourni avec cette branche active le mode fictif par défaut. Un `.env` déjà existant doit être vérifié séparément : il n'est jamais remplacé par une mise à jour Git.

## 2. Connecter sa propre boîte Gmail

1. Utiliser le compte Gmail qui doit servir d'expéditeur.
2. Activer la validation en deux étapes si nécessaire.
3. Ouvrir [Mots de passe d'application Google](https://myaccount.google.com/apppasswords), puis créer un mot de passe nommé « Jarvis ». L'option peut être indisponible selon le compte ou les règles de l'administrateur : dans ce cas, demander à celui-ci une configuration de messagerie compatible.
4. Inscrire ce mot de passe uniquement dans le `.env` personnel de la machine où tourne Jarvis. Ne pas utiliser le mot de passe habituel du compte et ne pas le publier sur GitHub ou Discord.

Google recommande OAuth quand l'application le propose. L'intégration SMTP de cette version de Jarvis utilise un mot de passe d'application. Voir [l'aide officielle Google](https://support.google.com/accounts/answer/185833?hl=fr).

Renseigner les variables suivantes avec **son propre compte** :

```dotenv
JARVIS_ENVOI=smtp
JARVIS_DEMO_ENVOI_SIMULE=false
JARVIS_SMTP_HOTE=smtp.gmail.com
JARVIS_SMTP_PORT=587
JARVIS_SMTP_UTILISATEUR=VOTRE_ADRESSE_GMAIL
JARVIS_SMTP_EXPEDITEUR=VOTRE_ADRESSE_GMAIL
JARVIS_SMTP_MOT_DE_PASSE=VOTRE_MOT_DE_PASSE_APPLICATION
```

Les valeurs en majuscules sont à remplacer, pas à recopier telles quelles. Utiliser le même compte pour l'authentification et l'expéditeur. Le port 587 utilise STARTTLS ; le port 465 avec TLS est également pris en charge. Ces paramètres sont décrits dans la [documentation SMTP officielle de Google](https://developers.google.com/workspace/gmail/imap/imap-smtp).

Pour une autre messagerie, utiliser les paramètres SMTP et le moyen d'authentification compatibles fournis par son administrateur. Le mode Composio existant ne prend pas encore en charge les PDF joints dans ce code : utiliser SMTP pour ces parcours.

## 3. Premier essai réel, vers une seule adresse de test

En plus des réglages SMTP ci-dessus :

```dotenv
JARVIS_ENVOI_DESTINATAIRES_REELS=false
JARVIS_ENVOI_DESTINATAIRE_TEST=VOTRE_ADRESSE_DE_TEST
```

Ce mode envoie **vraiment un mail**, mais toujours vers l'adresse de test, même si un autre destinataire est affiché dans la fiche. Le sujet est préfixé `[TEST Jarvis]`. Il ne faut pas le confondre avec la simulation sans réseau de la section 1.

## 4. Envoyer à l'adresse choisie dans le brouillon

Après avoir vérifié le premier essai :

```dotenv
JARVIS_ENVOI_DESTINATAIRES_REELS=true
JARVIS_ENVOI_DESTINATAIRE_TEST=
```

Le compte SMTP reste l'expéditeur. Le destinataire est celui du brouillon : il peut être changé sans modifier le propriétaire ou l'acquéreur. La fiche acquéreur et la sélection PDF peuvent être jointes au même mail, comme l'estimation et le mandat.

Jarvis doit afficher l'aperçu avec l'adresse et les PDF, puis attendre l'accord vocal ou le bouton Envoyer. En mode réel, laisser le serveur traiter cet accord ; ne pas demander au modèle de contourner ce mécanisme avec un appel direct à `--confirme`. Une modification de l'adresse ou des PDF exige un nouvel aperçu et un nouvel accord.

Une réussite SMTP confirme l'acceptation par le serveur de messagerie. Vérifier ensuite la réception et les éventuels indésirables ou retours d'erreur.

## 5. Avec Claude, ou sur un VPS

Pour Claude, garder `JARVIS_AGENT=claude` et le modèle déjà utilisé par l'équipe. Aucune connexion à Codex ou à la boîte de Daniel n'est nécessaire. Le serveur Jarvis utilise les mêmes variables SMTP quel que soit le moteur.

Sur un VPS, le responsable du déploiement renseigne ces valeurs dans **l'environnement du serveur qui exécute Jarvis** (ou dans son mécanisme de secrets), puis redémarre ce service. Modifier le `.env` d'un autre ordinateur ne modifie pas celui du VPS. Les identifiants ne doivent pas être placés dans les fichiers du navigateur ni envoyés aux utilisateurs de l'URL. Les limites d'accès du serveur restent celles de l'équipe.

Après toute modification de configuration, redémarrer Jarvis et recharger la page. Les exemples de configuration de ce guide ne contiennent aucune clé ni aucun compte connecté.

## Vérification rapide

- Mode fictif : aperçu et PDF disponibles, résultat simulé, aucun message reçu.
- Test SMTP : message reçu uniquement dans l'adresse de test.
- Mode réel : changer le destinataire du brouillon, vérifier l'aperçu, confirmer, vérifier la boîte destinataire.
- Acquéreur : vérifier les deux pièces jointes et que son adresse de contact n'a pas changé.
- Si le message revient toujours à l'expéditeur : vérifier le mode test et `JARVIS_ENVOI_DESTINATAIRE_TEST` avant toute nouvelle tentative.
- Si l'authentification échoue : vérifier le compte, le mot de passe d'application et l'autorisation du fournisseur. Ne jamais désactiver le chiffrement pour contourner l'erreur.

Les fichiers concernés sont détaillés dans le [guide d'intégration Daniel](integration-daniel.md).
