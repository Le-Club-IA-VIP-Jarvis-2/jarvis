"""Rapprochement entre les critères d'un acquéreur et les biens en vente.

Le modèle d'IA décide QUOI chercher (il range la phrase de l'agent dans la fiche
acquéreur). Ce module décide, toujours de la même façon, QUELS biens
correspondent. Les règles sont celles de data/acquereurs/docs/spec.md :

- un critère est obligatoire, sauf s'il est listé dans feature.criteres_souhaites ;
- un critère obligatoire admet une petite tolérance (budget + 5 %, surface - 10 %) :
  le bien correspond, avec une alerte ;
- un peu plus loin (budget + 10 %, une pièce de moins, pas de balcon...), le bien
  devient une « piste proche », à condition qu'il ne rate qu'un seul critère ;
- au-delà, ou s'il rate deux critères, il est écarté ;
- un critère souhaité ne fait jamais écarter un bien : il change seulement l'ordre ;
- une information absente de la fiche du bien n'est jamais un « non » : elle est
  signalée « à vérifier ».
"""

from __future__ import annotations

import pathlib
import re

import dvf

from commun import (DOSSIER_STOCK, DOSSIERS_MANDATS, aujourd_hui, champ, euros,
                    euros_oral, journal, lire_json, normaliser, pourcent, valeur)

# ------------------------------------------------------------------ réglages

TOLERANCE_BUDGET = 0.05      # bien encore « correspondant », avec une alerte
PROCHE_BUDGET = 0.10         # au-delà de la tolérance : piste proche
TOLERANCE_SURFACE = 0.10
PROCHE_SURFACE = 0.20
MAX_CORRESPONDANTS = 6       # affichés sur la carte et envoyés
MAX_PROCHES = 3

TYPES_BIEN = {"appartement", "maison", "terrain", "local_commercial", "immeuble", "autre"}
CRITERES_COMMUNS = {"types_bien", "villes", "surface_habitable_m2", "pieces", "chambres", "budget_eur"}
CRITERES_COMPLEMENTAIRES = {"exterieur", "parking", "ascenseur", "cave", "etage_minimum",
                            "dpe_maximum", "etats_general", "proximite", "mots_cles",
                            "surface_terrain_m2", "secteurs"}
# Les deux secteurs de l'agence de démonstration, repérés par le département du bien.
SECTEURS = {"68": "Haut-Rhin", "69": "Lyon"}
DPE = "ABCDEFG"

# Ce qu'un mot de l'agent peut désigner dans la fiche d'un bien.
SYNONYMES = {
    "balcon": {"balcon", "loggia", "terrasse"},
    "terrasse": {"terrasse", "toit terrasse"},
    "jardin": {"jardin"},
    "loggia": {"loggia"},
    "cour": {"cour"},
    "garage": {"garage", "box"},
    "box": {"box", "garage"},
    "gare": {"gare"},
    "ecole": {"ecole", "college", "lycee", "creche", "groupe scolaire"},
    "commerce": {"commerce", "commercant", "boulangerie", "supermarche", "marche"},
    "transport": {"transport", "metro", "tram", "tramway", "bus", "gare"},
    "metro": {"metro"},
    "tram": {"tram", "tramway"},
    "centre": {"centre", "centre ville", "hyper centre"},
    "parc": {"parc", "espace vert"},
}
LIBELLES = {"balcon": "Balcon", "terrasse": "Terrasse", "jardin": "Jardin", "loggia": "Loggia",
            "cour": "Cour", "exterieur": "Extérieur", "garage": "Garage", "box": "Box",
            "parking": "Parking"}

# Poids du classement : seul l'ordre compte, pas la valeur.
POINTS = {"tolerance": -6, "a_verifier": -4, "proche": -20, "manque": -8, "bonus": 5}


# ------------------------------------------------------------------ biens

def mandat_valide(fiche: dict) -> tuple[bool, str]:
    """Un mandat n'est proposé à un acquéreur qu'une fois validé, donc signé.

    Le skill mandat enregistre un brouillon à chaque tour de parole. Seul `valider`
    (script du skill mandat) attribue `feature.numero_mandat`, et seulement à une
    fiche « complete » (data/mandats/docs/spec.md, section 10). On exige les deux.
    Renvoie (valide, raison du refus).
    """
    etat, numero = champ(fiche.get("feature"), "numero_mandat")
    if etat != "renseigne" or not str(numero or "").strip():
        return False, "pas de numéro de mandat (pas encore validé)"
    if fiche.get("statut_saisie") != "complete":
        return False, f"statut de saisie « {fiche.get('statut_saisie')} »"
    return True, ""


