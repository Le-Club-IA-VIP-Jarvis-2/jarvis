#!/usr/bin/env python3
"""Prix du secteur à partir des données publiques DVF (demandes de valeurs foncières).

Source : « Demandes de valeurs foncières géolocalisées » (DGFiP, mise en forme par
Etalab), un fichier CSV par commune et par année, gratuit et sans clé :
    https://files.data.gouv.fr/geo-dvf/latest/csv/<année>/communes/<dép>/<code commune>.csv
Licence Ouverte 2.0. Lyon, Paris et Marseille ont un fichier par arrondissement.

Ce module ne garde que des AGRÉGATS : la médiane du prix au mètre carré, les
quartiles et le nombre de ventes, par commune, type de bien et nombre de pièces.
Aucune vente individuelle, aucune adresse, aucun identifiant n'est écrit sur le
disque, et un groupe de moins de 10 ventes n'est jamais publié.

Fluidité : la recherche de biens lit seulement le cache (quelques millisecondes).
Le téléchargement se fait à l'import du stock, ou en arrière-plan quand une
commune manque, jamais pendant la réponse vocale.

Usage :
    python3 dvf.py --communes 69266,69383      # remplit le cache du dossier de travail
    python3 dvf.py --biens '[["69100", "Villeurbanne"]]'
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import pathlib
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from commun import DVF_GRAINE, WORKSPACE, normaliser, sortie_utf8  # noqa: E402

URL_DVF = "https://files.data.gouv.fr/geo-dvf/latest/csv/{annee}/communes/{dep}/{code}.csv"
URL_GEO = "https://geo.api.gouv.fr/communes?codePostal={cp}&fields=nom,code&format=json"
SOURCE = "DVF (DGFiP, Etalab), data.gouv.fr, Licence Ouverte 2.0"
NB_ANNEES = 3              # période de comparaison : les 3 dernières années complètes
MIN_VENTES = 10            # en dessous, rien n'est publié (une vente isolée se reconnaîtrait)
MIN_VENTES_PIECES = 20     # en dessous, on compare au type de bien seul, toutes tailles
PRIX_M2_PLAUSIBLE = (500, 25000)
DELAI_RESEAU = 20          # secondes par fichier
DUREE_CACHE_JOURS = 30


def hors_ligne() -> bool:
    return os.environ.get("JARVIS_HORS_LIGNE", "").lower() in ("1", "true", "oui")


def annees() -> list[int]:
    """Les 3 dernières années complètes : 2023 à 2025 en 2026."""
    fin = dt.date.today().year - 1
    return list(range(fin - NB_ANNEES + 1, fin + 1))


def chemin_cache(workspace: pathlib.Path) -> pathlib.Path:
    return workspace / "acquereurs" / "cache" / "dvf.json"


# ------------------------------------------------------------------ cache

def lire_cache(workspace: pathlib.Path) -> dict:
    """Le cache du dossier de travail, complété par le cache de démonstration versionné."""
    cache = {"communes": {}, "codes": {}}
    for chemin in (DVF_GRAINE, chemin_cache(workspace)):  # le plus récent l'emporte
        try:
            donnees = json.loads(chemin.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        cache["communes"].update(donnees.get("communes", {}))
        cache["codes"].update(donnees.get("codes", {}))
    return cache


def ecrire_cache(chemin: pathlib.Path, communes: dict, codes: dict) -> None:
    """Fusionne et écrit le cache de façon atomique (pas de fichier à moitié écrit)."""
    try:
        ancien = json.loads(chemin.read_text("utf-8"))
    except (OSError, ValueError):
        ancien = {}
    donnees = {
        "source": SOURCE,
        "methode": ("médiane du prix au m² des ventes d'un seul logement (maison ou appartement, "
                    f"dépendances comprises), au moins {MIN_VENTES} ventes par groupe"),
        "communes": {**ancien.get("communes", {}), **communes},
        "codes": {**ancien.get("codes", {}), **codes},
    }
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=1, sort_keys=True) + "\n", "utf-8")
    tmp.replace(chemin)


# ------------------------------------------------------------------ communes

def code_arrondissement(cp: str) -> str | None:
    """Lyon, Paris, Marseille : DVF est publié par arrondissement (69003 -> 69383)."""
    if cp.startswith("690") and cp[3:].isdigit() and 1 <= int(cp[3:]) <= 9:
        return f"6938{int(cp[3:])}"
    if cp.startswith("750") and cp[3:].isdigit() and 1 <= int(cp[3:]) <= 20:
        return f"751{int(cp[3:]):02d}"
    if cp.startswith("130") and cp[3:].isdigit() and 1 <= int(cp[3:]) <= 16:
        return f"132{int(cp[3:]):02d}"
    return None


def cle_commune(cp: str, ville: str) -> str:
    return f"{cp}|{normaliser(ville)}"


def resoudre_code(cp: str, ville: str, codes: dict, reseau: bool) -> str | None:
    """Code INSEE de la commune, par l'arrondissement, le cache, puis l'API Découpage administratif."""
    if cp.startswith("code:"):
        return cp[5:]  # code INSEE donné directement (option --communes)
    code = code_arrondissement(cp) or codes.get(cle_commune(cp, ville))
    if code or not reseau:
        return code
    try:
        with urllib.request.urlopen(_requete(URL_GEO.format(cp=urllib.parse.quote(cp))),
                                    timeout=DELAI_RESEAU) as rep:
            candidats = json.loads(rep.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    voulu = normaliser(ville)
    for c in candidats:
        if normaliser(c["nom"]) == voulu:
            return c["code"]
    return candidats[0]["code"] if len(candidats) == 1 else None


def _requete(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": "jarvis-hackathon-acquereurs/1.0"})


# ------------------------------------------------------------------ calcul

def tranche(pieces) -> str:
    """Nombre de pièces regroupé : 1, 2, 3, 4, puis 5 et plus."""
    try:
        n = int(float(pieces))
    except (TypeError, ValueError):
        return ""
    return str(min(n, 5)) if n >= 1 else ""  # « 0 pièce » : saisie douteuse, ignorée


def agreger(lignes) -> dict:
    """Médianes du prix au m² à partir des lignes d'un ou plusieurs fichiers DVF.

    Une mutation DVF peut compter plusieurs lignes (plusieurs parcelles, plusieurs
    locaux). On ne garde que les ventes d'UN seul logement, avec ou sans dépendance,
    sans local commercial, pour que le prix rapporté à la surface ait un sens.
    """
    mutations: dict[str, dict] = {}
    for r in lignes:
        if r.get("nature_mutation") != "Vente":
            continue
        m = mutations.setdefault(r["id_mutation"], {"valeur": r.get("valeur_fonciere"),
                                                    "locaux": set(), "exclu": False})
        type_local = r.get("type_local") or ""
        if type_local in ("Maison", "Appartement"):
            m["locaux"].add((type_local, r.get("surface_reelle_bati"), r.get("nombre_pieces_principales"),
                             r.get("id_parcelle"), r.get("lot1_numero")))
        elif type_local and type_local != "Dépendance":
            m["exclu"] = True  # local industriel ou commercial dans la même vente
    groupes: dict[str, dict[str, list[float]]] = {}
    for m in mutations.values():
        if m["exclu"] or len(m["locaux"]) != 1:
            continue
        type_local, surface, pieces, _, _ = next(iter(m["locaux"]))
        try:
            valeur, surface = float(m["valeur"]), float(surface)
        except (TypeError, ValueError):
            continue
        if surface < 9 or valeur <= 0:
            continue
        prix_m2 = valeur / surface
        if not PRIX_M2_PLAUSIBLE[0] <= prix_m2 <= PRIX_M2_PLAUSIBLE[1]:
            continue
        g = groupes.setdefault("appartement" if type_local == "Appartement" else "maison", {})
        g.setdefault("tous", []).append(prix_m2)
        if tranche(pieces):
            g.setdefault(tranche(pieces), []).append(prix_m2)

    resultat = {}
    for type_bien, par_tranche in groupes.items():
        for t, valeurs in par_tranche.items():
            if len(valeurs) < MIN_VENTES:
                continue
            q1, med, q3 = statistics.quantiles(valeurs, n=4) if len(valeurs) > 1 else (valeurs[0],) * 3
            resultat.setdefault(type_bien, {})[t] = {
                "mediane": int(round(statistics.median(valeurs), -1)),
                "q1": int(round(q1, -1)), "q3": int(round(q3, -1)), "ventes": len(valeurs)}
    return resultat


def telecharger_commune(code: str, liste_annees: list[int]) -> tuple[dict, list[int]]:
    """Télécharge les années d'une commune, agrège en mémoire, ne garde que les médianes."""
    dep = code[:3] if code.startswith("97") else code[:2]
    lignes, trouvees = [], []
    for annee in liste_annees:
        try:
            with urllib.request.urlopen(_requete(URL_DVF.format(annee=annee, dep=dep, code=code)),
                                        timeout=DELAI_RESEAU) as rep:
                texte = rep.read().decode("utf-8")
        except OSError:
            continue  # année pas encore publiée, ou réseau indisponible
        lignes.extend(csv.DictReader(io.StringIO(texte)))
        trouvees.append(annee)
    return agreger(lignes), trouvees


