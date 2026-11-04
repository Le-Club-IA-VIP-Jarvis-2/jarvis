"""Carte « aperçu du mail » : ce qui va partir, avant le oui de l'agent.

Elle montre l'objet, l'expéditeur, le destinataire, les biens, le texte du mail
et la pièce jointe PDF, avec deux boutons, « Envoyer » et « Modifier ». Ils
passent par le pont des cartes du socle (gabarit_carte.SCRIPT_PONT, puis
main.carte_action) : un clic sur Envoyer renvoie à Jarvis la même phrase qu'un
« oui » dit à voix haute, et Jarvis lance le même envoi (--confirme).

Après l'envoi, la même carte est redessinée sans boutons, avec l'état final.
"""

from __future__ import annotations

import re

from carte import faits
from gabarit_carte import e, page, picto

# À reprendre par Daniel : mise en page propre à l'aperçu du mail.
STYLE = """
.entetes { display: grid; grid-template-columns: max-content 1fr; gap: var(--esp-2) var(--esp-4);
           font-size: var(--fs-base); }
.entetes dt { color: var(--dim); font-size: var(--fs-petit); text-transform: uppercase; letter-spacing: .12em;
              padding-top: 2px; }
.entetes dd { font-weight: 600; min-width: 0; overflow-wrap: anywhere; }
.entetes dd .note-demo { display: block; color: var(--warn); font-weight: 400; font-size: var(--fs-petit); }
.biens { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: var(--esp-3); }
.mini { border: 1px solid var(--line2); border-radius: var(--rayon-petit); overflow: hidden; background: var(--panel2); }
.mini img, .mini .picto { width: 100%; height: 96px; object-fit: cover; display: grid; border: 0; border-radius: 0; }
.mini .t { padding: var(--esp-2) var(--esp-3); }
.mini .p { font-size: var(--fs-prix-petit); font-weight: 750; color: var(--accent); }
.mini .l { font-size: var(--fs-petit); color: var(--dim); }
@media (max-width: 560px) {
  .mini { display: grid; grid-template-columns: 96px 1fr; }
  .mini img, .mini .picto { height: 100%; min-height: 76px; }
}
.actions.haut-de-carte { margin-top: var(--esp-4); }
.papier ol { padding-left: 1.6em; } .papier p { margin: 0 0 .7em; } .papier li { margin-bottom: .6em; }
.papier { background: var(--papier); color: var(--papier-texte); border-radius: var(--rayon-petit); padding: var(--esp-4);
          max-height: 340px; overflow: auto; font-size: var(--fs-petit); }
.pj { display: flex; align-items: center; gap: var(--esp-3); flex-wrap: wrap; }
.pj .fichier { font-weight: 600; }
.pj .taille { color: var(--dim); font-size: var(--fs-petit); }
.fait { color: var(--ok); font-weight: 600; margin-top: var(--esp-5); font-size: var(--fs-base); }
"""


def corps_du_mail(mail_html: str) -> str:
    """Le contenu du <body> du mail HTML, pour l'afficher dans la carte."""
    m = re.search(r"<body[^>]*>(.*)</body>", mail_html, re.S)
    return m.group(1) if m else mail_html


def taille_lisible(octets: int) -> str:
    return f"{octets / 1024:.0f} Ko" if octets < 1024 * 1024 else f"{octets / 1024 / 1024:.1f} Mo"


def carte_mail_html(*, nom: str, objet: str, expediteur: str, destinataire: str, note_envoi: str,
                    biens: list[dict], mail_html: str, pj: dict | None, nom_fiche: str,
                    envoye: dict | None = None) -> str:
    """La carte d'aperçu. `envoye` (date, fichier, texte) : l'état après l'envoi, sans boutons."""
    minis = "".join(
        f'<div class="mini">{"<img src=%s alt=%s>" % (chr(34) + r["photo_data"] + chr(34), chr(34) + chr(34)) if r.get("photo_data") else "<span class=picto>" + picto(r.get("type_bien")) + "</span>"}'
        f'<div class="t"><div class="p">{e(r["prix"])}</div><div class="l">{e(r["lieu"])}</div>'
        f'<div class="l">{faits({**r, "type_bien": None})}</div></div></div>'
        for r in biens)
    if pj:
        piece = (f'<div class="pj"><span class="fichier">{e(pj["nom"])}</span>'
                 f'<span class="taille">PDF, {e(taille_lisible(pj["taille"]))}</span>'
                 f'<button class="lien" data-jarvis-document="{e(pj["chemin"])}">Voir le PDF</button></div>')
    else:
        piece = '<p class="vide">Pas de pièce jointe : le PDF n&#x27;a pas pu être produit.</p>'
    if envoye:
        statut = f'<span class="statut ok">{e(envoye["titre"])}</span>'
        pied = (f'<p class="fait">{e(envoye["texte"])}</p>'
                f'<p class="note">Copie enregistrée : {e(envoye["fichier"])}</p>')
    else:
        statut = '<span class="statut attente">En attente de votre accord</span>'
        pied = ('<div class="actions haut-de-carte">'
                '<button class="bouton principal" data-jarvis-action="envoyer">Envoyer</button>'
                '<button class="bouton" data-jarvis-action="modifier">Modifier</button></div>'
                '<p class="note">Envoyer a le même effet que dire « oui » à Jarvis.</p>')
    n = len(biens)
    corps = f"""<header class="entete">
  <div><div class="kicker">Mail de sélection</div><h1>Pour {e(nom)}</h1>
  <div class="sous">{n} bien{"s" if n > 1 else ""} et la sélection en PDF</div></div>
  {statut}
</header>
<section class="boite"><dl class="entetes">
  <dt>Objet</dt><dd>{e(objet)}</dd>
  <dt>À</dt><dd>{e(destinataire)}<span class="note-demo">{e(note_envoi)}</span></dd>
  <dt>De</dt><dd>{e(expediteur)}</dd>
</dl></section>
{pied}
<h2>Les biens ({n})</h2>
<div class="biens">{minis}</div>
<h2>Pièce jointe</h2>
{piece}
<h2>Le texte</h2>
<div class="papier">{corps_du_mail(mail_html)}</div>
<footer><span>fiche {e(nom_fiche)}</span><span>Données fictives de démonstration</span></footer>"""
    return page(f"Mail pour {nom}", corps, STYLE, boutons=not envoye)
