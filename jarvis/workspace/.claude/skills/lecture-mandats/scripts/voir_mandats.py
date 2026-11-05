#!/usr/bin/env python3
"""Affiche les mandats à l'écran, en lecture seule.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --jour
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --nom Morel
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --numero 3
    python .claude/skills/lecture-mandats/scripts/voir_mandats.py --tous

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
from gabarit_carte import e, page  # noqa: E402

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

# À reprendre par Daniel : mise en page propre à la carte mandat.
STYLE = """
ol { list-style: none; display: grid; gap: var(--esp-5); }
li.mandat { display: grid; grid-template-columns: 148px 1fr; border: 1px solid var(--filet); border-radius: var(--rayon);
            overflow: hidden; background: var(--verre), var(--panel); box-shadow: var(--ombre); }
li.mandat.brouillon { background: rgba(255,255,255,.012); border-style: dashed; border-color: var(--filet-fort); box-shadow: none; }
.numero { display: grid; place-items: center; align-content: center; gap: var(--esp-2); padding: var(--esp-5) var(--esp-3);
          border-right: 1px solid var(--filet);
          background: radial-gradient(circle at 50% 35%, rgba(57,217,138,.16), transparent 70%), rgba(255,255,255,.015); }
.brouillon .numero { background: radial-gradient(circle at 50% 35%, rgba(255,200,87,.12), transparent 70%); }
.numero .n { font-size: 46px; font-weight: 700; color: var(--blanc); line-height: 1; letter-spacing: -.02em;
             text-shadow: 0 0 24px rgba(57,217,138,.35); }
.brouillon .numero .n { color: var(--warn); font-size: var(--fs-base); text-align: center; }
.numero .l { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .2em; }
.corps { display: grid; gap: var(--esp-2); min-width: 0; padding: var(--esp-5) var(--esp-6) var(--esp-5) var(--esp-5); }
.haut { display: flex; gap: var(--esp-3); align-items: center; justify-content: space-between; flex-wrap: wrap; }
.haut .sous { margin: 0; }
.prix-ligne { margin-top: var(--esp-2); }
.adresse { font-size: var(--fs-titre-bien); font-weight: 600; color: var(--blanc); }
.faits { color: var(--dim); font-size: var(--fs-petit); }
.chiffres { margin-top: var(--esp-4); padding-top: var(--esp-4); border-top: 1px solid var(--filet); }
.info .valeur small { display: block; font-size: var(--fs-mini); color: var(--dim); font-weight: 400; }
.pdf { margin-top: var(--esp-3); }
@media (max-width: 560px) { li.mandat { grid-template-columns: 1fr; }
  .numero { padding: var(--esp-3) var(--esp-4); grid-auto-flow: column; justify-content: start; border-right: 0;
            border-bottom: 1px solid var(--filet); }
  .numero { gap: var(--esp-3); align-items: baseline; }
  .numero .n { font-size: 30px; }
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
            "pdf": f"mandats/{pdf.name}" if pdf and pdf.is_file() else None,
        })
    return mandats


def _info(etiquette: str, v, detail: str = "") -> str:
    if v in (None, ""):
        return (f'<div class="info"><div class="etiquette">{e(etiquette)}</div>'
                f'<div class="valeur manque">à compléter</div></div>')
    sous = f"<small>{e(detail)}</small>" if detail else ""
    return f'<div class="info"><div class="etiquette">{e(etiquette)}</div><div class="valeur">{e(v)}{sous}</div></div>'


def _tuile(m: dict) -> str:
    faits = " · ".join(x for x in (TYPES.get(m["type_bien"], ""),
                                   f"{m['pieces']} pièces" if m["pieces"] else "",
                                   f"{m['surface']:g} m²" if m["surface"] else "") if x)
    numero = (f'<div class="numero"><span class="l">Mandat</span><span class="n">n° {m["numero"]}</span></div>'
              if m["valide"] else f'<div class="numero"><span class="n">{e(m["statut"])}</span></div>')
    pdf = (f'<button class="bouton" data-jarvis-document="{e(m["pdf"])}">Voir le PDF du mandat</button>'
           if m["pdf"] else '<span class="sous">PDF disponible après la validation</span>')
    badge = (f'<span class="statut ok">Validé le {e(date_longue(m["valide_le"]))}</span>' if m["valide"]
             else f'<span class="statut attente">{e(m["statut"])}</span>')
    duree = f"{m['duree']} mois" if m["duree"] else None
    charge = {"vendeur": "à la charge du vendeur", "acquereur": "à la charge de l'acquéreur"}.get(m["charge"], "")
    return (f'<li class="mandat{"" if m["valide"] else " brouillon"}">{numero}<div class="corps">'
            f'<div class="haut"><span class="sous">{e(m["proprietaires"])}</span>{badge}</div>'
            f'<div class="prix-ligne"><span class="gros">{e(euros(m["prix"])) if m["prix"] else "Prix à compléter"}</span></div>'
            f'<div class="adresse">{e(m["adresse"] or m["ville"] or "Adresse à compléter")}</div>'
            f'<div class="faits">{e(faits)}{(" · " + e(m["complement"])) if m["complement"] else ""}</div>'
            f'<div class="grille chiffres">'
            f'{_info("Honoraires TTC", euros(m["honoraires"]) if m["honoraires"] is not None else None, charge)}'
            f'{_info("Net vendeur", euros(m["net_vendeur"]) if m["net_vendeur"] is not None else None)}'
            f'{_info("Durée", duree)}'
            f'</div><div class="pdf">{pdf}</div></div></li>')


def carte(titre: str, sous: str, mandats: list[dict]) -> str:
    corps = (f'<header class="entete"><div><div class="kicker">Mandats</div><h1>{e(titre)}</h1>'
             f'<div class="sous">{e(sous)}</div></div></header>')
    corps += (f"<ol>{''.join(_tuile(m) for m in mandats)}</ol>" if mandats
              else '<p class="vide">Aucun mandat à afficher.</p>')
    corps += ('<footer><span>Lecture seule, les mandats ne sont jamais modifiés ici</span>'
              '<span>Données fictives de démonstration</span></footer>')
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
    else:
        trouves = sorted(tous, key=lambda m: (not m["valide"], -(m["numero"] or 0)))
        titre, sous = "Tous les mandats", f"{sum(m['valide'] for m in tous)} validés sur {len(tous)}"

    chemin = workspace / "lecture_mandats" / "cartes" / "mandats.html"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(carte(titre, sous, trouves), "utf-8")

    if not trouves:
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
