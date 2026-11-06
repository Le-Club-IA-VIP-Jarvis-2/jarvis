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

import base64
import hashlib
import html
import pathlib

# Photos d'illustration par type de bien (fictives, générées par IA, sans marque ni personne).
# Proposition de Cindy : les cartes d'estimation et de mandat n'ont pas de photo du bien,
# elles prennent ici une photo du même type. Nom des fichiers : <type>-<n>.jpg.
PHOTOS_TYPES = pathlib.Path(__file__).resolve().parents[6] / "data" / "acquereurs" / "docs" / "exemples" / "photos-types"
# Villa avec piscine, maison alsacienne, maison de ville, corps de ferme : réservées aux annonces de ce
# sous-type (generer_flux_demo.py), jamais prises au hasard pour une maison ordinaire.
PHOTOS_SOUS_TYPES = {"maison-4", "maison-5", "maison-6", "maison-7"}

# À reprendre par Daniel : couleurs, tailles et espacements de toutes les cartes.
# Palette, police et lumière reprises de l'univers de l'orbe de Daniel
# (jarvis/static/index.html : fond nuit, cyan et violet, halo radial). Les
# tailles visent une lecture de loin (vidéo 1080p en partage d'écran) et restent
# lisibles sur un téléphone grâce au bloc @media plus bas. Les espacements
# suivent une seule échelle (4, 8, 12, 16, 24, 32, 48 px).
VARIABLES = """
/* À reprendre par Daniel : couleurs, tailles et espacements */
:root {
  --bg: #05070d; --panel: #0b101c; --panel2: #111a2e; --line: #18223a; --line2: #22304f;
  --accent: #59d4fc; --accent2: #9e6bfa; --text: #dfe9ff; --blanc: #f4f8ff; --dim: #8597bd; --faint: #56668a;
  --ok: #39d98a; --err: #ff6b6b; --warn: #ffc857;
  --ok-fond: rgba(57,217,138,.10); --warn-fond: rgba(255,200,87,.08); --accent-fond: rgba(89,212,252,.07);
  --ok-bord: rgba(57,217,138,.34); --warn-bord: rgba(255,200,87,.34); --err-bord: rgba(255,107,107,.34);
  --accent-bord: rgba(89,212,252,.34); --violet-bord: rgba(158,107,250,.34); --texte-doux: #a9bcdf;
  --filet: rgba(134,160,214,.14); --filet-fort: rgba(134,160,214,.24);
  --verre: linear-gradient(180deg, rgba(255,255,255,.035), rgba(255,255,255,.012));
  --lueur: radial-gradient(900px 420px at 12% -12%, rgba(89,212,252,.09), transparent 62%),
           radial-gradient(720px 420px at 100% -8%, rgba(158,107,250,.08), transparent 60%);
  --ombre: 0 1px 0 rgba(255,255,255,.04) inset, 0 24px 48px -28px rgba(0,0,0,.75);
  --papier: #ffffff; --papier-texte: #1d2433;
  --duree-apparition: .48s; --decalage-apparition: 60ms; --courbe: cubic-bezier(.2,.75,.25,1);
  --police: "Segoe UI", system-ui, -apple-system, sans-serif;
  --fs-base: 17px; --fs-petit: 14.5px; --fs-mini: 12.5px; --fs-titre: 32px; --fs-prix: 36px;
  --fs-prix-petit: 24px; --fs-kicker: 12.5px; --fs-titre-bien: 18px;
  --rayon: 18px; --rayon-petit: 12px; --rayon-pastille: 999px;
  --esp-1: 4px; --esp-2: 8px; --esp-3: 12px; --esp-4: 16px; --esp-5: 24px; --esp-6: 32px; --esp-7: 48px;
  --photo-l: 100%; --photo-h: auto; --photo-ratio: 16 / 9; --largeur-max: 1180px; --colonne-min: 320px;
}
@media (max-width: 560px) {
  :root { --fs-base: 16px; --fs-petit: 14px; --fs-titre: 25px; --fs-prix: 30px; --fs-prix-petit: 21px;
          --fs-titre-bien: 17px; --esp-5: 20px; --esp-6: 24px; --esp-7: 32px; --colonne-min: 260px; }
}
"""

BASE = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html { background: var(--bg); scrollbar-width: none; }
html::-webkit-scrollbar { display: none; }
body { background: var(--lueur), var(--bg); background-repeat: no-repeat; color: var(--text);
       font: var(--fs-base)/1.5 var(--police); font-variant-numeric: tabular-nums;
       -webkit-font-smoothing: antialiased; padding: var(--esp-6); max-width: var(--largeur-max);
       margin: 0 auto; min-height: 100vh; }