def charger_biens(workspace: pathlib.Path) -> tuple[list[dict], list[str]]:
    """Toutes les fiches de biens en vente : un bien avec un prix de vente.

    Deux origines, au même format commun :
    - le stock de l'agence, importé de son flux d'annonces (acquereurs/stock/) :
      des annonces déjà diffusées, donc sous mandat ;
    - les mandats de l'équipe (mandats/, biens/), seulement s'ils sont validés
      (numéro attribué, saisie complète). Un brouillon est ignoré sans bruit.
    Un mandat déjà présent dans le stock n'est gardé qu'une fois, dans sa version
    mandat, la plus récente : voir dedoublonner().
    Chaque bien reçoit _ref (nom du fichier) et _source (stock ou mandat).
    """
    dossiers = [(workspace.joinpath(*DOSSIER_STOCK), "stock")]
    dossiers += [(workspace / d, "mandat") for d in DOSSIERS_MANDATS]
    biens, avertissements = [], []
    for dossier, source in dossiers:
        if not dossier.is_dir():
            continue
        for chemin in sorted(dossier.glob("*.json")):
            if chemin.name.startswith("_"):
                continue  # compte rendu d'import, registre...
            try:
                fiche = lire_json(chemin)
            except (OSError, ValueError):
                avertissements.append(f"Fiche illisible ignorée : {chemin.name}")
                continue
            if fiche.get("type_fiche") == "acquereur" or not isinstance(fiche.get("bien"), dict):
                continue
            if valeur(fiche["bien"], "prix_vente_eur") is None:
                continue  # pas encore en vente (une estimation, par exemple)
            if source == "mandat":
                valide, raison = mandat_valide(fiche)
                if not valide:
                    journal(f"mandat ignoré : {chemin.name}, {raison}")
                    continue
            fiche["_ref"] = chemin.stem if source == "stock" else f"mandat-{chemin.stem}"
            fiche["_source"] = source
            biens.append(fiche)
    return dedoublonner(biens), avertissements


# ------------------------------------------------------------------ doublons stock / mandat

ECART_SURFACE = 0.05    # même bien : surfaces à 5 % près (ou 3 m²)
ECART_PRIX = 0.10       # et prix à 10 % près (le prix du mandat peut avoir bougé)
ABREVIATIONS = {"r": "rue", "av": "avenue", "ave": "avenue", "bd": "boulevard", "bld": "boulevard",
                "pl": "place", "imp": "impasse", "all": "allee", "ch": "chemin", "chem": "chemin",
                "rte": "route", "fbg": "faubourg", "sq": "square", "crs": "cours", "qu": "quai",
                "st": "saint", "ste": "sainte"}


def adresse_normalisee(fiche: dict) -> str | None:
    """« 14, Imp. des Lilas » à 69004 -> « 69004 14 impasse des lilas »."""
    b = fiche.get("bien") or {}
    voie, cp = valeur(b, "voie"), valeur(b, "code_postal")
    if not voie or not cp:
        return None
    mots = [ABREVIATIONS.get(m, m) for m in normaliser(voie).split()]
    return f"{str(cp).strip()} {' '.join(mots)}"


def references(fiche: dict) -> set[str]:
    """Les références d'annonce que porte une fiche (stock : son nom de fichier aussi)."""
    f = fiche.get("feature") or {}
    refs = {str(valeur(f, cle)).strip().upper() for cle in ("reference_annonce", "reference_bien", "reference")
            if valeur(f, cle)}
    if fiche.get("_source") == "stock":
        refs.add(fiche["_ref"].upper())
    return refs


def _proches(a, b, ecart: float, minimum: float = 0) -> bool:
    """Vrai si l'un des deux manque (on ne peut pas dire non) ou s'ils sont proches."""
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return True
    return abs(a - b) <= max(minimum, ecart * max(a, b))


def meme_bien(mandat: dict, stock: dict) -> bool:
    """Un mandat de l'équipe et une annonce du stock décrivent-ils le même bien ?

    1. La référence de l'annonce, si le mandat la porte : elle suffit.
    2. Le même numéro de mandat.
    3. Sinon la même adresse (normalisée), avec une surface et un prix proches.
    """
    if references(mandat) & references(stock):
        return True
    num_m, num_s = valeur(mandat.get("feature"), "numero_mandat"), valeur(stock.get("feature"), "numero_mandat")
    if num_m and num_s and str(num_m).strip() == str(num_s).strip():
        return True
    adr = adresse_normalisee(mandat)
    if not adr or adr != adresse_normalisee(stock):
        return False
    bm, bs = mandat["bien"], stock["bien"]
    for cle in ("type_bien", "pieces", "etage"):  # deux lots du même immeuble restent deux biens
        if valeur(bm, cle) is not None and valeur(bs, cle) is not None and valeur(bm, cle) != valeur(bs, cle):
            return False
    return (_proches(valeur(bm, "surface_habitable_m2"), valeur(bs, "surface_habitable_m2"), ECART_SURFACE, 3)
            and _proches(valeur(bm, "prix_vente_eur"), valeur(bs, "prix_vente_eur"), ECART_PRIX))


