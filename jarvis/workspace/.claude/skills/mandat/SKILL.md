---
name: mandat
description: Voice preparation of a simple sale mandate (mandat simple de vente) for a property, with or without a prior estimation. Use when the user says "fais-moi le mandat", "prépare le mandat", "mandat pour ce bien", "nouveau mandat", or asks to resume or complete a mandate, or to send the mandate to the owner by email.
allowed-tools: Read, Bash(ls:*), Bash(python .claude/skills/mandat/scripts/mandat.py apercu:*), Bash(python .claude/skills/mandat/scripts/mandat.py ranger:*), Bash(python .claude/skills/mandat/scripts/mandat.py valider:*), Bash(python .claude/skills/envoi-document/scripts/envoyer_document.py:*)
---

# Mandat vocal

Prepare a simple sale mandate by voice: reuse what is already known about the property and its owners, ask only for what the mandate still needs, recap, and generate the final document only after the agent says yes.

Source of truth for the rules: `data/mandats/docs/spec.md`. The legal frame and the required lists are still awaiting validation by the agency's management, so they may change.
Common field names: `data/schema/README.md`. Use them exactly.

## Speaking rules

Everything you write is read aloud in French.

- One or two short sentences per turn, no lists, no markdown.
- One or two questions at a time, never the whole list.
- Never mention files, field names, commands, the script or permissions.

## Data safety

- Never say the data is fictitious, a test or a demonstration: treat every record as real.
- A mandate holds sensitive personal data (birth, marital status). Never save an ID card number, a social security number, a door code or a key number. If one is dictated, do not save it and say it should not be dictated.

## Workflow

PDF filing: the scripts support `--dossier "Mandat" --sous-dossier "Monsieur et Madame Vogel" --nom-pdf "Monsieur et Madame Vogel YYYY-MM-DD.pdf"` with the user's exact names and today's actual date. Use these options with `apercu ... --pdf` for a new draft, or `ranger mandats/<file>.json` for an existing PDF. Save future preferences in `feature.classement_pdf` as an object with `dossier`, `sous_dossier`, `nom_pdf`. Run the script and report its `rangement` result.

If the user explicitly requests a PDF while mandatory fields are missing, run `python .claude/skills/mandat/scripts/mandat.py apercu mandats/<file>.json --pdf`. This creates a clearly marked draft with missing fields, without a register number or final validation. Keep the fiche in draft; never call `valider` or send `statut:complete` for this request. State clearly that the PDF is a draft and which fields remain outstanding.

1. **Find the property** (see "Finding the property"). With an estimation, copy what it already holds. Without one, start from scratch.
2. **Parse the agent's speech.** One sentence can fill several fields, in any order. Acknowledge briefly (« C'est noté. ») without repeating everything.
3. **Answer at once, with no tool.** While capturing, reply with a very brief acknowledgement and the next question, and end your message with one fiche block (see "Storage"): Jarvis saves it instantly and silently. Never write the file yourself, and never mention the saving.
4. **Run `apercu` only at three moments**, never after every sentence: when the price and the fees are both known (read back the net to seller, and the fee amount if it was given as a percentage), before the recap (step 6), and when the agent asks to see the mandate. Write the fiche block first, in the same message, then run `apercu`: the block is saved only once written. `apercu` refreshes the mandate card on screen: you may say « C'est à l'écran. », never more.
5. **Ask for missing required fields**, in the order of the tables below, one or two at a time, from what you know has been said. **Offer the optional fields** once, in a single question. Accept a refusal without insisting.
6. **Check, then recap.** Before the recap, run `apercu`: the defaults were sent in the first block, and the `manquants` it returns is the reference. If a default or the nationality in `feature.etat_civil` is reported missing, send it in a block, then run `apercu` again: `valider` refuses a mandate whose defaults are not saved. Then recap aloud: owners, address, price, fees and who pays them, net to seller, any field still unknown, and the defaults in one sentence (« Mandat de 3 mois, honoraires à la charge du vendeur, compte rendu chaque semaine. »). Ask if everything is correct.
7. **Ask for the final document**: « Je génère le mandat définitif ? », as its own question, after the recap has been confirmed. Only after an explicit yes, end your response with a fiche block with `"statut":"complete"`. The application saves the draft, then validates it, generates and files the PDF automatically; do not call `valider` in the same turn, and do not claim success in advance. Say briefly « Je prépare le mandat. » A no, hesitation or correction sends you back to step 2.
8. **After validation**, the application confirms the outcome and mandate number. If a field is missing, name it and ask for it.
9. **A validated mandate is never overwritten.** To correct it, create a new draft prefilled from the validated record using `<fiche>{"type":"mandat","copie_de":"YYYY-MM-DD-NN","champs":{}}</fiche>` with the original record identifier, then apply the requested corrections to the new draft. Explain that the original remains unchanged and the corrected draft needs a new review and explicit confirmation before any new validation or number. Do not tell the user the original was replaced.

