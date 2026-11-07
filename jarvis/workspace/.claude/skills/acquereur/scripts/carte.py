"""Carte d'affichage de la feature Acquéreurs, et corps du mail de sélection.

La carte est une page HTML autonome, sans script ni ressource externe : elle
s'ouvre seule dans un navigateur, et l'interface de Jarvis peut l'afficher dans
un cadre isolé (iframe sandbox). Elle montre la fiche de l'acquéreur, les biens
qui correspondent, les pistes proches et l'état de l'envoi.

Les textes visibles n'ont ni tiret long ni point-virgule (règle de l'équipe).
"""

from __future__ import annotations

import base64
import pathlib

from commun import euros, valeur
from gabarit_carte import DPE_COULEURS, badge_dpe, badge_origine, e, page, photo_illustration, picto
from rapprochement import resume_criteres

# À reprendre par Daniel : les variables communes sont dans gabarit_carte.VARIABLES.
# Ci-dessous, la mise en page propre à la carte acquéreur.
STYLE = """
.criteres { margin-top: var(--esp-1); }
ol { list-style: none; display: grid; gap: var(--esp-5);
     grid-template-columns: repeat(auto-fill, minmax(min(100%, var(--colonne-min)), 1fr)); }
li.bien { display: flex; flex-direction: column; border: 1px solid var(--filet); border-radius: var(--rayon);
          overflow: hidden; background: var(--verre), var(--panel); box-shadow: var(--ombre);
          transition: border-color .25s, transform .25s var(--courbe); }
li.bien:hover { border-color: var(--accent-bord); }
li.bien.proche { background: rgba(255,255,255,.012); border-style: dashed; border-color: var(--filet-fort); box-shadow: none; }
/* Photo en 16/9, cadrée en haut : la bande de légende des illustrations reste hors cadre. */
.visuel { position: relative; aspect-ratio: var(--photo-ratio); background: var(--panel2); }
.visuel img, .visuel .picto { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;
                              object-position: 50% 0; border: 0; border-radius: 0; display: grid; }
.visuel::after { content: ""; position: absolute; inset: auto 0 0 0; height: 45%;
                 background: linear-gradient(180deg, transparent, rgba(5,7,13,.55)); pointer-events: none; }
.proche .visuel img { filter: saturate(.75) brightness(.9); }
.rang { position: absolute; z-index: 1; top: var(--esp-3); left: var(--esp-3); min-width: 34px; height: 34px; padding: 0 8px;
        border-radius: var(--rayon-pastille); display: grid; place-items: center; font-weight: 700;
        font-size: var(--fs-petit); background: rgba(5,7,13,.72); backdrop-filter: blur(6px); color: var(--blanc);
        border: 1px solid rgba(255,255,255,.16); }
.proche .rang { color: var(--accent2); }
.visuel .badge { position: absolute; z-index: 1; top: var(--esp-3); right: var(--esp-3); }
.corps { min-width: 0; display: grid; gap: var(--esp-2); padding: var(--esp-4) var(--esp-5) var(--esp-5); }
.prix-ligne { display: flex; align-items: baseline; justify-content: space-between; gap: var(--esp-3); flex-wrap: wrap; }
.ref { color: var(--faint); font-size: var(--fs-mini); letter-spacing: .04em; }
.titre-bien { font-size: var(--fs-titre-bien); font-weight: 600; color: var(--blanc); line-height: 1.3; }
.lieu { font-size: var(--fs-petit); color: var(--texte-doux); }
.lieu .quartier { color: var(--dim); }
.faits { color: var(--dim); font-size: var(--fs-petit); }
.faits b { color: var(--text); font-weight: 600; }
.corps .pastilles { margin-top: var(--esp-2); }
.raison { font-size: var(--fs-petit); color: var(--err); background: rgba(255,107,107,.06);
          border: 1px solid var(--err-bord); border-radius: var(--rayon-petit); padding: 6px 10px; }
.raison b { color: var(--blanc); font-weight: 600; }
.dvf { display: block; font-size: var(--fs-mini); color: var(--texte-doux); margin-top: var(--esp-2);
       padding-top: var(--esp-3); border-top: 1px solid var(--filet); line-height: 1.5; }
.dvf b { color: var(--blanc); font-weight: 600; }
.dvf small { display: block; font-size: 11.5px; color: var(--faint); margin-top: 2px; }
.avert { color: var(--warn); font-size: var(--fs-petit); margin-top: var(--esp-4); }
/* L'acquéreur en une ligne compacte : le carrousel des biens prend la place. */
.tete { display: grid; gap: var(--esp-2); padding-bottom: var(--esp-3); border-bottom: 1px solid var(--filet); }
.tete-ligne { display: flex; align-items: center; gap: var(--esp-3) var(--esp-5); flex-wrap: wrap; }
.qui { display: flex; align-items: baseline; gap: var(--esp-3); min-width: 0; flex-wrap: wrap; }
.qui .kicker { font-size: 11px; }
@media (max-width: 1100px) { .qui .kicker { display: none; } }
.qui h1 { font-size: 22px; margin: 0; }
.qui .sous { margin: 0; }
.qui .sous .mail { display: none; }
.court { color: var(--dim); font-size: var(--fs-petit); white-space: nowrap; }
.court b { color: var(--blanc); font-weight: 650; }
.tete-ligne .statut { margin-left: auto; font-size: var(--fs-mini); padding: 5px 12px 5px 10px; }
.tete .criteres { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; }
.tete .criteres::-webkit-scrollbar { display: none; }
.tete .pastille { white-space: nowrap; }
.deplier { display: none; }
/* Carrousel horizontal : points d'accroche, sans barre de défilement. */
.rangee-tete { display: flex; align-items: center; gap: var(--esp-3); margin: var(--esp-6) 0 var(--esp-4); }
.rangee-tete h2 { flex: 1; margin: 0; }
.compteur { font-size: var(--fs-petit); color: var(--texte-doux); min-width: 3.5em; text-align: right; }
.fleche { width: 44px; height: 44px; border-radius: 50%; border: 1px solid var(--filet-fort); background: rgba(255,255,255,.03);
          color: var(--blanc); font: 600 20px/1 var(--police); cursor: pointer; display: grid; place-items: center; }
.fleche:hover { border-color: var(--accent-bord); } .fleche:disabled { opacity: .35; cursor: default; }
.fleche:focus-visible, li.bien:focus-visible, .retour:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
ol.carrousel { display: grid; grid-auto-flow: column; grid-auto-columns: calc((100% - 2 * var(--esp-5)) / 3.2);
               grid-template-columns: none; overflow-x: auto; overscroll-behavior-x: contain; scroll-snap-type: x mandatory;
               scroll-behavior: smooth; scrollbar-width: none; padding: 4px 4px var(--esp-3); margin: -4px; }
ol.carrousel::-webkit-scrollbar { display: none; }
ol.carrousel > li { scroll-snap-align: start; }
li.bien { cursor: pointer; }
.voir { font-size: var(--fs-mini); color: var(--accent); margin-top: var(--esp-2); letter-spacing: .04em; }
/* La fiche complète d'un bien, ouverte dans la carte. */
.fiche-bien[hidden], .selection[hidden] { display: none; }
.retour { min-height: 44px; padding: 0 var(--esp-4); border-radius: var(--rayon-pastille); border: 1px solid var(--filet-fort);
          background: rgba(255,255,255,.03); color: var(--blanc); font: 600 var(--fs-petit) var(--police); cursor: pointer;
          margin: var(--esp-5) 0 var(--esp-4); }
.galerie { display: grid; grid-auto-flow: column; grid-auto-columns: 100%; overflow-x: auto; scroll-snap-type: x mandatory;
           scrollbar-width: none; border-radius: var(--rayon); border: 1px solid var(--filet); }
.galerie::-webkit-scrollbar { display: none; }
.galerie img, .galerie .picto { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; object-position: 50% 0;
                                scroll-snap-align: start; display: grid; border: 0; border-radius: 0; }
.fiche-bien .prix-ligne { margin-top: var(--esp-5); }
.fiche-bien h3 { font-size: var(--fs-titre); font-weight: 600; color: var(--blanc); line-height: 1.2; margin-top: var(--esp-2); }
.fiche-bien .grille { margin-top: var(--esp-5); }
.description { margin-top: var(--esp-5); color: var(--texte-doux); font-size: var(--fs-base); line-height: 1.6; max-width: 70ch; }
@media (max-width: 860px) { ol.carrousel { grid-auto-columns: calc((100% - var(--esp-5)) / 2); } }
@media (max-width: 560px) {
  ol.carrousel { grid-auto-columns: 66%; }
  .fleche { display: none; }
  /* Téléphone : l'en-tête replié tient sur une ligne, un toucher sur « Détails » le déplie. */
  .tete { position: sticky; top: 0; z-index: 5; background: var(--bg); margin: calc(var(--esp-4) * -1) calc(var(--esp-4) * -1) 0;
          padding: var(--esp-3) var(--esp-4); }
  .qui .kicker, .qui .sous, .tete-ligne .statut, .tete .criteres { display: none; }
  .tete.ouverte .qui .sous, .tete.ouverte .tete-ligne .statut { display: inline-flex; }
  .tete.ouverte .criteres { display: flex; flex-wrap: wrap; }
  .tete.ouverte .tete-ligne .statut { margin-left: 0; white-space: normal; }
  .qui h1 { font-size: 19px; }
  .tete-ligne { flex-wrap: nowrap; } .qui { flex: 1; } .court { font-size: 12px; }
  .tete.ouverte .tete-ligne { flex-wrap: wrap; }
  .tete.ouverte .qui .sous .mail { display: inline; }
  .deplier { display: inline-flex; align-items: center; margin-left: auto; min-height: 44px; padding: 0 var(--esp-3);
             border-radius: var(--rayon-pastille); border: 1px solid var(--filet-fort); background: none; color: var(--texte-doux);
             font: 600 var(--fs-mini) var(--police); cursor: pointer; }
}
.source { color: var(--faint); font-size: var(--fs-mini); margin-top: var(--esp-5); line-height: 1.6; }
"""


