#!/usr/bin/env python3
"""Prix du secteur et tendance à partir des données publiques DVF (demandes de valeurs foncières).

Source : « Demandes de valeurs foncières géolocalisées » (DGFiP, mise en forme par
Etalab), data.gouv.fr, Licence Ouverte 2.0, gratuit et sans clé.
- Livraison d'octobre 2026 : ventes jusqu'au 30 juin 2026, en fichiers nationaux
  annuels (full-<année>.csv.gz, full-2026-s1.csv.gz). Ils servent à construire le cache.
- Fichiers par commune (files.data.gouv.fr/geo-dvf/latest/csv/), plus rapides mais
  arrêtés au 31 décembre 2025 (livraison d'avril, archivée) : ils servent seulement à
  calculer en arrière-plan une commune absente du cache.

Pas de DVF en Alsace-Moselle (Bas-Rhin, Haut-Rhin, Moselle) ni à Mayotte : ces ventes
relèvent du livre foncier et ne sont pas publiées. Le module le dit, sans rien inventer.

Ce module ne garde que des AGRÉGATS : médiane du prix au mètre carré, quartiles et
nombre de ventes, par commune (arrondissement à Lyon, Paris, Marseille), type de bien
et nombre de pièces. Aucune vente, aucune adresse, aucun identifiant n'est écrit sur
le disque, et un groupe de moins de 10 ventes n'est jamais publié.

- Médiane : les 36 derniers mois disponibles (juillet 2023 à juin 2026 aujourd'hui).
- Tendance : médiane des 12 derniers mois comparée aux 12 mois précédents, publiée
  seulement si chaque période compte au moins 30 ventes comparables.

Fluidité : la recherche de biens lit seulement le cache (quelques millisecondes).

Usage :
    python3 dvf.py --national --biens '[["69300", "Caluire-et-Cuire"]]'   # 4 fichiers nationaux
    python3 dvf.py --biens '[["69300", "Caluire-et-Cuire"]]'              # fichiers par commune
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from commun import DVF_GRAINE, WORKSPACE, normaliser, sortie_utf8  # noqa: E402

URL_JEU = "https://www.data.gouv.fr/api/1/datasets/demandes-de-valeurs-foncieres-geolocalisees/"
URL_COMMUNE = "https://files.data.gouv.fr/geo-dvf/latest/csv/{annee}/communes/{dep}/{code}.csv"
URL_GEO = "https://geo.api.gouv.fr/communes?codePostal={cp}&fields=nom,code&format=json"
SOURCE = "DVF (DGFiP, Etalab), data.gouv.fr, Licence Ouverte 2.0"
SANS_DVF = {"57": "Moselle", "67": "Bas-Rhin", "68": "Haut-Rhin", "976": "Mayotte"}
MOIS_PERIODE = 36
MOIS_TENDANCE = 12
MIN_VENTES = 10            # en dessous, rien n'est publié (une vente isolée se reconnaîtrait)
MIN_VENTES_PIECES = 20     # en dessous, on compare au type de bien seul, toutes tailles
MIN_VENTES_TENDANCE = 30   # par période, pour publier une tendance
PRIX_M2_PLAUSIBLE = (500, 25000)
DELAI_RESEAU = 60
DUREE_CACHE_JOURS = 30
COLONNES = ("id_mutation", "date_mutation", "nature_mutation", "valeur_fonciere", "type_local",
            "surface_reelle_bati", "nombre_pieces_principales", "id_parcelle", "lot1_numero")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def hors_ligne() -> bool:
    return os.environ.get("JARVIS_HORS_LIGNE", "").lower() in ("1", "true", "oui")


def chemin_cache(workspace: pathlib.Path) -> pathlib.Path:
    return workspace / "acquereurs" / "cache" / "dvf.json"


def departement(code_postal: str) -> str:
    return code_postal[:3] if code_postal.startswith("97") else code_postal[:2]


def sans_dvf(code_postal: str) -> str | None:
    """Le nom du département si DVF ne le couvre pas (Alsace-Moselle, Mayotte)."""
    return SANS_DVF.get(departement(code_postal or ""))


def mois_lisible(aaaa_mm: str) -> str:
    annee, mois = aaaa_mm.split("-")
    return f"{MOIS[int(mois) - 1]} {annee}"


def _requete(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": "jarvis-hackathon-acquereurs/1.0"})


# ------------------------------------------------------------------ cache

def lire_cache(workspace: pathlib.Path) -> dict:
    """Le cache du dossier de travail, complété par le cache de démonstration versionné."""
    cache = {"communes": {}, "codes": {}}
    for chemin in (DVF_GRAINE, chemin_cache(workspace)):  # le plus récent l'emporte
        try:
            donnees = json.loads(chemin.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        for code, entree in donnees.get("communes", {}).items():
            ancienne = cache["communes"].get(code)
            # Une livraison plus récente (fin de période plus tardive) l'emporte toujours.
            if not ancienne or entree.get("periode", {}).get("fin", "") >= ancienne.get("periode", {}).get("fin", ""):
                cache["communes"][code] = entree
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
        "methode": (f"médiane du prix au m² sur les {MOIS_PERIODE} derniers mois des ventes d'un seul logement "
                    f"(maison ou appartement, dépendances comprises), au moins {MIN_VENTES} ventes par groupe. "
                    f"Tendance : {MOIS_TENDANCE} derniers mois contre les {MOIS_TENDANCE} précédents, "
                    f"au moins {MIN_VENTES_TENDANCE} ventes par période"),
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


# ------------------------------------------------------------------ calcul

def tranche(pieces) -> str:
    """Nombre de pièces regroupé : 1, 2, 3, 4, puis 5 et plus."""
    try:
        n = int(float(pieces))
    except (TypeError, ValueError):
        return ""
    return str(min(n, 5)) if n >= 1 else ""  # « 0 pièce » : saisie douteuse, ignorée


def _mois(date: str) -> int:
    """« 2026-06-30 » -> numéro de mois continu, pour compter les périodes."""
    return int(date[:4]) * 12 + int(date[5:7]) - 1


def _aaaa_mm(n: int) -> str:
    return f"{n // 12}-{n % 12 + 1:02d}"


def ventes_valides(lignes) -> list[tuple[str, str, int, float]]:
    """(type, tranche, mois, prix au m²) des ventes d'UN seul logement.

    Une mutation DVF compte souvent plusieurs lignes (parcelles, dépendances, cultures).
    On écarte les ventes de plusieurs logements et celles avec un local commercial,
    pour que le prix rapporté à la surface ait un sens.
    """
    mutations: dict[str, dict] = {}
    for r in lignes:
        if r.get("nature_mutation") != "Vente" or not r.get("date_mutation"):
            continue
        m = mutations.setdefault(r["id_mutation"], {"valeur": r.get("valeur_fonciere"), "date": r["date_mutation"],
                                                    "locaux": set(), "exclu": False})
        type_local = r.get("type_local") or ""
        if type_local in ("Maison", "Appartement"):
            m["locaux"].add((type_local, r.get("surface_reelle_bati"), r.get("nombre_pieces_principales"),
                             r.get("id_parcelle"), r.get("lot1_numero")))
        elif type_local and type_local != "Dépendance":
            m["exclu"] = True
    ventes = []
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
        if PRIX_M2_PLAUSIBLE[0] <= prix_m2 <= PRIX_M2_PLAUSIBLE[1]:
            ventes.append(("appartement" if type_local == "Appartement" else "maison",
                           tranche(pieces), _mois(m["date"]), prix_m2))
    return ventes


def _resume(valeurs: list[float]) -> dict:
    q1, _, q3 = statistics.quantiles(valeurs, n=4)
    return {"mediane": int(round(statistics.median(valeurs), -1)), "q1": int(round(q1, -1)),
            "q3": int(round(q3, -1)), "ventes": len(valeurs)}


def agreger(lignes) -> dict:
    """Médianes sur 36 mois et tendance sur 12 mois, par type de bien et nombre de pièces.

    Renvoie {"agregats": {type: {tranche|"tous": {...}}}, "periode": {"debut", "fin"}}.
    """
    ventes = ventes_valides(lignes)
    if not ventes:
        return {"agregats": {}, "periode": {}}
    fin = max(v[2] for v in ventes)
    debut = fin - MOIS_PERIODE + 1
    recent = (fin - MOIS_TENDANCE + 1, fin)
    precedent = (fin - 2 * MOIS_TENDANCE + 1, fin - MOIS_TENDANCE)
    groupes: dict[tuple[str, str], list[tuple[int, float]]] = {}
    for type_bien, t, mois, prix_m2 in ventes:
        if mois < debut:
            continue
        for cle in ((type_bien, "tous"), (type_bien, t)) if t else ((type_bien, "tous"),):
            groupes.setdefault(cle, []).append((mois, prix_m2))

    agregats: dict[str, dict] = {}
    for (type_bien, t), liste in groupes.items():
        if len(liste) < MIN_VENTES:
            continue
        g = _resume([p for _, p in liste])
        r = [p for m, p in liste if recent[0] <= m <= recent[1]]
        a = [p for m, p in liste if precedent[0] <= m <= precedent[1]]
        if len(r) >= MIN_VENTES_TENDANCE and len(a) >= MIN_VENTES_TENDANCE:
            med_r, med_a = statistics.median(r), statistics.median(a)
            g["tendance"] = {"evolution_pct": round((med_r - med_a) / med_a * 100, 1),
                             "mediane_recente": int(round(med_r, -1)), "ventes_recentes": len(r),
                             "mediane_precedente": int(round(med_a, -1)), "ventes_precedentes": len(a)}
        else:
            g["tendance"] = {"insuffisant": True, "ventes_recentes": len(r), "ventes_precedentes": len(a)}
        agregats.setdefault(type_bien, {})[t] = g
    return {"agregats": agregats,
            "periode": {"debut": _aaaa_mm(debut), "fin": _aaaa_mm(fin),
                        "tendance_debut": _aaaa_mm(recent[0]), "tendance_fin": _aaaa_mm(recent[1])}}


# ------------------------------------------------------------------ téléchargement

def fichiers_nationaux() -> list[str]:
    """Les fichiers annuels de la dernière livraison qui couvrent la période (36 mois)."""
    with urllib.request.urlopen(_requete(URL_JEU), timeout=DELAI_RESEAU) as rep:
        ressources = json.loads(rep.read().decode("utf-8"))["resources"]
    fichiers = {}
    for r in ressources:
        m = re.search(r"/full-(\d{4})(?:-s([12]))?\.csv\.gz$", r["url"])
        if m:
            fichiers[(int(m.group(1)), m.group(2) or "")] = r["url"]
    if not fichiers:
        return []
    derniere = max(fichiers)
    premiere_annee = derniere[0] - 3  # 36 mois peuvent toucher 4 années civiles
    return [url for (annee, _), url in sorted(fichiers.items()) if annee >= premiere_annee]


def lire_national(url: str, codes: set[str]) -> dict[str, list[dict]]:
    """Lit un fichier national en flux (jamais entièrement en mémoire), garde les communes voulues."""
    par_commune: dict[str, list[dict]] = {}
    with urllib.request.urlopen(_requete(url), timeout=DELAI_RESEAU) as rep:
        for r in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=rep), encoding="utf-8")):
            if r["code_commune"] in codes:
                par_commune.setdefault(r["code_commune"], []).append({k: r[k] for k in COLONNES})
    return par_commune


def lignes_commune(code: str) -> list[dict]:
    """Repli rapide pour une commune : fichiers par commune, jusqu'à fin 2025."""
    dep = code[:3] if code.startswith("97") else code[:2]
    lignes = []
    for annee in range(dt.date.today().year - 4, dt.date.today().year):
        try:
            with urllib.request.urlopen(_requete(URL_COMMUNE.format(annee=annee, dep=dep, code=code)),
                                        timeout=DELAI_RESEAU) as rep:
                texte = rep.read().decode("utf-8")
        except OSError:
            continue
        lignes.extend({k: r.get(k) for k in COLONNES} for r in csv.DictReader(io.StringIO(texte)))
    return lignes