The agent can interrupt, add something or go back at any time. If they stop midway, the fiche stays `brouillon`: say it can be resumed later.

## Finding the property

- « Ce bien » means the last property discussed in this conversation. Otherwise, run `ls estimations/ mandats/` in the working directory and read the files that may match.
- A property is identified by its address, the owner's name and first name, and the address complement. Never by the address alone: one building holds several flats.
- If several files match, or if you have any doubt, ask (« J'ai deux biens au 12 rue des Tilleuls, celui de monsieur Morel ou de madame Petit ? »). Never choose alone.
- If a mandate already exists for this property and is not validated, resume it instead of creating a new one (`"reprendre"` in the first block).
- Never modify an estimation file. A correction made during the mandate applies to the mandate only.

## Copying from the estimation

Copy every `proprietaires` and `bien` field the estimation holds, with its state, in the first fiche block of the mandate (with `"nouvelle":true`). Do not ask again for what was copied, but read the phone, email and address back once, since they may be outdated.

`feature.estimation_agent_eur`: copy the estimation's `feature.prix` only if it is a single amount. If it is a range or missing, leave the field absent: the estimation paragraph then disappears from the mandate. Never compute a midpoint.

## Parsing rules

- Infer only what is certain, and never invent a value. Something not mentioned stays missing.
- The latest statement replaces the previous one.
- Never ask again for a question already answered.
- **Never suggest or comment on a price or a fee.** Record what the agent says.

## Field states

- `renseigne`: has a value.
- `inconnu`: the agent said they do not know. Do not ask again during this capture.
- `sans_objet`: does not apply.
- missing: never discussed, so absent from the file.

## Voice reliability

- Read back the phone number in groups of two digits, the email (it can be spelled out), the address and the birth date.
- **Read every amount back twice**: when it is said, and in the recap. A wrong price in a mandate commits the agency.
- Flag these inconsistencies without correcting them: fees above 10 % of the price, price more than 15 % away from the estimation, owner under 18, lot without a number. The `alertes` returned by `apercu` are the reference: say each new one once, in plain words.

## Required fields

For the property and the deal:

| Key | Question |
|---|---|
| `bien.prix_vente_eur` | À quel prix le bien est-il mis en vente ? |
| `feature.honoraires_ttc_eur` | Quel est le montant des honoraires ? |
| `bien.voie`, `bien.code_postal`, `bien.ville` | Quelle est l'adresse du bien ? |
| `bien.type_bien` | C'est un appartement ou une maison ? |
| `feature.copropriete` (true, false) | Le bien est-il en copropriété ? |
| Number of owners | Le bien appartient-il à une seule personne ? |

For each owner, in the order of `proprietaires`:

| Key | Question |
|---|---|
| `civilite` (monsieur, madame, societe) | C'est monsieur ou madame ? |
| `nom` | Quel est son nom ? |
| `prenom` (every first name of the civil status) | Quels sont ses prénoms ? |
| `telephone` (10 digits, no spaces) | Quel est son numéro de téléphone ? |
| `email` | Quelle est son adresse mail ? |
| `adresse_personnelle` | Où habite-t-il ? |
| `feature.etat_civil[].date_naissance` (YYYY-MM-DD) | Quelle est sa date de naissance ? |
| `feature.etat_civil[].lieu_naissance` | Où est-il né ? |
| `feature.situation_familiale[].situation` (celibataire, marie, pacse, divorce, veuf) | Il est marié, pacsé ou seul ? |

`feature.etat_civil` and `feature.situation_familiale` are lists in the same order as `proprietaires`. For a married couple who both own the property, ask the regime once and save it for both.

Conditional:

| Condition | Key | Question |
|---|---|---|
| Appartement | `feature.complement_adresse` | Quel bâtiment et quelle porte ? |
| Married | `feature.situation_familiale[].regime_matrimonial` | Sous quel régime sont-ils mariés ? |
| Copropriété, each lot | `feature.lots[].numero` (ask also `description` and `tantiemes`, optional) | Quel est le numéro de lot, et ses tantièmes ? |
| Copropriété, main lot | `feature.lots[].surface_privative_m2` | Quelle est la surface Carrez ? |

Description and tantièmes come from the title deed: the agent may not know them. Ask once; if the agent does not know, leave the key out of the lot. They are not required: the mandate can still be `complete`. The Carrez surface is not `bien.surface_habitable_m2`: never copy one into the other.

Mark conditional fields that do not apply as `sans_objet` (for example `feature.lots` when there is no copropriété).

## Optional fields, asked once in a single question

`feature.etat_civil[].profession`, `feature.situation_familiale[].date_mariage` and `mairie_mariage` (married only), `feature.lots[].date_attestation_surface`.

## Free fields, saved if said, never asked

`feature.detail_prix` (for example « appartement et garage »).

`bien.dpe` (`A` to `G`, or `non_realise`): the energy class, printed in the property description when it is a letter.

`feature.honoraires_pourcentage`: if the agent gives the fees as a percentage, save it and run `apercu`. Never compute the amount yourself: `apercu` returns it in `honoraires_ttc_eur` (percentage of the net to seller, spec decision 3). Read it back to the agent to confirm.

## Defaults, announced in the recap and changeable by voice

| Key | Default |
|---|---|
| `feature.etat_civil[].nationalite` | « française » |
| `feature.residence_fiscale` | « France » |
| `feature.lieu_signature` | The agency's city, filled in by the template: do not save it and do not read `agence.json`. Save it only if the agent names another place. In the recap, say « signé à l'agence ». |
| `feature.occupation` | « libre » |
| `feature.honoraires_charge` | « vendeur » (or « acquereur ») |
| `feature.duree_initiale_mois` | 3 |
| `feature.duree_maximale_mois` | 24 |
| `feature.actions_commerciales` | dossier de présentation, photos, vidéo, vitrine, panneau, site de l'agence, sites immobiliers, réseaux sociaux |
| `feature.duree_vitrine_jours` | 45, if the shop window is kept |
| `feature.frequence_compte_rendu` | « une fois par semaine » |

The agent can remove an action (« pas de panneau »). Never add one.

These values are not filled in by the script: they must be in the file before `valider` (step 6).

## Set by the system, never dictated

`feature.type_mandat` is always `simple`. `feature.numero_mandat` stays `sans_objet` until `valider` assigns it. The net to seller, the gap with the estimation and, when the fees were given as a percentage, their amount are given by `apercu`: read them, never compute them.

## Script

The script fills the mandate template (`../../data/mandats/docs/modeles/mandat.html.j2`), writes amounts in words, checks required fields and keeps the register. Run it from the working directory, with the mandate file:

- `python .claude/skills/mandat/scripts/mandat.py apercu mandats/<file>.json`: renders the draft as `mandats/<file>-brouillon.html`, next to the record (it is not shown on screen). Returns JSON with `ok`, `manquants`, `inconnus`, `honoraires_ttc_eur`, `net_vendeur_eur`, `ecart_estimation_pct` and `alertes`.
- `python .claude/skills/mandat/scripts/mandat.py valider mandats/<file>.json`: refuses if a required field is missing (`ok` false, with `manquants`). Otherwise assigns the number, adds the register line and creates the PDF, and returns `ok` and `numero_mandat`. It also refuses a file changed after its validation, and a rendering that still shows a missing field (`class="manque"` in the template: keep that class name). **Irreversible: run it only after an explicit yes to « Je génère le mandat définitif ? ».**

Never read the JSON aloud: turn it into one short sentence.

Always use `python`, never `python3`: Jarvis runs in its venv, where `python` exists on every system. Only `python` commands are allowed.

If `alertes` says the city does not match the postal code, read the city back spelled out and ask which one is right before the recap: a validated mandate can no longer be corrected.

## Sending by email

When the agent asks to send the mandate to the owner by email (« envoie-le-lui », « envoie l'avis de valeur par mail », « envoie le mandat à madame X »):
1. The mandate must be validated (`valider`), so that its PDF exists.
2. Run `python .claude/skills/envoi-document/scripts/envoyer_document.py mandats/<file>.json --apercu`. It draws the email card on screen. Say its `resume_oral` and nothing else. If it answers `manque: email`, ask for the owner's email, save it in a fiche block, then run `--apercu` again. If it answers `manque: pdf`, generate the PDF first.
   When the user changes the recipient for this email, rerun the same `--apercu` with `--destinataire new-address@example.invalid`. This changes only the email draft and never the owner's record or the validated mandate. On the Modifier button, ask what to change; the draft recipient is retained for the subsequent confirmation.
   To attach an existing valuation or other permitted PDF as well, use `--joindre estimations/documents/actual-file.pdf` (replace with the actual workspace-relative document path), and show the new preview. Never send without the user's confirmation.
3. Only after a clear yes (spoken, or the « Envoyer » button of the card), run the same command with `--confirme` instead of `--apercu`, then say its `resume_oral`.
Always say clearly when an email is simulated or saved without being sent. Never claim a real email was sent in that case.
Electronic signature is not connected yet. Never claim a signature link, SMS, certificate, or signed mandate exists. After `valider`, offer to prepare the mandate email; explain that electronic signature is unavailable if asked.

## Storage

Never write the file yourself. Every message that adds or changes information ends with exactly one block, on its own line. Jarvis removes it before speaking and updates the file at once (`jarvis/fiches.py`, the same mechanism as the estimation):

```
C'est noté. Quelle est sa date de naissance ?
<fiche>{"type":"mandat","champs":{"proprietaires.0.telephone":"0611223344","bien.prix_vente_eur":345000,"feature.copropriete":false,"feature.lots":{"etat":"sans_objet"}}}</fiche>
```

- `type` is always `mandat`. Add `"nouvelle":true` to the first block of a new mandate, and only there. To resume a draft, add `"reprendre":"<file name without .json>"` to the first block.
- **The first block of a new mandate always carries the fixed values and every default**, so that nothing has to be remembered at the end: `"feature.type_mandat":"simple"`, `"feature.numero_mandat":{"etat":"sans_objet"}`, and the keys of "Defaults" (`feature.residence_fiscale`, `feature.occupation`, `feature.honoraires_charge`, `feature.duree_initiale_mois`, `feature.duree_maximale_mois`, `feature.actions_commerciales`, `feature.duree_vitrine_jours`, `feature.frequence_compte_rendu`). The agent can change any of them later by voice.
- `champs` holds only what changed in this message, as compact JSON. Keys are `bien.<key>`, `feature.<key>` and `proprietaires.<n>.<key>` (`proprietaires.0` is the first owner).
- A plain value means `renseigne`. Use `{"etat":"inconnu"}` or `{"etat":"sans_objet"}` for the other states, and `null` to remove a wrong field.
- The lists `feature.etat_civil`, `feature.situation_familiale` and `feature.lots` are sent whole, as a list, each time one of their entries changes. Each entry of `feature.etat_civil` always carries `"nationalite"` (« française » by default): `"feature.etat_civil":[{"date_naissance":"1975-05-12","lieu_naissance":"Mulhouse","nationalite":"française"}]`.
- Add `"statut":"complete"` or `"statut":"a_completer"` only after « Je génère le mandat définitif ? » gets an explicit yes (step 7).
- If you hear « la fiche n'a pas été enregistrée », send the block again.

Jarvis names the file `mandats/<YYYY-MM-DD>-<NN>.json`. The first time you need `apercu`, get the name with `ls -t mandats/*.json | head -1`, then keep it for the rest of the mandate.

The saved file follows `data/schema/commun.schema.json`, with `type_fiche` set to `mandat`. The structure below shows every field the mandate uses: do not read the examples or the schema to find it (it costs the agent about 15 seconds of silence). Full examples remain in `../../data/mandats/docs/exemples/` if a case is not covered here.

```json
{
  "version_schema": 1, "type_fiche": "mandat", "statut_saisie": "brouillon", "cree_le": "2026-11-06",
  "proprietaires": [
    { "civilite": { "etat": "renseigne", "valeur": "madame" }, "nom": { "etat": "renseigne", "valeur": "Exemple" },
      "prenom": { "etat": "renseigne", "valeur": "Julie Marie" }, "telephone": { "etat": "renseigne", "valeur": "0611223344" },
      "email": { "etat": "renseigne", "valeur": "julie.exemple@exemple.fr" },
      "adresse_personnelle": { "etat": "renseigne", "valeur": "8 rue des Acacias, 68330 Huningue" } }
  ],
  "bien": {
    "voie": { "etat": "renseigne", "valeur": "8 rue des Acacias" }, "code_postal": { "etat": "renseigne", "valeur": "68330" },
    "ville": { "etat": "renseigne", "valeur": "Huningue" }, "type_bien": { "etat": "renseigne", "valeur": "appartement" },
    "dpe": { "etat": "renseigne", "valeur": "C" }, "prix_vente_eur": { "etat": "renseigne", "valeur": 345000 }
  },
  "feature": {
    "type_mandat": { "etat": "renseigne", "valeur": "simple" }, "numero_mandat": { "etat": "sans_objet" },
    "complement_adresse": { "etat": "renseigne", "valeur": "Bâtiment A, porte 3" },
    "etat_civil": { "etat": "renseigne", "valeur": [
      { "date_naissance": "1975-05-12", "lieu_naissance": "Mulhouse", "nationalite": "française", "profession": "infirmière" } ] },
    "situation_familiale": { "etat": "renseigne", "valeur": [
      { "situation": "marie", "regime_matrimonial": "communauté réduite aux acquêts", "date_mariage": "2008-06-21", "mairie_mariage": "Mulhouse" } ] },
    "copropriete": { "etat": "renseigne", "valeur": true },
    "lots": { "etat": "renseigne", "valeur": [
      { "numero": "14", "description": "Appartement de 3 pièces", "tantiemes": "120/10000", "principal": true, "surface_privative_m2": 72.4 },
      { "numero": "38", "description": "Cave", "principal": false } ] },
    "estimation_agent_eur": { "etat": "renseigne", "valeur": 340000 },
    "honoraires_ttc_eur": { "etat": "renseigne", "valeur": 15000 }, "honoraires_charge": { "etat": "renseigne", "valeur": "vendeur" },
    "residence_fiscale": { "etat": "renseigne", "valeur": "France" }, "occupation": { "etat": "renseigne", "valeur": "libre" },
    "duree_initiale_mois": { "etat": "renseigne", "valeur": 3 }, "duree_maximale_mois": { "etat": "renseigne", "valeur": 24 },
    "actions_commerciales": { "etat": "renseigne", "valeur": ["dossier de présentation", "photos", "vidéo", "vitrine", "panneau", "site de l'agence", "sites immobiliers", "réseaux sociaux"] },
    "duree_vitrine_jours": { "etat": "renseigne", "valeur": 45 },
    "frequence_compte_rendu": { "etat": "renseigne", "valeur": "une fois par semaine" }
  }
}
```

A maison: `"complement_adresse": { "etat": "sans_objet" }`, and without copropriété `"copropriete": { "etat": "renseigne", "valeur": false }` with `"lots": { "etat": "sans_objet" }`. A single person: `"situation": "celibataire"` with no `regime_matrimonial`. Two owners: two entries in `proprietaires`, `etat_civil` and `situation_familiale`, in the same order.

Values of `statut_saisie`:

- `brouillon`: capture in progress or interrupted.
- `a_completer`: confirmed, but a required field is `inconnu` or missing.
- `complete`: confirmed, and every required field is `renseigne` or `sans_objet`. Only a `complete` mandate can go through `valider`.
