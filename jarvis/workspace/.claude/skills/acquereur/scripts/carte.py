"""Carte d'affichage de la feature Acquéreurs, et corps du mail de sélection.

La carte est une page HTML autonome, sans script ni ressource externe : elle
s'ouvre seule dans un navigateur, et l'interface de Jarvis peut l'afficher dans
un cadre isolé (iframe sandbox). Elle montre la fiche de l'acquéreur, les biens
qui correspondent, les pistes proches et l'état de l'envoi.

Les textes visibles n'ont ni tiret long ni point-virgule (règle de l'équipe).
"""

from __future__ import annotations

import base64
import html
import pathlib

from commun import euros, valeur
from reperes import texte_evolution
from rapprochement import resume_criteres

STYLE = """
:root { --bg:#05070d; --panel:#0b101c; --line:#18223a; --accent:#59d4fc; --accent2:#9e6bfa;
        --text:#dfe9ff; --dim:#7d8fb3; --ok:#39d98a; --warn:#ffc857; --err:#ff6b6b; }
* { box-sizing:border-box; margin:0; padding:0; }
body { background:var(--bg); color:var(--text); font:14px/1.45 "Segoe UI",system-ui,-apple-system,sans-serif; padding:18px; }
header { display:flex; align-items:flex-start; justify-content:space-between; gap:12px; margin-bottom:12px; }
.kicker { font-size:11px; letter-spacing:.22em; text-transform:uppercase; color:var(--accent); }
h1 { font-size:20px; font-weight:600; margin-top:2px; }
.contact { color:var(--dim); font-size:13px; margin-top:2px; }
.statut { font-size:12px; padding:4px 10px; border-radius:999px; border:1px solid var(--line); white-space:nowrap; color:var(--dim); }
.statut.attente { color:var(--warn); border-color:var(--warn); }
.statut.envoye { color:var(--ok); border-color:var(--ok); }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin:6px 0 16px; }
.chip { font-size:12px; padding:4px 10px; border-radius:999px; background:#111a2e; border:1px solid #22304f; }
.chip.souhaite { border-style:dashed; color:var(--dim); }
.chip.souhaite::after { content:" (souhaité)"; font-size:11px; }
h2 { font-size:11px; letter-spacing:.2em; text-transform:uppercase; color:var(--dim); font-weight:600; margin:14px 0 8px; }
ol { list-style:none; display:grid; gap:8px; }
li.bien { display:grid; grid-template-columns:28px 96px 1fr auto; gap:3px 12px; align-items:start;
          border:1px solid var(--line); border-radius:12px; padding:10px 12px; background:linear-gradient(180deg,rgba(89,212,252,.06),transparent); }
li.bien.proche { background:none; border-style:dashed; }
.vignette { grid-row:span 4; width:96px; height:64px; object-fit:cover; border-radius:8px; border:1px solid var(--line); }
.rang { grid-row:span 4; width:28px; height:28px; border-radius:50%; display:grid; place-items:center;
        font-weight:700; font-size:13px; background:#13213d; color:var(--accent); }
.proche .rang { color:var(--accent2); font-size:11px; }
.titre { font-weight:600; }
.prix { font-weight:700; color:var(--accent); white-space:nowrap; text-align:right; }
.lieu { color:var(--dim); font-size:12.5px; grid-column:3 / span 2; }
.tags { grid-column:3 / span 2; display:flex; flex-wrap:wrap; gap:4px 10px; font-size:12px; color:#a9bcdf; }
.tag.ok::before { content:"✓ "; color:var(--ok); }
.tag.alerte { color:var(--warn); }
.tag.alerte::before { content:"! "; }
.tag.ecart { color:var(--err); }
.tag.ecart::before { content:"✗ "; }
.ref { color:#4d5d80; font-size:11px; }
.origine { color:#6f7fa3; font-size:10.5px; letter-spacing:.04em; border:1px solid #22304f; border-radius:6px; padding:0 5px; margin-left:4px; }
.origine.mandat { color:var(--ok); border-color:rgba(57,217,138,.45); }
.dvf { grid-column:3 / span 2; font-size:12px; color:#9fb4e0; }

.dvf b { color:var(--text); font-weight:600; }
.dvf .ecart { color:var(--dim); }
.dvf .tendance { color:var(--text); }
.vide { color:var(--dim); font-style:italic; padding:8px 0; }
footer { margin-top:16px; padding-top:10px; border-top:1px solid var(--line); color:var(--dim); font-size:11.5px;
         display:flex; justify-content:space-between; gap:12px; flex-wrap:wrap; }
.avert { color:var(--warn); font-size:12px; margin-top:8px; }
.source { color:var(--dim); font-size:11.5px; margin-top:12px; }
"""