.entete { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--esp-4);
          flex-wrap: wrap; margin-bottom: var(--esp-5); }
.kicker { display: inline-flex; align-items: center; gap: var(--esp-2); font-size: var(--fs-kicker); font-weight: 600;
          letter-spacing: .24em; text-transform: uppercase; color: var(--accent); }
.kicker::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--accent);
                  box-shadow: 0 0 10px var(--accent); }
h1 { font-size: var(--fs-titre); font-weight: 600; line-height: 1.15; letter-spacing: -.01em; color: var(--blanc);
     margin-top: var(--esp-2); }
h2 { display: flex; align-items: center; gap: var(--esp-3); font-size: var(--fs-kicker); letter-spacing: .22em;
     text-transform: uppercase; color: var(--dim); font-weight: 600; margin: var(--esp-6) 0 var(--esp-4); }
h2::after { content: ""; flex: 1; height: 1px; background: linear-gradient(90deg, var(--filet-fort), transparent); }
.sous { color: var(--dim); font-size: var(--fs-petit); margin-top: var(--esp-1); }
/* Pastille d'état : un point et un texte. « En attente de votre accord » respire doucement. */
.statut { display: inline-flex; align-items: center; gap: var(--esp-2); font-size: var(--fs-petit); font-weight: 500;
          padding: 7px 14px 7px 12px; border-radius: var(--rayon-pastille); border: 1px solid var(--filet-fort);
          color: var(--texte-doux); background: rgba(255,255,255,.02); white-space: nowrap; }
.statut::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: currentColor; flex: none; }
.statut.ok { color: var(--ok); border-color: var(--ok-bord); background: var(--ok-fond); }
.statut.attente { color: var(--warn); border-color: var(--warn-bord);
                  background: linear-gradient(90deg, rgba(255,200,87,.10), rgba(255,200,87,.03)); }
.statut.attente::before { box-shadow: 0 0 0 0 rgba(255,200,87,.55); animation: attente 2.4s ease-out infinite; }
@keyframes attente { 0% { box-shadow: 0 0 0 0 rgba(255,200,87,.5); } 70%, 100% { box-shadow: 0 0 0 7px rgba(255,200,87,0); } }
.pastilles { display: flex; flex-wrap: wrap; gap: 6px; }
.pastille { font-size: var(--fs-mini); line-height: 1.35; padding: 3px 10px; border-radius: var(--rayon-pastille);
            background: transparent; border: 1px solid var(--filet-fort); color: var(--texte-doux);
            max-width: 100%; overflow-wrap: anywhere; }
.pastille.ok { color: var(--ok); border-color: var(--ok-bord); }
.pastille.ok::before { content: "✓ "; }
.pastille.alerte { color: var(--warn); border-color: var(--warn-bord); }
.pastille.ecart { color: var(--err); border-color: var(--err-bord); }
.pastille.souhaite { border-style: dashed; color: var(--dim); }
.pastille.manque { color: var(--warn); border-color: var(--warn-bord); background: var(--warn-fond); }
.badge { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 600; letter-spacing: .14em;
         text-transform: uppercase; padding: 4px 9px; border-radius: 7px; line-height: 1.2;
         border: 1px solid var(--filet-fort); color: var(--dim); white-space: nowrap;
         background: rgba(5,7,13,.72); backdrop-filter: blur(6px); }
.badge::before { content: ""; width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
.badge.mandat { color: var(--ok); border-color: var(--ok-bord); }
.badge.jour { color: var(--warn); border-color: var(--warn-bord); }
.badge.stock { color: var(--accent); border-color: var(--accent-bord); }
.boite { border: 1px solid var(--filet); border-radius: var(--rayon); background: var(--verre), var(--panel);
         box-shadow: var(--ombre); padding: var(--esp-5); }
.grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: var(--esp-4) var(--esp-5); }
.info .etiquette { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .14em; }
.info .valeur { font-size: var(--fs-base); font-weight: 600; color: var(--blanc); margin-top: var(--esp-1); }
.info .valeur.manque { color: var(--warn); font-weight: 500; font-style: italic; }
.gros { font-size: var(--fs-prix); font-weight: 700; color: var(--blanc); line-height: 1.05; letter-spacing: -.015em; }
.actions { display: flex; gap: var(--esp-3); flex-wrap: wrap; margin-top: var(--esp-5); }
.bouton { font: 600 var(--fs-base) var(--police); min-height: 50px; padding: 0 var(--esp-5); border-radius: var(--rayon-petit);
          border: 1px solid var(--filet-fort); background: rgba(255,255,255,.03); color: var(--blanc); cursor: pointer;
          transition: border-color .2s, background-color .2s, transform .2s var(--courbe); }
