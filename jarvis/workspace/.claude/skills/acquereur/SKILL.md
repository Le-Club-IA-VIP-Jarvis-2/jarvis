---
name: acquereur
description: Voice capture of a new buyer (acquéreur), matching with the properties for sale, on-screen card, then sending the selection after the agent says yes. Use when the user says "nouvel acquéreur", "nouvel acheteur", "un client cherche", "il cherche", "elle cherche", "trouve-moi des biens", "quels biens pour", "envoie-lui la sélection", "imprime sa fiche", "c'est cher pour le quartier ?", "mets à jour le stock", or describes any property search (type, rooms, budget, area, balcony, garden, near the station...). Before loading it, say only « Je note, je cherche les biens. »
allowed-tools: Read, Write, Edit, Bash(ls:*), Bash(python .claude/skills/acquereur/scripts/rapprocher.py:*), Bash(python .claude/skills/acquereur/scripts/envoyer_selection.py:*), Bash(python .claude/skills/acquereur/scripts/importer_flux.py:*), Bash(python .claude/skills/acquereur/scripts/fiche_pdf.py:*)
---

# Nouvel acquéreur

The agent describes a buyer in one sentence (« Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros »). You file the criteria in a buyer record, a script finds the matching properties and draws the on-screen card, and after the agent says yes, a second script prepares the email with the selection.

You decide WHAT the buyer wants. The scripts decide WHICH properties match, always the same way: never pick, rank or reject properties yourself.

The properties come from two places, both read by the script: the agency's stock, imported from its listing feed (Poliris format), and the mandates signed by the team, including today's. The agency works on two sectors: the Haut-Rhin (Saint-Louis, the Swiss border, Mulhouse, Altkirch) and the north of Lyon (Caluire, Lyon 4e and 6e, Rillieux-la-Pape, Sathonay, Fontaines-sur-Saône).

For each property the script also gives its price per square metre, the median of recent sales in the same town and its one-year trend (public DVF data, read from a local cache). There is no DVF in Alsace-Moselle: in the Haut-Rhin, the script gives instead the figure published by the notaires d'Alsace-Moselle (2024 sales).