def nom_contact(fiche: dict) -> str:
    contact = fiche.get("contact") or {}
    civ = {"monsieur": "M.", "madame": "Mme", "societe": ""}.get(valeur(contact, "civilite"), "")
    nom = " ".join(x for x in (valeur(contact, "prenom"), valeur(contact, "nom")) if x)
    return " ".join(x for x in (civ, nom) if x) or "Acquéreur sans nom"


def faits(r: dict) -> str:
    """« Appartement · 3 pièces · 68 m² », d'après les champs du bien."""
    nom = {"appartement": "Appartement", "maison": "Maison", "terrain": "Terrain",
           "local_commercial": "Local commercial", "immeuble": "Immeuble"}.get(r.get("type_bien"), "")
    morceaux = [nom] if nom else []
    if r.get("pieces"):
        morceaux.append(f"<b>{e(r['pieces'])} pièce{'s' if r['pieces'] > 1 else ''}</b>")
    if r.get("surface_m2"):
        morceaux.append(f"<b>{e(format(r['surface_m2'], 'g'))} m²</b>")
    return " · ".join(morceaux) or e(r["titre"])


def _dpe(r: dict) -> str | None:
    """La lettre DPE du bien, lue dans ses atouts (« DPE C ») ou dans sa fiche."""
    for t in list(r.get("criteres_ok") or []) + list(r.get("atouts") or []):
        if isinstance(t, str) and t.startswith("DPE ") and len(t) == 5:
            return t[-1]
    return valeur(((r.get("fiche_bien") or {}).get("bien")), "dpe")


