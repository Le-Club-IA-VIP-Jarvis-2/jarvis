"""Suivi graphique du mandat, construit à partir des règles du moteur existant."""
import functools
import importlib.util
import pathlib


@functools.lru_cache(maxsize=1)
def moteur():
    path = pathlib.Path(__file__).parent / 'workspace/.claude/skills/mandat/scripts/mandat.py'
    spec = importlib.util.spec_from_file_location('jarvis_mandat_moteur', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


NOMS = {
    'proprietaires': 'Propriétaires', 'civilite': 'Civilité', 'nom': 'Nom',
    'prenom': 'Prénom', 'telephone': 'Téléphone', 'email': 'Adresse mail',
    'adresse_personnelle': 'Adresse personnelle', 'date_naissance': 'Date de naissance',
    'lieu_naissance': 'Lieu de naissance', 'situation': 'Situation familiale',
    'regime_matrimonial': 'Régime matrimonial', 'voie': 'Adresse du bien',
    'code_postal': 'Code postal', 'ville': 'Ville', 'type_bien': 'Type de bien',
    'complement_adresse': 'Complément d’adresse', 'copropriete': 'Copropriété',
    'lots': 'Lots', 'numero': 'Numéro du lot', 'surface_privative_m2': 'Surface privative',
    'prix_vente_eur': 'Prix de vente', 'honoraires_ttc_eur': 'Honoraires TTC',
}


def checklist_mandat(fiche, regles):
    m = moteur()
    groupes = {}
    vus = set()
    alignes = regles.get('listes_alignees', {})
    for regle in regles.get('champs', []):
        chemin = regle['chemin']
        avant, apres = m._analyser_chemin(chemin)
        indices = [None] if apres is None else m._indices_expansion(fiche, avant, alignes)
        for i in indices:
            segments = avant if apres is None else avant + [i] + apres
            if regle.get('si') and not m._condition_verifiee(fiche, regle['si'], i):
                continue
            cle = m._formatter_chemin(segments)
            if cle in vus:
                continue
            vus.add(cle)
            etat, valeur = m._resoudre(fiche, segments)
            etat = {'rempli': 'fait', 'inconnu': 'inconnu'}.get(etat, 'manquant')
            if chemin.startswith('proprietaires'):
                groupe = f'Propriétaire {i + 1}' if i is not None else 'Propriétaires'
            elif chemin.startswith(('feature.etat_civil', 'feature.situation_familiale')):
                groupe = f'État civil {i + 1}' if i is not None else 'État civil'
            elif chemin.startswith(('feature.copropriete', 'feature.lots', 'feature.complement_adresse')):
                groupe = 'Copropriété et lots'
            elif chemin in ('bien.prix_vente_eur', 'feature.honoraires_ttc_eur'):
                groupe = 'Prix et honoraires'
            else:
                groupe = 'Le bien'
            champ = chemin.split('.')[-1].removesuffix('[]')
            libelle = NOMS.get(champ, champ.replace('_', ' ').capitalize())
            if i is not None and chemin.startswith('feature.lots[]'):
                libelle += f' {i + 1}'
            affichage = '' if valeur is None or isinstance(valeur, (list, dict)) else ('Oui' if valeur is True else 'Non' if valeur is False else str(valeur))
            groupes.setdefault(groupe, []).append({'cle': cle, 'libelle': libelle, 'etat': etat, 'valeur': affichage})
    cartes = [{'titre': titre, 'champs': champs} for titre, champs in groupes.items()]
    total = sum(len(x['champs']) for x in cartes)
    faits = sum(item['etat'] == 'fait' for x in cartes for item in x['champs'])
    return {'titre': 'Mandat', 'statut': fiche.get('statut_saisie', 'brouillon'),
            'nom': pathlib.PurePath(fiche.get('_id', '')).stem, 'faits': faits, 'total': total, 'cartes': cartes}
