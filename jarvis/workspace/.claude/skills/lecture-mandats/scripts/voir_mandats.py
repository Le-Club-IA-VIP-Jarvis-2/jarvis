#!/usr/bin/env python3
"""Affiche les mandats à l'écran, en lecture seule.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --jour
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --nom Morel
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --numero 3
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --tous
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --actifs

Ne fait que LIRE mandats/ (les fiches et les PDF du skill mandat d'Amine). La
carte est écrite à part, dans lecture_mandats/cartes/mandats.html, jamais
dans mandats/. Les honoraires et le net vendeur viennent du calcul du skill
mandat (mandat.calculer), lu sans rien écrire. Réponse : un JSON.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

ICI = pathlib.Path(__file__).resolve().parent
SKILLS = ICI.parents[1]
sys.path.insert(0, str(SKILLS / "acquereur" / "scripts"))

from commun import WORKSPACE, euros, euros_oral, lire_json, normaliser, repondre, sortie_utf8, valeur  # noqa: E402
import base64  # noqa: E402
import hashlib  # noqa: E402

import gabarit_carte  # noqa: E402
from gabarit_carte import badge_dpe, e, page, picto  # noqa: E402

sys.path.insert(0, str(SKILLS / "agence" / "scripts"))
import agence  # noqa: E402  (dossier de l'agence et mémoire de l'AI OS)

try:
    sys.path.insert(0, str(SKILLS / "mandat" / "scripts"))
    import mandat as _mandat  # noqa: E402
    if _mandat.DEPENDANCE_ABSENTE:
        _mandat = None
except Exception:
    _mandat = None

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
TYPES = {"appartement": "Appartement", "maison": "Maison", "terrain": "Terrain",
         "local_commercial": "Local commercial", "immeuble": "Immeuble"}

# Carte liste refaite le 06/11 (demande du président) : un résumé du portefeuille, puis une
# grille de fiches avec photo, une colonne au téléphone.
STYLE = """
.resume { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--esp-4); margin-bottom: var(--esp-6); }
.resume .boite { padding: var(--esp-4) var(--esp-5); }
.resume .valeur { font-size: var(--fs-prix-petit); font-weight: 700; color: var(--blanc); margin-top: var(--esp-1);
                  letter-spacing: -.01em; white-space: nowrap; }
.resume .etiquette { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .14em; }
ol.mandats { list-style: none; display: grid; gap: var(--esp-5);
             grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); }
li.mandat { display: flex; flex-direction: column; border: 1px solid var(--filet); border-radius: var(--rayon);
            overflow: hidden; background: var(--verre), var(--panel); box-shadow: var(--ombre); min-width: 0; }
li.mandat.brouillon { border-style: dashed; border-color: var(--filet-fort); box-shadow: none; }
.photo { position: relative; aspect-ratio: 16 / 9; background: var(--panel2); overflow: hidden; }
.photo img { width: 100%; height: 100%; object-fit: cover; display: block; }
.photo .picto { position: absolute; inset: 0; display: grid; place-items: center; color: var(--faint); }
.photo .picto svg { width: 56px; height: 56px; }
.photo .num { position: absolute; left: var(--esp-3); top: var(--esp-3); padding: 5px 11px; border-radius: 9px;
              background: rgba(5,7,13,.78); backdrop-filter: blur(6px); border: 1px solid var(--filet-fort);
              color: var(--blanc); font-weight: 700; font-size: var(--fs-petit); letter-spacing: .02em; }
.corps { display: flex; flex-direction: column; gap: var(--esp-2); padding: var(--esp-4) var(--esp-5) var(--esp-5); flex: 1; }
.haut { display: flex; gap: var(--esp-3); align-items: center; justify-content: space-between; flex-wrap: wrap; }
.qui { color: var(--texte-doux); font-size: var(--fs-petit); font-weight: 600; min-width: 0; overflow-wrap: anywhere; }
.statut { font-size: var(--fs-mini); padding: 4px 11px 4px 9px; }
.prix-ligne .gros { font-size: var(--fs-prix-petit); }
.adresse { font-size: var(--fs-base); font-weight: 600; color: var(--blanc); line-height: 1.3; }
.faits { color: var(--dim); font-size: var(--fs-petit); }
.chiffres { display: grid; grid-template-columns: 1fr 1fr; gap: var(--esp-3) var(--esp-4); margin-top: var(--esp-3);
            padding-top: var(--esp-3); border-top: 1px solid var(--filet); }