def dedoublonner(biens: list[dict]) -> list[dict]:
    """Un bien à la fois dans le stock et dans un mandat ne sort qu'une fois.

    On garde la version mandat, la plus récente, avec son badge « Nouveau mandat »
    (ou « Mandat du jour »). Elle reprend la photo de l'annonce si elle n'en a pas,
    et la référence du stock reste utilisable (_alias), par exemple pour --biens.
    Tout se fait en mémoire : les fiches de mandat ne sont jamais modifiées.
    """
    mandats = [f for f in biens if f["_source"] == "mandat"]
    retires = set()
    for s in (f for f in biens if f["_source"] == "stock"):
        m = next((m for m in mandats if meme_bien(m, s)), None)
        if m is None:
            continue
        retires.add(id(s))
        m.setdefault("_alias", []).append(s["_ref"])
        photos_s = valeur(s.get("feature"), "photos")
        if photos_s and not valeur(m.get("feature"), "photos"):
            m["feature"] = {**(m.get("feature") or {}), "photos": {"etat": "renseigne", "valeur": photos_s}}
        journal(f"doublon : {s['_ref']} (stock) est le même bien que {m['_ref']}, gardé une fois")
    return [f for f in biens if id(f) not in retires]


def origine(fiche: dict) -> str:
    """« Stock agence », « Nouveau mandat », ou « Mandat du jour » s'il a été validé aujourd'hui.

    La date de validation est lue dans `feature.valide_le` (AAAA-MM-JJ), que le script
    `valider` du skill mandat écrit dans la fiche au moment de la validation (confirmé
    par Brian le 2026-11-04). Une fiche validée ne peut plus être modifiée : `valider`
    refuse si son contenu a changé. On ne fait que lire la fiche, jamais le registre.
    Jamais `cree_le`, qui est la date du premier brouillon.
    """
    if fiche.get("_source") == "stock":
        return "Stock agence"
    return "Mandat du jour" if valeur(fiche.get("feature"), "valide_le") == aujourd_hui() else "Nouveau mandat"


def texte_du_bien(fiche: dict) -> str:
    """Tout ce que la fiche dit du bien, pour chercher « gare », « piscine »..."""
    b, f = fiche.get("bien", {}), fiche.get("feature", {})
    morceaux = [valeur(b, "voie", ""), valeur(b, "ville", ""), valeur(b, "exposition", "")]
    for cle in ("exterieur", "parking", "cave", "grenier"):
        annexe = valeur(b, cle)
        if isinstance(annexe, dict) and annexe.get("present"):
            morceaux.append(annexe.get("detail") or "")
    for cle in ("secteur", "services_proximite", "points_positifs", "commentaire",
                "autres_equipements", "autres_annexes", "quartier", "sous_type_bien"):
        v = valeur(f, cle)
        morceaux += v if isinstance(v, list) else [v or ""]
    return normaliser(" ".join(str(m) for m in morceaux))


def contient(texte_normalise: str, terme: str) -> bool:
    """Vrai si le texte contient le terme, ou un de ses synonymes, en mots entiers."""
    t = normaliser(terme)
    cle = t[:-1] if len(t) > 3 and t.endswith("s") else t
    for variante in SYNONYMES.get(cle, {cle}):
        # « non viabilisé », « sans jardin », « pas de garage », « rez-de-jardin », « en cours » ne comptent pas.
        if re.search(rf"(?<!non )(?<!sans )(?<!pas de )(?<!rez de )(?<!en )\b{re.escape(variante)}s?\b",
                     texte_normalise):
            return True
    return False


def secteur(fiche: dict) -> str:
    """« Haut-Rhin » ou « Lyon », d'après le code postal du bien."""
    cp = valeur(fiche.get("bien"), "code_postal", "") or ""
    return SECTEURS.get(cp[:2], cp[:2])


def arrondissement(code_postal: str | None) -> str:
    """69003 -> « 3e », seulement pour Lyon, Paris et Marseille."""
    if code_postal and code_postal[:3] in {"690", "750", "130"} and code_postal[3:] != "00":
        n = int(code_postal[3:])
        return "1er" if n == 1 else f"{n}e"
    return ""


def lieu(fiche: dict) -> str:
    b = fiche["bien"]
    ville = valeur(b, "ville", "")
    arr = arrondissement(valeur(b, "code_postal"))
    return f"{ville} {arr}".strip() if arr and ville.lower() in {"lyon", "paris", "marseille"} else ville


def titre(fiche: dict) -> str:
    """« Appartement 3 pièces, 68 m² », « Studio, 24 m² », « Terrain, 700 m² »."""
    b = fiche["bien"]
    type_bien = valeur(b, "type_bien", "autre")
    pieces = valeur(b, "pieces")
    surface = valeur(b, "surface_habitable_m2")
    terrain = valeur(b, "surface_terrain_m2")
    if type_bien == "terrain":
        return f"Terrain, {terrain:g} m²" if terrain else "Terrain"
    nom = {"appartement": "Appartement", "maison": "Maison", "local_commercial": "Local commercial",
           "immeuble": "Immeuble", "autre": "Bien"}.get(type_bien, "Bien")
    if type_bien == "appartement" and pieces == 1:
        nom = "Studio"
    elif pieces:
        nom += f" {pieces} pièces"
    morceaux = [nom]
    if surface:
        morceaux.append(f"{surface:g} m²")
    if type_bien == "maison" and terrain:
        morceaux.append(f"terrain {terrain:g} m²")
    return ", ".join(morceaux)