def _bien(r: dict) -> str:
    pastilles = [f'<span class="pastille ok">{e(t)}</span>' for t in r["criteres_ok"]]
    pastilles += [f'<span class="pastille">{e(t)}</span>' for t in r["atouts"] if t not in r["criteres_ok"]]
    pastilles += [f'<span class="pastille alerte">{e(t)}</span>' for t in r["alertes"]]
    proche = r["categorie"] == "proche"
    raison = (f'<div class="raison"><b>Écart :</b> {e(", ".join(r["ecarts"]))}</div>'
              if proche and r["ecarts"] else "")
    quartier = f' <span class="quartier">· {e(r["secteur"])}</span>' if r.get("secteur") else ""
    visuel = (f'<img src="{r["photo_data"]}" alt="Photo du bien {e(r["ref"])}">' if r.get("photo_data")
              else f'<span class="picto">{picto(r.get("type_bien"))}</span>')
    # Hiérarchie : le prix, puis le titre du bien, puis le lieu et les détails.
    aria = f"{r['prix']}, {faits_titre(r)}, {r['lieu']}. Voir la fiche du bien"
    return (f'<li class="bien{" proche" if proche else ""}" role="button" tabindex="0" '
            f'data-bien="{e(r["ref"])}" aria-label="{e(aria)}">'
            f'<div class="visuel">{visuel}<span class="rang">{e(r["rang"])}</span>'
            f'{badge_origine(r.get("origine", ""))}{badge_dpe(_dpe(r))}</div>'
            f'<div class="corps">'
            f'<div class="prix-ligne"><span class="gros">{e(r["prix"])}</span><span class="ref">réf. {e(r["ref"])}</span></div>'
            f'<div class="titre-bien">{faits_titre(r)}</div>'
            f'<div class="lieu">{e(r["lieu"])}{quartier}</div>'
            f'{raison}'
            f'<div class="pastilles">{"".join(pastilles)}</div>'
            f'{ligne_dvf(r.get("dvf"))}<div class="voir" aria-hidden="true">Voir le bien →</div></div></li>')


