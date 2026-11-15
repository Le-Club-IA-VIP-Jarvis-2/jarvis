#!/usr/bin/env python3
"""Carte d'une estimation à l'écran, et avis de valeur en PDF. Proposition pour Nicolas et Muriel.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python .claude/skills/estimation-carte/scripts/carte_estimation.py estimations/2026-11-04-01.json
    ... --pdf      # produit aussi l'avis de valeur en PDF

Lit la fiche d'estimation sans jamais la modifier. Écrit la carte dans
estimations/cartes/<fiche>.html (affichée par le socle) et, avec --pdf,
estimations/documents/<fiche>-avis-de-valeur.pdf, rendu par le même moteur que
le mandat (Jinja2 et xhtml2pdf de mandat.py) depuis le modèle
data/estimations/docs/avis-de-valeur.html.j2, tiré de avis-de-valeur.html.

La carte affiche la valeur validée par l'agent (feature.prix). L'option
--proposition calcule un repère indicatif sans modifier la fiche. Le prix au m² est cette
valeur divisée par la surface. Le repère de secteur vient de dvf.py (ventes
publiques DVF, ou repère des notaires en Alsace-Moselle) et reste un repère,
jamais un avis de valeur. Réponse : un JSON.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import pathlib
import re
import sys
import unicodedata
import uuid

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = ICI.parents[1]
sys.path.insert(0, str(SKILLS / "acquereur" / "scripts"))

import dvf  # noqa: E402
from commun import PROJET, WORKSPACE, euros, lire_json, sortie_utf8, valeur  # noqa: E402
from gabarit_carte import badge_dpe, dpe_vertical, e, page, photo_illustration, picto  # noqa: E402
from reperes import texte_evolution  # noqa: E402

sys.path.insert(0, str(SKILLS / "agence" / "scripts"))
import agence  # noqa: E402  (dossier de l'agence et mémoire de l'AI OS)

try:
    sys.path.insert(0, str(SKILLS / "mandat" / "scripts"))
    import mandat as _mandat  # noqa: E402
    if _mandat.DEPENDANCE_ABSENTE:
        _mandat = None
except Exception:
    _mandat = None

MODELE_PDF = PROJET / "data" / "estimations" / "docs" / "avis-de-valeur.html.j2"
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
TYPES = {"appartement": "Appartement", "maison": "Maison", "terrain": "Terrain",
         "local_commercial": "Local commercial", "immeuble": "Immeuble", "autre": "Autre"}
ETATS = {"neuf": "Neuf", "renove": "Rénové", "a_renover": "À rénover"}
STATUTS = {"brouillon": ("Brouillon", "attente"), "a_completer": ("À compléter", "attente"),
           "complete": ("Complète", "ok")}

# Les champs obligatoires, recopiés des tableaux du SKILL estimation (spec, sections 3 et 4).
# (chemins séparés par une espace, libellé) : 17 toujours, 5 si appartement, 1 si maison,
# 1 si rendu par mail. « proprietaires.x » vise le premier propriétaire.
OBLIGATOIRES = [
    ("proprietaires.nom", "Nom du propriétaire"), ("proprietaires.telephone", "Téléphone"),
    ("feature.projet", "Projet et délai"), ("feature.mode_rendu", "Mode de rendu"),
    ("bien.voie", "Adresse"), ("bien.code_postal bien.ville", "Code postal et ville"),
    ("bien.type_bien", "Type de bien"), ("bien.surface_habitable_m2", "Surface"),
    ("bien.pieces", "Pièces"), ("bien.chambres", "Chambres"),
    ("bien.annee_construction", "Année de construction"), ("bien.parking", "Parking ou garage"),
    ("bien.exterieur", "Extérieur"), ("bien.etat_general", "État général"),
    ("bien.chauffage_mode bien.chauffage_energie", "Chauffage"),
    ("bien.dpe", "DPE"), ("bien.taxe_fonciere_annuelle_eur", "Taxe foncière"),
]
SI_APPARTEMENT = [("bien.etage bien.etages_total", "Étage et nombre d'étages"),
                  ("bien.ascenseur", "Ascenseur"), ("bien.cave", "Cave"),
                  ("bien.etat_copropriete", "État de la copropriété"),
                  ("bien.charges_annuelles_eur", "Charges annuelles")]
SI_MAISON = [("bien.surface_terrain_m2", "Surface du terrain")]
SI_MAIL = [("proprietaires.email", "Mail du propriétaire")]

# À reprendre par Daniel : mise en page propre à la carte estimation.
STYLE = """
.valeur-bloc { display: grid; grid-template-columns: 1fr auto; gap: var(--esp-3) var(--esp-5); align-items: end; }
.valeur-bloc .etiquette { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .16em;
                          margin-bottom: var(--esp-2); }