def titre_oral(fiche: dict) -> str:
    """« un appartement de 3 pièces de 68 mètres carrés à Villeurbanne »."""
    b = fiche["bien"]
    type_bien = valeur(b, "type_bien", "autre")
    pieces, surface = valeur(b, "pieces"), valeur(b, "surface_habitable_m2")
    if type_bien == "terrain":
        terrain = valeur(b, "surface_terrain_m2")
        texte = f"un terrain de {terrain:g} mètres carrés" if terrain else "un terrain"
    else:
        nom = {"appartement": "un appartement", "maison": "une maison",
               "local_commercial": "un local commercial", "immeuble": "un immeuble"}.get(type_bien, "un bien")
        if type_bien == "appartement" and pieces == 1:
            texte = "un studio"
        else:
            texte = f"{nom} de {pieces} pièces" if pieces else nom
        if surface:
            texte += f" de {surface:g} mètres carrés"
    return f"{texte} à {lieu(fiche)}"


def atouts(fiche: dict) -> list[str]:
    """Les points forts lisibles d'un bien, pour la carte et le mail."""
    b = fiche["bien"]
    liste = []
    ext = valeur(b, "exterieur")
    if isinstance(ext, dict) and ext.get("present"):
        liste.append((ext.get("detail") or "Extérieur").capitalize())
    park = valeur(b, "parking")
    if isinstance(park, dict) and park.get("present"):
        liste.append((park.get("detail") or "Parking").capitalize())
    etage = valeur(b, "etage")
    if etage is not None and valeur(b, "type_bien") == "appartement":
        txt = "Rez-de-chaussée" if etage == 0 else ("1er étage" if etage == 1 else f"{etage}e étage")
        total = valeur(b, "etages_total")
        if total:
            txt += f" sur {total}"
        asc = valeur(b, "ascenseur")
        if asc is True:
            txt += " avec ascenseur"
        elif asc is False and etage > 0:
            txt += " sans ascenseur"
        liste.append(txt)
    cave = valeur(b, "cave")
    if isinstance(cave, dict) and cave.get("present"):
        liste.append("Cave")
    dpe = valeur(b, "dpe")
    if dpe and dpe != "non_realise":
        liste.append(f"DPE {dpe}")
    etat = valeur(b, "etat_general")
    if etat:
        liste.append({"neuf": "Neuf", "renove": "Rénové", "a_renover": "À rénover"}[etat])
    return liste


# ------------------------------------------------------------------ critères

def lire_criteres(fiche_acquereur: dict) -> tuple[dict, set[str], list[str]]:
    """Rassemble les critères communs et complémentaires d'une fiche acquéreur.

    Renvoie (criteres, souhaites, avertissements). Un critère inconnu est
    ignoré et signalé, jamais deviné.
    """
    crit, avert = {}, []
    bloc = fiche_acquereur.get("criteres") or {}
    for cle in CRITERES_COMMUNS:
        v = valeur(bloc, cle)
        if v not in (None, [], {}):
            crit[cle] = v
    for cle in bloc:
        if cle not in CRITERES_COMMUNS:
            avert.append(f"Critère inconnu du format commun, ignoré : {cle}")
    feature = fiche_acquereur.get("feature") or {}
    compl = valeur(feature, "criteres_complementaires", {}) or {}
    for cle, v in compl.items():
        if cle in CRITERES_COMPLEMENTAIRES:
            if v not in (None, [], {}, False):
                crit[cle] = v
        else:
            avert.append(f"Critère non pris en compte : {cle}. Utilise mots_cles pour le chercher dans le texte.")
    souhaites = set(valeur(feature, "criteres_souhaites", []) or [])
    for cle in sorted(souhaites - set(crit)):
        avert.append(f"Critère souhaité sans valeur, ignoré : {cle}")
    for t in crit.get("types_bien", []):
        if t not in TYPES_BIEN:
            avert.append(f"Type de bien inconnu : {t}")
    return crit, souhaites & set(crit), avert


def _fourchette(v) -> tuple[float | None, float | None]:
    if isinstance(v, dict):
        return v.get("minimum"), v.get("maximum")
    if isinstance(v, (int, float)):
        return v, v
    return None, None


def _ville_correspond(demande: str, fiche: dict) -> bool:
    """« Lyon » couvre tout Lyon, « Lyon 3e » le seul 69003, « 69100 » un code postal."""
    b = fiche["bien"]
    ville = re.sub(r"\bst\b", "saint", normaliser(valeur(b, "ville", "")))
    cp = valeur(b, "code_postal", "") or ""
    d = re.sub(r"\bst\b", "saint", normaliser(demande))
    if re.fullmatch(r"\d{5}", d):
        return cp == d
    m = re.fullmatch(r"(.+?) (\d{1,2}) ?(?:e|er|eme|ieme)?", d)
    if m:
        return ville.startswith(m.group(1)) and cp[-2:] == f"{int(m.group(2)):02d}"
    return ville == d or ville.startswith(d + " ")


