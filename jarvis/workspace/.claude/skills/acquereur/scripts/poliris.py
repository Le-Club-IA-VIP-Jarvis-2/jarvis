"""Lecture d'un flux d'annonces au format Poliris et conversion au format commun.

Poliris est le format CSV que les logiciels d'agence utilisent pour diffuser leurs
annonces vers les portails. Référence : « Spécifications Techniques d'Exportation »,
version 4.09 du 31 mai 2021 (voir data/acquereurs/docs/spec.md, section Sources).

- Le paquet envoyé aux portails contient Annonces.csv, Config.txt, Photos.cfg et
  les photos (spécification, « Fichiers à fournir »).
- Annonces.csv : une annonce par ligne (CRLF), champs entre guillemets séparés
  par !# , repérés par leur RANG (le rang n'est pas écrit dans le fichier).
- 329 rangs en 4.09, 334 dans la version 4.11 : on lit par rang et les colonnes
  en plus ou en moins sont tolérées. Les rangs non lus (latitude, longitude...)
  restent dans le flux sans servir ici.
- Encodage non imposé : UTF-8 ou Windows-1252, détecté à la lecture.
- La source peut être un dossier (le paquet décompressé), Annonces.csv seul,
  l'archive .zip envoyée aux portails, ou une URL vers l'un d'eux.

La conversion n'invente rien : un champ vide dans le flux reste absent de la fiche.
"""

from __future__ import annotations

import datetime as dt
import io
import pathlib
import re
import urllib.request
import zipfile

from commun import normaliser, renseigne

# Rangs utilisés (numérotation de la spécification, à partir de 1).
R = {
    "id_agence": 1, "reference": 2, "type_annonce": 3, "type_bien": 4, "cp": 5, "ville": 6,
    "adresse": 8, "proximite": 9, "prix": 11, "surface": 16, "terrain": 17, "pieces": 18,
    "chambres": 19, "libelle": 20, "descriptif": 21, "etage": 24, "nb_etages": 25,
    "annee": 27, "refait_neuf": 28, "orient_sud": 35, "orient_est": 36, "orient_ouest": 37,
    "orient_nord": 38, "nb_balcons": 39, "sf_balcon": 40, "ascenseur": 41, "cave": 42,
    "nb_parkings": 43, "nb_boxes": 44, "terrasse": 48, "calme": 63, "climatisation": 64,
    "piscine": 65, "cheminee": 68, "vue_degagee": 78, "cp_reel": 108, "ville_reelle": 109,
    "numero_mandat": 112, "date_mandat": 113, "recent": 162, "travaux": 163,
    "photo1": 85, "titre_photo1": 94,
    "id_technique": 175, "dpe": 177, "sous_type": 181, "parquet": 191, "transport_station": 194,
    "constructible": 223, "viabilise": 250, "copropriete": 258, "charges_annuelles": 260,
    "version": 301, "sf_terrasse": 329,
}
VENTES = {"vente", "vente de prestige"}
TYPES = {
    "appartement": "appartement", "maison/villa": "maison", "maison avec terrain": "maison",
    "chateau": "maison", "hotel particulier": "maison", "terrain": "terrain",
    "villa": "maison", "maison d'architecte": "maison", "ferme": "maison", "propriete": "maison",
    "studio": "appartement", "duplex": "appartement", "loft": "appartement",
    "loft/atelier/surface": "appartement", "lo/atelier/surface": "appartement",  # loft habitable
    "boutique": "local_commercial", "local": "local_commercial", "bureaux": "local_commercial",
    "immeuble": "immeuble", "batiment": "immeuble",
}
TYPES_NORMALISES = {normaliser(k): v for k, v in TYPES.items()}  # « Maison/villa » -> « maison villa »
EQUIPEMENTS = {"piscine": "piscine", "calme": "calme", "vue_degagee": "vue dégagée",
               "cheminee": "cheminée", "climatisation": "climatisation", "parquet": "parquet"}
TAILLE_MAX = 50 * 1024 * 1024


# ------------------------------------------------------------------ lecture

def lire_paquet(source: str) -> tuple[str, str, dict, dict]:
    """Le paquet Poliris : (texte d'Annonces.csv, encodage, Config.txt, photos {nom: octets})."""
    config, photos = {}, {}
    chemin = pathlib.Path(source)
    if not re.match(r"^https?://", source) and chemin.is_dir():
        fichiers = {f.name: f for f in chemin.iterdir() if f.is_file()}
        annonces = next((f for n, f in fichiers.items() if n.lower() == "annonces.csv"), None)
        if not annonces:
            raise ValueError("Annonces.csv absent du dossier")
        texte, encodage = lire_source(str(annonces))
        for nom, f in fichiers.items():
            if nom.lower() == "config.txt":
                config = _config(f.read_text("utf-8", errors="replace"))
            elif re.search(r"\.(jpe?g|png|gif|bmp)$", nom, re.IGNORECASE):
                photos[nom] = f
        return texte, encodage, config, photos
    texte, encodage = lire_source(source)
    return texte, encodage, config, photos


