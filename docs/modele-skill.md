# Modèle de skill Jarvis

Copie ce modèle dans `jarvis/workspace/.claude/skills/<skill>/SKILL.md`, puis remplace ce qui est entre chevrons. Le skill `estimation` sert d'exemple complet. Les consignes sont en anglais comme les autres fichiers techniques, et ce que Jarvis dit à l'utilisateur reste en français.

```markdown
---
name: <skill>
description: <What it does, in one sentence>. Use when the user says "<phrase 1>", "<phrase 2>".
allowed-tools: Read, Write, Edit, Bash(ls:*)
---

# <Titre>

<What this skill captures or does, in two sentences.>

Source of truth for the rules: `data/<feature>/docs/spec.md`.
Common field names: `data/schema/README.md`. Use them exactly.

## Speaking rules

Everything you write is read aloud in French.

- One or two short sentences per turn, no lists, no markdown.
- One or two questions at a time, never the whole list.
- Never mention files, field names, commands or permissions.

## Data safety

- Test data only for now. On the first turn, say once: « Rappel : uniquement des données fictives pour l'instant. »
- <Sensitive data this feature must never save.>

## Workflow

1. **Start.** Check `<feature>/` in the working directory for a file to resume.
2. **Parse the speech.** One sentence can fill several fields, in any order.
3. **Save the draft** after each turn that adds or changes information.
4. **Ask for missing required fields**, one or two at a time.
5. **Offer the optional fields** once, in a single question.
6. **Recap** aloud and ask for confirmation.
7. **Save the final status** only after confirmation.

## Parsing rules

- Infer only what is certain, and never invent a value.
- Something not mentioned stays missing.
- The latest statement replaces the previous one.
- Flag inconsistencies without correcting them yourself.

## Required fields

| Key | Question |
|---|---|
| `<common.key or feature.key>` | <Question in French> |

## Optional fields, asked once

`<keys>`

## Free fields, saved if said, never asked

`<keys>`

## Storage

Save to `<feature>/<YYYY-MM-DD>-<NN>.json` in the working directory, with no personal data in the file name. The file follows `data/schema/commun.schema.json`, with `type_fiche` set to `<estimation, mandat or acquereur>`.
```

Avant de finir, vérifie que :
- les champs communs viennent bien de `data/schema/README.md` ;
- la spec de la feature est validée ;
- le skill fonctionne à la voix avec tes exemples fictifs ;
- tu as cliqué sur « Nouvelle conversation » avant de tester, pour que Jarvis le prenne en compte.