def _accorde(nom: str, n: float) -> str:
    """« Pièces » -> « pièce » au singulier, « pièces » au pluriel."""
    nom = nom.lower()
    return nom[:-1] if n <= 1 and nom.endswith("s") else nom


def _plage(nom: str, unite: str, demande, reel, tol: float | None = None, proche: float | None = None):
    """Compare une valeur à une fourchette. Renvoie (niveau, texte)."""
    mini, maxi = _fourchette(demande)
    if reel is None:
        return "a_verifier", f"{nom} à vérifier"
    if mini is not None and reel < mini:
        if tol is not None:
            ecart = (mini - reel) / mini
            if ecart <= tol:
                return "tolerance", f"{nom} {reel:g}{unite} pour {mini:g}{unite} demandés"
            if ecart <= proche:
                return "proche", f"{nom} {reel:g}{unite} pour {mini:g}{unite} demandés"
        elif reel >= mini - 1:
            return "proche", f"{reel:g} {_accorde(nom, reel)} au lieu de {mini:g}"
        return "ecarte", ""
    if maxi is not None and reel > maxi:
        if tol is not None:
            ecart = (reel - maxi) / maxi
            if ecart <= tol:
                return "tolerance", f"{nom} {reel:g}{unite}, un peu au-dessus de {maxi:g}{unite}"
            if ecart <= proche:
                return "proche", f"{nom} {reel:g}{unite} pour {maxi:g}{unite} au plus"
        elif reel <= maxi + 1:
            return "proche", f"{reel:g} {_accorde(nom, reel)}, une de plus que demandé"
        return "ecarte", ""
    return "ok", ""


def _annexe(fiche: dict, cle: str, demande) -> tuple[str, str]:
    """Extérieur, parking, cave : présence, et type précis si demandé (balcon, garage)."""
    b = fiche["bien"]
    etat, v = champ(b, cle)
    generique = LIBELLES.get(cle, cle.capitalize())
    types = [t for t in (demande if isinstance(demande, list) else []) if normaliser(t) != normaliser(cle)]
    if etat == "sans_objet" or (etat == "renseigne" and isinstance(v, dict) and v.get("present") is False):
        return "proche", f"Pas de {generique.lower()}" if cle != "exterieur" else "Pas d'extérieur"
    if etat != "renseigne" or not isinstance(v, dict):
        return "a_verifier", f"{generique} à vérifier"
    if not types:
        return "ok", (v.get("detail") or generique).capitalize()
    detail = normaliser(v.get("detail") or "")
    if not detail:
        return "a_verifier", f"{generique} présent, type à vérifier"
    for t in types:
        if contient(detail, t):
            return "ok", (v.get("detail") or LIBELLES.get(t, t)).capitalize()
    voulu = " ou ".join(LIBELLES.get(normaliser(t), t).lower() for t in types)
    return "proche", f"{(v.get('detail') or generique).capitalize()}, pas de {voulu}"