def _config(texte: str) -> dict:
    return dict(l.split("=", 1) for l in texte.splitlines() if "=" in l)


def lire_source(source: str) -> tuple[str, str]:
    """Le texte d'Annonces.csv depuis un fichier, une archive .zip ou une URL.

    Renvoie (texte, encodage détecté).
    """
    if re.match(r"^https?://", source):
        with urllib.request.urlopen(urllib.request.Request(
                source, headers={"User-Agent": "jarvis-hackathon-acquereurs/1.0"}), timeout=60) as rep:
            brut = rep.read(TAILLE_MAX + 1)
        if len(brut) > TAILLE_MAX:
            raise ValueError("flux trop volumineux")
    else:
        brut = pathlib.Path(source).read_bytes()
    if brut[:2] == b"PK":  # archive envoyée aux portails : on y prend Annonces.csv
        with zipfile.ZipFile(io.BytesIO(brut)) as z:
            nom = next((n for n in z.namelist() if n.lower().rsplit("/", 1)[-1] == "annonces.csv"), None)
            if not nom:
                raise ValueError("Annonces.csv absent de l'archive")
            brut = z.read(nom)
    for encodage in ("utf-8-sig", "cp1252"):
        try:
            return brut.decode(encodage), encodage
        except UnicodeDecodeError:
            continue
    return brut.decode("latin-1"), "latin-1"


def decouper(texte: str) -> list[list[str]]:
    """Une liste de champs par annonce. Les guillemets autour des champs sont retirés."""
    annonces = []
    for ligne in texte.splitlines():
        if not ligne.strip():
            continue
        champs = [c.strip().strip('"') for c in ligne.split("!#")]
        annonces.append(champs)
    return annonces


# ------------------------------------------------------------------ conversion

def _champ(champs: list[str], nom: str) -> str:
    rang = R[nom]
    return champs[rang - 1].strip() if len(champs) >= rang else ""


def _entier(texte: str) -> int | None:
    try:
        return int(float(texte.replace(",", ".")))
    except ValueError:
        return None


def _decimal(texte: str) -> float | None:
    try:
        v = float(texte.replace(",", ".").replace(" ", ""))
    except ValueError:
        return None
    return int(v) if v == int(v) else v


def _oui_non(texte: str) -> bool | None:
    return {"OUI": True, "NON": False}.get(texte.upper())