def actualiser(workspace: pathlib.Path, demandes: list[tuple[str, str]], forcer: bool = False,
               national: bool = False, cible: pathlib.Path | None = None) -> dict:
    """Remplit le cache pour des biens [(code postal, ville)], hors Alsace-Moselle."""
    if hors_ligne():
        return {"success": False, "erreur": "mode hors ligne"}
    debut_chrono = time.monotonic()
    cache = lire_cache(workspace)
    demandes = [d for d in demandes if not sans_dvf(d[0]) or d[0].startswith("code:")]
    with ThreadPoolExecutor(max_workers=6) as pool:  # l'API des communes peut être lente
        codes = list(pool.map(lambda d: resoudre_code(d[0], d[1], cache["codes"], reseau=True), demandes))
    codes_trouves, a_faire = {}, set()
    limite = (dt.date.today() - dt.timedelta(days=DUREE_CACHE_JOURS)).isoformat()
    for (cp, ville), code in zip(demandes, codes):
        if not code:
            continue
        codes_trouves[cle_commune(cp, ville)] = code
        entree = cache["communes"].get(code)
        if forcer or not entree or entree.get("calcule_le", "") < limite:
            a_faire.add(code)
    communes, fichiers = {}, []
    if a_faire and national:
        fichiers = fichiers_nationaux()
        lignes: dict[str, list[dict]] = {}
        with ThreadPoolExecutor(max_workers=2) as pool:  # 2 fichiers à la fois : mémoire et débit
            for par_commune in pool.map(lambda u: lire_national(u, a_faire), fichiers):
                for code, liste in par_commune.items():
                    lignes.setdefault(code, []).extend(liste)
        resultats = {code: agreger(lignes.get(code, [])) for code in a_faire}
    elif a_faire:
        with ThreadPoolExecutor(max_workers=6) as pool:
            resultats = dict(zip(sorted(a_faire), pool.map(lambda c: agreger(lignes_commune(c)), sorted(a_faire))))
    else:
        resultats = {}
    for code, res in resultats.items():
        if res["periode"]:
            communes[code] = {**res, "calcule_le": dt.date.today().isoformat(),
                              "livraison": "nationale" if national else "par commune"}
    ecrire_cache(cible or chemin_cache(workspace), communes, codes_trouves)
    return {"success": True, "communes_calculees": sorted(communes), "fichiers": fichiers,
            "duree_s": round(time.monotonic() - debut_chrono, 1)}