def evaluer(fiche: dict, crit: dict) -> dict[str, tuple[str, str]]:
    """Le verdict de chaque critère pour un bien : {critère: (niveau, texte)}.

    Niveaux : ok, tolerance, a_verifier, proche, ecarte.
    """
    b = fiche["bien"]
    type_bien = valeur(b, "type_bien")
    appartement = type_bien == "appartement"
    texte = None  # calculé seulement si un critère de texte est demandé
    v: dict[str, tuple[str, str]] = {}

    for cle, demande in crit.items():
        if cle == "types_bien":
            v[cle] = ("ok", "") if type_bien in demande else ("ecarte", "")
        elif cle == "villes":
            v[cle] = ("ok", "") if any(_ville_correspond(d, fiche) for d in demande) else ("ecarte", "")
        elif cle == "budget_eur":
            prix = valeur(b, "prix_vente_eur")
            mini, maxi = _fourchette(demande)
            if maxi is not None and prix > maxi:
                ecart = (prix - maxi) / maxi
                if ecart <= TOLERANCE_BUDGET:
                    v[cle] = ("tolerance", f"Prix {pourcent(ecart * 100)} au-dessus du budget, dans la marge de négociation")
                elif ecart <= PROCHE_BUDGET:
                    v[cle] = ("proche", f"Prix {pourcent(ecart * 100)} au-dessus du budget")
                else:
                    v[cle] = ("ecarte", "")
            else:
                # Le minimum ne sert qu'à l'ordre : un bien moins cher n'est pas un défaut.
                v[cle] = ("ok", "")
        elif cle == "surface_habitable_m2":
            v[cle] = _plage("Surface", " m²", demande, valeur(b, "surface_habitable_m2"),
                            TOLERANCE_SURFACE, PROCHE_SURFACE)
        elif cle == "surface_terrain_m2":
            v[cle] = _plage("Terrain", " m²", demande, valeur(b, "surface_terrain_m2"),
                            TOLERANCE_SURFACE, PROCHE_SURFACE)
        elif cle == "pieces":
            v[cle] = _plage("Pièces", "", demande, valeur(b, "pieces"))
        elif cle == "chambres":
            v[cle] = _plage("Chambres", "", demande, valeur(b, "chambres"))
        elif cle in ("exterieur", "parking", "cave"):
            v[cle] = _annexe(fiche, cle, demande)
        elif cle == "ascenseur":
            asc, etage = valeur(b, "ascenseur"), valeur(b, "etage")
            if not appartement or asc is True or etage == 0:
                v[cle] = ("ok", "Ascenseur" if asc else "")
            elif asc is False:
                v[cle] = ("proche", f"Sans ascenseur, {etage}e étage" if etage else "Sans ascenseur")
            else:
                v[cle] = ("a_verifier", "Ascenseur à vérifier")
        elif cle == "etage_minimum":
            etage = valeur(b, "etage")
            if not appartement:
                v[cle] = ("ok", "")
            elif etage is None:
                v[cle] = ("a_verifier", "Étage à vérifier")
            elif etage < int(demande):
                v[cle] = ("proche", "Rez-de-chaussée" if etage == 0 else f"{etage}e étage seulement")
            else:
                v[cle] = ("ok", "")
        elif cle == "dpe_maximum":
            dpe = valeur(b, "dpe")
            limite = str(demande).upper()[:1]
            if dpe in (None, "non_realise") or limite not in DPE:
                v[cle] = ("a_verifier", "DPE à vérifier")
            elif DPE.index(dpe) > DPE.index(limite):
                v[cle] = ("proche", f"DPE {dpe}")
            else:
                v[cle] = ("ok", f"DPE {dpe}")
        elif cle == "etats_general":
            etat = valeur(b, "etat_general")
            libelle = {"neuf": "Neuf", "renove": "Rénové", "a_renover": "À rénover"}
            if etat is None:
                v[cle] = ("a_verifier", "État à vérifier")
            else:
                v[cle] = ("ok", libelle[etat]) if etat in demande else ("proche", libelle[etat])
        elif cle == "secteurs":
            v[cle] = ("ok", "") if secteur(fiche) in demande else ("ecarte", "")
        elif cle in ("proximite", "mots_cles"):
            texte = texte if texte is not None else texte_du_bien(fiche)
            manquants = [t for t in demande if not contient(texte, t)]
            trouves = [t for t in demande if t not in manquants]
            prefixe = "Proche " if cle == "proximite" else ""
            if manquants:
                v[cle] = ("proche", "Non mentionné dans la fiche : " + ", ".join(manquants))
            else:
                v[cle] = ("ok", prefixe + ", ".join(trouves) if prefixe else ", ".join(trouves).capitalize())
    return v


def _qualite(b: dict, crit: dict) -> int:
    """Départage des biens qui remplissent autant de critères.

    Sans critère sur l'état ou le DPE, un bien à rénover ou très énergivore passe
    après les autres, et un bien de la taille demandée avant un plus grand.
    """
    points = 0
    if valeur(b, "etat_general") == "a_renover" and "etats_general" not in crit:
        points -= 3
    if valeur(b, "dpe") in ("F", "G") and "dpe_maximum" not in crit:
        points -= 2
    mini, _ = _fourchette(crit.get("pieces"))
    if mini is not None and valeur(b, "pieces") == mini:
        points += 1
    return points


def classer(fiche: dict, crit: dict, souhaites: set[str], cache_dvf: dict | None = None) -> dict | None:
    """Range un bien : correspond, proche, ou None s'il est écarté."""
    verdicts = evaluer(fiche, crit)
    score, ok, alertes, ecarts, bonus, manques = 100, [], [], [], [], []
    for cle, (niveau, texte) in verdicts.items():
        if cle in souhaites:
            # Un souhait ne fait jamais écarter : il ne change que l'ordre.
            if niveau in ("ok", "tolerance"):
                score += POINTS["bonus"]
                if texte:
                    bonus.append(texte)
            elif niveau in ("proche", "ecarte"):
                score += POINTS["manque"]
                if texte:
                    manques.append(texte)
            continue
        if niveau == "ecarte":
            return None
        if niveau == "ok" and texte:
            ok.append(texte)
        elif niveau in ("tolerance", "a_verifier"):
            score += POINTS[niveau]
            alertes.append(texte)
        elif niveau == "proche":
            score += POINTS["proche"]
            ecarts.append(texte)
    if len(ecarts) > 1:
        return None
    b = fiche["bien"]
    score += _qualite(b, crit)
    return {
        "categorie": "proche" if ecarts else "correspond",
        "ref": fiche["_ref"],
        "source": fiche["_source"],
        "titre": titre(fiche),
        "titre_oral": titre_oral(fiche),
        # Pour l'affichage seulement (carte, PDF) : ne change ni le tri ni le contenu.
        "type_bien": valeur(b, "type_bien"),
        "pieces": valeur(b, "pieces"),
        "surface_m2": valeur(b, "surface_habitable_m2"),
        "lieu": lieu(fiche),
        "secteur": valeur(fiche.get("feature"), "secteur", ""),
        "prix_eur": valeur(b, "prix_vente_eur"),
        "prix": euros(valeur(b, "prix_vente_eur")),
        "atouts": atouts(fiche),
        "criteres_ok": ok + bonus,
        "alertes": alertes,
        "ecarts": ecarts + [f"Souhait non rempli : {m[0].lower() + m[1:]}" for m in manques],
        "score": score,
        "origine": origine(fiche),
        "secteur_agence": secteur(fiche),
        "photo": (valeur(fiche.get("feature"), "photos", []) or [None])[0],
        "dvf": dvf.comparer(fiche, cache_dvf) if cache_dvf is not None else None,
    }