def _date(texte: str) -> str | None:
    try:
        return dt.datetime.strptime(texte, "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def _locution(texte: str, mots: tuple[str, ...]) -> str | None:
    """La locution du descriptif autour d'un mot : « jardin arboré », « box en sous-sol »."""
    for mot in mots:
        # « rez-de-jardin » n'est pas un jardin, « en cours » n'est pas une cour.
        m = re.search(rf"(?<!rez-de-)(?<!en )(?<!au )\b((?:place de |grand |petite? |beau |belle )?{mot}s?\b"
                      rf"[^.,;!?<]{{0,30}})", texte, re.IGNORECASE)
        if m:
            return " ".join(m.group(1).split()).rstrip(" -").lower()
    return None


def _exterieur(champs, texte):
    balcons, sf_balcon = _entier(_champ(champs, "nb_balcons")), _decimal(_champ(champs, "sf_balcon"))
    terrasse, sf_terrasse = _oui_non(_champ(champs, "terrasse")), _decimal(_champ(champs, "sf_terrasse"))
    # Poliris n'a pas de champ jardin : il se lit dans le libellé et le descriptif.
    jardin = _locution(texte, ("jardin",))
    if jardin:
        return {"present": True, "detail": jardin}
    if terrasse:
        return {"present": True, "detail": _locution(texte, ("terrasse",))
                or (f"terrasse de {sf_terrasse:g} m²" if sf_terrasse else "terrasse")}
    if balcons:
        return {"present": True, "detail": _locution(texte, ("balcon",))
                or (f"balcon de {sf_balcon:g} m²" if sf_balcon else "balcon")}
    autre = _locution(texte, ("loggia", "cour"))
    if autre:
        return {"present": True, "detail": autre}
    if balcons == 0 and terrasse is False:
        return {"present": False}
    return None  # le flux ne dit rien : champ absent, pas un « non »


def _parking(champs, texte):
    parkings, boxes = _entier(_champ(champs, "nb_parkings")), _entier(_champ(champs, "nb_boxes"))
    locution = _locution(texte, ("garage", "box", "parking"))
    if locution or parkings or boxes:
        return {"present": True, "detail": locution or ("box" if boxes else "place de parking")}
    if parkings == 0 and boxes == 0:
        return {"present": False}
    return None


def convertir(champs: list[str], importe_le: str) -> tuple[dict | None, str]:
    """Une annonce Poliris en fiche de bien au format commun. Renvoie (fiche, motif du rejet)."""
    ref = _champ(champs, "reference")
    if not ref:
        return None, "référence absente"
    if normaliser(_champ(champs, "type_annonce")) not in VENTES:
        return None, f"{ref} : pas une vente ({_champ(champs, 'type_annonce') or 'type vide'})"
    type_bien = TYPES_NORMALISES.get(normaliser(_champ(champs, "type_bien")), "autre")
    cp = _champ(champs, "cp_reel") or _champ(champs, "cp")
    ville = _champ(champs, "ville_reelle") or _champ(champs, "ville")
    prix = _decimal(_champ(champs, "prix"))
    if not re.fullmatch(r"\d{5}", cp) or not ville or not prix or prix <= 0:
        return None, f"{ref} : code postal, ville ou prix invalide"

    texte = " ".join((_champ(champs, "libelle"), _champ(champs, "descriptif").replace("<BR>", " ")))
    b = {"code_postal": renseigne(cp), "ville": renseigne(ville.title() if ville.isupper() else ville),
         "type_bien": renseigne(type_bien), "prix_vente_eur": renseigne(prix)}
    if _champ(champs, "adresse"):
        b["voie"] = renseigne(_champ(champs, "adresse"))
    for cle, nom, lire in (("surface_habitable_m2", "surface", _decimal), ("surface_terrain_m2", "terrain", _decimal),
                           ("pieces", "pieces", _entier), ("chambres", "chambres", _entier),
                           ("etage", "etage", _entier), ("etages_total", "nb_etages", _entier),
                           ("annee_construction", "annee", _entier),
                           ("charges_annuelles_eur", "charges_annuelles", _decimal)):
        v = lire(_champ(champs, nom))
        if v is not None and v >= 0 and not (cle == "surface_terrain_m2" and v == 0):
            b[cle] = renseigne(v)
    for cle, nom in (("ascenseur", "ascenseur"),):
        v = _oui_non(_champ(champs, nom))
        if v is not None:
            b[cle] = renseigne(v)
    cave = _oui_non(_champ(champs, "cave"))
    if cave is not None:
        b["cave"] = renseigne({"present": cave})
    for cle, valeur_annexe in (("exterieur", _exterieur(champs, texte)), ("parking", _parking(champs, texte))):
        if valeur_annexe is not None:
            b[cle] = renseigne(valeur_annexe)
    dpe = _champ(champs, "dpe").upper()
    if dpe in tuple("ABCDEFG"):
        b["dpe"] = renseigne(dpe)
    elif dpe == "VI":
        b["dpe"] = renseigne("non_realise")
    elif dpe == "NS":
        b["dpe"] = {"etat": "sans_objet"}
    if _oui_non(_champ(champs, "travaux")):
        b["etat_general"] = renseigne("a_renover")
    elif _oui_non(_champ(champs, "refait_neuf")):
        b["etat_general"] = renseigne("renove")
    elif _oui_non(_champ(champs, "recent")):
        b["etat_general"] = renseigne("neuf")
    orientations = [o for o, nom in (("sud", "orient_sud"), ("est", "orient_est"), ("ouest", "orient_ouest"),
                                     ("nord", "orient_nord")) if _oui_non(_champ(champs, nom))]
    if orientations:
        b["exposition"] = renseigne(", ".join(orientations))

    f = {"reference_annonce": renseigne(ref)}
    secteur = ", ".join(x for x in (_champ(champs, "proximite"),
                                    f"station {_champ(champs, 'transport_station')}"
                                    if _champ(champs, "transport_station") else "") if x)
    if secteur:
        f["secteur"] = renseigne(secteur)
    if _champ(champs, "descriptif"):
        f["commentaire"] = renseigne(_champ(champs, "descriptif").replace("<BR>", " "))
    equipements = [lib for nom, lib in EQUIPEMENTS.items() if _oui_non(_champ(champs, nom))]
    if type_bien == "terrain":
        if _oui_non(_champ(champs, "constructible")) is not None:
            equipements.append("constructible" if _oui_non(_champ(champs, "constructible")) else "non constructible")
        if _oui_non(_champ(champs, "viabilise")) is not None:
            equipements.append("viabilisé" if _oui_non(_champ(champs, "viabilise")) else "non viabilisé")
    if equipements:
        f["autres_equipements"] = renseigne(equipements)
    if _champ(champs, "numero_mandat"):
        f["numero_mandat"] = renseigne(_champ(champs, "numero_mandat"))
    if _champ(champs, "sous_type"):
        f["sous_type_bien"] = renseigne(_champ(champs, "sous_type"))
    if _champ(champs, "id_agence"):
        f["identifiant_agence"] = renseigne(_champ(champs, "id_agence"))
    if _champ(champs, "photo1"):
        f["photos"] = renseigne([_champ(champs, "photo1")])

    fiche = {"version_schema": 1, "type_fiche": "mandat", "statut_saisie": "a_completer",
             "cree_le": _date(_champ(champs, "date_mandat")) or importe_le, "modifie_le": importe_le,
             "bien": b, "feature": f}
    return fiche, ""


def nom_fichier(reference: str) -> str:
    """La référence de l'annonce, sans caractère gênant dans un nom de fichier."""
    return re.sub(r"[^A-Za-z0-9_-]+", "-", reference).strip("-") or "sans-reference"
