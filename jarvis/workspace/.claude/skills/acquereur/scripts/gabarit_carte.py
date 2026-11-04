"""Gabarit commun des cartes à l'écran : variables CSS, éléments de base, pont des boutons.

Toutes les cartes (acquéreur, aperçu du mail, mandat, estimation) partent d'ici,
pour garder la palette et la police du socle (jarvis/static/index.html).

Une carte est une page autonome affichée dans un cadre isolé : aucune ressource
externe, images en data URI ou en SVG intégré. Une carte qui a des boutons
ajoute SCRIPT_PONT : un clic sur un élément data-jarvis-action poste un message
fixe à la page de Jarvis, qui le contrôle puis le transmet (voir main.py,
carte_action). Les autres cartes n'ont aucun script.

Les textes visibles n'ont ni tiret long ni point-virgule (règle de l'équipe).
"""

from __future__ import annotations

import html

# À reprendre par Daniel : couleurs, tailles et espacements de toutes les cartes.
# Palette et police reprises du socle (jarvis/static/index.html). Les tailles
# visent une lecture de loin (vidéo 1080p en partage d'écran) et restent
# lisibles sur un téléphone grâce au bloc @media plus bas.
VARIABLES = """
/* À reprendre par Daniel : couleurs, tailles et espacements */
:root {
  --bg: #05070d; --panel: #0b101c; --panel2: #111a2e; --line: #18223a; --line2: #22304f;
  --accent: #59d4fc; --accent2: #9e6bfa; --text: #dfe9ff; --dim: #8597bd; --faint: #4d5d80;
  --ok: #39d98a; --err: #ff6b6b; --warn: #ffc857;
  --ok-fond: rgba(57,217,138,.12); --warn-fond: rgba(255,200,87,.12); --accent-fond: rgba(89,212,252,.08);
  --ok-bord: rgba(57,217,138,.40); --warn-bord: rgba(255,200,87,.40); --err-bord: rgba(255,107,107,.40);
  --accent-bord: rgba(89,212,252,.40); --texte-doux: #a9bcdf;
  --papier: #ffffff; --papier-texte: #1d2433;
  --ombre: 0 1px 0 rgba(255,255,255,.03) inset;
  --duree-apparition: .32s; --decalage-apparition: 45ms;
  --police: "Segoe UI", system-ui, -apple-system, sans-serif;
  --fs-base: 16px; --fs-petit: 13.5px; --fs-mini: 12px; --fs-titre: 26px; --fs-prix: 30px;
  --fs-prix-petit: 22px; --fs-kicker: 12px;
  --rayon: 14px; --rayon-petit: 8px; --rayon-pastille: 999px;
  --esp-1: 4px; --esp-2: 8px; --esp-3: 12px; --esp-4: 18px; --esp-5: 26px;
  --photo-l: 200px; --photo-h: 140px; --largeur-max: 1120px; --colonne-min: 500px;
}
@media (max-width: 560px) {
  :root { --fs-base: 15px; --fs-titre: 21px; --fs-prix: 24px; --fs-prix-petit: 19px;
          --esp-4: 14px; --esp-5: 18px; --photo-l: 100%; --photo-h: 150px; }
}
"""

BASE = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font: var(--fs-base)/1.45 var(--police);
       padding: var(--esp-4); max-width: var(--largeur-max); margin: 0 auto; }
.entete { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--esp-3);
          flex-wrap: wrap; margin-bottom: var(--esp-4); }
.kicker { font-size: var(--fs-kicker); letter-spacing: .22em; text-transform: uppercase; color: var(--accent); }
h1 { font-size: var(--fs-titre); font-weight: 650; line-height: 1.2; margin-top: var(--esp-1); }
h2 { font-size: var(--fs-kicker); letter-spacing: .2em; text-transform: uppercase; color: var(--dim);
     font-weight: 650; margin: var(--esp-5) 0 var(--esp-3); }
.sous { color: var(--dim); font-size: var(--fs-petit); margin-top: var(--esp-1); }
.statut { font-size: var(--fs-petit); padding: var(--esp-1) var(--esp-3); border-radius: var(--rayon-pastille);
          border: 1px solid var(--line2); color: var(--dim); white-space: nowrap; }
.statut.ok { color: var(--ok); border-color: var(--ok); background: var(--ok-fond); }
.statut.attente { color: var(--warn); border-color: var(--warn); background: var(--warn-fond); }
.pastilles { display: flex; flex-wrap: wrap; gap: var(--esp-2); }
.pastille { font-size: var(--fs-mini); line-height: 1.3; padding: 3px var(--esp-2); border-radius: var(--rayon-pastille);
            background: var(--panel2); border: 1px solid var(--line2); color: var(--texte-doux);
            max-width: 100%; overflow-wrap: anywhere; }
.pastille.ok { color: var(--ok); border-color: var(--ok-bord); background: var(--ok-fond); }
.pastille.ok::before { content: "✓ "; }
.pastille.alerte { color: var(--warn); border-color: var(--warn-bord); background: var(--warn-fond); }
.pastille.ecart { color: var(--err); border-color: var(--err-bord); }
.pastille.souhaite { border-style: dashed; color: var(--dim); }
.pastille.manque { color: var(--warn); border-color: var(--warn); background: var(--warn-fond); }
.badge { display: inline-block; font-size: var(--fs-mini); font-weight: 650; letter-spacing: .06em;
         text-transform: uppercase; padding: 3px var(--esp-2); border-radius: var(--rayon-petit);
         border: 1px solid var(--line2); color: var(--dim); white-space: nowrap; }