def actualiser(workspace: pathlib.Path, demandes: list[tuple[str, str]], forcer: bool = False,
               cible: pathlib.Path | None = None) -> dict:
    """Remplit le cache pour des biens [(code postal, ville)], communes en parallèle."""
    if hors_ligne():
        return {"success": False, "erreur": "mode hors ligne"}
    cache = lire_cache(workspace)
    codes_trouves, a_faire = {}, set()
    with ThreadPoolExecutor(max_workers=6) as pool:  # l'API des communes peut être lente
        codes = list(pool.map(lambda d: resoudre_code(d[0], d[1], cache["codes"], reseau=True), demandes))
    for (cp, ville), code in zip(demandes, codes):
        if not code:
            continue
        codes_trouves[cle_commune(cp, ville)] = code
        entree = cache["communes"].get(code)
        vieux = not entree or entree.get("calcule_le", "") < (
            dt.date.today() - dt.timedelta(days=DUREE_CACHE_JOURS)).isoformat()
        if forcer or vieux:
            a_faire.add(code)
    debut, communes = time.monotonic(), {}
    liste_annees = annees()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for code, (agregats, trouvees) in zip(sorted(a_faire), pool.map(
                lambda c: telecharger_commune(c, liste_annees), sorted(a_faire))):
            if trouvees:
                communes[code] = {"agregats": agregats, "annees": trouvees,
                                  "calcule_le": dt.date.today().isoformat()}
    ecrire_cache(cible or chemin_cache(workspace), communes, codes_trouves)
    return {"success": True, "communes_calculees": sorted(communes), "duree_s": round(time.monotonic() - debut, 1)}