def rapprocher(fiche_acquereur: dict, biens: list[dict], cache_dvf: dict | None = None) -> dict:
    """Le résultat complet du rapprochement, trié du meilleur au moins bon.

    Avec cache_dvf, chaque bien retenu reçoit son prix au m² et celui du secteur,
    lus dans le cache seulement : la recherche ne touche jamais au réseau.
    """
    crit, souhaites, avert = lire_criteres(fiche_acquereur)
    resultats = [r for r in (classer(f, crit, souhaites, cache_dvf) for f in biens) if r]
    # À égalité, le bien le plus proche du budget d'abord : c'est ce qu'un agent présente en premier.
    _, budget = _fourchette(crit.get("budget_eur"))
    resultats.sort(key=lambda r: (-r["score"], abs(budget - r["prix_eur"]) if budget else r["prix_eur"]))
    corr = [r for r in resultats if r["categorie"] == "correspond"][:MAX_CORRESPONDANTS]
    proches = [r for r in resultats if r["categorie"] == "proche"][:MAX_PROCHES]
    for i, r in enumerate(corr, 1):
        r["rang"] = i
    for i, r in enumerate(proches, 1):
        r["rang"] = f"P{i}"
    return {"criteres": crit, "souhaites": sorted(souhaites), "correspondants": corr,
            "proches": proches, "nb_biens_parcourus": len(biens), "avertissements": avert}


# ------------------------------------------------------------------ résumés

def resume_criteres(fiche_acquereur: dict) -> list[dict]:
    """Les critères en étiquettes lisibles : [{texte, souhaite}]."""
    crit, souhaites, _ = lire_criteres(fiche_acquereur)
    noms = {"appartement": "Appartement", "maison": "Maison", "terrain": "Terrain",
            "local_commercial": "Local commercial", "immeuble": "Immeuble", "autre": "Autre bien"}
    etiquettes = []

    def ajoute(cle, texte):
        etiquettes.append({"texte": texte, "souhaite": cle in souhaites})

    def plage(v, unite, singulier=None):
        mini, maxi = _fourchette(v)
        if mini is not None and maxi is not None and mini == maxi:
            return f"{mini:g}{unite}"
        if mini is not None and maxi is not None:
            return f"{mini:g} à {maxi:g}{unite}"
        return f"{mini:g}{unite} et plus" if mini is not None else f"{maxi:g}{unite} au plus"

    if "types_bien" in crit:
        ajoute("types_bien", " ou ".join(noms.get(t, t) for t in crit["types_bien"]))
    if "pieces" in crit:
        mini, maxi = _fourchette(crit["pieces"])
        ajoute("pieces", "Studio" if maxi == 1 else plage(crit["pieces"], " pièces"))
    if "chambres" in crit:
        ajoute("chambres", plage(crit["chambres"], " chambres"))
    if "surface_habitable_m2" in crit:
        ajoute("surface_habitable_m2", plage(crit["surface_habitable_m2"], " m²"))
    if "budget_eur" in crit:
        mini, maxi = _fourchette(crit["budget_eur"])
        ajoute("budget_eur", f"Jusqu'à {euros(maxi)}" if maxi else f"À partir de {euros(mini)}")
    if "villes" in crit:
        ajoute("villes", " ou ".join(crit["villes"]))
    for cle in ("exterieur", "parking"):
        if cle in crit:
            d = crit[cle]
            ajoute(cle, " ou ".join(LIBELLES.get(normaliser(t), t) for t in d) if isinstance(d, list) and d
                   else LIBELLES[cle])
    if "ascenseur" in crit:
        ajoute("ascenseur", "Ascenseur")
    if "cave" in crit:
        ajoute("cave", "Cave")
    if "etage_minimum" in crit:
        ajoute("etage_minimum", "Pas de rez-de-chaussée" if crit["etage_minimum"] == 1
               else f"{crit['etage_minimum']}e étage et plus")
    if "dpe_maximum" in crit:
        ajoute("dpe_maximum", f"DPE {crit['dpe_maximum']} au pire")
    if "etats_general" in crit:
        lib = {"neuf": "neuf", "renove": "rénové", "a_renover": "à rénover"}
        ajoute("etats_general", "État " + " ou ".join(lib.get(e, e) for e in crit["etats_general"]))
    if "surface_terrain_m2" in crit:
        ajoute("surface_terrain_m2", "Terrain " + plage(crit["surface_terrain_m2"], " m²"))
    if "proximite" in crit:
        ajoute("proximite", "Proche " + ", ".join(crit["proximite"]))
    if "mots_cles" in crit:
        ajoute("mots_cles", ", ".join(crit["mots_cles"]).capitalize())
    if "secteurs" in crit:
        ajoute("secteurs", "Côté " + " ou ".join(crit["secteurs"]))
    return etiquettes


