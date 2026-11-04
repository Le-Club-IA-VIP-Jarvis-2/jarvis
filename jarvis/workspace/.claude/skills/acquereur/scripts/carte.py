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
from gabarit_carte import badge_origine, e, page, picto
from reperes import texte_evolution
from rapprochement import resume_criteres

# À reprendre par Daniel : les variables communes sont dans gabarit_carte.VARIABLES.
# Ci-dessous, la mise en page propre à la carte acquéreur.
STYLE = """
.criteres { margin-top: var(--esp-1); }
.chiffres-cles { display: flex; gap: var(--esp-6); flex-wrap: wrap; margin-top: var(--esp-5); }
.chiffres-cles span { color: var(--dim); font-size: var(--fs-petit); display: flex; align-items: baseline; gap: var(--esp-2); }
.chiffres-cles b { color: var(--blanc); font-size: 28px; font-weight: 650; line-height: 1; }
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
.dvf .ecart { color: var(--dim); }
.dvf .tendance { color: var(--text); }
.avert { color: var(--warn); font-size: var(--fs-petit); margin-top: var(--esp-4); }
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
    return (f'<li class="bien{" proche" if proche else ""}">'
            f'<div class="visuel">{visuel}<span class="rang">{e(r["rang"])}</span>'
            f'{badge_origine(r.get("origine", ""))}</div>'
            f'<div class="corps">'
            f'<div class="prix-ligne"><span class="gros">{e(r["prix"])}</span><span class="ref">réf. {e(r["ref"])}</span></div>'
            f'<div class="titre-bien">{faits_titre(r)}</div>'
            f'<div class="lieu">{e(r["lieu"])}{quartier}</div>'
            f'{raison}'
            f'<div class="pastilles">{"".join(pastilles)}</div>'
            f'{ligne_dvf(r.get("dvf"))}</div></li>')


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


def ligne_dvf(d: dict | None) -> str:
    """« 3 620 €/m² · secteur 3 800 €/m², en hausse de 4 % sur un an (médiane de 488 ventes…) »."""
    if not d:
        return ""
    if d.get("en_cours"):
        return '<span class="dvf">Prix du secteur en cours de calcul</span>'
    if d.get("sans_dvf"):
        prix = f'<b>{e(euros(d["prix_m2"]))}/m²</b> · ' if d.get("prix_m2") else ""
        r = d.get("repere")
        if not r:
            return (f'<span class="dvf">{prix}<span class="ecart">prix du secteur indisponible : pas de ventes '
                    f'publiques en Alsace-Moselle (livre foncier)</span></span>')
        valeur_repere = (f"{euros(r['valeur'])}/m²" if r["mesure"] == "prix_m2"
                         else f"prix de vente médian {euros(r['valeur'])}")
        evolution = texte_evolution(r.get("evolution_pct"))
        echelle = "département" if r["perimetre"] == "Haut-Rhin" else (
            "commune voisine" if r["voisin"] else r["perimetre"].split(" ")[0])
        return (f'<span class="dvf">{prix}repère des {e(r["source"])}, {e(r["libelle"])}, {e(r["perimetre"])} : '
                f'<b>{e(valeur_repere)}</b>{", " + e(evolution) if evolution else ""} ({e(r["periode"])})'
                f'<span class="ecart"> · repère à l\'échelle {"du " if echelle in ("département", "secteur") else "de la "}'
                f'{e(echelle)}, pas un prix du quartier</span></span>')
    ecart = d["ecart_pct"]
    sens = ("dans la médiane" if abs(ecart) < 3
            else f"{abs(ecart)}\u00a0% au-dessus" if ecart > 0 else f"{abs(ecart)}\u00a0% en dessous")
    t = d.get("tendance") or {}
    if "evolution_pct" in t:
        tendance = f'<span class="tendance">, {e(texte_evolution(t["evolution_pct"]))} (ventes {e(t["periode"])})</span>'
    else:
        tendance = '<span class="ecart"> · pas assez de ventes récentes pour une tendance</span>'
    return (f'<span class="dvf"><b>{e(euros(d["prix_m2"]))}/m²</b> · secteur <b>{e(euros(d["mediane_m2"]))}/m²</b>'
            f'{tendance} <span class="ecart">({e(sens)}, médiane de {d["ventes"]} ventes {e(d["de_comparables"])}, '
            f'{e(d["zone"])})</span></span>')


def pied_dvf(res: dict) -> str:
    """La source et la période des prix du secteur, une seule fois en bas de carte."""
    dvfs = [r["dvf"] for r in res["correspondants"] + res["proches"] if r.get("dvf")]
    periodes = sorted({d["periode"] for d in dvfs if "periode" in d})
    morceaux = []
    if periodes:
        morceaux.append(f'Prix du secteur : source DVF, ventes de {e(" et ".join(periodes))}, médianes par commune '
                        f'(par arrondissement à Lyon), tendance sur les 12 derniers mois.')
    if any(d.get("sans_dvf") for d in dvfs):
        morceaux.append("Haut-Rhin : pas de DVF en Alsace-Moselle (livre foncier). Repères des notaires "
                        "d'Alsace-Moselle, dossier de mars 2025 (ventes 2024), à l'échelle de la commune, "
                        "du secteur ou du département.")
    if not morceaux:
        return ""
    return f'<p class="source">{" ".join(morceaux)} Aucune vente individuelle n\'est affichée.</p>'


def statut_envoi(fiche: dict) -> tuple[str, str]:
    """(classe, texte) du badge d'état de la sélection."""
    envois = valeur(fiche.get("feature"), "envois", []) or []
    if envois:
        dernier = envois[-1]
        quand = dernier.get("date_lisible", dernier.get("date", ""))
        if dernier.get("envoye"):
            return "ok", f"Sélection envoyée le {quand} à l'adresse de test"
        return "ok", f"Sélection préparée pour l'envoi le {quand}"
    return "attente", "En attente de votre accord pour l'envoi"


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