.bouton.principal { background: linear-gradient(180deg, #7ddfff, var(--accent)); border-color: transparent; color: #04111c;
                    box-shadow: 0 0 0 1px rgba(89,212,252,.35), 0 10px 30px -10px rgba(89,212,252,.55); }
.bouton:hover { border-color: var(--accent-bord); background-color: rgba(89,212,252,.06); }
.bouton:active { transform: translateY(1px); }
.bouton:focus-visible, .lien:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.bouton:disabled { opacity: .5; cursor: default; }
.lien { color: var(--accent); background: none; border: 0; font: inherit; text-decoration: underline;
        text-underline-offset: 3px; cursor: pointer; padding: 0; }
.vide { color: var(--dim); font-style: italic; }
.note { color: var(--dim); font-size: var(--fs-mini); margin-top: var(--esp-3); }
h1, .sous, .lieu, .adresse, .titre-bien { overflow-wrap: anywhere; }
/* Apparition légère, coupée si l'utilisateur réduit les animations. */
@keyframes apparition { from { opacity: 0; transform: translateY(8px); } }
.entete, .tete, h2, .boite, .pastilles, li, .actions, .papier, .biens > * {
  animation: apparition var(--duree-apparition) var(--courbe) both; }
li:nth-child(2), .biens > :nth-child(2) { animation-delay: calc(var(--decalage-apparition) * 1); }
li:nth-child(3), .biens > :nth-child(3) { animation-delay: calc(var(--decalage-apparition) * 2); }
li:nth-child(4), .biens > :nth-child(4) { animation-delay: calc(var(--decalage-apparition) * 3); }
li:nth-child(5), .biens > :nth-child(5) { animation-delay: calc(var(--decalage-apparition) * 4); }
li:nth-child(n+6), .biens > :nth-child(n+6) { animation-delay: calc(var(--decalage-apparition) * 5); }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
footer { margin-top: var(--esp-6); padding-top: var(--esp-4); border-top: 1px solid var(--filet); color: var(--faint);
         font-size: var(--fs-mini); display: flex; justify-content: space-between; gap: var(--esp-3); flex-wrap: wrap; }
@media (max-width: 560px) { body { padding: var(--esp-4); } .entete { gap: var(--esp-3); }
  .statut { white-space: normal; max-width: 100%; } }
"""

# La carte dit sa hauteur à la page de Jarvis (un nombre, rien d'autre) : sur
# ordinateur, le cadre prend la hauteur de son contenu et c'est la page qui
# défile, sans barre de défilement dans la carte.
SCRIPT_HAUTEUR = """<script>
(function () {
  function dire() { parent.postMessage({ jarvis: 1, type: "hauteur", hauteur: Math.ceil(document.documentElement.scrollHeight) }, "*"); }
  new ResizeObserver(dire).observe(document.body); window.addEventListener("load", dire); dire();
})();
</script>"""

# Les boutons d'une carte : un clic sur un bouton déclaré poste un message fixe.
# La page de Jarvis n'accepte que les actions qu'elle connaît.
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
.picto { display: grid; place-items: center; color: var(--accent); border: 1px solid var(--filet);
         border-radius: var(--rayon-petit);
         background: radial-gradient(circle at 50% 40%, rgba(89,212,252,.14), transparent 65%), var(--panel2); }
.picto svg { width: 46%; height: 46%; fill: none; stroke: currentColor; stroke-width: 2.2;
             stroke-linecap: round; stroke-linejoin: round; }
"""


def e(texte) -> str:
    return html.escape(str(texte), quote=True)


def picto(type_bien: str | None) -> str:
    return PICTO.get(type_bien or "", PICTO["autre"])


def photo_illustration(type_bien: str | None, cle: str = "") -> str | None:
    """Une photo d'illustration du type de bien, en data URI, toujours la même pour une même clé.

    None si aucune photo de ce type n'existe : la carte garde alors son pictogramme.
    """
    nom = {"local_commercial": "immeuble", "autre": "maison"}.get(type_bien or "", type_bien or "")
    photos = sorted(p for p in PHOTOS_TYPES.glob(f"{nom}-*.jpg") if p.stem not in PHOTOS_SOUS_TYPES) if nom else []
    if not photos:
        return None
    choix = photos[int(hashlib.sha1(cle.encode("utf-8")).hexdigest(), 16) % len(photos)]
    return "data:image/jpeg;base64," + base64.b64encode(choix.read_bytes()).decode("ascii")


# Étiquette DPE posée sur la photo : la lettre dans la couleur officielle de l'étiquette énergie.
DPE_COULEURS = {"A": ("#009c6d", "#fff"), "B": ("#52b153", "#fff"), "C": ("#78bd76", "#0b1a0f"),
                "D": ("#f4e70f", "#1d1a00"), "E": ("#f0b50f", "#1d1400"), "F": ("#eb8235", "#1d0d00"),
                "G": ("#d7221f", "#fff")}
STYLE_DPE = """
.dpe { position: absolute; z-index: 1; display: inline-flex; align-items: center; gap: 1px; padding: 3px 5px;
       border-radius: 6px; background: rgba(5,7,13,.62); backdrop-filter: blur(4px); line-height: 1; }
.dpe .titre-dpe { font-size: 8.5px; font-weight: 700; letter-spacing: .1em; color: var(--texte-doux); margin-right: 4px; }
.dpe i { display: block; width: 5px; height: 8px; border-radius: 1px; font-size: 0; font-style: normal; opacity: .55; }
.dpe i.classe { display: grid; place-items: center; width: 15px; height: 15px; font-size: 10px; font-weight: 700;
                opacity: 1; border-radius: 3px; margin: 0 1px; }
"""


def badge_dpe(lettre, position: str = "right: var(--esp-2); bottom: var(--esp-2);") -> str:
    """L'étiquette énergie sur la photo, discrète : une fine bande des sept couleurs A à G, la classe du bien en lettre.

    Rien si la classe n'est pas une lettre de A à G.
    """
    lettre = str(lettre or "").strip().upper()
    if lettre not in DPE_COULEURS:
        return ""
    cases = "".join(f'<i class="{"classe" if x == lettre else ""}" style="background:{fond};color:{texte}">{x}</i>'
                    for x, (fond, texte) in DPE_COULEURS.items())
    return (f'<span class="dpe" style="{position}" role="img" aria-label="Classe énergie {lettre}">'
            f'<span class="titre-dpe">DPE</span>{cases}</span>')


# Étiquette énergie verticale, comme sur une annonce : les sept barres de A à G, de plus en plus
# longues, et la classe du bien repérée par une flèche (demande du président, 06/11).
STYLE_DPE_V = """
.dpe-v { margin: 0; min-width: 0; }
.dpe-v figcaption { font-size: var(--fs-mini); color: var(--dim); text-transform: uppercase; letter-spacing: .16em;
                    margin-bottom: var(--esp-2); }
.dpe-v .bornes { font-size: 10px; color: var(--dim); margin: 2px 0; }
.dpe-v ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 3px; }
.dpe-v li { display: flex; align-items: center; gap: 8px; height: 20px; }
.dpe-v .barre { height: 100%; display: flex; align-items: center; padding-left: 7px; font-size: 12px; font-weight: 700;
                clip-path: polygon(0 0, calc(100% - 9px) 0, 100% 50%, calc(100% - 9px) 100%, 0 100%); opacity: .82; }
.dpe-v li.actif { height: 26px; }
.dpe-v li.actif .barre { opacity: 1; font-size: 14px; }
.dpe-v .fleche { display: flex; align-items: center; height: 26px; padding: 0 10px 0 14px; font-size: 15px; font-weight: 800;
                 color: var(--blanc); background: var(--panel2); border: 1px solid var(--filet);
                 clip-path: polygon(10px 0, 100% 0, 100% 100%, 10px 100%, 0 50%); }
"""
DPE_LARGEURS = {"A": 34, "B": 45, "C": 56, "D": 67, "E": 78, "F": 89, "G": 100}


def dpe_vertical(lettre) -> str:
    """L'étiquette énergie verticale, la classe du bien fléchée. Rien si la classe n'est pas une lettre de A à G."""
    lettre = str(lettre or "").strip().upper()
    if lettre not in DPE_COULEURS:
        return ""
    lignes = "".join(
        f'<li class="{"actif" if x == lettre else ""}"><span class="barre" style="width:{DPE_LARGEURS[x] * 0.62:.0f}%;'
        f'background:{fond};color:{texte}">{x}</span>'
        f'{f"<span class=fleche>{x}</span>" if x == lettre else ""}</li>'
        for x, (fond, texte) in DPE_COULEURS.items())
    return (f'<figure class="dpe-v" role="img" aria-label="Diagnostic de performance énergétique : classe {lettre}">'
            f'<figcaption>Étiquette énergie</figcaption><div class="bornes">Logement économe</div>'
            f'<ol aria-hidden="true">{lignes}</ol><div class="bornes">Logement énergivore</div></figure>')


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
            f'<title>{e(titre)}</title>\n<style>{VARIABLES}{BASE}{STYLE_PICTO}{STYLE_DPE}{STYLE_DPE_V}{style}</style></head>\n'
            f'<body>\n{corps}\n{SCRIPT_PONT if boutons else ""}\n{SCRIPT_HAUTEUR}\n</body></html>\n')