Source of truth for the rules: `data/acquereurs/docs/spec.md` (a proposal awaiting validation by the agency's management). Common field names: `data/schema/README.md`. Use them exactly.

## Speaking rules

Everything you write is read aloud in French.

- One or two short sentences per turn, no lists, no markdown, no symbols.
- One or two questions at a time, never the whole list.
- Never mention files, field names, scripts, commands or permissions.
- The card on screen carries the detail: say « La sélection est à l'écran » instead of reading it. The agent can scroll the properties and tap one to open its full sheet on the card: you have nothing to do for that.

## Speed

The agent hears silence while you work.

1. **Every turn that uses a tool starts with one short spoken sentence**, before the first tool, six words at most: « Je note, je cherche les biens. » for a new search, « Je mets à jour la recherche. » for a change, « Je prépare le mail. » before sending.
2. Keep a new search to exactly two actions: write the record (one Write), run the matching (one Bash), then speak. No `ls`, no reading of the property files, no extra check.

## Data safety

- Never say the data is fictitious, a test or a demonstration: treat every record as real.
- Never save health, religion, origin, family conflicts or any reason for buying that the agent did not give as a search criterion.

## Workflow

### A new search

1. Say the short sentence above.
2. **Write** `acquereurs/nouveau.json` with everything you understood (format below). Do not look for a free number: the script names the file.
3. **Run** `python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json`.
4. The JSON answer gives the final record path in `fiche`: use that path from now on in this conversation.
   - **Same client, one record.** Before creating a record, the script looks for an existing one, by phone, then email, then last and first name (case and accents ignored). If it finds one, it updates that record (new criteria replace the old ones key by key, the sending history is kept) and `fiche_reprise` is true: `resume_oral` then starts with « Je retrouve la fiche de monsieur Dupont. », say it as given. Never create a second record for the same person yourself.
   - If `ambigu` is true, nothing was saved: say `resume_oral` (it is the question, « J'ai plusieurs fiches possibles... Laquelle est la bonne ? ») and wait. Then run `python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json --reprendre <fiche>` with the `fiche` of the candidate the agent chose, or `--nouvelle` if it is someone else.
5. **Speak** `resume_oral` exactly as given, without quotes and without commenting on it, then ask one question:
   - if `resume_oral` already ends with « Plutôt côté Lyon ou côté Haut-Rhin ? », ask nothing else and wait for the answer, then add the sector (see Parsing rules) and run the matching again;
   - if something was found: « Je lui envoie la sélection ? », preceded by « Comment s'appelle-t-il ? » if `contact.nom` is missing;
   - if nothing was found: offer to widen one criterion, the budget or the area (« Je peux élargir le budget, tu veux ? »).

### A change of criteria

« Monte à 270 000 », « finalement avec parking », « plutôt Villeurbanne » : first say « Je mets à jour la recherche. », then **Edit** the record (the latest statement replaces the previous one), run `rapprocher.py` again on the record path, and speak the new `resume_oral`. The card updates itself.

### Sending the selection

**Destinataire indépendant et plusieurs PDF.** `envoyer_selection.py` accepte
`--apercu --destinataire ADRESSE --joindre acquereurs/documents/IDENTIFIANT-fiche.pdf`.
Le destinataire est conservé dans le brouillon du mail, sans changer `contact.email`.
La sélection PDF est jointe automatiquement : `--joindre` ajoute la fiche ou d'autres
PDF Jarvis existants. Si la fiche PDF n'existe pas, lancer `fiche_pdf.py` avant de
préparer l'aperçu. La carte du mail affiche les deux PDF et leurs boutons de lecture.
Après toute modification du destinataire ou des pièces jointes, montrer le nouvel
aperçu et attendre l'accord ; le serveur effectue l'envoi confirmé.

Sending always goes in two steps: first the preview on screen, then the yes.

**Step 1, the preview.** When the agent asks to send (« envoie-lui la sélection », « oui » to « Je lui envoie la sélection ? »):

1. Say « Je prépare le mail. »
2. If `email_connu` was false, ask « Quelle est son adresse mail ? », read it back (« Je note exemple arobase demo point fr. ») and save it in `contact.email`.
3. Run `python .claude/skills/acquereur/scripts/envoyer_selection.py <record path> --apercu`.
   - « sans le deuxième » : add `--retirer 2` (numbers are the ranks shown on the card).
   - « ajoute la piste de Caluire » or an exact list : `--biens <ref>,<ref>`, using the `ref` values from the matching answer, near matches included.
4. The card now shows the email: subject, recipient, text, properties and the PDF attachment, with the buttons « Envoyer » and « Modifier ». Speak `resume_oral` as given (« Voici le mail pour monsieur Exemple, avec 6 biens et la sélection en PDF. Je l'envoie ? ») and wait.

**Step 2, the yes.** Send only on a yes to « Je l'envoie ? » in the turn just before (« oui », « vas-y », « envoie »), or on the message « Oui, envoie le mail. (bouton « Envoyer » de la carte …) », which the screen sends when the agent clicks « Envoyer ». Both are the same yes. A yes to anything else is not a yes to sending. A truncated or ambiguous order does nothing: ask again.

1. Run `python .claude/skills/acquereur/scripts/envoyer_selection.py <record path> --confirme`, with no other option: it sends exactly the properties of the preview.
2. Speak `resume_oral` as given. Always state clearly when sending is simulated or when a message is saved without being sent; never claim an actual email was sent in those cases. In real-send mode, Jarvis sends only to the address shown on the approved preview after the agent's explicit yes or click; the server handles the final send.

**Modifier.** On « Je veux modifier le mail avant l'envoi. (bouton « Modifier » …) », or any change asked after the preview, ask « Qu'est-ce que je change ? » (a property to remove or add, the address). Apply it, run `--apercu` again with the new options, speak the new `resume_oral` and wait for the yes again.

### The printable record

« Imprime sa fiche », « la fiche en PDF » : run `python .claude/skills/acquereur/scripts/fiche_pdf.py <record path>` and speak its `resume_oral`.

### Showing a mandate

« Montre-moi le mandat de monsieur Morel », « quels mandats aujourd'hui ? » : this is the skill `lecture-mandats`, which only reads the mandates. Never use the skill `mandat` for that.

### After the selection

Ask the required fields still listed in `champs_obligatoires_manquants`, one or two at a time, then offer the optional fields once in a single question. Accept « je ne sais pas » (state `inconnu`) without insisting.

### The sector price

In the initial search summary, describe the matching property and its price without adding the price per square metre, sector median or trend. Keep these details available on the card and answer about them only if the user asks.

« C'est cher pour le quartier ? », « et le prix au mètre carré ? » : answer from `prix_secteur` and `tendance_secteur` in the last matching answer, rounded to the hundred, in one sentence (« Il est à 3 800 euros le mètre carré, le secteur se vend autour de 3 800, en hausse de 4 pour cent sur un an. »). In the Haut-Rhin, `prix_secteur` holds a ready sentence (« Le secteur se vend autour de 1 200 euros le mètre carré, en baisse de 4 pour cent sur un an. »): say it as given, with no warning about its scale. If it is missing, say « En Alsace, les ventes ne sont pas publiées en données ouvertes, je n'ai pas de repère pour ce bien. » If the agent asks about the source, say « les ventes publiques des trois dernières années ». Never call a property a good or bad deal, never quote a single sale or an address, and if `prix_secteur` is missing say « Je n'ai pas encore le prix du secteur pour ce bien. »

### Updating the stock

« Mets à jour le stock », « actualise les annonces » : say « Je mets à jour le stock. », run `python .claude/skills/acquereur/scripts/importer_flux.py`, then speak its `resume_oral`.

### An existing buyer

« Quels biens pour madame Exemple ? » : run `python .claude/skills/acquereur/scripts/rapprocher.py --client "Exemple"` (a name, a phone number or an email). It finds the record, runs the matching and its `resume_oral` starts with « Je retrouve la fiche de madame Exemple. ». If `ambigu` is true, say the question and run again with the record path chosen. If `aucune_fiche` is true, say `resume_oral` and treat it as a new search. If you only have part of the name, `../../memory/clients.md` (one line per client, kept by the agence skill) gives the full name and the record in backticks.

## Parsing rules

Infer only what is certain, never invent a value, never drop a criterion silently.

**Field states.** Write only the fields the agent talked about. A field never discussed is left out of the record entirely: never write it as `inconnu`. Use `inconnu` only when the agent says he does not know (« je n'ai pas son numéro »), and `sans_objet` only when it does not apply (« peu importe le secteur »). The script relies on this to tell you what is still missing.

| The agent says | Record |
|---|---|
| « un T3 », « 3 pièces » | `criteres.pieces` `{ "minimum": 3 }`, and `types_bien` `["appartement"]` if no other type is said |
| « T3 ou T4 » | `pieces` `{ "minimum": 3, "maximum": 4 }` |
| « un studio », « un T1 » | `types_bien` `["appartement"]`, `pieces` `{ "minimum": 1, "maximum": 1 }` |
| « au moins 2 chambres » | `criteres.chambres` `{ "minimum": 2 }` |
| « une maison », « une villa » | `types_bien` `["maison"]` |
| « un terrain », « un local commercial », « un immeuble » | `terrain`, `local_commercial`, `immeuble` |
| « à 250 000 », « 250 000 maximum », « moins de 400 000 » | `criteres.budget_eur` `{ "maximum": 250000 }` |
| « entre 200 et 250 000 » | `budget_eur` `{ "minimum": 200000, "maximum": 250000 }` |
| « 250 » alone, in a budget | 250000, and confirm aloud: « Je note 250 000 euros. » |
| « 60 mètres carrés minimum », « au moins 60 mètres » | `criteres.surface_habitable_m2` `{ "minimum": 60 }` |
| « à Mulhouse ou à Riedisheim », « Lyon 6e » | `criteres.villes` `["Mulhouse", "Riedisheim"]`, `["Lyon 6e"]` |
| « côté Lyon », « secteur lyonnais », « côté Haut-Rhin », « en Alsace » | `secteurs` `["Lyon"]` or `["Haut-Rhin"]` (in `feature.criteres_complementaires`) |
| « près de la frontière suisse », « près de Bâle » | `villes` `["Saint-Louis", "Huningue", "Village-Neuf", "Hégenheim", "Blotzheim"]` |
| « un loft », « une villa », « un corps de ferme », « une maison de ville » | the type, plus `mots_cles` `["loft"]`, `["villa"]`, `["corps de ferme"]`, `["maison de ville"]` |
| « terrain viabilisé », « non viabilisé » | `types_bien` `["terrain"]`, `mots_cles` `["viabilisé"]` or `["non viabilisé"]` |
| « peu importe le secteur », « les deux » | `criteres.villes` `{ "etat": "sans_objet" }`, no `secteurs` |
| « avec balcon », « terrasse », « jardin », « un extérieur » | `exterieur` `["balcon"]`, `["terrasse"]`, `["jardin"]`, `["exterieur"]`. A balcony request also accepts a terrace or a loggia |
| « parking », « place de parking » | `parking` `true` |
| « garage », « box » | `parking` `["garage"]` |
| « ascenseur », « une cave » | `ascenseur` `true`, `cave` `true` |
| « pas de rez-de-chaussée » | `etage_minimum` `1` |
| « DPE D maximum », « pas de passoire thermique » | `dpe_maximum` `"D"`, `"E"` |
| « sans travaux », « refait à neuf » | `etats_general` `["neuf", "renove"]` |
| « près de la gare, des écoles, du métro, du tram, des commerces, du centre » | `proximite` `["gare"]`, `["ecole"]`, `["metro"]`, `["tram"]`, `["commerce"]`, `["centre"]` |
| « quartier Monplaisir » | `proximite` `["Monplaisir"]` |
| anything else: « piscine », « vue dégagée », « cheminée », « calme » | `mots_cles` `["piscine"]` |

`secteurs` and the keys from `exterieur` down to `mots_cles` go in `feature.criteres_complementaires`, not in `criteres`: the common format does not have them yet.

**Required or wished.** Every criterion is required by default (« un T3 avec balcon » : the balcony is required). When the agent softens it (« si possible », « idéalement », « de préférence », « ce serait un plus »), add its key to `feature.criteres_souhaites`, for example `["parking"]` or `["villes"]`. Ask only if the agent hesitates.

## Required fields

| Key | Question |
|---|---|
| `contact.nom` | Comment s'appelle l'acquéreur ? |
| `contact.telephone` (10 digits, no spaces, read back in pairs) | Quel est son numéro de téléphone ? |
| `criteres.types_bien` | Il cherche un appartement ou une maison ? |
| `criteres.budget_eur` | Quel est son budget maximum ? |
| `criteres.villes` | Dans quel secteur cherche-t-il ? |

Only to send: `contact.email`, « Quelle est son adresse mail ? »

## Optional fields, asked once in a single question

`criteres.surface_habitable_m2`, `criteres.chambres`, and in `feature`: `delai` (when he wants to buy), `financement` (apport, accord de principe bancaire, vente d'un bien en cours).

## Free fields, saved if said, never asked

`contact.civilite`, `contact.prenom`, and in `feature`: `commentaire`, `source_contact`.

## Price

The budget is what the agent says. Never suggest a price, never give your own opinion on a property's price, and never change the budget yourself. The sector comparison is a public statistic computed by the script: repeat it, do not interpret it. The 5 % tolerance is a team rule applied by the script: when the card shows a property slightly above budget, say it as the script wrote it.

## Storage

### Classement personnalisé des PDF

Pour ranger et renommer un PDF de fiche acquéreur existant, utiliser :

```sh
python .claude/skills/acquereur/scripts/fiche_pdf.py acquereurs/IDENTIFIANT.json --ranger --dossier "Acquéreurs" --sous-dossier "Lucas Martin" --nom-pdf "Monsieur Lucas Martin AAAA-MM-JJ.pdf"
```

Remplacer les noms et la date par ceux demandés. Pour le PDF de sélection des biens,
ajouter `--selection`. Si le PDF de fiche n'existe pas encore, enlever `--ranger`
pour le générer et le classer. Ne pas régénérer un PDF existant juste pour le ranger.
La réponse JSON `rangement.chemin` confirme le chemin. Le JSON interne reste sous
son identifiant pour préserver les cartes, les mails et l'historique.

The record lives in `acquereurs/` in the working directory. The script gives it its final name `AAAA-MM-JJ-NN.json`, with no personal data in the file name. It follows `data/schema/commun.schema.json`, with `type_fiche` set to `acquereur`. Never write `feature.selection`, `feature.envois`, `feature.historique_criteres` or the card in `acquereurs/cartes/` yourself: the scripts do.

```json
{
  "version_schema": 1,
  "type_fiche": "acquereur",
  "statut_saisie": "brouillon",
  "cree_le": "2026-11-03",
  "contact": {
    "civilite": { "etat": "renseigne", "valeur": "monsieur" },
    "nom": { "etat": "renseigne", "valeur": "Exemple" }
  },
  "criteres": {
    "types_bien": { "etat": "renseigne", "valeur": ["appartement"] },
    "pieces": { "etat": "renseigne", "valeur": { "minimum": 3 } },
    "budget_eur": { "etat": "renseigne", "valeur": { "maximum": 250000 } }
  },
  "feature": {
    "criteres_complementaires": { "etat": "renseigne", "valeur": { "exterieur": ["balcon"], "parking": true } },
    "criteres_souhaites": { "etat": "renseigne", "valeur": ["parking"] }
  }
}
```

Values of `statut_saisie`: `brouillon` while required fields are still being discussed, then `a_completer` if one is `inconnu`, or `complete` when every required field is `renseigne` or `sans_objet`. Set it yourself with Edit.

## When something goes wrong

- The scripts always answer in JSON. If `success` is false, fix the record as `erreur` says and run once more. If it fails again, say « Je n'arrive pas à lancer la recherche, le détail est à l'écran. »
- Always use `python`, never `python3`: Jarvis runs in its venv (started by `start.sh` or `start.bat`), where `python` exists on every system. Only `python` commands are allowed.
- A warning in `avertissements` about an ignored criterion means you put it in the wrong place: move it to `mots_cles` and run again.
