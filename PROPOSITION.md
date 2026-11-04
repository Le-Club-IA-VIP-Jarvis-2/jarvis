# Proposition : les écrans et les documents de Jarvis immobilier

Cette branche, `proposition/ecrans-et-documents`, part de `main`. Elle apporte la fonction Nouvel acquéreur, des cartes à l'écran pour les trois fonctions, les documents PDF et un aperçu du mail avant l'envoi. Tout est en commits séparés, à relire chacun par son responsable. Toutes les données montrées sont fictives.

L'enchaînement complet a été essayé de bout en bout le 4 novembre : estimation dictée, carte d'estimation, bouton « Préparer le mandat », mandat validé par le circuit d'Amine, puis nouvelle acquéreuse à qui le bien est proposé en « Mandat du jour ».

## 1. Nouvel acquéreur

Une phrase suffit : « Nouvel acheteur, il cherche un T3 avec balcon à 250 000 € ». Jarvis crée la fiche, trouve les biens du stock et des mandats, puis affiche la carte.

![Carte acquéreur](docs/proposition/carte-acquereur.png)

La carte montre la photo du bien (ou un pictogramme), le prix en gros, la ville, les pièces et la surface, les critères respectés en pastilles, un badge « Nouveau mandat », « Mandat du jour » ou « Stock agence », et les pistes proches avec la raison de l'écart. Le classement ne change pas. La carte reste lisible sur un téléphone.

<img src="docs/proposition/carte-acquereur-telephone.png" alt="Carte acquéreur sur téléphone" width="260">

Avant, la même carte ressemblait à ceci :

![Ancienne carte](docs/proposition/avant-carte-acquereur.png)

## 2. L'aperçu du mail, avec un bouton « Envoyer »

« Envoie-lui la sélection » : Jarvis montre d'abord le mail (objet, destinataire, texte, biens et sélection en PDF), puis demande « Je l'envoie ? ». L'agent répond oui, ou touche « Envoyer ». Les deux font exactement le même envoi. En démonstration, rien ne part : le mail est enregistré en .eml, avec le PDF joint.

![Aperçu du mail](docs/proposition/apercu-mail.png)

![Aperçu dans l'interface](docs/proposition/interface-apercu-mail.png)

![Mail enregistré](docs/proposition/mail-enregistre.png)

## 3. Les mandats à l'écran

« Quels mandats aujourd'hui ? » ou « Montre-moi le mandat de monsieur Morel » : numéro, bien, prix, honoraires, net vendeur, statut, date de validation et lien vers le PDF du mandat. C'est un petit skill de lecture seule, `lecture-mandats`. Il ne modifie aucun fichier du skill mandat.

![Carte mandats](docs/proposition/carte-mandats.png)

## 4. La carte d'estimation, proposée à Nicolas et Muriel

Un script à part lit la fiche d'estimation, sans la modifier, et dessine sa carte : le bien, la valeur dite par l'agent avec son prix au m², un repère public du secteur (jamais un avis de valeur), les champs manquants en orange, le statut et la date. Le bouton « Préparer le mandat » lance le skill mandat d'Amine. Le SKILL estimation n'est pas modifié : les 3 lignes à y ajouter sont dans `jarvis/workspace/.claude/skills/estimation-carte/PROPOSITION.md`.

![Carte d'estimation](docs/proposition/carte-estimation.png)

Après la validation du mandat, le bien sort chez le prochain acquéreur :

![Mandat du jour](docs/proposition/mandat-du-jour.png)

## 5. Les documents PDF

La sélection (jointe au mail), la fiche acquéreur imprimable et l'avis de valeur sont rendus par le même moteur que le mandat d'Amine (Jinja2 et xhtml2pdf), sans nouvelle dépendance. Les modèles sont rangés comme celui du mandat : `data/acquereurs/docs/modeles/`, déclarés dans `data/acquereurs/docs/reglages.json`. L'avis de valeur part de `data/estimations/docs/avis-de-valeur.html`, resté intact, avec sa version `avis-de-valeur.html.j2` à côté.

<img src="docs/proposition/pdf-selection.png" alt="PDF de la sélection" width="320"> <img src="docs/proposition/pdf-avis-de-valeur.png" alt="Avis de valeur" width="320">

## Ce que chacun doit relire

- **Brian, le socle** : le commit « Socle, à proposer à Brian ». Les cartes peuvent avoir un bouton. Un clic poste un message fixe, la page et le serveur le revérifient, puis Jarvis reçoit une phrase fixe, jamais un texte venu de la carte. Les cartes restent isolées (origine opaque, aucune requête réseau). Le commit ajoute aussi une route `/documents/` pour ouvrir les PDF et quatre droits dans `settings.json`. Fichiers touchés : `jarvis/main.py`, `jarvis/static/index.html` (le pont seulement, ni l'orbe ni le thème), `jarvis/workspace/.claude/settings.json`, et un nouveau test, `jarvis/tests/test_pont_carte.py`.
- **Amine, le mandat** : aucun fichier du skill mandat n'est modifié. Nos PDF importent `mandat.py` pour son rendu, et la carte mandat lit `mandats/` sans y écrire. Merci de vérifier que cet usage vous convient.
- **Nicolas et Muriel, l'estimation** : `estimation-carte/PROPOSITION.md`, le script `carte_estimation.py` et `avis-de-valeur.html.j2`. À décider : le format de `feature.prix` (un nombre ou une fourchette), et l'ajout des 3 lignes à votre SKILL.
- **Daniel, le style** : toutes les couleurs, polices, tailles et espacements des cartes sont des variables CSS en tête de `acquereur/scripts/gabarit_carte.py`, avec le commentaire « À reprendre par Daniel ». Les PDF ont le même repère dans leurs modèles. L'apparition des cartes est légère et coupée si l'appareil demande moins d'animations.

## Pour essayer

```
cd jarvis/workspace
python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json
python .claude/skills/acquereur/scripts/envoyer_selection.py acquereurs/<fiche>.json --apercu
python .claude/skills/lecture-mandats/scripts/voir_mandats.py --jour
python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/<fiche>.json --pdf
```

Tests : `jarvis/tests` (pont du socle, 7), `acquereur/tests` (58 et 1 ignoré, dont 17 nouveaux pour l'affichage), `mandat` (117, inchangés).