def faits_titre(r: dict) -> str:
    """« Appartement 3 pièces, 66 m² » : le titre du bien, en clair."""
    nom = {"appartement": "Appartement", "maison": "Maison", "terrain": "Terrain",
           "local_commercial": "Local commercial", "immeuble": "Immeuble"}.get(r.get("type_bien"), "")
    morceaux = []
    if r.get("pieces"):
        morceaux.append(f"{r['pieces']} pièce{'s' if r['pieces'] > 1 else ''}")
    debut = " ".join(x for x in (nom, " ".join(morceaux)) if x)
    if r.get("surface_m2"):
        debut = f"{debut}, {format(r['surface_m2'], 'g')} m²" if debut else f"{format(r['surface_m2'], 'g')} m²"
    return e(debut or r["titre"])


def _evolution_courte(pct) -> str:
    """« +9 % sur un an », « stable sur un an », ou rien."""
    if pct is None:
        return ""
    if abs(pct) < 1:
        return "stable sur un an"
    return f"{'+' if pct > 0 else '-'}{round(abs(pct))}\u00a0% sur un an"


def ligne_dvf(d: dict | None) -> str:
    """« 3 170 €/m² · Secteur : 3 170 €/m², +9 % sur un an », puis la source en petit, sur une ligne."""
    if not d:
        return ""
    if d.get("en_cours"):
        return '<span class="dvf">Prix du secteur en cours de calcul</span>'
    prix = f'<b>{e(euros(d["prix_m2"]))}/m²</b> · ' if d.get("prix_m2") else ""
    if d.get("sans_dvf"):
        r = d.get("repere")
        if not r:
            return f'<span class="dvf">{prix}<span class="ecart">Secteur : pas de ventes publiques en Alsace-Moselle</span></span>'
        valeur_repere = (f"{euros(r['valeur'])}/m²" if r["mesure"] == "prix_m2"
                         else f"prix médian {euros(r['valeur'])}")
        evolution = _evolution_courte(r.get("evolution_pct"))
        return (f'<span class="dvf">{prix}Secteur : <b>{e(valeur_repere)}</b>{", " + e(evolution) if evolution else ""}'
                f'<small class="ecart">notaires d&#x27;Alsace-Moselle, {e(r["periode"])}</small></span>')
    t = d.get("tendance") or {}
    evolution = _evolution_courte(t.get("evolution_pct"))
    return (f'<span class="dvf">{prix}Secteur : <b>{e(euros(d["mediane_m2"]))}/m²</b>{", " + e(evolution) if evolution else ""}'
            f'<small class="ecart">ventes publiques, {e(d["periode"])}</small></span>')


def pied_dvf(res: dict) -> str:
    """La source des prix du secteur, une fois, en une ligne."""
    dvfs = [r["dvf"] for r in res["correspondants"] + res["proches"] if r.get("dvf")]
    sources = []
    if any("mediane_m2" in d for d in dvfs):
        sources.append("ventes publiques (DVF)")
    if any(d.get("repere") for d in dvfs):
        sources.append("notaires d'Alsace-Moselle")
    return f'<p class="source">Prix du secteur : {e(" et ".join(sources))}.</p>' if sources else ""


def statut_envoi(fiche: dict) -> tuple[str, str]:
    """(classe, texte) du badge d'état de la sélection."""
    envois = valeur(fiche.get("feature"), "envois", []) or []
    if envois:
        dernier = envois[-1]
        quand = dernier.get("date_lisible", dernier.get("date", ""))
        if dernier.get("envoye") and dernier.get("simule"):
            return "ok", f"Envoyée le {quand}"
        if dernier.get("envoye"):
            return "ok", f"Envoyée en test le {quand}"
        return "ok", f"Enregistrée le {quand}"
    return "attente", "En attente de votre accord"


def photo_en_ligne(workspace: pathlib.Path, nom: str | None) -> str | None:
    """La photo du bien en data URI : la carte n'a le droit de charger aucun fichier."""
    if not nom:
        return None
    f = workspace / "acquereurs" / "stock" / "photos" / pathlib.Path(nom).name
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif",
            ".bmp": "image/bmp"}.get(f.suffix.lower())
    if mime and f.is_file() and f.stat().st_size < 400_000:
        return f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()
    return None