# ------------------------------------------------------------------ lecture

def comparer(fiche: dict, cache: dict) -> dict | None:
    """Prix au m² du bien et prix du secteur, depuis le cache seulement (aucun réseau).

    Renvoie None si le bien ne se compare pas (terrain, local, surface inconnue), ou
    {"manquant": (cp, ville)} si la commune n'est pas encore dans le cache.
    """
    from commun import valeur
    b = fiche.get("bien", {})
    type_bien = valeur(b, "type_bien")
    prix, surface = valeur(b, "prix_vente_eur"), valeur(b, "surface_habitable_m2")
    cp, ville = valeur(b, "code_postal"), valeur(b, "ville")
    if type_bien not in ("appartement", "maison") or not prix or not surface or not cp or not ville:
        return None
    code = resoudre_code(cp, ville, cache["codes"], reseau=False)
    entree = cache["communes"].get(code) if code else None
    if not entree:
        return {"manquant": (cp, ville)}
    par_type = entree["agregats"].get(type_bien, {})
    t = tranche(valeur(b, "pieces"))
    groupe, precision = (par_type.get(t), t) if par_type.get(t, {}).get("ventes", 0) >= MIN_VENTES_PIECES \
        else (par_type.get("tous"), "")
    if not groupe:
        return None
    prix_m2 = prix / surface
    comparables = (("appartements" if type_bien == "appartement" else "maisons")
                   + (f" de {'5 pièces et plus' if precision == '5' else precision + ' pièce' + ('s' if precision != '1' else '')}"
                      if precision else ""))
    return {
        "prix_m2": int(round(prix_m2, -1)),
        "mediane_m2": groupe["mediane"],
        "ventes": groupe["ventes"],
        "ecart_pct": round((prix_m2 - groupe["mediane"]) / groupe["mediane"] * 100),
        "comparables": comparables,
        "de_comparables": ("d'" if comparables[0] in "aeiou" else "de ") + comparables,  # d'appartements
        "zone": ville + (f" {int(cp[3:])}e" if code_arrondissement(cp) and int(cp[3:]) > 1
                         else " 1er" if code_arrondissement(cp) else ""),
        "periode": f"{min(entree['annees'])} à {max(entree['annees'])}",
    }


def lancer_en_arriere_plan(workspace: pathlib.Path, demandes: list[tuple[str, str]]) -> bool:
    """Calcule les communes manquantes sans faire attendre la réponse vocale.

    Un verrou évite de lancer deux calculs à la fois. La carte suivante en profitera.
    """
    if not demandes or hors_ligne():
        return False
    verrou = chemin_cache(workspace).with_suffix(".verrou")
    try:
        if time.time() - verrou.stat().st_mtime < 120:
            return False
    except OSError:
        pass
    verrou.parent.mkdir(parents=True, exist_ok=True)
    verrou.write_text(str(os.getpid()), "utf-8")
    options = {"start_new_session": True} if os.name == "posix" else {
        "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "DETACHED_PROCESS", 0)}
    subprocess.Popen([sys.executable, str(pathlib.Path(__file__).resolve()), "--workspace", str(workspace),
                      "--biens", json.dumps(sorted(set(demandes)), ensure_ascii=False), "--liberer-verrou"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options)
    return True


def main() -> None:
    sortie_utf8()
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--communes", default="", help="codes INSEE séparés par des virgules")
    p.add_argument("--biens", default="", help='JSON [["code postal", "ville"], ...]')
    p.add_argument("--forcer", action="store_true", help="recalculer même si le cache est récent")
    p.add_argument("--graine", action="store_true", help="écrire le cache de démonstration versionné")
    p.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    p.add_argument("--liberer-verrou", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args()
    workspace = pathlib.Path(args.workspace)
    demandes = [tuple(x) for x in json.loads(args.biens)] if args.biens else []
    try:
        if args.communes:
            # Un code INSEE donné directement : on passe par une clé fictive résolue d'avance.
            demandes += [(f"code:{c}", c) for c in args.communes.split(",") if c]
        res = actualiser(workspace, demandes, forcer=args.forcer, cible=DVF_GRAINE if args.graine else None)
    finally:
        if args.liberer_verrou:
            chemin_cache(workspace).with_suffix(".verrou").unlink(missing_ok=True)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