def carte_html(fiche: dict, res: dict, nom_fiche: str) -> str:
    """La page complète de la carte (aucun script : elle n'a pas de bouton)."""
    contact = fiche.get("contact") or {}
    tel = valeur(contact, "telephone") or ""
    tel = " ".join(tel[i:i + 2] for i in range(0, len(tel), 2))  # 06 00 00 00 01
    coord = " · ".join(x for x in (tel, valeur(contact, "email")) if x)
    chips = "".join(f'<span class="pastille{" souhaite" if c["souhaite"] else ""}">{e(c["texte"])}'
                    f'{" (souhaité)" if c["souhaite"] else ""}</span>'
                    for c in resume_criteres(fiche)) or '<span class="pastille">Aucun critère pour l\'instant</span>'
    classe, statut = statut_envoi(fiche)
    corr = "".join(_bien(r) for r in res["correspondants"])
    proches = "".join(_bien(r) for r in res["proches"])
    avert = "".join(f'<p class="avert">{e(a)}</p>' for a in res["avertissements"])
    n, p = len(res["correspondants"]), len(res["proches"])
    mandats = sum(1 for r in res["correspondants"] + res["proches"] if "mandat" in r.get("origine", "").lower())
    corps = f"""<header class="entete">
  <div><div class="kicker">Nouvel acquéreur</div><h1>{e(nom_contact(fiche))}</h1>
  <div class="sous">{e(coord) if coord else "Coordonnées à compléter"}</div></div>
  <span class="statut {classe}">{e(statut)}</span>
</header>
<div class="pastilles criteres">{chips}</div>
<div class="chiffres-cles"><span><b>{n}</b> bien{"s" if n > 1 else ""} qui correspond{"ent" if n > 1 else ""}</span>
<span><b>{p}</b> piste{"s" if p > 1 else ""} proche{"s" if p > 1 else ""}</span>
{f'<span><b>{mandats}</b> mandat{"s" if mandats > 1 else ""} de l&#x27;équipe</span>' if mandats else ""}</div>
<h2>Biens qui correspondent ({n})</h2>
{f"<ol>{corr}</ol>" if corr else '<p class="vide">Aucun bien ne correspond exactement.</p>'}
{f"<h2>Pistes proches ({p}), un critère n&#x27;est pas rempli</h2><ol>{proches}</ol>" if proches else ""}
{avert}
{pied_dvf(res)}
<footer><span>{res["nb_biens_parcourus"]} biens parcourus · fiche {e(nom_fiche)}</span>
<span>Données fictives de démonstration</span></footer>"""
    return page(f"Acquéreur · {nom_contact(fiche)}", corps, STYLE)


def mail_html(fiche: dict, biens: list[dict]) -> str:
    """Corps HTML du mail envoyé à l'acquéreur : les biens retenus, sans les écarts internes."""
    contact = fiche.get("contact") or {}
    civ = {"monsieur": "Monsieur", "madame": "Madame"}.get(valeur(contact, "civilite"), "")
    salut = f"Bonjour {civ} {valeur(contact, 'nom', '')}".strip() if civ else "Bonjour"
    items = "".join(
        f'<li style="margin:0 0 12px"><b>{e(r["titre"])}</b>, {e(r["lieu"])}<br>'
        f'<span style="color:#1a6fa3;font-weight:bold">{e(r["prix"])}</span>'
        f'{" · " + e(", ".join(r["atouts"])) if r["atouts"] else ""}'
        f'{"<br><i>" + e(r["secteur"]) + "</i>" if r.get("secteur") else ""}</li>'
        for r in biens)
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"></head>
<body style="font-family:Arial,Helvetica,sans-serif;color:#1d2433;font-size:15px;line-height:1.5">
<p>{e(salut)},</p>
<p>Suite à notre échange, voici {len(biens)} bien{"s" if len(biens) > 1 else ""} qui correspond{"ent" if len(biens) > 1 else ""} à votre recherche.</p>
<ol>{items}</ol>
<p>Dites-moi lesquels vous souhaitez visiter, je vous propose des créneaux.</p>
<p>Bien cordialement,<br>Votre conseiller<br>Agence de démonstration</p>
<p style="color:#888;font-size:12px">Message de démonstration, données fictives.</p>
</body></html>
"""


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
               "Bien cordialement,", "Votre conseiller", "Agence de démonstration", "",
               "Message de démonstration, données fictives."]
    return "\n".join(lignes)
