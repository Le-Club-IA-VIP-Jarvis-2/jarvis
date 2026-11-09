"""Noms personnalisés pour les PDF du projet, avec liens vers le même fichier."""
import datetime
import json
import os
import pathlib
import unicodedata
import uuid


def composant(nom):
    if not isinstance(nom, str):
        raise ValueError('Le nom doit être du texte.')
    nom = unicodedata.normalize('NFKC', nom).strip()
    reserves = {'CON','PRN','AUX','NUL', *(f'COM{i}' for i in range(1,10)), *(f'LPT{i}' for i in range(1,10))}
    if (not nom or len(nom)>150 or nom in {'.','..'} or nom.endswith(('.', ' '))
            or any(c in '<>:"/\\|?*' or ord(c)<32 for c in nom)
            or nom.split('.')[0].upper() in reserves):
        raise ValueError('Nom de fichier ou de dossier invalide ; indique un nom sans chemin.')
    return nom


def proprietaires(fiche):
    gens = fiche.get('proprietaires') or []
    def valeur(p,k):
        x=p.get(k,{})
        return x.get('valeur','') if isinstance(x,dict) else x
    noms=[valeur(p,'nom') for p in gens if valeur(p,'nom')]
    civilites=[{'monsieur':'Monsieur','madame':'Madame','societe':'Société'}.get(valeur(p,'civilite'),'') for p in gens]
    if noms and len(set(noms))==1:
        titres=list(dict.fromkeys(x for x in civilites if x))
        return (' et '.join(titres)+' ' if titres else '')+noms[0]
    return ' et '.join(' '.join(filter(None,(civilites[i], valeur(p,'nom')))) for i,p in enumerate(gens)) or 'Propriétaire à préciser'


def ranger(workspace, fiche, pdf, cle, options=None, defaults=None):
    workspace=pathlib.Path(workspace).resolve()
    pdf=pathlib.Path(pdf).resolve()
    if not pdf.is_relative_to(workspace) or not pdf.is_file() or pdf.suffix.lower()!='.pdf':
        raise ValueError('PDF du projet introuvable.')
    registre=workspace/'.classement-pdf'/(composant(cle)+'.json')
    try:
        precedent=json.loads(registre.read_text('utf8'))
    except (OSError,ValueError):
        precedent={}
    choix=dict(defaults or {})
    choix.update(precedent.get('options',{}))
    champ=fiche.get('feature',{}).get('classement_pdf',{})
    if isinstance(champ,dict) and champ.get('etat')=='renseigne' and isinstance(champ.get('valeur'),dict):
        choix.update(champ['valeur'])
    choix.update({k:v for k,v in (options or {}).items() if v is not None})
    nom=proprietaires(fiche)
    dossier=composant(choix.get('dossier') or ('Mandat' if fiche.get('type_fiche')=='mandat' else 'Estimation'))
    sous=composant(choix.get('sous_dossier') or nom)
    fichier=composant(choix.get('nom_pdf') or f'{nom} {datetime.date.today().isoformat()}.pdf')
    if not fichier.lower().endswith('.pdf'):
        fichier += '.pdf'
    cible=workspace/dossier/sous/fichier
    if not cible.resolve().is_relative_to(workspace):
        raise ValueError('Dossier extérieur au projet refusé.')
    if cible.exists() and not os.path.samefile(cible,pdf):
        info=cible.stat()
        if not (precedent.get('chemin')==cible.relative_to(workspace).as_posix()
                and precedent.get('inode')==info.st_ino and precedent.get('device')==info.st_dev):
            raise FileExistsError('Un autre PDF porte déjà ce nom ; choisis un autre nom.')
    cible.parent.mkdir(parents=True,exist_ok=True)
    if not cible.exists() or not os.path.samefile(cible,pdf):
        temporaire=cible.parent/(uuid.uuid4().hex+'.tmp')
        try:
            os.link(pdf,temporaire)
            os.replace(temporaire,cible)
        finally:
            temporaire.unlink(missing_ok=True)
    info=cible.stat()
    registre.parent.mkdir(parents=True,exist_ok=True)
    registre.write_text(json.dumps({'chemin':cible.relative_to(workspace).as_posix(),
        'inode':info.st_ino,'device':info.st_dev,'options':{'dossier':dossier,'sous_dossier':sous,'nom_pdf':fichier}},ensure_ascii=False),encoding='utf8')
    return cible