def e(texte) -> str:
    return html.escape(str(texte), quote=True)


def nom_contact(fiche: dict) -> str:
    contact = fiche.get("contact") or {}
    civ = {"monsieur": "M.", "madame": "Mme", "societe": ""}.get(valeur(contact, "civilite"), "")
    nom = " ".join(x for x in (valeur(contact, "prenom"), valeur(contact, "nom")) if x)
    return " ".join(x for x in (civ, nom) if x) or "Acquéreur sans nom"


def _bien(r: dict) -> str:
    tags = [f'<span class="tag ok">{e(t)}</span>' for t in r["criteres_ok"]]
    tags += [f'<span class="tag">{e(t)}</span>' for t in r["atouts"] if t not in r["criteres_ok"]]
    tags += [f'<span class="tag alerte">{e(t)}</span>' for t in r["alertes"]]
    tags += [f'<span class="tag ecart">{e(t)}</span>' for t in r["ecarts"]]
    lieu = r["lieu"] + (f" · {r['secteur']}" if r.get("secteur") else "")
    classe = "bien proche" if r["categorie"] == "proche" else "bien"
    origine = r.get("origine", "")
    badge = (f'<span class="origine{" mandat" if origine.startswith("Mandat") else ""}">{e(origine)}</span>'
             if origine else "")
    vignette = (f'<img class="vignette" src="{r["photo_data"]}" alt="">' if r.get("photo_data")
                else '<span class="vignette"></span>')
    return (f'<li class="{classe}"><span class="rang">{e(r["rang"])}</span>{vignette}'
            f'<span class="titre">{e(r["titre"])}</span><span class="prix">{e(r["prix"])}</span>'
            f'<span class="lieu">{e(lieu)} <span class="ref">réf. {e(r["ref"])}</span>{badge}</span>'
            f'<span class="tags">{"".join(tags)}</span>{ligne_dvf(r.get("dvf"))}</li>')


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
            return "envoye", f"Sélection envoyée le {quand} à l'adresse de test"
        return "envoye", f"Sélection préparée pour l'envoi le {quand}"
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
    """La page complète de la carte."""
    contact = fiche.get("contact") or {}
    tel = valeur(contact, "telephone") or ""
    tel = " ".join(tel[i:i + 2] for i in range(0, len(tel), 2))  # 06 00 00 00 01
    coord = " · ".join(x for x in (tel, valeur(contact, "email")) if x)
    chips = "".join(f'<span class="chip{" souhaite" if c["souhaite"] else ""}">{e(c["texte"])}</span>'
                    for c in resume_criteres(fiche)) or '<span class="chip">Aucun critère pour l\'instant</span>'
    classe, statut = statut_envoi(fiche)
    corr = "".join(_bien(r) for r in res["correspondants"])
    proches = "".join(_bien(r) for r in res["proches"])
    avert = "".join(f'<p class="avert">{e(a)}</p>' for a in res["avertissements"])
    n = len(res["correspondants"])
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Acquéreur · {e(nom_contact(fiche))}</title>
<style>{STYLE}</style></head>
<body>
<header>
  <div><div class="kicker">Nouvel acquéreur</div><h1>{e(nom_contact(fiche))}</h1>
  <div class="contact">{e(coord) if coord else "Coordonnées à compléter"}</div></div>
  <span class="statut {classe}">{e(statut)}</span>
</header>
<div class="chips">{chips}</div>
<h2>Biens qui correspondent ({n})</h2>
{f"<ol>{corr}</ol>" if corr else '<p class="vide">Aucun bien ne correspond exactement.</p>'}
{f"<h2>Pistes proches ({len(res['proches'])})</h2><ol>{proches}</ol>" if proches else ""}
{avert}
{pied_dvf(res)}
<footer><span>{res["nb_biens_parcourus"]} biens parcourus · fiche {e(nom_fiche)}</span>
<span>Données fictives de démonstration</span></footer>
</body></html>
"""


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