.valeur-bloc .gros { font-size: calc(var(--fs-prix) * 1.25); }
.valeur-bloc .m2 { font-size: var(--fs-prix-petit); font-weight: 650; color: var(--blanc); text-align: right; }
.valeur-bloc .m2 small { display: block; font-size: var(--fs-mini); color: var(--dim); font-weight: 400; margin-top: 2px; }
.boite.valeur { background: radial-gradient(600px 220px at 0% 0%, rgba(89,212,252,.10), transparent 70%), var(--verre), var(--panel); }
.repere { margin-top: var(--esp-4); padding-top: var(--esp-4); border-top: 1px solid var(--filet);
          font-size: var(--fs-petit); color: var(--texte-doux); }
.repere b { color: var(--blanc); }
.repere small { display: block; color: var(--dim); font-size: var(--fs-mini); margin-top: 2px; }
.visuel-bien { display: grid; grid-template-columns: 76px 1fr; gap: var(--esp-4); align-items: center; }
.visuel-bien .picto { width: 76px; height: 76px; border-radius: var(--rayon); }
.progres { height: 6px; border-radius: var(--rayon-pastille); background: rgba(255,255,255,.05); border: 0;
           overflow: hidden; margin: var(--esp-3) 0 var(--esp-4); }
.progres span { display: block; height: 100%; border-radius: inherit;
                background: linear-gradient(90deg, var(--accent), var(--ok)); box-shadow: 0 0 12px rgba(57,217,138,.5); }
.compte { font-size: var(--fs-petit); color: var(--dim); }
.compte b { color: var(--blanc); font-size: 22px; font-weight: 650; }
.photo-bien { position: relative; margin-bottom: var(--esp-5); border-radius: var(--rayon); overflow: hidden;
              border: 1px solid var(--filet); aspect-ratio: 16 / 7; background: var(--panel2); }
.photo-bien img { display: block; width: 100%; height: 100%; object-fit: cover; }
.photo-bien figcaption { position: absolute; left: var(--esp-3); bottom: var(--esp-3); font-size: var(--fs-mini);
                         color: var(--texte-doux); background: rgba(5,7,13,.72); padding: 3px 10px;
                         border-radius: var(--rayon-pastille); }
.bien-dpe { display: grid; grid-template-columns: minmax(0, 1fr) 210px; gap: var(--esp-5); align-items: start; }
@media (max-width: 640px) { .bien-dpe { grid-template-columns: 1fr; } }
@media (max-width: 560px) { .valeur-bloc { grid-template-columns: 1fr; } .valeur-bloc .m2 { text-align: left; }
  .photo-bien { aspect-ratio: 3 / 2; } }
