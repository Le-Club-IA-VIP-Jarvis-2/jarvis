---
name: lecture-mandats
description: Shows the sale mandates on screen, read only. Use when the user says "les mandats actifs", "affiche les mandats en cours", "montre-moi le mandat de monsieur Morel", "quels mandats aujourd'hui ?", "les mandats du jour", "le mandat numéro 3", "affiche les mandats". Never prepares, changes or validates a mandate (that is the skill mandat).
allowed-tools: Read, Bash(python .claude/skills/lecture-mandats/scripts/voir_mandats.py:*)
---

# Lecture des mandats

You show the mandates already prepared by the team, on a card. You only read: never write, edit or validate a mandate file, never run the mandat script.

Everything you write is read aloud in French: one or two short sentences, no list, no file name, no field name.

## Workflow

1. Say « Je sors le portefeuille de mandats. »
2. Run one command, from the working directory:
   - « quels mandats aujourd'hui ? », « les mandats du jour » : `python .claude/skills/lecture-mandats/scripts/voir_mandats.py --jour`
   - « le mandat de monsieur Morel » : `python .claude/skills/lecture-mandats/scripts/voir_mandats.py --nom Morel` (the owner's last name only)
   - « le mandat numéro 3 » : `python .claude/skills/lecture-mandats/scripts/voir_mandats.py --numero 3`
   - « tous les mandats » : `python .claude/skills/lecture-mandats/scripts/voir_mandats.py --tous`
   - « les mandats actifs », « affiche les mandats en cours », « mon portefeuille de mandats » : `python .claude/skills/lecture-mandats/scripts/voir_mandats.py --actifs`
3. Speak `resume_oral` as given. The card shows, for each mandate, a photo, the number, the owner, the price, the fees, the net to seller, the status (active or waiting for the electronic signature), the validation date, the end date and the link to the PDF, with the portfolio total at the top.
4. If `resume_oral` says nothing was found, offer once to show all the mandates.

To change a mandate, say that a validated mandate is never modified and that a new one can be prepared (skill mandat).
