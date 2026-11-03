# Modèle de skill Jarvis

Copie ce modèle dans `jarvis/workspace/.claude/skills/<skill>/SKILL.md`, puis remplace ce qui est entre chevrons. Le skill `estimation` sert d'exemple complet. Les consignes sont en anglais comme les autres fichiers techniques, et ce que Jarvis dit à l'utilisateur reste en français.

```markdown
---
name: <skill>
description: <What it does, in one sentence>. Use when the user says "<phrase 1>", "<phrase 2>".
allowed-tools: Read, Bash(ls:*)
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

1. **Start.** For a new capture, read nothing. Only if the agent asks to resume, run `ls <feature>/` and read the matching file.
2. **Parse the speech.** One sentence can fill several fields, in any order.
3. **Answer at once, with no tool.** Reply with a very brief acknowledgement and the next question, then end the message with one fiche block (see Storage). Never mention saving.
4. **Ask for missing required fields**, one or two at a time.
5. **Offer the optional fields** once, in a single question.
6. **Recap** aloud and ask for confirmation.
7. **Send the final status** only after confirmation.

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

Never write the file yourself. Every message that adds or changes information ends with exactly one block, on its own line. Jarvis removes it before speaking and updates the file at once:

<fiche>{"type":"<estimation, mandat or acquereur>","nouvelle":true,"champs":{"bien.pieces":4,"bien.dpe":{"etat":"inconnu"}}}</fiche>

- `champs` holds only what changed in this message. A plain value means `renseigne`, and `null` removes a wrong field. `proprietaires[].nom` becomes `proprietaires.0.nom`.
- Add `"nouvelle":true` to the first block of a new capture only.
- To resume, add `"reprendre":"<file name without .json>"` to the first block.
- Add `"statut":"a_completer"` or `"statut":"complete"` only after the recap is confirmed.
- If you hear « la fiche n'a pas été enregistrée », send the block again.
```

Avant de finir, vérifie que :
- les champs communs viennent bien de `data/schema/README.md` ;
- la spec de la feature est validée ;
- le skill fonctionne à la voix avec tes exemples fictifs ;
- tu as cliqué sur « Nouvelle conversation » avant de tester, pour que Jarvis le prenne en compte.
