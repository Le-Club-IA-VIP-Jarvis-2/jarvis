// Lance le validateur Poliris (fabricevilhon/validateur-poliris, app/utils/validator.ts) sur un fichier.
import { readFileSync } from 'node:fs'
import { tryDecode, validateFile } from './validator.ts'
const buf = readFileSync(process.argv[2])
const dec = tryDecode(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength))
if (!dec) { console.log('encodage non reconnu'); process.exit(1) }
const r = validateFile(dec.content)
const parSev: Record<string, number> = {}, parCat: Record<string, number> = {}
for (const e of r.errors) { parSev[e.severity] = (parSev[e.severity] ?? 0) + 1; parCat[e.category] = (parCat[e.category] ?? 0) + 1 }
console.log(JSON.stringify({ encodage: dec.encoding, lignes: r.totalLines, colonnes: r.detectedColumns,
  structure_globale_en_erreur: r.isGlobalStructureError, identifiants_agence: r.uniqueAgencyIds,
  erreurs: r.errors.length, par_gravite: parSev, par_categorie: parCat, exemples: r.errors.slice(0, 12) }, null, 1))