.badge.mandat { color: var(--bg); background: var(--ok); border-color: var(--ok); }
.badge.jour { color: var(--bg); background: var(--warn); border-color: var(--warn); }
.badge.stock { color: var(--accent); border-color: var(--accent-bord); }
.boite { border: 1px solid var(--line); border-radius: var(--rayon); background: var(--panel);
         padding: var(--esp-4); }
.grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: var(--esp-3); }
.info .etiquette { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .12em; }
.info .valeur { font-size: var(--fs-base); font-weight: 600; margin-top: 2px; }
.info .valeur.manque { color: var(--warn); font-weight: 500; font-style: italic; }
.gros { font-size: var(--fs-prix); font-weight: 750; color: var(--accent); line-height: 1.1; }
.actions { display: flex; gap: var(--esp-3); flex-wrap: wrap; margin-top: var(--esp-5); }
.bouton { font: 600 var(--fs-base) var(--police); padding: var(--esp-3) var(--esp-5); border-radius: var(--rayon-petit);
          border: 1px solid var(--line2); background: var(--panel2); color: var(--text); cursor: pointer; }
.bouton.principal { background: var(--accent); border-color: var(--accent); color: var(--bg); }
.bouton:hover { border-color: var(--accent); }
.bouton:disabled { opacity: .5; cursor: default; }
.lien { color: var(--accent); background: none; border: 0; font: inherit; text-decoration: underline; cursor: pointer; padding: 0; }
.vide { color: var(--dim); font-style: italic; }
.note { color: var(--dim); font-size: var(--fs-mini); margin-top: var(--esp-4); }
h1, .sous, .lieu, .adresse { overflow-wrap: anywhere; }
/* Apparition légère, coupée si l'utilisateur réduit les animations. */
@keyframes apparition { from { opacity: 0; transform: translateY(6px); } }
.entete, h2, .boite, .pastilles, li, .actions, .papier, .biens > * {
  animation: apparition var(--duree-apparition) ease-out both; }
li:nth-child(2), .biens > :nth-child(2) { animation-delay: calc(var(--decalage-apparition) * 1); }
li:nth-child(3), .biens > :nth-child(3) { animation-delay: calc(var(--decalage-apparition) * 2); }
li:nth-child(4), .biens > :nth-child(4) { animation-delay: calc(var(--decalage-apparition) * 3); }
li:nth-child(5), .biens > :nth-child(5) { animation-delay: calc(var(--decalage-apparition) * 4); }
li:nth-child(n+6), .biens > :nth-child(n+6) { animation-delay: calc(var(--decalage-apparition) * 5); }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
footer { margin-top: var(--esp-5); padding-top: var(--esp-3); border-top: 1px solid var(--line); color: var(--faint);
         font-size: var(--fs-mini); display: flex; justify-content: space-between; gap: var(--esp-3); flex-wrap: wrap; }
"""

# Le seul script autorisé dans une carte : un clic sur un bouton déclaré poste
# un message fixe. La page de Jarvis n'accepte que les actions qu'elle connaît.
SCRIPT_PONT = """<script>
document.addEventListener("click", function (e) {
  var b = e.target.closest("[data-jarvis-action],[data-jarvis-document]");
  if (!b || b.disabled) return;
  if (b.hasAttribute("data-jarvis-action")) {
    b.disabled = true;
    parent.postMessage({ jarvis: 1, type: "action", action: b.getAttribute("data-jarvis-action") }, "*");
  } else {
    parent.postMessage({ jarvis: 1, type: "document", chemin: b.getAttribute("data-jarvis-document") }, "*");
  }
});
</script>"""

# Pictogrammes en SVG intégré, quand le bien n'a pas de photo.
PICTO = {
    "appartement": ('<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="10" y="6" width="28" height="36" rx="2"/>'
                    '<path d="M16 13h5M27 13h5M16 21h5M27 21h5M16 29h5M27 29h5M21 42v-6h6v6"/></svg>'),
    "maison": ('<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M6 23 24 8l18 15"/>'
               '<path d="M11 19v22h26V19"/><path d="M20 41V29h8v12"/></svg>'),
    "terrain": ('<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M4 38c8-10 14-10 20-4s12 6 20-4"/>'
                '<path d="M14 26V14M10 18l4-4 4 4M32 24V10M28 14l4-4 4 4"/></svg>'),
    "autre": ('<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="8" y="14" width="32" height="26" rx="2"/>'
              '<path d="M8 22h32M20 40V30h8v10"/></svg>'),
}
STYLE_PICTO = """
.picto { display: grid; place-items: center; background: var(--panel2); border: 1px solid var(--line2);
         border-radius: var(--rayon-petit); color: var(--accent); }
.picto svg { width: 46%; height: 46%; fill: none; stroke: currentColor; stroke-width: 2.2;
             stroke-linecap: round; stroke-linejoin: round; }
"""


def e(texte) -> str:
    return html.escape(str(texte), quote=True)


def picto(type_bien: str | None) -> str:
    return PICTO.get(type_bien or "", PICTO["autre"])


def badge_origine(origine: str) -> str:
    """« Nouveau mandat », « Mandat du jour » ou « Stock agence » en badge."""
    if not origine:
        return ""
    classe = "jour" if origine == "Mandat du jour" else "mandat" if "mandat" in origine.lower() else "stock"
    return f'<span class="badge {classe}">{e(origine)}</span>'


def page(titre: str, corps: str, style: str = "", boutons: bool = False) -> str:
    """Une page de carte complète. Avec boutons=True, le script du pont est ajouté."""
    return (f'<!doctype html>\n<html lang="fr"><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{e(titre)}</title>\n<style>{VARIABLES}{BASE}{STYLE_PICTO}{style}</style></head>\n'
            f'<body>\n{corps}\n{SCRIPT_PONT if boutons else ""}\n</body></html>\n')
