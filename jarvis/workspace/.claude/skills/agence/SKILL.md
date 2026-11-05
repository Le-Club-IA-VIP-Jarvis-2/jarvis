---
name: agence
description: The agency folder and the AI OS memory. Every document produced by the three features (buyer records, mandate, valuation and selection PDFs, .eml emails) is also filed in data/agence/<year>/<type>/ with a readable index, and one useful fact per client is kept in memory/clients.md. The feature scripts do it on their own. Use this skill when the user asks where a document is filed, asks to "range les documents", or asks what the agency knows about a client (« Que sait-on de monsieur Dupont ? », « Quels biens pour madame Bernard ? »).
allowed-tools: Read, Bash(python .claude/skills/agence/scripts/agence.py:*)
---

# Le dossier de l'agence

The scripts of the acquéreur, estimation and lecture-mandats features call this skill at the end of their work: you normally have nothing to do.

- `data/agence/index.md` lists every filed document (date, type, client, file). `data/agence/index.json` holds the same list for scripts. Never edit them by hand: they are rewritten at each filing.
- `memory/clients.md` holds one line per client, the last known fact, with the client's record in backticks at the end. Read it first when the user asks about a client by name, then use the feature that answers (for a buyer: `rapprocher.py --client "<nom>"`).
- To file everything again, run `python .claude/skills/agence/scripts/agence.py ranger`. It only copies files: the originals stay in the workspace.

Speaking rules: answer in one or two French sentences, never read paths or file names aloud. Say « C'est rangé dans le dossier de l'agence. »