"""


def date_longue(iso) -> str:
    try:
        d = dt.date.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return str(iso or "")
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def etat_de(fiche: dict, chemins: str) -> str:
    """renseigne, inconnu, sans_objet ou absent. Plusieurs chemins : le pire des états."""
    etats = [_etat(fiche, c) for c in chemins.split()]
    for pire in ("absent", "inconnu"):
        if pire in etats:
            return pire
    return etats[0]


def _etat(fiche: dict, chemin: str) -> str:
    bloc, cle = chemin.split(".")
    conteneur = fiche.get(bloc)
    if bloc == "proprietaires":
        conteneur = (conteneur or [{}])[0]
    champ_ = (conteneur or {}).get(cle)
    return champ_.get("etat", "absent") if isinstance(champ_, dict) else "absent"


def obligatoires(fiche: dict) -> list[tuple[str, str]]:
    b, f = fiche.get("bien") or {}, fiche.get("feature") or {}
    liste = list(OBLIGATOIRES)
    if valeur(b, "type_bien") == "appartement":
        liste += SI_APPARTEMENT
    if valeur(b, "type_bien") == "maison":
        liste += SI_MAISON
    if valeur(f, "mode_rendu") == "mail":
        liste += SI_MAIL
    return liste


def manquants(fiche: dict) -> tuple[list[str], list[str], int]:
    """(libellés manquants, libellés inconnus, nombre d'obligatoires)."""
    liste = obligatoires(fiche)
    absents = [lib for ch, lib in liste if etat_de(fiche, ch) == "absent"]
    inconnus = [lib for ch, lib in liste if etat_de(fiche, ch) == "inconnu"]
    return absents, inconnus, len(liste)


def annexe(b: dict, cle: str) -> str | None:
    """« Oui, balcon », « Non », ou None si jamais abordé."""
    etat = (b.get(cle) or {}).get("etat") if isinstance(b.get(cle), dict) else None
    v = valeur(b, cle)
    if etat == "inconnu":
        return "Inconnu"
    if etat == "sans_objet":
        return "Sans objet"
    if isinstance(v, dict):
        return ("Oui" + (f", {v['detail']}" if v.get("detail") else "")) if v.get("present") else "Non"
    if isinstance(v, bool):
        return "Oui" if v else "Non"
    return None


def prix_annonce(f: dict) -> tuple[str | None, float | None]:
    """(texte, valeur pour le prix au m²) d'après feature.prix, sans rien calculer d'autre."""
    v = valeur(f, "prix")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return euros(v), float(v)
    if isinstance(v, dict):
        mini, maxi = v.get("minimum"), v.get("maximum")
        if mini and maxi:
            return f"{euros(mini)} à {euros(maxi)}", None
        if mini or maxi:
            return euros(mini or maxi), float(mini or maxi)
        # Un seul montant rangé sous un autre nom (« estimation_agent_eur ») : on le lit tel quel.
        nombres = [x for x in v.values() if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if len(nombres) == 1:
            return euros(nombres[0]), float(nombres[0])
    return None, None


def repere_secteur(fiche: dict, workspace: pathlib.Path) -> str:
    """Le prix du secteur, depuis dvf.py, sans réseau (une donnée publique, pas la valeur du bien)."""
    b = fiche.get("bien") or {}
    if valeur(b, "type_bien") not in ("appartement", "maison") or not valeur(b, "surface_habitable_m2"):
        return ""
    if not valeur(b, "code_postal") or not valeur(b, "ville"):
        return ""
    copie = copy.deepcopy(fiche)
    # dvf.comparer attend un prix : une valeur neutre, dont on n'affiche aucun dérivé.
    copie["bien"]["prix_vente_eur"] = {"etat": "renseigne", "valeur": 1}
    d = dvf.comparer(copie, dvf.lire_cache(workspace))
    if not d or "manquant" in d:
        return ""
    if d.get("sans_dvf"):
        r = d.get("repere")
        if not r:
            return ""
        mesure = f"{euros(r['valeur'])}/m²" if r["mesure"] == "prix_m2" else f"prix médian {euros(r['valeur'])}"
        evo = texte_evolution(r.get("evolution_pct"))
        return (f'<p class="repere">Secteur : <b>{e(mesure)}</b>{", " + e(evo) if evo else ""}'
                f'<small>notaires d&#x27;Alsace-Moselle, ventes {e(r["periode"])}</small></p>')
    t = d.get("tendance") or {}
    evo = f", {texte_evolution(t['evolution_pct'])} sur un an" if "evolution_pct" in t else ""
    return (f'<p class="repere">Secteur : <b>{e(euros(d["mediane_m2"]))}/m²</b>{e(evo)}'
            f'<small>ventes publiques, {e(d["periode"])}</small></p>')


def proposition_prix(fiche: dict, workspace: pathlib.Path) -> dict:
    """Repère indicatif, jamais enregistré sans validation de l'agent immobilier."""
    b = fiche.get("bien") or {}
    surface = valeur(b, "surface_habitable_m2")
    cp, ville = valeur(b, "code_postal"), valeur(b, "ville")
    if (valeur(b, "type_bien") != "appartement" or isinstance(surface, bool)
            or not isinstance(surface, (int, float)) or not 9 <= surface <= 1000
            or not isinstance(cp, str) or not isinstance(ville, str) or not ville.strip()):
        return {"disponible": False, "raison": "Il faut un appartement, sa surface et une commune précises."}
    copie = copy.deepcopy(fiche)
    copie["bien"]["prix_vente_eur"] = {"etat": "renseigne", "valeur": 1}
    d = dvf.comparer(copie, dvf.lire_cache(workspace))
    if not d or "manquant" in d:
        return {"disponible": False, "raison": "Aucun repère de ventes comparable n'est disponible dans le cache."}
    if d.get("sans_dvf"):
        rep = d.get("repere") or {}
        if not cp.startswith("68") or rep.get("mesure") != "prix_m2" or not str(rep.get("perimetre", "")).startswith("commune "):
            return {"disponible": False, "raison": "Aucun repère au mètre carré pour cette commune n'est disponible."}
        taux, source, periode = rep.get("valeur"), rep.get("source"), rep.get("periode")
        zone = rep.get("perimetre")
    else:
        if d.get("ventes", 0) < 20:
            return {"disponible": False, "raison": "Pas assez de ventes comparables dans le cache."}
        taux, source, periode, zone = d.get("mediane_m2"), "ventes DVF", d.get("periode"), d.get("zone")
    if isinstance(taux, bool) or not isinstance(taux, (int, float)) or not 100 <= taux <= 30000:
        return {"disponible": False, "raison": "Le repère disponible ne permet pas un calcul fiable."}
    montant = int(round(surface * taux / 1000) * 1000)
    return {"disponible": True, "montant_euros": montant, "surface_m2": surface,
            "mediane_euros_m2": taux, "source": source, "periode": periode, "zone": zone,
            "methode": "surface habitable multipliée par le prix médian au mètre carré, arrondi au millier",
            "limites": "Repère historique non ajusté à l'état ni aux particularités du bien ; validation de l'agent indispensable.",
            "resume_oral": f"À titre indicatif, le calcul donne {euros(montant)}, selon {source}, {periode}. C'est un repère à vérifier : tu peux le garder ou le modifier."}


def _info(etiquette: str, v) -> str:
    if v in (None, ""):
        return ""
    return f'<div class="info"><div class="etiquette">{e(etiquette)}</div><div class="valeur">{e(v)}</div></div>'


def faits(fiche: dict) -> list[tuple[str, str | None]]:
    b = fiche.get("bien") or {}
    pieces, chambres = valeur(b, "pieces"), valeur(b, "chambres")
    etage, total = valeur(b, "etage"), valeur(b, "etages_total")
    chauffage = " ".join(x for x in (valeur(b, "chauffage_mode"), valeur(b, "chauffage_energie")) if x)
    return [
        ("Type", TYPES.get(valeur(b, "type_bien"))),
        ("Surface", f"{valeur(b, 'surface_habitable_m2'):g} m²" if valeur(b, "surface_habitable_m2") else None),
        ("Pièces", f"{pieces}" + (f", dont {chambres} chambre{'s' if chambres > 1 else ''}" if chambres else "")
         if pieces else None),
        ("Étage", ("Rez-de-chaussée" if etage == 0 else f"{etage}e") + (f" sur {total}" if total else "")
         if etage is not None else None),
        ("État", ETATS.get(valeur(b, "etat_general"))),
        ("Extérieur", annexe(b, "exterieur")),
        ("Stationnement", annexe(b, "parking")),
        ("Ascenseur", annexe(b, "ascenseur")),
        ("Cave", annexe(b, "cave")),
        ("Année", str(valeur(b, "annee_construction")) if valeur(b, "annee_construction") else None),
        ("DPE", valeur(b, "dpe") if valeur(b, "dpe") != "non_realise" else "Non réalisé"),
        ("Chauffage", chauffage or None),
        ("Terrain", f"{valeur(b, 'surface_terrain_m2'):g} m²" if valeur(b, "surface_terrain_m2") else None),
    ]


def carte_html(fiche: dict, nom_fiche: str, workspace: pathlib.Path, pdf: str | None) -> str:
    b, f = fiche.get("bien") or {}, fiche.get("feature") or {}
    proprio = (fiche.get("proprietaires") or [{}])[0]
    titre = valeur(b, "voie") or valeur(b, "ville") or "Adresse à compléter"
    ville = " ".join(x for x in (valeur(b, "code_postal"), valeur(b, "ville")) if x)
    statut, classe = STATUTS.get(fiche.get("statut_saisie"), ("Brouillon", "attente"))
    quand = date_longue(fiche.get("modifie_le") or fiche.get("cree_le"))
    qui = " ".join(x for x in ({"monsieur": "M.", "madame": "Mme"}.get(valeur(proprio, "civilite"), ""),
                               valeur(proprio, "nom", "")) if x)
    texte_prix, montant = prix_annonce(f)
    surface = valeur(b, "surface_habitable_m2")
    if texte_prix:
        m2 = (f'<div class="m2">{e(euros(montant / surface))}/m²<small>valeur divisée par la surface</small></div>'
              if montant and surface else "")
        valeur_html = (f'<div class="valeur-bloc"><div><div class="etiquette">Valeur annoncée par l&#x27;agent</div>'
                       f'<div class="gros">{e(texte_prix)}</div></div>{m2}</div>')
    else:
        valeur_html = ('<div class="valeur-bloc"><div><div class="etiquette">Valeur</div>'
                       '<p class="vide">Pas encore de valeur : c&#x27;est l&#x27;agent qui la donne.</p></div></div>')
    absents, inconnus, total = manquants(fiche)
    faits_ok = total - len(absents) - len(inconnus)
    liste = "".join(f'<span class="pastille manque">{e(x)}</span>' for x in absents)
    liste += "".join(f'<span class="pastille alerte">{e(x)} : inconnu</span>' for x in inconnus)
    infos = "".join(_info(k, v) for k, v in faits(fiche))
    bouton_pdf = (f'<button class="bouton" data-jarvis-document="{e(pdf)}">Voir l&#x27;avis de valeur</button>'
                  if pdf else "")
    photo = photo_illustration(valeur(b, "type_bien"), nom_fiche)
    photo_html = (f'<figure class="photo-bien"><img src="{photo}" alt="Photo d&#x27;illustration du bien">'
                  f'<figcaption>Photo d&#x27;illustration</figcaption>{badge_dpe(valeur(b, "dpe"))}</figure>'
                  if photo else "")
    grille = (f'<div class="grille">{infos}</div>' if infos
              else '<p class="vide">Rien de noté sur le bien pour l&#x27;instant.</p>')
    dpe = dpe_vertical(valeur(b, "dpe"))
    bien_html = f'<div class="bien-dpe">{grille}{dpe}</div>' if dpe else grille
    corps = f"""<header class="entete">
  <div class="visuel-bien"><span class="picto">{picto(valeur(b, "type_bien"))}</span>
  <div><div class="kicker">Estimation</div><h1>{e(titre)}</h1>
  <div class="sous">{e(ville or "Ville à compléter")}{" · " + e(qui) if qui else ""}</div></div></div>
  <span class="statut {classe}">{e(statut)} · {e(quand)}</span>
</header>
{photo_html}
<section class="boite valeur">{valeur_html}{repere_secteur(fiche, workspace)}</section>
<h2>Le bien</h2>
{bien_html}
<h2>Champs obligatoires</h2>
<div class="compte"><b>{faits_ok}</b> sur {total} récupérés</div>
<div class="progres"><span style="width:{round(100 * faits_ok / total) if total else 0}%"></span></div>
{f'<div class="pastilles">{liste}</div>' if liste else '<p class="sous">Tous les champs obligatoires sont récupérés.</p>'}
<div class="actions">
  <button class="bouton principal" data-jarvis-action="preparer_mandat">Préparer le mandat</button>
  {bouton_pdf}
</div>
<footer><span>fiche {e(nom_fiche)} · lecture seule</span></footer>"""
    return page(f"Estimation · {titre}", corps, STYLE, boutons=True)


def pdf_avis(fiche: dict, cible: pathlib.Path) -> pathlib.Path | None:
    """L'avis de valeur en PDF, avec le moteur du mandat. None si impossible."""
    if not _mandat or not MODELE_PDF.is_file():
        return None
    absents, inconnus, _ = manquants(fiche)
    texte_prix, _ = prix_annonce(fiche.get("feature") or {})
    try:
        agence = json.loads((PROJET / "data" / "mandats" / "docs" / "agence.json").read_text("utf-8"))
    except (OSError, ValueError):
        agence = {}
    contexte = {"proprietaires": fiche.get("proprietaires") or [], "bien": fiche.get("bien") or {},
                "feature": fiche.get("feature") or {}, "agence": agence,
                "faits": [(k, v) for k, v in faits(fiche) if v], "prix": texte_prix,
                "manquants": absents + [f"{x} (inconnu)" for x in inconnus],
                "statut": STATUTS.get(fiche.get("statut_saisie"), ("Brouillon", ""))[0],
                "date": date_longue(dt.date.today().isoformat())}
    cible.parent.mkdir(parents=True, exist_ok=True)
    _mandat.ecrire_pdf(_mandat.rendre_html(contexte, MODELE_PDF), cible)
    return cible


def ranger_pdf_client(fiche: dict, pdf: pathlib.Path, workspace: pathlib.Path) -> dict:
    """Ajoute un nom lisible au même fichier, sans remplacer les chemins techniques."""
    personnes = fiche.get("proprietaires") or []
    nom = valeur(personnes[0], "nom") if personnes and isinstance(personnes[0], dict) else None
    if not isinstance(nom, str) or not nom.strip():
        return {"range": False, "raison": "Nom du client absent."}
    nom = unicodedata.normalize("NFKC", nom).strip()
    nom = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", nom)
    nom = re.sub(r'\s+', ' ', nom).strip(' .')[:80]
    if not nom or nom.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}:
        return {"range": False, "raison": "Nom de dossier invalide."}
    dossier = workspace / "estimations" / "Estimation" / nom
    dossier.mkdir(parents=True, exist_ok=True)
    if not dossier.resolve().is_relative_to((workspace / "estimations").resolve()):
        return {"range": False, "raison": "Dossier extérieur refusé."}
    date = dt.date.today().isoformat()
    cible = dossier / f"{nom} {date}.pdf"
    registre = workspace / "estimations" / ".classement" / f"{pdf.stem}.json"
    try:
        precedent = json.loads(registre.read_text("utf-8"))
    except (OSError, ValueError):
        precedent = {}
    if (cible.is_file() and precedent.get("chemin") == cible.relative_to(workspace).as_posix()
            and precedent.get("inode") == cible.stat().st_ino
            and precedent.get("device") == cible.stat().st_dev and not os.path.samefile(cible, pdf)):
        provisoire = dossier / f".{uuid.uuid4().hex}.tmp"
        try:
            os.link(pdf, provisoire)
            os.replace(provisoire, cible)
        finally:
            provisoire.unlink(missing_ok=True)
    if cible.exists() and not os.path.samefile(cible, pdf):
        cible = dossier / f"{nom} {date} {pdf.stem}.pdf"
    if not cible.exists():
        os.link(pdf, cible)
    elif not os.path.samefile(cible, pdf):
        return {"range": False, "raison": "Un autre document porte déjà ce nom."}
    registre.parent.mkdir(parents=True, exist_ok=True)
    info = cible.stat()
    registre.write_text(json.dumps({"chemin": cible.relative_to(workspace).as_posix(),
                                    "inode": info.st_ino, "device": info.st_dev}), encoding="utf-8")
    return {"range": True, "chemin": cible.relative_to(workspace).as_posix()}


def fait_memoire(fiche: dict) -> str:
    """« M. et Mme Morel : estimation, appartement de 74 m², 12 rue des Tilleuls, Lyon, valeur 340 000 € »."""
    b = fiche.get("bien") or {}
    qui = agence.client_de(fiche) or "Propriétaire à préciser"
    bien = TYPES.get(valeur(b, "type_bien"), "bien").lower()
    if valeur(b, "surface_habitable_m2"):
        bien += f" de {valeur(b, 'surface_habitable_m2'):g} m²"
    lieu = ", ".join(x for x in (valeur(b, "voie"), valeur(b, "ville")) if x)
    texte_prix, _ = prix_annonce(fiche.get("feature") or {})
    return (f"{qui} : estimation, {bien}{', ' + lieu if lieu else ''}"
            f"{', valeur ' + texte_prix if texte_prix else ', valeur à donner'}")


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fiche")
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--dossier")
    parser.add_argument("--sous-dossier")
    parser.add_argument("--nom-pdf")
    parser.add_argument("--ranger", action="store_true", help="ranger le PDF existant sans le régénérer")
    parser.add_argument("--proposition", action="store_true", help="calcul indicatif sans enregistrer le prix")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = parser.parse_args()
    workspace = pathlib.Path(args.workspace).resolve()
    chemin = (workspace / args.fiche).resolve()
    if chemin.parent != workspace / "estimations" or chemin.suffix != ".json" or not chemin.is_file():
        print(json.dumps({"success": False, "erreur": f"Estimation introuvable : {args.fiche}"}, ensure_ascii=False))
        sys.exit(1)
    fiche = lire_json(chemin)
    if fiche.get("type_fiche") != "estimation":
        print(json.dumps({"success": False, "erreur": "Ce n'est pas une estimation."}, ensure_ascii=False))
        sys.exit(1)
    if args.proposition:
        print(json.dumps(proposition_prix(fiche, workspace), ensure_ascii=False))
        return
    pdf = workspace / "estimations" / "documents" / f"{chemin.stem}-avis-de-valeur.pdf"
    if args.pdf:
        pdf = pdf_avis(fiche, pdf)
    pdf_rel = pdf.relative_to(workspace).as_posix() if pdf and pdf.is_file() else None
    try:
        personnalise = any((args.dossier, args.sous_dossier, args.nom_pdf, args.ranger)) or (workspace / '.classement-pdf' / ('estimation-' + chemin.stem + '.json')).is_file() or 'classement_pdf' in fiche.get('feature', {})
        if personnalise and pdf_rel:
            sys.path.insert(0, str(PROJET / 'jarvis'))
            from classement_pdf import ranger as ranger_personnalise
            cible = ranger_personnalise(workspace, fiche, pdf, 'estimation-' + chemin.stem,
                {'dossier':args.dossier, 'sous_dossier':args.sous_dossier, 'nom_pdf':args.nom_pdf})
            dossier_client = {'range':True, 'chemin':cible.relative_to(workspace).as_posix()}
        else:
            dossier_client = ranger_pdf_client(fiche, pdf, workspace) if pdf_rel else {"range": False, "raison": "PDF absent."}
    except OSError as exc:
        dossier_client = {"range": False, "raison": str(exc)}
    carte = workspace / "estimations" / "cartes" / f"{chemin.stem}.html"
    carte.parent.mkdir(parents=True, exist_ok=True)
    carte.write_text(carte_html(fiche, chemin.name, workspace, pdf_rel), "utf-8")
    absents, inconnus, total = manquants(fiche)
    rangement = agence.apres(workspace, [(chemin.relative_to(workspace).as_posix(), fait_memoire(fiche))])
    print(json.dumps({"success": True, "carte": carte.relative_to(workspace).as_posix(), "pdf": pdf_rel, "dossier_client": dossier_client,
                      "manquants": absents, "inconnus": inconnus, "obligatoires": total, "agence": rangement},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"success": False, "erreur": f"{exc.__class__.__name__} : {exc}"}, ensure_ascii=False))
        sys.exit(1)
