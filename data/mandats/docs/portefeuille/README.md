# Portefeuille de départ de l'Agence des Tilleuls

Les 5 mandats fictifs validés le 06/11/2026, installés tels quels dans le dossier de
travail de Jarvis (`jarvis/workspace/mandats/`) quand celui-ci n'a encore aucun registre.
C'est le pendant des biens du stock (`data/acquereurs/docs/exemples/flux/`) : tout le
monde part de la même agence, avec les mêmes mandats.

| N° | Propriétaire | Bien | Prix |
|---|---|---|---|
| 1 | Mme Justine Marie | maison, 15 rue de la Paix, 69001 Lyon | 350 000 € |
| 2 | M. et Mme Keller | maison, Colmar 68000 | 395 000 € |
| 3 | M. Julien Schmitt | maison, Mulhouse 68100 | 185 000 € |
| 4 | Mme Élodie Rousseau | appartement, Lyon 69006 | 620 000 € |
| 5 | Mme Sofia Benali | appartement, Lyon 69003 | 298 000 € |

- **Quand.** Au démarrage du serveur de Jarvis (`jarvis/main.py`), ou à la main :
  `python .claude/skills/mandat/scripts/portefeuille.py` depuis `jarvis/workspace`.
- **Jamais d'écrasement.** Si `mandats/registre.csv` existe déjà, rien n'est copié : un
  dossier de travail qui a déjà ses mandats les garde. Les nouveaux mandats prennent la suite (n° 6...).
- **Les fichiers.** Les fiches, le registre (numéros et empreintes) et les PDF sont recopiés
  ensemble, pour que le registre reste cohérent avec les fiches.