def photo_du_bien(workspace: pathlib.Path, r: dict) -> str | None:
    """Sa photo, ou à défaut une photo d'illustration du même type (un mandat de l'équipe n'a pas de photo).

    La clé est le nom de la fiche du mandat : la carte du mandat montre la même photo.
    """
    cle = r["ref"].removeprefix("mandat-") + ".json" if str(r.get("ref", "")).startswith("mandat-") else str(r.get("ref"))
    return photo_en_ligne(workspace, r.get("photo")) or photo_illustration(r.get("type_bien"), cle)


TYPES_BIEN = {"appartement": "Appartement", "maison": "Maison", "terrain": "Terrain",
              "local_commercial": "Local commercial", "immeuble": "Immeuble", "autre": "Autre bien"}


def _present(bloc, cle) -> str | None:
    """« Oui, balcon de 8 m² », « Non », ou None si la fiche n'en dit rien."""
    v = valeur(bloc, cle)
    if isinstance(v, dict):
        return ("Oui" + (f", {v['detail']}" if v.get("detail") else "")) if v.get("present") else "Non"
    if isinstance(v, bool):
        return "Oui" if v else "Non"
    return None


def _info(etiquette: str, v) -> str:
    if v in (None, ""):
        return ""
    return f'<div class="info"><div class="etiquette">{e(etiquette)}</div><div class="valeur">{e(v)}</div></div>'


def _fiche_bien(r: dict) -> str:
    """La fiche complète d'un bien, cachée tant qu'on ne l'ouvre pas. Seulement ce que dit la fiche du bien."""
    fiche = r.get("fiche_bien") or {}
    b, f = fiche.get("bien") or {}, fiche.get("feature") or {}
    photos = r.get("photos_data") or ([r["photo_data"]] if r.get("photo_data") else [])
    galerie = "".join(f'<img src="{x}" alt="Photo {i + 1} du bien {e(r["ref"])}">' for i, x in enumerate(photos)) \
        or f'<span class="picto">{picto(r.get("type_bien"))}</span>'
    etage, total = valeur(b, "etage"), valeur(b, "etages_total")
    etage_txt = None
    if etage is not None:
        etage_txt = ("Rez-de-chaussée" if etage == 0 else f"{etage}e étage") + (f" sur {total}" if total else "")
        if _present(b, "ascenseur"):
            etage_txt += ", ascenseur" if _present(b, "ascenseur") == "Oui" else ", sans ascenseur"
    chauffage = " ".join(x for x in (valeur(b, "chauffage_mode"), valeur(b, "chauffage_energie")) if x)
    infos = "".join([
        _info("Type", TYPES_BIEN.get(valeur(b, "type_bien"))),
        _info("Pièces", f"{valeur(b, 'pieces')}" + (f", dont {valeur(b, 'chambres')} chambres" if valeur(b, "chambres") else "")
              if valeur(b, "pieces") else None),
        _info("Surface", f"{valeur(b, 'surface_habitable_m2'):g} m²" if valeur(b, "surface_habitable_m2") else None),
        _info("Terrain", f"{valeur(b, 'surface_terrain_m2'):g} m²" if valeur(b, "surface_terrain_m2") else None),
        _info("Extérieur", _present(b, "exterieur")),
        _info("Stationnement", _present(b, "parking")),
        _info("Étage", etage_txt),
        _info("Cave", _present(b, "cave")),
        _info("DPE", valeur(b, "dpe")),
        _info("Exposition", (valeur(b, "exposition") or "").capitalize() or None),
        _info("Année", valeur(b, "annee_construction")),
        _info("Chauffage", chauffage or None),
        _info("Charges", f"{euros(valeur(b, 'charges_annuelles_eur'))} par an" if valeur(b, "charges_annuelles_eur") else None),
    ])
    quartier = f" · {r['secteur']}" if r.get("secteur") else ""
    description = valeur(f, "commentaire")
    m2 = (r.get("dvf") or {}).get("prix_m2")
    return (f'<section class="fiche-bien" id="bien-{e(r["ref"])}" data-bien="{e(r["ref"])}" hidden '
            f'aria-labelledby="titre-{e(r["ref"])}">'
            f'<button class="retour" type="button">← Retour à la sélection</button>'
            f'<div class="galerie">{galerie}</div>'
            f'<div class="prix-ligne"><span class="gros">{e(r["prix"])}</span>'
            f'{badge_origine(r.get("origine", ""))}</div>'
            f'<h3 id="titre-{e(r["ref"])}" tabindex="-1">{faits_titre(r)}</h3>'
            f'<div class="lieu">{e(r["lieu"])}{e(quartier)} · réf. {e(r["ref"])}'
            f'{" · " + e(euros(m2)) + "/m²" if m2 else ""}</div>'
            f'<div class="grille">{infos}</div>'
            f'{f"<p class=description>{e(description)}</p>" if description else ""}'
            f'{ligne_dvf(r.get("dvf"))}</section>')


