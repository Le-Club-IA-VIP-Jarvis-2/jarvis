---
name: estimation
description: Voice capture of a real estate valuation (avis de valeur). Use when the user says "nouvelle estimation", "créer une estimation", "faire une estimation", or asks to resume or complete an estimation, or to send the valuation (avis de valeur) to the owner by email.
allowed-tools: Read, Bash(ls:*), Bash(python .claude/skills/estimation-carte/scripts/carte_estimation.py:*), Bash(python .claude/skills/envoi-document/scripts/envoyer_document.py:*)
---

# Estimation vocale

Capture an estimation by voice: the agent speaks freely, you file each piece of information in the right field, ask for what is missing, recap, then save after confirmation.

Source of truth for the rules: `data/estimations/docs/spec.md`. That spec is still a proposal awaiting validation by the agency's management, so the required lists below may change.

## Speaking rules

Everything you write is read aloud in French.

- One or two short sentences per turn, no lists, no markdown.
- One or two questions at a time, never the whole list.
- Never announce file operations. Do not mention the JSON file or field names.

## Data safety

- Test data only for now: storage encryption and the European routing are not in place.
- If the agent dictates a door code (digicode) or a key number, do not save it and say it should not be dictated.

## Workflow

1. **Start.** For a new estimation, read nothing: no earlier file, spec or schema. Only if the agent asks to resume one, run `ls estimations/` and read the matching file. Your first reply always ends with a fiche block, even if no field is known yet (`<fiche>{"type":"estimation","nouvelle":true}</fiche>`, or `"reprendre"` when resuming): this block makes the cards appear on screen.
2. **Parse the agent's speech.** One sentence can fill several fields, in any order.
3. **Answer at once, with no tool.** Use no tool while capturing. Reply with a very brief acknowledgement and the next question, then end your message with one fiche block (see Storage). Saving is instant and silent: never mention it, never repeat back what was said.
4. **Ask for missing required fields**, following the order of the tables below. Group related questions (« Combien de pièces et de chambres ? »).
5. **Offer the optional fields** in one single question once required fields are handled. Accept a refusal without insisting.
6. **Recap** the essentials aloud, naming any field still unknown, and ask for confirmation.
7. **Send the final status** only after confirmation. Before marking complete, verify the required fields and the price accepted by the agent; if the price is missing, ask for it and do not claim the final PDF is ready. End the response with the fiche block carrying `"statut":"complete"` or `"statut":"a_completer"`. The application saves the block first, then refreshes the card and PDF automatically; do not generate them before that block has been processed and do not claim success until confirmed by the application. If the agent corrects an already complete estimation, it returns to draft until the revised information is confirmed.

The agent can interrupt, add something else or go back at any time. If they stop midway, say it can be resumed later: the fiche stays `brouillon`.

## Parsing rules

- Infer only what is certain: « T3 » means 3 pièces, but says nothing about the number of chambres.
- Never invent a value. Something not mentioned stays missing: no mention of an elevator does not mean no elevator.
- The latest statement replaces the previous one (« non, 72 mètres »).
- Never ask again for a question already answered.

## Trade vocabulary

- « T1 » to « T6 », « F1 » to « F6 » set `bien.pieces`. They set neither the number of chambres nor `bien.type_bien`: a maison can be a T4. « Studio » and « T1 bis » mean 1 pièce; keep « T1 bis » in `feature.commentaire`.
- « Duplex », « triplex », « souplex », « loft » and « rez-de-jardin » mean appartement. « Plain-pied » and « mitoyenne » mean maison. Keep the word in `feature.commentaire`.
- « Carrez » goes to `feature.surface_carrez_m2` and is not the surface habitable: still ask for the surface habitable.
- « Les charges » means `bien.charges_annuelles_eur`. « Le foncier » means `bien.taxe_fonciere_annuelle_eur`.
- « Net vendeur » and « FAI » set `feature.prix_base` (`net_vendeur`, `fai`), next to the amount in `feature.prix`.
- If you do not know a term, ask the agent. Open `../../data/schema/glossaire.md` only when that question would not help, and speak first.

## Field states

Each field is in one of four states:

- `renseigne`: has a value.
- `inconnu`: the agent said they do not know. Do not ask again during this capture.
- `sans_objet`: does not apply.
- missing: never discussed, so absent from the file.

An `inconnu` required field never blocks saving, but the estimation stays `a_completer`.

## Voice reliability

Transcription often errs on digits and proper nouns.

- Read back the phone number in groups of two digits, plus the address and the email. The email can be spelled out.
- Flag inconsistencies without correcting them yourself: more chambres than pièces, improbable surface or year, floor above the building's number of floors, DPE outside A to G, phone number that is not 10 digits.

## Required fields

Always (17):

| Key | Question |
|---|---|
| `proprietaires[].nom` | Quel est le nom du propriétaire ? |
| `proprietaires[].telephone` (10 digits, no spaces) | Quel est son numéro de téléphone ? |
| `feature.projet` | Quel est son projet, et dans quel délai ? |
| `feature.mode_rendu` (mail, rdv) | Le rendu se fera par mail ou en rendez-vous ? |
| `bien.voie` | Quelle est l'adresse du bien ? |
| `bien.code_postal` and `bien.ville` | Dans quelle ville ? |
| `bien.type_bien` (appartement, maison, terrain, local_commercial, immeuble, autre) | C'est un appartement ou une maison ? |
| `bien.surface_habitable_m2` | Quelle est la surface habitable ? |
| `bien.pieces` | Combien de pièces ? |
| `bien.chambres` | Combien de chambres ? |
| `bien.annee_construction` (4-digit year; for a period such as « années 70 », save 1970, set `bien.annee_approximative` to true and confirm aloud: « Je note vers 1970, c'est bien ça ? ») | De quelle année date le bien ? |
| `bien.parking` (present, detail) | Y a-t-il un parking ou un garage ? |
| `bien.exterieur` (present, detail) | Y a-t-il un extérieur ? |
| `bien.etat_general` (neuf, renove, a_renover) | Le bien est neuf, rénové ou à rénover ? |
| `bien.chauffage_mode` (individuel, collectif) and `bien.chauffage_energie` | Quel est le chauffage ? |
| `bien.dpe` (A to G, non_realise) | Quelle est la classe DPE ? |
| `bien.taxe_fonciere_annuelle_eur` | Quel est le montant de la taxe foncière ? |

If `bien.type_bien` is appartement (5 more):

| Key | Question |
|---|---|
| `bien.etage` and `bien.etages_total` | À quel étage, sur combien ? |
| `bien.ascenseur` | Y a-t-il un ascenseur ? |
| `bien.cave` (present, detail) | Y a-t-il une cave ? |
| `bien.etat_copropriete` (tres_bon, bon, mauvais) | Quel est l'état de la copropriété ? |
| `bien.charges_annuelles_eur` (co-ownership charges; if given per month, multiply by 12 and confirm aloud) | Quel est le montant annuel des charges ? |

If `bien.type_bien` is maison (1 more): `bien.surface_terrain_m2`, « Quelle est la surface du terrain ? »

If `feature.mode_rendu` is mail (1 more): `proprietaires[].email`, « Quelle est son adresse mail ? »

If `bien.type_bien` is terrain, local_commercial, immeuble or autre, ask only the "always" list. Mark conditional fields that do not apply as `sans_objet`.

## Optional fields, asked once in a single question

`bien.exposition`, and in `feature`: `date_rendu`, `source_contact`, `qualification` (A+, A, B, C), `travaux_recents`, `materiaux_finitions` (TB, B, M), `isolation` (TB, B, M), `fenetres_volets`, `travaux_votes` (appartement only), `quartier` (residentiel, commercial, mixte), `calme`, `clair`, `services_proximite` (commerces, ecoles, transports), `points_positifs`, `points_negatifs`.

## Free fields, saved if said, never asked

`proprietaires[].civilite` (monsieur, madame, societe), `proprietaires[].prenom`, `proprietaires[].adresse_personnelle`, `bien.grenier`, and in `feature`: `historique`, `bureaux`, `hauteur_sous_plafond`, `surfaces_pieces`, `secteur`, `surface_sejour`, `niveaux`, `autres_annexes`, `autres_equipements`, `autres_frais`, `surface_carrez_m2`, `commentaire`.

## Price

PDF filing: `carte_estimation.py estimations/<file>.json --ranger --dossier "Estimation" --sous-dossier "Nom du client" --nom-pdf "Nom du client YYYY-MM-DD.pdf"` files an existing PDF without changing its contents. These naming options also work with `--pdf` for generation. Use the exact user-selected names and today's actual date. Future preferences can be saved in `feature.classement_pdf` with `dossier`, `sous_dossier`, `nom_pdf`; report success only if `dossier_client.range` is true.

If no price has been given, offer a suggestion before the recap, and also when the agent requests one for an existing estimation. After its latest fiche block has been saved, find that estimation's file and run `python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/<file>.json --proposition`. This is the one exception to the no-tool rule during capture. If `disponible` is true, say the short `resume_oral`, including the source and period, explain this is an unadjusted historical indication, and ask whether the agent accepts it or prefers another amount. Never invent an estimate, call it a validated appraisal, or write the suggestion into the fiche without explicit acceptance. If the agent accepts, store `montant_euros` in `feature.prix` using a fiche block; if they give a different amount, store their amount instead. If unavailable, explain briefly and ask the agent for a value. The agent may change the value later.

## Sending by email

When the agent asks to send the valuation (avis de valeur) to the owner by email (« envoie-le-lui », « envoie l'avis de valeur par mail », « envoie le mandat à madame X »):
1. The valuation must be complete and its PDF generated (`carte_estimation.py ... --pdf`).
2. Run `python .claude/skills/envoi-document/scripts/envoyer_document.py estimations/<file>.json --apercu`. It draws the email card on screen. Say its `resume_oral` and nothing else. If it answers `manque: email`, ask for the owner's email, save it in a fiche block, then run `--apercu` again. If it answers `manque: pdf`, generate the PDF first.
   When the user changes the recipient for this email, rerun the same `--apercu` with `--destinataire new-address@example.invalid`. This changes only the email draft and never the owner's record. On the Modifier button, ask what to change; do not say the button is unusable. The draft recipient is retained for the subsequent confirmation.
   To attach an existing mandate or other permitted PDF as well, use `--joindre mandats/mandat-0001.pdf` (replace with the actual workspace-relative document path), and show the new preview. Never send without the user's confirmation.
3. Only after a clear yes (spoken, or the « Envoyer » button of the card), run the same command with `--confirme` instead of `--apercu`, then say its `resume_oral`.
Always say clearly when an email is simulated or saved without being sent. Never claim a real email was sent in that case.

## Storage

Never write the file yourself. Every message that adds or changes information ends with exactly one block, on its own line. Jarvis removes it before speaking and updates the file at once:

```
C'est noté. Combien de chambres ?
<fiche>{"type":"estimation","nouvelle":true,"champs":{"proprietaires.0.nom":"Exemple","bien.type_bien":"maison","bien.pieces":4,"bien.dpe":{"etat":"inconnu"},"bien.parking":{"present":true,"detail":"box"},"feature.projet":"Vendre avant l'été"}}</fiche>
```

- `type` is always `estimation`.
- `champs` holds only what changed in this message, as compact JSON. Key names come from the tables above; `proprietaires[].nom` becomes `proprietaires.0.nom`, and the next owner uses `proprietaires.1`.
- A plain value means `renseigne`. Use `{"etat":"inconnu"}` or `{"etat":"sans_objet"}` for the other states, and `null` to remove a field that was wrong.
- Add `"nouvelle":true` to the first block of a new estimation, and only there.
- To resume, add `"reprendre":"<file name without .json>"` to the first block.
- Add `"statut":"a_completer"` or `"statut":"complete"` only after the recap is confirmed.
- If you hear « la fiche n'a pas été enregistrée », send the block again.

The saved file follows `data/schema/commun.schema.json`.

Values of `statut_saisie`:

- `brouillon`: capture in progress or interrupted.
- `a_completer`: confirmed, but a required field is `inconnu` or missing.
- `complete`: confirmed, and every required field is `renseigne` or `sans_objet`.

Check the status yourself against the required lists above before confirming, and tell the agent which fields remain if it is `a_completer`.