# ------------------------------------------------------------------ lecture

def comparer(fiche: dict, cache: dict) -> dict | None:
    """Prix au m² du bien, prix et tendance du secteur, depuis le cache seulement (aucun réseau).

    Renvoie None si le bien ne se compare pas (terrain, local, surface inconnue),
    {"sans_dvf": département, "repere": repère des notaires} en Alsace-Moselle, ou
    {"manquant": (cp, ville)} si la commune n'est pas encore dans le cache.
    """
    from commun import valeur
    b = fiche.get("bien", {})
    type_bien = valeur(b, "type_bien")
    prix, surface = valeur(b, "prix_vente_eur"), valeur(b, "surface_habitable_m2")
    cp, ville = valeur(b, "code_postal"), valeur(b, "ville")
    if cp and sans_dvf(cp):
        # Alsace-Moselle : pas de DVF, on donne le repère publié par les notaires.
        from reperes import repere
        r = {"sans_dvf": sans_dvf(cp), "repere": repere(fiche)}
        if type_bien in ("appartement", "maison") and prix and surface:
            r["prix_m2"] = int(round(prix / surface, -1))
        return r if r["repere"] or "prix_m2" in r else None
    if type_bien not in ("appartement", "maison") or not prix or not surface or not cp or not ville:
        return None
    code = resoudre_code(cp, ville, cache["codes"], reseau=False)
    entree = cache["communes"].get(code) if code else None
    if not entree:
        return {"manquant": (cp, ville)}
    par_type = entree["agregats"].get(type_bien, {})
    t = tranche(valeur(b, "pieces"))
    precis = par_type.get(t, {}).get("ventes", 0) >= MIN_VENTES_PIECES
    groupe = par_type.get(t) if precis else par_type.get("tous")
    if not groupe:
        return None
    nom_type = "appartements" if type_bien == "appartement" else "maisons"
    comparables = nom_type + (f" de {'5 pièces et plus' if t == '5' else t + ' pièce' + ('s' if t != '1' else '')}"
                              if precis else "")
    # Tendance du même groupe, sinon de tout le type de bien, sinon rien.
    tendance, tendance_de = None, None
    for g, nom in ((groupe, comparables), (par_type.get("tous"), nom_type)):
        if g and "evolution_pct" in g.get("tendance", {}):
            tendance, tendance_de = g["tendance"], nom
            break
    p = entree["periode"]
    arr = code_arrondissement(cp)
    prix_m2 = prix / surface
    return {
        "prix_m2": int(round(prix_m2, -1)),
        "mediane_m2": groupe["mediane"],
        "ventes": groupe["ventes"],
        "ecart_pct": round((prix_m2 - groupe["mediane"]) / groupe["mediane"] * 100),
        "comparables": comparables,
        "de_comparables": ("d'" if comparables[0] in "aeiou" else "de ") + comparables,
        "zone": ville + ((" 1er" if int(cp[3:]) == 1 else f" {int(cp[3:])}e") if arr else ""),
        "periode": f"{mois_lisible(p['debut'])} à {mois_lisible(p['fin'])}",
        "tendance": ({"evolution_pct": tendance["evolution_pct"], "de": tendance_de,
                      "periode": f"{mois_lisible(p['tendance_debut'])} à {mois_lisible(p['tendance_fin'])}",
                      "ventes_recentes": tendance["ventes_recentes"],
                      "ventes_precedentes": tendance["ventes_precedentes"]}
                     if tendance else {"insuffisant": True}),
    }


def lancer_en_arriere_plan(workspace: pathlib.Path, demandes: list[tuple[str, str]]) -> bool:
    """Calcule les communes manquantes sans faire attendre la réponse vocale.

    Un verrou évite de lancer deux calculs à la fois. La carte suivante en profitera.
    """
    demandes = [d for d in demandes if not sans_dvf(d[0])]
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
    p.add_argument("--national", action="store_true", help="fichiers nationaux de la dernière livraison")
    p.add_argument("--forcer", action="store_true", help="recalculer même si le cache est récent")
    p.add_argument("--graine", action="store_true", help="écrire le cache de démonstration versionné")
    p.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    p.add_argument("--liberer-verrou", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args()
    workspace = pathlib.Path(args.workspace)
    demandes = [tuple(x) for x in json.loads(args.biens)] if args.biens else []
    demandes += [(f"code:{c}", c) for c in args.communes.split(",") if c]
    try:
        res = actualiser(workspace, demandes, forcer=args.forcer, national=args.national,
                         cible=DVF_GRAINE if args.graine else None)
    finally:
        if args.liberer_verrou:
            chemin_cache(workspace).with_suffix(".verrou").unlink(missing_ok=True)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
