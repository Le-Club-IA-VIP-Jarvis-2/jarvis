"""Carte du mandat à l'écran, et contrôle de la ville par son code postal. Proposition de Cindy pour Amine.

Appelée par mandat.py après `apercu` et après `valider`, sans commande de plus :
la carte se met à jour à chaque phrase dictée, sans faire attendre l'agent.
Elle s'écrit dans lecture_mandats/cartes/mandat-<fiche>.html, que le socle affiche tout seul
(main.py, cartes_modifiees). Elle montre le bien avec une photo d'illustration
du même type, le prix, les honoraires, le net vendeur, les alertes et les
champs qui manquent encore. Une fois le mandat validé, elle donne son numéro
et ouvre le PDF.

Rien ici ne doit faire échouer le mandat : en cas de problème, pas de carte,
et le mandat continue comme avant.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parents[1] / "acquereur" / "scripts"))

from gabarit_carte import badge_dpe, dpe_vertical, e, page, photo_illustration, picto  # noqa: E402

LIBELLES = {
    "proprietaires": "Propriétaires", "civilite": "Civilité", "nom": "Nom", "prenom": "Prénoms",
    "telephone": "Téléphone", "email": "E-mail", "adresse_personnelle": "Adresse du propriétaire",
    "date_naissance": "Date de naissance", "lieu_naissance": "Lieu de naissance",
    "situation": "Situation familiale", "regime_matrimonial": "Régime matrimonial",
    "voie": "Adresse du bien", "code_postal": "Code postal", "ville": "Ville", "type_bien": "Type de bien",
    "complement_adresse": "Bâtiment et porte", "copropriete": "Copropriété", "lots": "Lots",
    "numero": "Numéro de lot", "surface_privative_m2": "Surface Carrez",
    "prix_vente_eur": "Prix de vente", "honoraires_ttc_eur": "Honoraires",
}
TYPES = {"appartement": "Appartement", "maison": "Maison"}
CHARGE = {"vendeur": "à la charge du vendeur", "acquereur": "à la charge de l'acquéreur"}

STYLE = """
.bien-dpe { display: grid; grid-template-columns: minmax(0, 1fr) 210px; gap: var(--esp-5); align-items: start; }
@media (max-width: 640px) { .bien-dpe { grid-template-columns: 1fr; } }
.photo-bien { position: relative; margin-bottom: var(--esp-5); border-radius: var(--rayon); overflow: hidden;
              border: 1px solid var(--filet); aspect-ratio: 16 / 7; background: var(--panel2); }
.photo-bien img { display: block; width: 100%; height: 100%; object-fit: cover; }
.photo-bien figcaption { position: absolute; left: var(--esp-3); bottom: var(--esp-3); font-size: var(--fs-mini);
                         color: var(--texte-doux); background: rgba(5,7,13,.72); padding: 3px 10px;
                         border-radius: var(--rayon-pastille); }
.visuel-bien { display: grid; grid-template-columns: 76px 1fr; gap: var(--esp-4); align-items: center; }
.visuel-bien .picto { width: 76px; height: 76px; border-radius: var(--rayon); }
.montants { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--esp-5); }
.montants .etiquette { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .16em;
                       margin-bottom: var(--esp-2); }
