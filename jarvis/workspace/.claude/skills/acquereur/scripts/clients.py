"""Un même client, une seule fiche acquéreur.

Avant de créer une fiche, on cherche une fiche existante : par téléphone, puis
par mail, puis par nom et prénom (sans casse ni accents). Une fiche retrouvée
est reprise : ses critères sont mis à jour, son historique d'envois est gardé.
Si le doute est permis (deux fiches possibles, ou un même numéro sous un autre
nom), rien n'est décidé : Jarvis pose la question.
"""

from __future__ import annotations

import pathlib
import re

from commun import aujourd_hui, champ, lire_json, normaliser, renseigne, valeur

# Premiers mots d'un critère qui s'écrivent en minuscule au milieu d'une phrase.
MOTS_COMMUNS = {"appartement", "maison", "terrain", "local", "immeuble", "autre", "studio", "jusqu'à",
                "balcon", "terrasse", "jardin", "garage", "parking", "cave", "ascenseur", "extérieur"}


def fait_memoire(fiche: dict, criteres: list[dict]) -> str:
    """Le fait gardé dans la mémoire de l'AI OS : « Mme Bernard cherche un appartement, 3 pièces et plus... »."""
    morceaux = []
    for c in criteres:
        texte = c["texte"]
        premier = texte.split(" ")[0].lower()
        if premier in MOTS_COMMUNS or premier.startswith("jusqu"):
            texte = texte[0].lower() + texte[1:]
        morceaux.append(texte + (" (souhaité)" if c.get("souhaite") else ""))
    from carte import nom_contact  # « Mme Sophie Bernard », comme sur la carte
    fait = f"{nom_contact(fiche)} cherche : {', '.join(morceaux) or 'critères à préciser'}"
    envois = valeur(fiche.get("feature"), "envois", []) or []
    if envois:
        dernier = envois[-1]
        fait += f". Sélection de {len(dernier.get('biens') or [])} biens envoyée le {dernier.get('date_lisible', dernier.get('date', ''))}"
    return fait


NOM_DEFINITIF = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{2}$")
# Ce qui décrit la recherche : remplacé clé par clé par la nouvelle demande.
CLES_RECHERCHE = ("criteres_complementaires", "criteres_souhaites")


def telephone(fiche: dict) -> str | None:
    """« +33 6 12 34 56 78 » et « 06.12.34.56.78 » donnent « 0612345678 »."""
    v = valeur(fiche.get("contact"), "telephone")
    if not v:
        return None
    chiffres = re.sub(r"\D", "", str(v))
    for prefixe in ("0033", "33"):
        if chiffres.startswith(prefixe) and len(chiffres) == len(prefixe) + 9:
            chiffres = "0" + chiffres[len(prefixe):]
    return chiffres or None


def email(fiche: dict) -> str | None:
    v = valeur(fiche.get("contact"), "email")
    return str(v).strip().lower() if v else None


def nom(fiche: dict) -> str | None:
    v = valeur(fiche.get("contact"), "nom")
    return normaliser(v) or None if v else None


def prenom(fiche: dict) -> str | None:
    v = valeur(fiche.get("contact"), "prenom")
    return normaliser(v) or None if v else None


def appellation(fiche: dict) -> str:
    """« monsieur Dupont », « madame Martin », « Jean Dupont » : pour la voix."""
    c = fiche.get("contact")
    n = valeur(c, "nom", "") or ""
    civ = valeur(c, "civilite")
    if civ in ("monsieur", "madame"):
        return f"{civ} {n}".strip()
    return f"{valeur(c, 'prenom', '') or ''} {n}".strip() or "ce client"


def _conflit(a, b) -> bool:
    return bool(a and b and a != b)


def fiches_existantes(dossier: pathlib.Path) -> list[tuple[pathlib.Path, dict]]:
    fiches = []
    for chemin in sorted(dossier.glob("*.json")):
        if not NOM_DEFINITIF.match(chemin.stem):
            continue
        try:
            f = lire_json(chemin)
        except (OSError, ValueError):
            continue
        if f.get("type_fiche") == "acquereur":
            fiches.append((chemin, f))
    return fiches


def chercher(nouvelle: dict, existantes: list[tuple[pathlib.Path, dict]]) -> tuple[str, list]:
    """Renvoie ("aucune", []), ("trouvee", [(chemin, fiche)]) ou ("ambigu", [...])."""
    tel, mail, n, p = telephone(nouvelle), email(nouvelle), nom(nouvelle), prenom(nouvelle)
    for cle, val in ((telephone, tel), (email, mail)):
        if not val:
            continue
        memes = [(c, f) for c, f in existantes if cle(f) == val]
        if len(memes) == 1:
            f = memes[0][1]
            # Même numéro sous un autre nom (un couple, une erreur de saisie ?) : on demande.
            if _conflit(n, nom(f)) or _conflit(p, prenom(f)):
                return "ambigu", memes
            return "trouvee", memes
        if len(memes) > 1:
            return "ambigu", memes
    if not n:
        return "aucune", []
    memes = [(c, f) for c, f in existantes
             if nom(f) == n and not _conflit(p, prenom(f))
             # Un autre numéro ou un autre mail : c'est quelqu'un d'autre.
             and not _conflit(tel, telephone(f)) and not _conflit(mail, email(f))]
    if len(memes) == 1:
        return "trouvee", memes
    if len(memes) > 1:
        return "ambigu", memes
    return "aucune", []


