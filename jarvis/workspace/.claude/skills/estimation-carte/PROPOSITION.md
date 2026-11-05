# Carte d'estimation : proposition pour Nicolas et Muriel

Ce dossier ajoute une carte à l'écran et un avis de valeur en PDF à votre fonction Estimation, sans toucher à votre skill. Le script lit la fiche d'estimation, ne la modifie jamais, et n'invente aucun prix.

## Ce que montre la carte

- l'adresse ou la ville, le type, la surface, les pièces, l'état, l'extérieur et le stationnement.
- la valeur ou la fourchette dite par l'agent (`feature.prix`), avec le prix au m² (valeur divisée par la surface).
- le prix du secteur, calculé par `dvf.py` de la fonction Acquéreurs (ventes DVF, ou chiffres des notaires en Alsace-Moselle), affiché simplement (« Secteur : 3 200 €/m², +9 % sur un an ») avec sa source en petit.
- les champs obligatoires encore manquants, en orange, avec une barre de progression.
- le statut (brouillon, à compléter, complète) et la date.
- un bouton « Préparer le mandat », qui envoie à Jarvis « Prépare le mandat pour ce bien. » par le pont des cartes du socle, et un lien vers l'avis de valeur en PDF.

L'avis de valeur en PDF reprend la mise en page de la fiche de l'agence, `data/estimations/docs/Fiche d'estimation v2.pdf` : en-tête « Avis de valeur » avec l'adresse, bandeaux marine, Propriétaire, puis deux colonnes (Le bien, Aspect financier, Qualité et état, Annexes, Environnement, Surfaces), Commentaires + et -, et une page de notes. Le modèle est `data/estimations/docs/avis-de-valeur.html.j2`, rendu par le même moteur que le mandat d'Amine (xhtml2pdf). `avis-de-valeur.html` reste intact.

Format conseillé pour la valeur : `feature.prix` vaut un nombre (175000) ou une fourchette (`{"minimum": 170000, "maximum": 180000}`). Lors de l'essai, Jarvis a écrit `{"estimation_agent_eur": 175000}` : la carte le lit aussi, mais une ligne dans votre SKILL fixerait le format.

## Le branchement : 3 lignes dans votre SKILL.md

1. Dans l'en-tête, ajoutez à `allowed-tools` :
   `Bash(python .claude/skills/estimation-carte/scripts/carte_estimation.py:*)`
2. À l'étape 3 du déroulé (« Save the draft »), ajoutez :
   `Then run python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/<file>.json so the screen shows the estimation. Never read its JSON aloud.`
3. À l'étape 7 (« Save the final status »), ajoutez :
   `Then run the same command with --pdf: the card links to the avis de valeur.`

La règle de droit correspondante est déjà dans `settings.json` (commit du socle à proposer à Brian).

## Pour essayer

```
cd jarvis/workspace
python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/2026-11-04-01.json --pdf
```

Les tests sont dans `../acquereur/tests/test_affichage.py`, classe `CarteEstimation`.
