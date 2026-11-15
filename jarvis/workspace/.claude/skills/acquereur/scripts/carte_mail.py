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
.accord { display: grid; grid-template-columns: 1fr auto; gap: var(--esp-5); align-items: center; }
.entetes { display: grid; grid-template-columns: max-content 1fr; gap: var(--esp-3) var(--esp-5);
           font-size: var(--fs-base); }
.entetes dt { color: var(--dim); font-size: var(--fs-mini); text-transform: uppercase; letter-spacing: .16em;
              padding-top: 4px; }
.entetes dd { font-weight: 600; color: var(--blanc); min-width: 0; overflow-wrap: anywhere; }
.entetes dd .note-demo { display: block; color: var(--warn); font-weight: 400; font-size: var(--fs-mini); margin-top: 2px; }
.boite.attente { border-color: var(--warn-bord);
                 background: linear-gradient(180deg, rgba(255,200,87,.05), transparent 55%), var(--verre), var(--panel); }
.accord .actions { margin-top: 0; flex-direction: column; align-items: stretch; min-width: 210px; }
.accord .note { text-align: center; margin-top: 0; }
.biens { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr)); gap: var(--esp-4); }
.mini { border: 1px solid var(--filet); border-radius: var(--rayon-petit); overflow: hidden;
        background: var(--verre), var(--panel); box-shadow: var(--ombre); }
.mini .ph { position: relative; aspect-ratio: 16 / 9; background: var(--panel2); }
.mini img, .mini .picto { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;
                          object-position: 50% 0; display: grid; border: 0; border-radius: 0; }
.mini .t { padding: var(--esp-3) var(--esp-4) var(--esp-4); display: grid; gap: 2px; }
.mini .p { font-size: var(--fs-prix-petit); font-weight: 700; color: var(--blanc); letter-spacing: -.01em; }
.mini .l { font-size: var(--fs-petit); color: var(--texte-doux); }
.mini .l.d { color: var(--dim); font-size: var(--fs-mini); }
@media (max-width: 560px) {
  .accord { grid-template-columns: 1fr; }
  .mini { display: grid; grid-template-columns: 116px 1fr; }
  .mini .ph { aspect-ratio: auto; min-height: 92px; overflow: hidden; }
  .mini .ph img { height: 116%; }
}
.papier ol { padding-left: 1.6em; } .papier p { margin: 0 0 .7em; } .papier li { margin-bottom: .6em; }
.papier { background: var(--papier); color: var(--papier-texte); border-radius: var(--rayon-petit); padding: var(--esp-5);
          font-size: var(--fs-petit); box-shadow: 0 24px 48px -28px rgba(0,0,0,.8); }
.pj { display: flex; align-items: center; gap: var(--esp-4); flex-wrap: wrap; border: 1px solid var(--filet);
      border-radius: var(--rayon-petit); padding: var(--esp-3) var(--esp-4); background: var(--verre); }
.pj .doc { width: 34px; height: 42px; border-radius: 6px; border: 1px solid var(--accent-bord); display: grid; place-items: center;
           font-size: 10px; font-weight: 700; letter-spacing: .08em; color: var(--accent); background: var(--accent-fond); }
.pj .fichier { font-weight: 600; color: var(--blanc); }
.pj .taille { color: var(--dim); font-size: var(--fs-petit); }
.fait { color: var(--ok); font-weight: 600; font-size: var(--fs-base); }
.voir-mail { margin-top: var(--esp-6); }
.boite .fait { margin-top: var(--esp-4); }
.voir-mail summary { display: inline-block; list-style: none; font-size: var(--fs-petit); min-height: 44px; line-height: 44px; }
.voir-mail summary::-webkit-details-marker { display: none; }
.voir-mail[open] summary { margin-bottom: var(--esp-3); }
"""


def corps_du_mail(mail_html: str) -> str:
    """Le contenu du <body> du mail HTML, pour l'afficher dans la carte."""
    m = re.search(r"<body[^>]*>(.*)</body>", mail_html, re.S)
    return m.group(1) if m else mail_html