def chercher_texte(texte: str, existantes: list[tuple[pathlib.Path, dict]]) -> list:
    """« Dupont », « Jean Dupont », un numéro ou un mail : les fiches qui correspondent."""
    t = normaliser(texte)
    chiffres = re.sub(r"\D", "", texte)
    trouvees = []
    for c, f in existantes:
        mots = set((nom(f) or "").split()) | set((prenom(f) or "").split())
        if (len(chiffres) >= 9 and (telephone(f) or "").endswith(chiffres[-9:])) \
                or (email(f) and email(f) == texte.strip().lower()) \
                or (t and set(t.split()) - {"monsieur", "madame", "m", "mme"} <= mots
                    and set(t.split()) & mots):
            trouvees.append((c, f))
    return trouvees


def decrire(chemin: pathlib.Path, fiche: dict) -> dict:
    """Une ligne par fiche possible, pour que Jarvis pose la question."""
    crit = fiche.get("criteres") or {}
    types = valeur(crit, "types_bien", []) or []
    villes = valeur(crit, "villes", []) or []
    budget = (valeur(crit, "budget_eur", {}) or {}).get("maximum")
    morceaux = [appellation(fiche)]
    if telephone(fiche):
        morceaux.append(f"téléphone finissant par {telephone(fiche)[-4:]}")
    if types or villes or budget:
        morceaux.append(" ".join(filter(None, [", ".join(types), ", ".join(villes),
                                               f"{budget:,} euros".replace(",", " ") if budget else ""])))
    return {"fiche": f"acquereurs/{chemin.name}", "description": ", ".join(morceaux),
            "cree_le": fiche.get("cree_le")}


def question(candidats: list) -> str:
    if len(candidats) == 1:
        return (f"J'ai déjà une fiche avec ces coordonnées, au nom de {appellation(candidats[0][1])}. "
                "C'est la même personne ?")
    noms = " ou ".join(decrire(c, f)["description"] for c, f in candidats[:3])
    return f"J'ai plusieurs fiches possibles : {noms}. Laquelle est la bonne ?"


def fusionner(existante: dict, nouvelle: dict) -> dict:
    """La fiche existante, mise à jour avec la nouvelle demande.

    - Contact : un champ dit dans la nouvelle demande remplace l'ancien, un champ
      non abordé garde sa valeur.
    - Recherche : les critères dits remplacent les anciens, clé par clé ; les
      anciens critères sont gardés dans feature.historique_criteres.
    - feature.envois (l'historique des envois) n'est jamais touché.
    """
    f = existante
    pareil = {"telephone": telephone, "email": email, "nom": nom, "prenom": prenom}
    for cle, v in (nouvelle.get("contact") or {}).items():
        if champ(nouvelle.get("contact"), cle)[0] == "absent":
            continue
        if cle in pareil and pareil[cle](nouvelle) and pareil[cle](nouvelle) == pareil[cle](f):
            continue  # même valeur écrite autrement (« dupont », « +33 6 ») : on garde l'original
        f.setdefault("contact", {})[cle] = v
    ancien = {"date": f.get("modifie_le") or f.get("cree_le"),
              "criteres": f.get("criteres") or {},
              **{k: (f.get("feature") or {}).get(k) for k in CLES_RECHERCHE if (f.get("feature") or {}).get(k)}}
    nouveaux = nouvelle.get("criteres") or {}
    if nouveaux:
        f["criteres"] = {**(f.get("criteres") or {}), **nouveaux}
    feat = f.setdefault("feature", {})
    nfeat = nouvelle.get("feature") or {}
    for cle in CLES_RECHERCHE:
        if cle in nfeat:
            if cle == "criteres_complementaires":
                avant = valeur(feat, cle, {}) or {}
                feat[cle] = renseigne({**avant, **(valeur(nfeat, cle, {}) or {})})
            else:
                feat[cle] = nfeat[cle]
    for cle, v in nfeat.items():  # délai, financement, commentaire...
        if cle not in CLES_RECHERCHE and cle not in ("envois", "selection", "historique_criteres"):
            feat[cle] = v
    historique = valeur(feat, "historique_criteres", []) or []
    historique.append(ancien)
    feat["historique_criteres"] = renseigne(historique[-10:])
    f["modifie_le"] = aujourd_hui()
    return f