def _rangee(titre: str, cle: str, biens: list[dict]) -> str:
    """Une rangée de biens qui défile, avec ses flèches et son compteur « 1 / 6 »."""
    n = len(biens)
    return (f'<div class="rangee-tete"><h2 id="t-{cle}">{titre}</h2>'
            f'<span class="compteur" aria-live="polite">1 / {n}</span>'
            f'<button class="fleche prec" type="button" aria-label="Biens précédents">‹</button>'
            f'<button class="fleche suiv" type="button" aria-label="Biens suivants">›</button></div>'
            f'<ol class="carrousel" tabindex="0" aria-labelledby="t-{cle}">{"".join(_bien(r) for r in biens)}</ol>')


# Le seul script de la carte acquéreur : le carrousel et la fiche d'un bien, sans réseau.
# La fiche s'ouvre par l'ancre (#bien-REF) : le retour du navigateur, Échap et le bouton
# « Retour à la sélection » ramènent au carrousel, sur le même bien.
SCRIPT_SELECTION = """<script>
(function () {
  var sel = document.querySelector(".selection"), tete = document.querySelector(".tete");
  var deplier = tete.querySelector(".deplier");
  deplier.onclick = function () {
    var ouverte = tete.classList.toggle("ouverte");
    deplier.setAttribute("aria-expanded", String(ouverte)); deplier.textContent = ouverte ? "Replier" : "Détails";
  };
  function rangee(ol) {
    var tete = ol.previousElementSibling, items = ol.children;
    function maj() {
      var pas = items.length > 1 ? items[1].offsetLeft - items[0].offsetLeft : 1;
      var i = Math.min(items.length, Math.round(ol.scrollLeft / pas) + 1);
      tete.querySelector(".compteur").textContent = i + " / " + items.length;
      tete.querySelector(".prec").disabled = ol.scrollLeft < 4;
      tete.querySelector(".suiv").disabled = ol.scrollLeft + ol.clientWidth >= ol.scrollWidth - 4;
    }
    function aller(sens) { ol.scrollBy({ left: sens * (items[0] ? items[0].offsetWidth + 24 : 300), behavior: "smooth" }); }
    tete.querySelector(".prec").onclick = function () { aller(-1); };
    tete.querySelector(".suiv").onclick = function () { aller(1); };
    ol.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") { aller(1); e.preventDefault(); }
      if (e.key === "ArrowLeft") { aller(-1); e.preventDefault(); }
    });
    ol.addEventListener("scroll", maj, { passive: true }); maj();
  }
  document.querySelectorAll("ol.carrousel").forEach(rangee);
  var dernier = null, hauteur = 0;
  function montrer() {
    var ref = location.hash.indexOf("#bien-") === 0 ? decodeURIComponent(location.hash.slice(6)) : null;
    var fiche = ref && document.getElementById("bien-" + ref);
    document.querySelectorAll(".fiche-bien").forEach(function (f) { f.hidden = f !== fiche; });
    sel.hidden = !!fiche;
    if (fiche) { window.scrollTo(0, 0); fiche.querySelector("h3").focus(); }
    else if (dernier) { window.scrollTo(0, hauteur); dernier.focus({ preventScroll: true }); }
  }
  function ouvrir(li) { dernier = li; hauteur = window.scrollY; location.hash = "bien-" + li.getAttribute("data-bien"); }
  function fermer() { if (location.hash) history.back(); }
  document.addEventListener("click", function (e) {
    var li = e.target.closest("li.bien"); if (li) ouvrir(li);
    if (e.target.closest(".retour")) fermer();
  });
  document.addEventListener("keydown", function (e) {
    var li = e.target.closest && e.target.closest("li.bien");
    if (li && (e.key === "Enter" || e.key === " ")) { ouvrir(li); e.preventDefault(); }
    if (e.key === "Escape") fermer();
  });
  window.addEventListener("hashchange", montrer);
  if (location.hash) montrer();
})();
</script>"""