def taille_lisible(octets: int) -> str:
    return f"{octets / 1024:.0f} Ko" if octets < 1024 * 1024 else f"{octets / 1024 / 1024:.1f} Mo"


def carte_mail_html(*, nom: str, objet: str, expediteur: str, destinataire: str, note_envoi: str,
                    biens: list[dict], mail_html: str, pj: dict | None, nom_fiche: str,
                    envoye: dict | None = None, pieces_extra: list[dict] | None = None) -> str:
    """La carte d'aperçu. `envoye` (date, fichier, texte) : l'état après l'envoi, sans boutons."""
    minis = "".join(
        f'<div class="mini"><div class="ph">{"<img src=%s alt=%s>" % (chr(34) + r["photo_data"] + chr(34), chr(34) + chr(34)) if r.get("photo_data") else "<span class=picto>" + picto(r.get("type_bien")) + "</span>"}</div>'
        f'<div class="t"><div class="p">{e(r["prix"])}</div><div class="l">{e(r["lieu"])}</div>'
        f'<div class="l d">{faits({**r, "type_bien": None})}</div></div></div>'
        for r in biens)
    if pj:
        piece = (f'<div class="pj"><span class="doc">PDF</span><span class="fichier">{e(pj["nom"])}</span>'
                 f'<span class="taille">PDF, {e(taille_lisible(pj["taille"]))}</span>'
                 f'<button class="lien" data-jarvis-document="{e(pj["chemin"])}">Voir le PDF</button></div>')
    else:
        piece = '<p class="vide">Pas de pièce jointe : le PDF n&#x27;a pas pu être produit.</p>'
    for extra in pieces_extra or []:
        piece += (f'<div class="pj"><span class="doc">PDF</span><span class="fichier">{e(extra["nom"])}</span>'
                  f'<span class="taille">PDF, {e(taille_lisible(extra["taille"]))}</span>'
                  f'<button class="lien" data-jarvis-document="{e(extra["chemin"])}">Voir le PDF</button></div>')
    if envoye:
        statut = f'<span class="statut ok">{e(envoye["titre"])}</span>'
        pied = (f'<div><p class="fait">{e(envoye["texte"])}</p>'
                f'{"" if envoye.get("simule") else "<p class=note>Copie enregistrée : " + e(envoye["fichier"]) + "</p>"}</div>')
    else:
        statut = '<span class="statut attente">En attente de votre accord</span>'
        pied = ('<div class="actions">'
                '<button class="bouton principal" data-jarvis-action="envoyer">Envoyer</button>'
                '<button class="bouton" data-jarvis-action="modifier">Modifier</button>'
                '<p class="note">Envoyer a le même effet que dire « oui » à Jarvis.</p></div>')
    n = len(biens)
    corps = f"""<header class="entete">
  <div><div class="kicker">Mail de sélection</div><h1>Pour {e(nom)}</h1>
  <div class="sous">{n} bien{"s" if n > 1 else ""} et la sélection en PDF</div></div>
  {statut}
</header>
<section class="boite{"" if envoye else " accord attente"}"><dl class="entetes">
  <dt>Objet</dt><dd>{e(objet)}</dd>
  <dt>À</dt><dd>{e(destinataire)}{f'<span class="note-demo">{e(note_envoi)}</span>' if note_envoi else ""}</dd>
  <dt>De</dt><dd>{e(expediteur)}</dd>
</dl>{pied}</section>
<h2>Les biens ({n})</h2>
<div class="biens">{minis}</div>
<h2>Pièce{'s' if pieces_extra else ''} jointe{'s' if pieces_extra else ''}</h2>
{piece}
{f'<details class="voir-mail"><summary class="lien">Voir le mail</summary><div class="papier">{corps_du_mail(mail_html)}</div></details>'
  if envoye else f'<h2>Le texte</h2><div class="papier">{corps_du_mail(mail_html)}</div>'}
<footer><span>fiche {e(nom_fiche)}</span></footer>"""
    # Le PDF reste ouvrable après l'envoi, même sans boutons Envoyer/Modifier.
    return page(f"Mail pour {nom}", corps, STYLE, boutons=True)