.montants .moyen { font-size: var(--fs-prix-petit); font-weight: 650; color: var(--blanc); white-space: nowrap; }
.montants small { display: block; font-size: var(--fs-mini); color: var(--dim); margin-top: 2px; }
.numero { font-size: var(--fs-prix); font-weight: 700; color: var(--ok); }
@media (max-width: 560px) { .photo-bien { aspect-ratio: 3 / 2; } }
"""


def _valeur(bloc: dict | None, cle: str):
    champ = (bloc or {}).get(cle)
    if isinstance(champ, dict) and champ.get("etat") == "renseigne":
        return champ.get("valeur")
    return None


def _euros(montant) -> str | None:
    if not isinstance(montant, (int, float)) or isinstance(montant, bool):
        return None
    return f"{round(montant):,}".replace(",", " ") + " €"


def _libelle(chemin: str) -> str:
    cle = re.sub(r"\[\d*\]", "", chemin).split(".")[-1]
    return LIBELLES.get(cle, cle)


def carte_html(fiche: dict, nom_fiche: str, resultat: dict, pdf: str | None) -> str:
    b, f = fiche.get("bien") or {}, fiche.get("feature") or {}
    proprietaires = fiche.get("proprietaires") or []
    titre = _valeur(b, "voie") or "Adresse à dicter"
    lieu = " ".join(str(x) for x in (_valeur(b, "code_postal"), _valeur(b, "ville")) if x)
    complement = _valeur(f, "complement_adresse")
    qui = " et ".join(
        " ".join(str(x) for x in ({"monsieur": "M.", "madame": "Mme"}.get(_valeur(p, "civilite"), ""),
                                  _valeur(p, "prenom"), _valeur(p, "nom")) if x)
        for p in proprietaires if _valeur(p, "nom"))
    numero = resultat.get("numero_mandat")
    if numero:
        statut = f'<span class="statut ok">Validé · n° {e(numero)}</span>'
    else:
        statut = '<span class="statut attente">Brouillon en cours</span>'

    type_bien = _valeur(b, "type_bien")
    photo = photo_illustration(type_bien, nom_fiche)
    photo_html = (f'<figure class="photo-bien"><img src="{photo}" alt="Photo d&#x27;illustration du bien">'
                  f'<figcaption>Photo d&#x27;illustration</figcaption>{badge_dpe(_valeur(b, "dpe"))}</figure>'
                  if photo else "")

    prix = _euros(_valeur(b, "prix_vente_eur"))
    honoraires = _euros(resultat.get("honoraires_ttc_eur") or _valeur(f, "honoraires_ttc_eur"))
    net = _euros(resultat.get("net_vendeur_eur"))
    charge = CHARGE.get(_valeur(f, "honoraires_charge"), "")
    montants = (
        f'<div><div class="etiquette">Prix de vente</div><div class="gros">{e(prix or "À dicter")}</div></div>'
        f'<div><div class="etiquette">Honoraires TTC</div><div class="moyen">{e(honoraires or "À dicter")}</div>'
        f'{"<small>" + e(charge) + "</small>" if charge else ""}</div>'
        f'<div><div class="etiquette">Net vendeur</div><div class="moyen">{e(net or "À calculer")}</div></div>')

    alertes = "".join(f'<span class="pastille alerte">{e(a)}</span>' for a in resultat.get("alertes") or [])
    manquants = list(dict.fromkeys(_libelle(c) for c in resultat.get("manquants") or []))
    inconnus = list(dict.fromkeys(_libelle(c) for c in resultat.get("inconnus") or []))
    pastilles = "".join(f'<span class="pastille manque">{e(x)}</span>' for x in manquants)
    pastilles += "".join(f'<span class="pastille alerte">{e(x)} : inconnu</span>' for x in inconnus)

    infos = [("Type", TYPES.get(type_bien, type_bien)), ("Propriétaire" + ("s" if len(proprietaires) > 1 else ""), qui),
             ("Bâtiment et porte", complement), ("Durée", f"{_valeur(f, 'duree_initiale_mois')} mois"
                                                 if _valeur(f, "duree_initiale_mois") else None)]
    grille = "".join(f'<div class="info"><div class="etiquette">{e(k)}</div><div class="valeur">{e(v)}</div></div>'
                     for k, v in infos if v)
    bouton_pdf = (f'<div class="actions"><button class="bouton principal" data-jarvis-document="{e(pdf)}">'
                  f'{"Voir le brouillon PDF" if resultat.get("pdf_brouillon") else "Voir le mandat en PDF"}</button></div>' if pdf else "")

    dpe = dpe_vertical(_valeur(b, "dpe"))
    corps = f"""<header class="entete">
  <div class="visuel-bien"><span class="picto">{picto(type_bien)}</span>
  <div><div class="kicker">Mandat simple de vente</div><h1>{e(titre)}</h1>
  <div class="sous">{e(lieu or "Ville à dicter")}{" · " + e(qui) if qui else ""}</div></div></div>
  {statut}