def carte_html(fiche: dict, res: dict, nom_fiche: str) -> str:
    """La page complète de la carte : l'acquéreur en haut, les biens en carrousel, la fiche d'un bien au clic."""
    contact = fiche.get("contact") or {}
    tel = valeur(contact, "telephone") or ""
    tel = " ".join(tel[i:i + 2] for i in range(0, len(tel), 2))  # 06 00 00 00 01
    coord = " · ".join(x for x in (tel, valeur(contact, "email")) if x)
    chips = "".join(f'<span class="pastille{" souhaite" if c["souhaite"] else ""}">{e(c["texte"])}'
                    f'{" (souhaité)" if c["souhaite"] else ""}</span>'
                    for c in resume_criteres(fiche)) or '<span class="pastille">Aucun critère pour l\'instant</span>'
    classe, statut = statut_envoi(fiche)
    tous = res["correspondants"] + res["proches"]
    avert = "".join(f'<p class="avert">{e(a)}</p>' for a in res["avertissements"])
    n, p = len(res["correspondants"]), len(res["proches"])
    mandats = sum(1 for r in tous if "mandat" in r.get("origine", "").lower())
    corr = (_rangee(f"Biens qui correspondent ({n})", "corr", res["correspondants"]) if n
            else '<h2>Biens qui correspondent (0)</h2><p class="vide">Aucun bien ne correspond exactement.</p>')
    proches = _rangee(f"Pistes proches ({p}), un critère n&#x27;est pas rempli", "proches", res["proches"]) if p else ""
    court = f"<b>{n}</b> bien{'s' if n > 1 else ''} · <b>{p}</b> piste{'s' if p > 1 else ''} proche{'s' if p > 1 else ''}"
    if mandats:
        court += f" · <b>{mandats}</b> mandat{'s' if mandats > 1 else ''} de l&#x27;équipe"
    corps = f"""<header class="tete"><div class="tete-ligne">
  <div class="qui"><span class="kicker">Nouvel acquéreur</span><h1>{e(nom_contact(fiche))}</h1>
  <span class="sous">{e(tel) if tel else ""}{f'<span class="mail">{" · " if tel else ""}{e(valeur(contact, "email"))}</span>' if valeur(contact, "email") else ""}{"" if coord else "Coordonnées à compléter"}</span></div>
  <span class="court">{court}</span>
  <span class="statut {classe}">{e(statut)}</span>
  <button class="deplier" type="button" aria-expanded="false">Détails</button>
</div>
<div class="pastilles criteres">{chips}</div></header>
<div class="selection">
{corr}
{proches}
{avert}
{pied_dvf(res)}
</div>
{"".join(_fiche_bien(r) for r in tous)}
<footer><span>{res["nb_biens_parcourus"]} biens parcourus · fiche {e(nom_fiche)}</span>
</footer>
{SCRIPT_SELECTION}"""
    return page(f"Acquéreur · {nom_contact(fiche)}", corps, STYLE)


def _agence_infos() -> dict:
    """L'agence (nom, téléphone lisible, mail) pour l'en-tête et la signature du mail."""
    try:
        from documents_pdf import agence_lisible
        return agence_lisible()
    except Exception:
        return {"nom_commercial": "Votre agence"}


def _mail_bien(r: dict, rang: int) -> str:
    """Une ligne de bien du mail : photo, prix, description, lieu, atouts et DPE (styles en ligne)."""
    lettre = _dpe(r)
    fond, texte = DPE_COULEURS.get(lettre, (None, None)) if lettre else (None, None)
    dpe = (f'<span style="display:inline-block;padding:1px 7px;border-radius:4px;background:{fond};color:{texte};'
           f'font-size:12px;font-weight:bold">DPE {e(lettre)}</span>' if fond else "")
    atouts = [t for t in r.get("atouts") or [] if not (isinstance(t, str) and t.startswith("DPE "))]
    photo = (f'<img src="{r["photo_data"]}" width="150" height="100" alt="" '
             f'style="display:block;width:150px;height:100px;object-fit:cover;border-radius:6px">'
             if r.get("photo_data") else
             '<div style="width:150px;height:100px;border-radius:6px;background:#eef1f6"></div>')
    lieu = e(r["lieu"]) + (f", {e(r['secteur'])}" if r.get("secteur") else "")
    return (f'<tr><td style="padding:0 0 14px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="border:1px solid #d5dbe6;border-radius:8px;border-collapse:separate"><tr>'
            f'<td width="150" style="padding:12px;vertical-align:top">{photo}</td>'
            f'<td style="padding:12px 14px 12px 4px;vertical-align:top">'
            f'<div style="font-size:11px;color:#5b6478;font-weight:bold;letter-spacing:1px;text-transform:uppercase">Bien {rang}</div>'
            f'<div style="font-size:20px;font-weight:bold;color:#1f2a44;line-height:1.3">{e(r["prix"])}</div>'
            f'<div style="font-size:14px;font-weight:bold;color:#1d2433">{faits_titre(r)}</div>'
            f'<div style="font-size:13px;color:#3d4659">{lieu}</div>'
            f'{"<div style=" + chr(34) + "font-size:12px;color:#5b6478;margin-top:4px" + chr(34) + ">" + e(" · ".join(atouts)) + "</div>" if atouts else ""}'
            f'{"<div style=" + chr(34) + "margin-top:6px" + chr(34) + ">" + dpe + "</div>" if dpe else ""}'
            f'</td></tr></table></td></tr>')


