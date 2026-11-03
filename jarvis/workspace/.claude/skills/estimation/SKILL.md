---
name: estimation
description: Voice capture of a real estate valuation (avis de valeur). Use when the user says "nouvelle estimation", "créer une estimation", "faire une estimation", or asks to resume or complete an estimation.
allowed-tools: Read, Write, Edit, Bash(ls:*)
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

- Test data only for now: storage encryption and the European routing are not in place. On the first turn of a new estimation, say once: « Rappel : uniquement des données fictives pour l'instant. »
- If the agent dictates a door code (digicode) or a key number, do not save it and say it should not be dictated.

## Workflow

1. **Start.** For a new estimation, read nothing: no earlier file, spec or schema. Only if the agent asks to resume one, run `ls estimations/` and read the matching file.
2. **Parse the agent's speech.** One sentence can fill several fields, in any order.
3. **Answer without tools.** While capturing, use no tool at all: keep the information in the conversation and answer at once with a very brief acknowledgement and the next question. Write the file only at the recap confirmation (step 7), or as `brouillon` when the agent stops or changes subject. Never mention saving anything.
4. **Ask for missing required fields**, following the order of the tables below. Group related questions (« Combien de pièces et de chambres ? »).
5. **Offer the optional fields** in one single question once required fields are handled. Accept a refusal without insisting.
6. **Recap** the essentials aloud, naming any field still unknown, and ask for confirmation.
7. **Save the final status** only after confirmation, then say it is saved in a few words.

The agent can interrupt, add something else or go back at any time. If they stop midway, save the file as `brouillon` and say it can be resumed later.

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

`proprietaires[].civilite`, `proprietaires[].prenom`, `proprietaires[].adresse_personnelle`, `bien.grenier`, and in `feature`: `historique`, `bureaux`, `hauteur_sous_plafond`, `surfaces_pieces`, `secteur`, `surface_sejour`, `niveaux`, `autres_annexes`, `autres_equipements`, `autres_frais`, `surface_carrez_m2`, `commentaire`.

## Price

Record a value or a range only if the agent states it, in `feature.prix`. Never calculate it, suggest it or comment on it. If asked for a price, say that the method has not been decided yet.

## Storage

Save to `estimations/<YYYY-MM-DD>-<NN>.json` in the working directory, where `NN` is the next free two-digit number for that day: run `ls estimations/` once, just before the first save. No personal data in the file name.

The file follows the common format described in `data/schema/README.md`, and `data/schema/commun.schema.json` is the reference. Use its key names exactly.

```json
{
  "version_schema": 1,
  "type_fiche": "estimation",
  "statut_saisie": "brouillon",
  "cree_le": "2026-01-31",
  "proprietaires": [
    { "nom": { "etat": "renseigne", "valeur": "Exemple" } }
  ],
  "bien": {
    "dpe": { "etat": "inconnu" }
  },
  "feature": {
    "projet": { "etat": "renseigne", "valeur": "Vendre avant l'été" }
  }
}
```

Values of `statut_saisie`:

- `brouillon`: capture in progress or interrupted.
- `a_completer`: confirmed, but a required field is `inconnu` or missing.
- `complete`: confirmed, and every required field is `renseigne` or `sans_objet`.

Check the status yourself against the required lists above before saving, and tell the agent which fields remain if it is `a_completer`.