</header>
{photo_html}
<section class="boite"><div class="montants">{montants}</div></section>
{f'<h2>À vérifier</h2><div class="pastilles">{alertes}</div>' if alertes else ""}
{f'<h2>Le mandat</h2><div class="bien-dpe"><div class="grille">{grille}</div>{dpe}</div>' if grille and dpe else f'<h2>Le mandat</h2><div class="grille">{grille}</div>' if grille else ""}
<h2>Champs obligatoires</h2>
{f'<div class="pastilles">{pastilles}</div>' if pastilles else '<p class="sous">Tous les champs obligatoires sont dictés.</p>'}
{bouton_pdf}
<footer><span>fiche {e(nom_fiche)}</span></footer>"""
    return page(f"Mandat · {titre}", corps, STYLE, boutons=bool(pdf))


def dossier_cartes(dossier_mandats: Path) -> Path:
    """lecture_mandats/cartes/, à côté de mandats/ : mandats/ ne reçoit que les fiches,
    le registre, les brouillons et les PDF (les tests du mandat le vérifient)."""
    return dossier_mandats.parent / "lecture_mandats" / "cartes"


def ecrire_carte(fiche_path: Path, resultat: dict) -> None:
    """Écrit mandats/cartes/<fiche>.html. Ne lève jamais d'exception."""
    try:
        fiche = json.loads(fiche_path.read_text("utf-8"))
        numero = resultat.get("numero_mandat")
        pdf = f"mandats/mandat-{numero:04d}.pdf" if isinstance(numero, int) else resultat.get("pdf_brouillon")
        if pdf and not (fiche_path.parent / Path(pdf).name).is_file():
            pdf = None
        cible = dossier_cartes(fiche_path.parent) / f"mandat-{fiche_path.stem}.html"
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(carte_html(fiche, fiche_path.name, resultat, pdf), "utf-8")
    except Exception:  # la carte est un plus : elle ne bloque jamais le mandat
        pass


# --- Ville et code postal ------------------------------------------------------
#
# Une ville mal transcrite (« Blotsheim » au lieu de « Blotzheim ») passait
# jusqu'au mandat validé, qui ne se corrige plus. On compare la ville au code
# postal grâce à l'API publique des communes (geo.api.gouv.fr). Seul le code
# postal est envoyé. Sans réseau, rien n'est signalé. Les réponses sont gardées
# dans mandats/.communes.json pour ne demander qu'une fois par code postal.
# JARVIS_VERIF_COMMUNES=false coupe le contrôle (tests hors ligne).

def _normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", sans_accents.lower().replace("saint", "st"))


def communes_du_code(code_postal: str, dossier: Path) -> list[str] | None:
    cache_path = dossier_cartes(dossier).parent / ".communes.json"
    try:
        cache = json.loads(cache_path.read_text("utf-8"))
    except (OSError, ValueError):
        cache = {}
    if code_postal in cache:
        return cache[code_postal]
    url = "https://geo.api.gouv.fr/communes?" + urllib.parse.urlencode({"codePostal": code_postal, "fields": "nom"})
    try:
        with urllib.request.urlopen(url, timeout=2) as reponse:
            noms = [c["nom"] for c in json.load(reponse)]
    except Exception:
        return None
    cache[code_postal] = noms
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), "utf-8")
    except OSError:
        pass
    return noms


def alerte_commune(fiche: dict, dossier: Path) -> str | None:
    """Une phrase si la ville ne correspond pas au code postal, sinon None."""
    if os.environ.get("JARVIS_VERIF_COMMUNES", "true").lower() == "false":
        return None
    b = fiche.get("bien") or {}
    code, ville = _valeur(b, "code_postal"), _valeur(b, "ville")
    if not code or not ville or not re.fullmatch(r"\d{5}", str(code)):
        return None
    noms = communes_du_code(str(code), dossier)
    if not noms:  # pas de réseau, ou code postal inconnu de l'API : on ne dit rien
        return None
    if _normaliser(str(ville)) in {_normaliser(n) for n in noms}:
        return None
    return (f"La ville « {ville} » ne correspond pas au code postal {code}. "
            f"Communes de ce code postal : {', '.join(noms[:4])}.")