def arrondi_oral(montant: int) -> str:
    """3 584 -> « 3 600 » : à l'oral, on arrondit à la centaine."""
    return f"{int(round(montant, -2)):,}".replace(",", " ")


def phrase_secteur(r: dict) -> str:
    """« Il est à 3 600 euros le mètre carré, et le secteur se vend autour de 3 400. »"""
    d = r.get("dvf")
    if d and d.get("repere"):
        return phrase_repere(d)
    if not d or "mediane_m2" not in d:
        return ""
    texte = (f" Il est à {arrondi_oral(d['prix_m2'])} euros le mètre carré, et le secteur "
             f"se vend autour de {arrondi_oral(d['mediane_m2'])}")
    return texte + tendance_orale(d.get("tendance") or {}) + "."


def phrase_repere(d: dict) -> str:
    """Haut-Rhin : « Repère des notaires pour les appartements anciens de la commune de Mulhouse… »."""
    from reperes import texte_evolution
    r = d["repere"]
    prix = f" Il est à {arrondi_oral(d['prix_m2'])} euros le mètre carré." if d.get("prix_m2") else ""
    if r["mesure"] == "prix_m2":
        valeur_orale = f"autour de {arrondi_oral(r['valeur'])} euros le mètre carré"
    else:
        montant = f"{int(round(r['valeur'], -3)):,}".replace(",", " ")
        valeur_orale = f"prix de vente médian autour de {montant} euros"
    # « du Haut-Rhin », « de la commune de Mulhouse », « du secteur de Saint-Louis »
    perimetre = r["perimetre"]
    article = "du" if perimetre == "Haut-Rhin" or perimetre.startswith("secteur") else "de la"
    evolution = texte_evolution(r.get("evolution_pct"), oral=True)
    return (f"{prix} Repère des notaires pour les {r['libelle']} {article} {perimetre} : {valeur_orale} "
            f"en 2024{', ' + evolution if evolution else ''}.")


def tendance_orale(t: dict) -> str:
    """« , en hausse de 4 pour cent sur un an » ; rien si les ventes récentes sont trop peu nombreuses."""
    if "evolution_pct" not in t:
        return ""
    e = t["evolution_pct"]
    if abs(e) < 1:
        return ", stable sur un an"
    return f", en {'hausse' if e > 0 else 'baisse'} de {round(abs(e))} pour cent sur un an"


def resume_oral(res: dict) -> str:
    """Deux ou trois phrases à lire telles quelles, sans liste ni symbole."""
    corr, proches = res["correspondants"], res["proches"]

    def description(r):
        txt = f"{r['titre_oral']}, à {euros_oral(r['prix_eur'])}"
        if r["alertes"] and "budget" in r["alertes"][0]:
            txt += ", un peu au-dessus du budget"
        return txt

    sans_secteur = not ({"villes", "secteurs"} & set(res["criteres"]))
    repartition = {}
    for r in corr:
        repartition[r["secteur_agence"]] = repartition.get(r["secteur_agence"], 0) + 1
    if corr and sans_secteur and len(repartition) > 1:
        # Pas de secteur donné : on cherche partout et on le dit, puis Jarvis demande lequel.
        detail = " et ".join(f"{n} côté {s}" for s, n in sorted(repartition.items(), key=lambda x: -x[1]))
        return (f"J'ai cherché sur nos deux secteurs : {len(corr)} biens correspondent, {detail}. "
                f"Le premier est {description(corr[0])}.{phrase_secteur(corr[0])} "
                f"La sélection est à l'écran. Plutôt côté Lyon ou côté Haut-Rhin ?")
    if corr:
        n = len(corr)
        debut = "J'ai trouvé un bien qui correspond" if n == 1 else f"J'ai trouvé {n} biens qui correspondent"
        if proches:
            debut += f", et {len(proches)} piste{'s' if len(proches) > 1 else ''} proche{'s' if len(proches) > 1 else ''}"
        return f"{debut}. Le premier est {description(corr[0])}.{phrase_secteur(corr[0])} La sélection est à l'écran."
    if proches:
        r = proches[0]
        ecart = r["ecarts"][0].lower() if r["ecarts"] else "un critère n'est pas rempli"
        return (f"Aucun bien ne correspond exactement. La piste la plus proche est {description(r)}, "
                f"mais {ecart}. Elle est à l'écran.")
    return "Aucun bien ne correspond pour l'instant, même en élargissant un peu la recherche."