def mail_html(fiche: dict, biens: list[dict]) -> str:
    """Corps HTML du mail envoyé à l'acquéreur : les biens retenus, sans les écarts internes.

    Mis en forme le 06/11 (demande du président) : en-tête à la marine de l'agence, une carte
    par bien, signature avec les coordonnées. Tableaux et styles en ligne pour les messageries.
    """
    contact = fiche.get("contact") or {}
    civ = {"monsieur": "Monsieur", "madame": "Madame"}.get(valeur(contact, "civilite"), "")
    salut = f"Bonjour {civ} {valeur(contact, 'nom', '')}".strip() if civ else "Bonjour"
    ag = _agence_infos()
    nom_agence = ag.get("nom_commercial") or "Votre agence"
    n = len(biens)
    lignes = "".join(_mail_bien(r, i) for i, r in enumerate(biens, 1))
    coord = " · ".join(e(x) for x in (ag.get("telephone"), ag.get("email")) if x)
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#f3f5f9">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f5f9"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;background:#ffffff;border-radius:10px;font-family:Arial,Helvetica,sans-serif;color:#1d2433;font-size:15px;line-height:1.5">
<tr><td style="background:#1f2a44;border-radius:10px 10px 0 0;padding:18px 24px">
  <div style="font-size:18px;font-weight:bold;color:#ffffff;letter-spacing:1px">{e(nom_agence.upper())}</div>
  <div style="font-size:13px;color:#c9d6ea">Votre sélection de {n} bien{"s" if n > 1 else ""}</div>
</td></tr>
<tr><td style="padding:22px 24px 6px">
  <p style="margin:0 0 12px">{e(salut)},</p>
  <p style="margin:0 0 18px">Suite à notre échange, voici {n} bien{"s" if n > 1 else ""} qui correspond{"ent" if n > 1 else ""} à votre recherche. Vous retrouverez la sélection complète en PDF, jointe à ce mail.</p>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{lignes}</table>
  <p style="margin:6px 0 18px">Dites-moi lesquels vous souhaitez visiter, je vous propose des créneaux.</p>
  <p style="margin:0 0 4px">Bien cordialement,</p>
  <p style="margin:0;font-weight:bold;color:#1f2a44">Votre conseiller, {e(nom_agence)}</p>
  {f'<p style="margin:0 0 6px;font-size:13px;color:#5b6478">{coord}</p>' if coord else ""}
</td></tr>
<tr><td style="padding:14px 24px 18px;border-top:1px solid #e3e7ef;font-size:11px;color:#8a92a3">Prix honoraires inclus, selon les annonces de l'agence. Photos non contractuelles.</td></tr>
</table></td></tr></table>
</body></html>
"""


def _agence() -> str:
    """Le nom de l'agence (celui des mandats) pour signer le mail."""
    try:
        from documents_pdf import agence
        return agence().get("nom_commercial") or "Votre agence"
    except Exception:
        return "Votre agence"


def mail_texte(fiche: dict, biens: list[dict]) -> str:
    """Version texte du même mail, pour les messageries sans HTML."""
    contact = fiche.get("contact") or {}
    civ = {"monsieur": "Monsieur", "madame": "Madame"}.get(valeur(contact, "civilite"), "")
    salut = f"Bonjour {civ} {valeur(contact, 'nom', '')}".strip() if civ else "Bonjour"
    lignes = [f"{salut},", "", f"Suite à notre échange, voici {len(biens)} bien(s) qui correspondent à votre recherche.", ""]
    for i, r in enumerate(biens, 1):
        lignes.append(f"{i}. {r['titre']}, {r['lieu']}, {r['prix']}")
        if r["atouts"]:
            lignes.append("   " + ", ".join(r["atouts"]))
    lignes += ["", "Dites-moi lesquels vous souhaitez visiter, je vous propose des créneaux.", "",
               "Bien cordialement,", f"Votre conseiller, {_agence()}",
               " · ".join(x for x in (_agence_infos().get("telephone"), _agence_infos().get("email")) if x), "",
               "Prix honoraires inclus, selon les annonces de l'agence."]
    return "\n".join(lignes)