.chiffres .info .valeur { font-size: var(--fs-petit); }
.info .valeur small { display: block; font-size: var(--fs-mini); color: var(--dim); font-weight: 400; }
.pdf { margin-top: auto; padding-top: var(--esp-4); }
.pdf .bouton { width: 100%; min-height: 44px; font-size: var(--fs-petit); }
@media (max-width: 560px) { .resume { gap: var(--esp-2); margin-bottom: var(--esp-5); }
  .resume .boite { padding: var(--esp-3); border-radius: var(--rayon-petit); }
  .resume .etiquette { font-size: 10.5px; letter-spacing: .08em; }
  .resume .valeur { font-size: 16px; }
  .corps { padding: var(--esp-4); } }
"""


def date_longue(iso: str | None) -> str:
    try:
        d = dt.date.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return str(iso or "")
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def proprietaires(fiche: dict) -> str:
    noms = []
    for p in fiche.get("proprietaires") or []:
        civ = {"monsieur": "M.", "madame": "Mme"}.get(valeur(p, "civilite"), "")
        noms.append(" ".join(x for x in (civ, valeur(p, "prenom", "").split(" ")[0], valeur(p, "nom", "")) if x))
    # « M. et Mme Morel » pour un couple du même nom.
    familles = {valeur(p, "nom") for p in fiche.get("proprietaires") or []}
    if len(noms) == 2 and len(familles) == 1:
        civs = [valeur(p, "civilite") for p in fiche["proprietaires"]]
        if sorted(civs) == ["madame", "monsieur"]:
            return f"M. et Mme {familles.pop()}"
    return " et ".join(noms) or "Propriétaire à compléter"


def echeance(valide_le: str | None, mois) -> str | None:
    """La fin de la durée initiale du mandat : la date de validation plus sa durée en mois."""
    try:
        d = dt.date.fromisoformat(str(valide_le))
        n = int(mois)
    except (TypeError, ValueError):
        return None
    a, m = divmod(d.month - 1 + n, 12)
    annee, mois_ = d.year + a, m + 1
    jours = [31, 29 if annee % 4 == 0 and (annee % 100 or annee % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return dt.date(annee, mois_, min(d.day, jours[mois_ - 1])).isoformat()


def envoye_pour_signature(dossier: pathlib.Path, stem: str) -> bool:
    """Vrai si le mandat est parti par mail pour signature électronique (envoi-document, mandats/envois/)."""
    for trace in (dossier / "envois").glob(f"{stem}-*.json") if (dossier / "envois").is_dir() else []:
        try:
            if json.loads(trace.read_text("utf-8")).get("envoye"):
                return True
        except (OSError, ValueError):
            continue
    return False


def lire_mandats(workspace: pathlib.Path) -> list[dict]:
    """Toutes les fiches mandat du dossier, avec leurs chiffres. Ne modifie rien."""
    dossier = workspace / "mandats"
    reglages = None
    if _mandat:
        try:
            reglages = _mandat.charger_reglages()
        except Exception:
            reglages = None
    mandats = []
    for chemin in sorted(dossier.glob("*.json")) if dossier.is_dir() else []:
        try:
            fiche = lire_json(chemin)
        except (OSError, ValueError):
            continue
        if fiche.get("type_fiche") != "mandat":
            continue
        b, f = fiche.get("bien") or {}, fiche.get("feature") or {}
        numero = valeur(f, "numero_mandat")
        valide = isinstance(numero, int) and valeur(f, "statut_mandat") == "valide"
        calcul = _mandat.calculer(fiche, reglages) if _mandat and reglages else {}
        honoraires = calcul.get("honoraires_ttc_eur", valeur(f, "honoraires_ttc_eur"))
        pdf = dossier / f"mandat-{numero:04d}.pdf" if valide else None
        mandats.append({
            "fiche": chemin.name, "numero": numero if valide else None, "valide": valide,
            "valide_le": valeur(f, "valide_le") if valide else None,
            "statut": "Validé" if valide else {"brouillon": "Brouillon", "a_completer": "À compléter",
                                              "complete": "Complet, à valider"}.get(fiche.get("statut_saisie"), "Brouillon"),
            "proprietaires": proprietaires(fiche),
            "noms": [normaliser(valeur(p, "nom", "")) for p in fiche.get("proprietaires") or []],
            "type_bien": valeur(b, "type_bien"), "pieces": valeur(b, "pieces"),
            "surface": valeur(b, "surface_habitable_m2"),
            "adresse": ", ".join(x for x in (valeur(b, "voie"), " ".join(
                x for x in (valeur(b, "code_postal"), valeur(b, "ville")) if x)) if x),
            "ville": valeur(b, "ville", ""),
            "complement": valeur(f, "complement_adresse"),
            "prix": valeur(b, "prix_vente_eur"), "honoraires": honoraires,
            "charge": valeur(f, "honoraires_charge", "vendeur"),
            "net_vendeur": calcul.get("net_vendeur_eur"),
            "duree": valeur(f, "duree_initiale_mois"),
            "echeance": echeance(valeur(f, "valide_le") if valide else None, valeur(f, "duree_initiale_mois")),
            "dpe": valeur(b, "dpe"),
            "signature": envoye_pour_signature(dossier, chemin.stem),
            "pdf": f"mandats/{pdf.name}" if pdf and pdf.is_file() else None,
        })
    return mandats


def _info(etiquette: str, v, detail: str = "") -> str:
    if v in (None, ""):
        return (f'<div class="info"><div class="etiquette">{e(etiquette)}</div>'
                f'<div class="valeur manque">à compléter</div></div>')
    sous = f"<small>{e(detail)}</small>" if detail else ""
    return f'<div class="info"><div class="etiquette">{e(etiquette)}</div><div class="valeur">{e(v)}{sous}</div></div>'


def photos_de_la_liste(mandats: list[dict]) -> dict[str, str]:
    """Une photo par mandat, sans doublon dans la liste quand il y a assez de photos du type.

    Le premier choix est celui de la carte du mandat et de la couverture de son PDF (même
    calcul que gabarit_carte.photo_illustration, clé = nom de la fiche). Si la photo est déjà
    prise par un mandat plus ancien, on passe à la suivante du même type.
    """
    prises, choix = set(), {}
    # Les plus anciens choisissent d'abord : ils gardent la photo de leur carte et de leur PDF.
    for m in sorted(mandats, key=lambda m: (m["numero"] is None, m["numero"] or 0, m["fiche"])):
        nom = {"local_commercial": "immeuble", "autre": "maison"}.get(m["type_bien"] or "", m["type_bien"] or "")
        photos = sorted(x for x in gabarit_carte.PHOTOS_TYPES.glob(f"{nom}-*.jpg")
                        if x.stem not in gabarit_carte.PHOTOS_SOUS_TYPES) if nom else []
        if not photos:
            continue
        depart = int(hashlib.sha1(m["fiche"].encode("utf-8")).hexdigest(), 16) % len(photos)
        ordre = photos[depart:] + photos[:depart]
        retenue = next((x for x in ordre if x not in prises), ordre[0])
        prises.add(retenue)
        choix[m["fiche"]] = "data:image/jpeg;base64," + base64.b64encode(retenue.read_bytes()).decode("ascii")
    return choix


def _tuile(m: dict, photo: str | None = None) -> str:
    faits = " · ".join(x for x in (TYPES.get(m["type_bien"], ""),
                                   f"{m['pieces']} pièces" if m["pieces"] else "",
                                   f"{m['surface']:g} m²" if m["surface"] else "") if x)
    image = (f'<img src="{photo}" alt="" loading="lazy">' if photo
             else f'<span class="picto">{picto(m["type_bien"])}</span>')
    num = f'<span class="num">n° {m["numero"]}</span>' if m["valide"] else ""
    if not m["valide"]:
        badge = f'<span class="statut attente">{e(m["statut"])}</span>'
    elif m["signature"]:
        badge = '<span class="statut attente">En attente de signature</span>'
    else:
        badge = '<span class="statut ok">Actif</span>'
    pdf = (f'<button class="bouton" data-jarvis-document="{e(m["pdf"])}">Voir le PDF du mandat</button>'
           if m["pdf"] else '<span class="sous">PDF disponible après la validation</span>')
    charge = {"vendeur": "charge vendeur", "acquereur": "charge acquéreur"}.get(m["charge"], "")
    dates = ""
    if m["valide"]:
        dates = (_info("Validé le", date_longue(m["valide_le"]))
                 + _info("Échéance", date_longue(m["echeance"]) if m["echeance"] else None,
                         f"{m['duree']} mois" if m["duree"] else ""))
    return (f'<li class="mandat{"" if m["valide"] else " brouillon"}">'
            f'<div class="photo">{image}{num}{badge_dpe(m["dpe"])}</div><div class="corps">'
            f'<div class="haut"><span class="qui">{e(m["proprietaires"])}</span>{badge}</div>'
            f'<div class="prix-ligne"><span class="gros">{e(euros(m["prix"])) if m["prix"] else "Prix à compléter"}</span></div>'
            f'<div class="adresse">{e(m["adresse"] or m["ville"] or "Adresse à compléter")}</div>'
            f'<div class="faits">{e(faits)}{(" · " + e(m["complement"])) if m["complement"] else ""}</div>'
            f'<div class="chiffres">'
            f'{_info("Honoraires TTC", euros(m["honoraires"]) if m["honoraires"] is not None else None, charge)}'
            f'{_info("Net vendeur", euros(m["net_vendeur"]) if m["net_vendeur"] is not None else None)}'
            f'{dates}</div>'
            f'<div class="pdf">{pdf}</div></div></li>')


def carte(titre: str, sous: str, mandats: list[dict]) -> str:
    corps = (f'<header class="entete"><div><div class="kicker">Mandats</div><h1>{e(titre)}</h1>'
             f'<div class="sous">{e(sous)}</div></div></header>')
    valides = [m for m in mandats if m["valide"]]
    photos = photos_de_la_liste(mandats)
    if len(mandats) > 1:
        total = sum(m["prix"] or 0 for m in valides)
        honoraires = sum(m["honoraires"] or 0 for m in valides)
        corps += ('<div class="resume">'
                  f'<div class="boite"><div class="etiquette">Mandats</div><div class="valeur">{len(mandats)}</div></div>'
                  f'<div class="boite"><div class="etiquette">En portefeuille</div><div class="valeur">{e(euros(total))}</div></div>'
                  f'<div class="boite"><div class="etiquette">Honoraires attendus</div><div class="valeur">{e(euros(honoraires))}</div></div>'
                  '</div>')
    corps += (f"<ol class=\"mandats\">{''.join(_tuile(m, photos.get(m['fiche'])) for m in mandats)}</ol>" if mandats
              else '<p class="vide">Aucun mandat à afficher.</p>')
    corps += '<footer><span>Lecture seule, les mandats ne sont jamais modifiés ici</span></footer>'
    return page(f"Mandats · {titre}", corps, STYLE, boutons=any(m["pdf"] for m in mandats))


def oral(m: dict) -> str:
    qui = m["proprietaires"].replace("M. et Mme", "monsieur et madame").replace("M. ", "monsieur ").replace("Mme ", "madame ")
    bien = {"appartement": "un appartement", "maison": "une maison"}.get(m["type_bien"], "un bien")
    if m["pieces"]:
        bien += f" de {m['pieces']} pièces"
    prix = f", à {euros_oral(m['prix'])}" if m["prix"] else ""
    if m["valide"]:
        quand = "aujourd'hui" if m["valide_le"] == dt.date.today().isoformat() else f"le {date_longue(m['valide_le'])}"
        return f"le mandat numéro {m['numero']} de {qui}, {bien} à {m['ville']}{prix}, validé {quand}"
    return f"le mandat de {qui}, {bien} à {m['ville']}{prix}, encore en {m['statut'].lower()}"


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    choix = parser.add_mutually_exclusive_group(required=True)
    choix.add_argument("--jour", action="store_true", help="les mandats validés aujourd'hui")
    choix.add_argument("--nom", help="nom d'un propriétaire")
    choix.add_argument("--numero", type=int)
    choix.add_argument("--tous", action="store_true")
    choix.add_argument("--actifs", action="store_true", help="les mandats validés dont la durée initiale court encore")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = parser.parse_args()
    workspace = pathlib.Path(args.workspace).resolve()
    tous = lire_mandats(workspace)
    aujourd_hui = dt.date.today().isoformat()

    if args.jour:
        trouves = [m for m in tous if m["valide"] and m["valide_le"] == aujourd_hui]
        titre, sous = "Mandats du jour", f"Validés le {date_longue(aujourd_hui)}"
    elif args.nom:
        cible = normaliser(args.nom)
        trouves = [m for m in tous if any(cible and (cible == n or cible in n.split()) for n in m["noms"])]
        trouves.sort(key=lambda m: (not m["valide"], -(m["numero"] or 0)))
        titre, sous = f"Mandats au nom de {args.nom.strip().title()}", f"{len(trouves)} trouvé{'s' if len(trouves) > 1 else ''}"
    elif args.numero:
        trouves = [m for m in tous if m["numero"] == args.numero]
        titre, sous = f"Mandat n° {args.numero}", ""
    elif args.actifs:
        trouves = sorted((m for m in tous if m["valide"] and (m["echeance"] or "9999") > aujourd_hui),
                         key=lambda m: -(m["numero"] or 0))
        total = sum(m["prix"] or 0 for m in trouves)
        titre = "Mandats actifs"
        sous = (f"{len(trouves)} mandat{'s' if len(trouves) > 1 else ''} en cours · {euros(total)} en portefeuille"
                if trouves else "Aucun mandat en cours")
    else:
        trouves = sorted(tous, key=lambda m: (not m["valide"], -(m["numero"] or 0)))
        titre, sous = "Tous les mandats", f"{sum(m['valide'] for m in tous)} validés sur {len(tous)}"

    chemin = workspace / "lecture_mandats" / "cartes" / "mandats.html"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(carte(titre, sous, trouves), "utf-8")

    if args.actifs and trouves:
        nb = {1: "Un", 2: "Deux", 3: "Trois", 4: "Quatre", 5: "Cinq", 6: "Six"}.get(len(trouves), str(len(trouves)))
        attente = sum(m["signature"] for m in trouves)
        parle = (f"{nb} mandat{'s' if len(trouves) > 1 else ''} actif{'s' if len(trouves) > 1 else ''}, "
                 f"pour {euros_oral(sum(m['prix'] or 0 for m in trouves))} en portefeuille"
                 + (f", dont {({1: 'un', 2: 'deux', 3: 'trois', 4: 'quatre'}).get(attente, attente)} en attente de signature"
                    if attente else "") + ". Le détail est à l'écran.")
    elif args.actifs:
        parle = "Aucun mandat n'est actif en ce moment."
    elif not trouves:
        parle = {True: "Aucun mandat n'a été validé aujourd'hui."}.get(args.jour, "Je ne trouve pas ce mandat.")
    elif len(trouves) == 1:
        parle = oral(trouves[0])[0].upper() + oral(trouves[0])[1:] + ". Le détail est à l'écran."
    else:
        nb = {2: "Deux", 3: "Trois", 4: "Quatre", 5: "Cinq"}.get(len(trouves), str(len(trouves)))
        parle = f"{nb} mandats, " + ", et ".join(oral(m) for m in trouves[:3]) + ". Le détail est à l'écran."
    # Les mandats validés (fiche et PDF d'Amine) rejoignent le dossier de l'agence et la mémoire.
    faits = [(f"mandats/{m['fiche']}", f"{m['proprietaires']} : mandat n° {m['numero']} validé le "
              f"{date_longue(m['valide_le'])}, {m['adresse'] or m['ville']}"
              f"{', ' + euros(m['prix']) if m['prix'] else ''}") for m in tous if m["valide"]]
    repondre({"success": True, "resume_oral": parle, "carte": chemin.relative_to(workspace).as_posix(),
              "mandats": [{k: m[k] for k in ("numero", "fiche", "statut", "valide_le", "prix", "honoraires", "pdf")}
                          for m in trouves],
              "agence": agence.apres(workspace, faits)})


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"success": False, "erreur": f"{exc.__class__.__name__} : {exc}"}, ensure_ascii=False))
        sys.exit(1)
