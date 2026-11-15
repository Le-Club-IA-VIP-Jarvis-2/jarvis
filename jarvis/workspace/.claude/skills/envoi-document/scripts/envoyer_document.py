"""Envoi par mail d'un avis de valeur ou d'un mandat au propriétaire, comme la sélection des acquéreurs.

Demande du président (06/11) : simuler l'envoi du mandat et de l'estimation comme pour
l'acquéreur. Deux temps, toujours :

    python .claude/skills/envoi-document/scripts/envoyer_document.py estimations/<fiche>.json --apercu
    python .claude/skills/envoi-document/scripts/envoyer_document.py mandats/<fiche>.json --confirme

--apercu dessine la carte du mail (objet, destinataire, texte, PDF joint) avec les boutons
Envoyer et Modifier, et ne fait rien d'autre. --confirme, seulement après le « oui » de
l'agent, envoie par le même module que les acquéreurs (acquereur/scripts/envoi.py, donc
le même réglage JARVIS_DEMO_ENVOI_SIMULE), garde une copie .eml dans <dossier>/envois/ et
redessine la carte avec l'état final. La fiche n'est jamais modifiée : un mandat validé
est figé (empreinte du registre).

Répond toujours par un JSON sur la sortie standard (success, resume_oral, carte...).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
from email.message import EmailMessage
from email.utils import format_datetime

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parents[1] / "acquereur" / "scripts"))

import envoi  # noqa: E402
from carte_mail import STYLE, corps_du_mail, taille_lisible  # noqa: E402
from commun import WORKSPACE, echec, repondre, sortie_utf8, valeur  # noqa: E402
from documents_pdf import agence  # noqa: E402
from gabarit_carte import DPE_COULEURS, e, page, photo_illustration  # noqa: E402

GENRES = {
    "estimations": {"quoi": "l'avis de valeur", "kicker": "Mail de l'avis de valeur"},
    # Président, 06/11 : le mandat part avec une signature électronique (fictive pour l'instant).
    "mandats": {"quoi": "le mandat", "kicker": "Mail du mandat"},
}


def euros(n) -> str:
    return f"{int(n):,}".replace(",", " ") + " €"


def lire_fiche(chemin: pathlib.Path) -> dict:
    try:
        return json.loads(chemin.read_text("utf-8"))
    except (OSError, ValueError):
        echec(f"Fiche illisible : {chemin.name}")


def proprietaire(fiche: dict) -> dict:
    p = (fiche.get("proprietaires") or [{}])[0] or {}
    civ = {"monsieur": "Monsieur", "madame": "Madame"}.get(valeur(p, "civilite"), "")
    nom = valeur(p, "nom", "") or ""
    prenom = valeur(p, "prenom", "") or ""
    return {"email": valeur(p, "email"), "salut": f"Bonjour {civ} {nom}".strip() if civ and nom else "Bonjour",
            "nom": " ".join(x for x in (civ, prenom, nom) if x) or "le propriétaire",
            "qui": " ".join(x for x in ({"Monsieur": "monsieur", "Madame": "madame"}.get(civ, ""), nom) if x)
            or "le propriétaire"}


def adresse_bien(fiche: dict) -> str:
    b = fiche.get("bien") or {}
    return " ".join(str(x) for x in (valeur(b, "voie"), valeur(b, "code_postal"), valeur(b, "ville")) if x)


def trouver_pdf(genre: str, chemin: pathlib.Path, fiche: dict, workspace: pathlib.Path) -> pathlib.Path | None:
    if genre == "estimations":
        pdf = chemin.parent / "documents" / f"{chemin.stem}-avis-de-valeur.pdf"
        return pdf if pdf.is_file() else None
    numero = valeur(fiche.get("feature") or {}, "numero_mandat")
    if isinstance(numero, int) and not isinstance(numero, bool):
        pdf = chemin.parent / f"mandat-{numero:04d}.pdf"
        return pdf if pdf.is_file() else None
    return None


def _carte_bien(genre: str, fiche: dict, cle: str) -> str:
    """Le bloc du bien dans le mail, comme une carte de la sélection des acquéreurs."""
    b, f = fiche.get("bien") or {}, fiche.get("feature") or {}
    type_bien = valeur(b, "type_bien")
    photo = photo_illustration(type_bien, cle) if type_bien else None
    if genre == "estimations":
        montant, etiquette = valeur(f, "prix"), "Valeur estimée"
    else:
        montant, etiquette = valeur(b, "prix_vente_eur"), "Prix de vente"
    details = " · ".join(x for x in (
        str(type_bien).replace("_", " ").capitalize() if type_bien else None,
        f"{valeur(b, 'pieces')} pièces" if valeur(b, "pieces") else None,
        f"{valeur(b, 'surface_habitable_m2')} m²" if valeur(b, "surface_habitable_m2") else None) if x)
    dpe = str(valeur(b, "dpe") or "").upper()
    pastille = ""
    if dpe in DPE_COULEURS:
        fond, texte = DPE_COULEURS[dpe]
        pastille = (f'<span style="display:inline-block;margin-top:8px;padding:2px 7px;border-radius:4px;'
                    f'background:{fond};color:{texte};font-size:12px">DPE {dpe}</span>')
    img = (f'<img src="{photo}" width="150" alt="" style="display:block;width:150px;height:100px;'
           f'object-fit:cover;border-radius:6px">' if photo else "")
    prix = (f'<div style="font-size:11px;letter-spacing:1px;color:#8a92a3;text-transform:uppercase">{e(etiquette)}</div>'
            f'<div style="font-size:22px;font-weight:bold;color:#1f2a44">{e(euros(montant))}</div>'
            if isinstance(montant, (int, float)) and not isinstance(montant, bool) else "")
    return f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid #dfe4ec;border-radius:8px;margin:0 0 18px"><tr>
{f'<td width="150" valign="top" style="padding:12px 0 12px 12px">{img}</td>' if img else ""}
<td valign="top" style="padding:12px 14px">{prix}
<div style="font-size:14px;color:#1d2433;margin-top:2px">{e(details)}</div>
<div style="font-size:13px;color:#5b6478">{e(adresse_bien(fiche))}</div>{pastille}</td></tr></table>"""


def textes(genre: str, fiche: dict, p: dict, ag: dict, cle: str = "") -> tuple[str, str, str]:
    """Objet, HTML et texte du mail. Même mise en page que le mail des acquéreurs (06/11)."""
    adresse = adresse_bien(fiche)
    pour = f" pour votre bien situé {adresse}" if adresse else ""
    if genre == "estimations":
        objet, bandeau = "Votre avis de valeur", "Votre avis de valeur"
        # La valeur est dans le bloc du bien : pas de phrase qui la répète au-dessus.
        lignes = [f"Suite à notre rendez-vous, vous trouverez ci-joint l'avis de valeur{pour}."]
        lignes.append("Je reste à votre disposition pour en parler et pour préparer la mise en vente.")
        apres = "Le détail de l'estimation est dans le PDF joint à ce mail."
    else:
        numero = valeur(fiche.get("feature") or {}, "numero_mandat")
        objet = f"Votre mandat de vente n° {numero}" if numero else "Votre mandat de vente"
        bandeau = f"Mandat de vente n° {numero}" if numero else "Mandat de vente"
        lignes = [f"Vous trouverez ci-joint le mandat simple de vente{pour}"
                  + (f", enregistré sous le numéro {numero}." if numero else "."),
                  "La signature électronique n'est pas encore disponible dans Jarvis.",
                  "Je reste à votre disposition pour toute question."]
        apres = ""
    nom_agence = ag.get("nom_commercial") or "Votre agence"
    tel = str(ag.get("telephone") or "").replace(" ", "")
    if tel.isdigit() and len(tel) == 10:
        tel = "\u00a0".join(tel[i:i + 2] for i in range(0, 10, 2))
    coord = " · ".join(e(x) for x in (tel, ag.get("email")) if x)
    paras = "".join(f'<p style="margin:0 0 12px">{e(x)}</p>' for x in lignes[:-1])
    html = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#f3f5f9">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f5f9"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;background:#ffffff;border-radius:10px;font-family:Arial,Helvetica,sans-serif;color:#1d2433;font-size:15px;line-height:1.5">
<tr><td style="background:#1f2a44;border-radius:10px 10px 0 0;padding:18px 24px">
  <div style="font-size:18px;font-weight:bold;color:#ffffff;letter-spacing:1px">{e(nom_agence.upper())}</div>
  <div style="font-size:13px;color:#c9d6ea">{e(bandeau)}</div>
</td></tr>
<tr><td style="padding:22px 24px 6px">
  <p style="margin:0 0 12px">{e(p['salut'])},</p>
  {paras}
  {_carte_bien(genre, fiche, cle)}
  <p style="margin:0 0 18px">{e(lignes[-1])}</p>
  <p style="margin:0 0 4px">Bien cordialement,</p>
  <p style="margin:0;font-weight:bold;color:#1f2a44">Votre conseiller, {e(nom_agence)}</p>
  {f'<p style="margin:0 0 6px;font-size:13px;color:#5b6478">{coord}</p>' if coord else ""}
</td></tr>
<tr><td style="padding:14px 24px 18px;border-top:1px solid #e3e7ef;font-size:11px;color:#8a92a3">{e(apres or "Document joint au format PDF.")} Photo non contractuelle.</td></tr>
</table></td></tr></table>
</body></html>
"""
    texte = "\n".join([f"{p['salut']},", "", *lignes, "", "Bien cordialement,", f"Votre conseiller, {nom_agence}",
                       " · ".join(x for x in (tel, ag.get("email")) if x)])
    return objet, html, texte


def carte(*, genre: str, nom: str, objet: str, expediteur: str, destinataire: str, mail_html: str,
          pj: dict | None, nom_fiche: str, envoye: dict | None = None, pieces_extra=()) -> str:
    g = GENRES[genre]
    if pj:
        piece = (f'<div class="pj"><span class="doc">PDF</span><span class="fichier">{e(pj["nom"])}</span>'
                 f'<span class="taille">PDF, {e(taille_lisible(pj["taille"]))}</span>'
                 f'<button class="lien" data-jarvis-document="{e(pj["chemin"])}">Voir le PDF</button></div>')
    else:
        piece = '<p class="vide">Pas de pièce jointe.</p>'
    for extra in pieces_extra:
        piece += (f'<div class="pj"><span class="doc">PDF</span><span class="fichier">{e(extra["nom"])}</span>'
                  f'<span class="taille">PDF, {e(taille_lisible(extra["taille"]))}</span>'
                  f'<button class="lien" data-jarvis-document="{e(extra["chemin"])}">Voir le PDF</button></div>')
    if envoye:
        statut = f'<span class="statut ok">{e(envoye["titre"])}</span>'
        pied = f'<div><p class="fait">{e(envoye["texte"])}</p></div>'
    else:
        statut = '<span class="statut attente">En attente de votre accord</span>'
        pied = ('<div class="actions">'
                '<button class="bouton principal" data-jarvis-action="envoyer">Envoyer</button>'
                '<button class="bouton" data-jarvis-action="modifier">Modifier</button>'
                '<p class="note">Envoyer a le même effet que dire « oui » à Jarvis.</p></div>')
    corps = f"""<header class="entete">
  <div><div class="kicker">{e(g["kicker"])}</div><h1>Pour {e(nom)}</h1>
  <div class="sous">{e(g["quoi"][0].upper() + g["quoi"][1:])}{"" if genre == "mandats" else " en PDF"}</div></div>
  {statut}
</header>
<section class="boite{"" if envoye else " accord attente"}"><dl class="entetes">
  <dt>Objet</dt><dd>{e(objet)}</dd>
  <dt>À</dt><dd>{e(destinataire)}</dd>
  <dt>De</dt><dd>{e(expediteur)}</dd>
</dl>{pied}</section>
<h2>Pièce jointe</h2>
{piece}
{f'<details class="voir-mail"><summary class="lien">Voir le mail</summary><div class="papier">{corps_du_mail(mail_html)}</div></details>'
  if envoye else f'<h2>Le texte</h2><div class="papier">{corps_du_mail(mail_html)}</div>'}
<footer><span>fiche {e(nom_fiche)}</span></footer>"""
    return page(f"Mail pour {nom}", corps, STYLE, boutons=not envoye)


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fiche", help="estimations/<fiche>.json ou mandats/<fiche>.json")
    parser.add_argument("--apercu", action="store_true", help="montrer le mail sans l'envoyer")
    parser.add_argument("--confirme", action="store_true", help="l'agent a dit oui à l'envoi")
    parser.add_argument("--destinataire", help="adresse pour ce mail seulement, sans modifier la fiche")
    parser.add_argument("--joindre", action="append", help="PDF supplémentaire relatif au workspace, répétable")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.apercu == args.confirme:
        echec("Choisir --apercu ou --confirme.")

    workspace = pathlib.Path(args.workspace).resolve()
    chemin = (workspace / args.fiche).resolve()
    genre = chemin.parent.name
    if genre not in GENRES or workspace not in chemin.parents or chemin.suffix != ".json":
        echec("Fiche attendue : estimations/<fiche>.json ou mandats/<fiche>.json")
    if not chemin.is_file():
        echec(f"Fiche introuvable : {args.fiche}")
    fiche = lire_fiche(chemin)
    p = proprietaire(fiche)
    # L'adresse du brouillon est séparée de la fiche : un envoi à un collègue
    # ne doit jamais remplacer l'adresse du propriétaire ni modifier un mandat figé.
    brouillon = chemin.parent / "envois" / f"{chemin.stem}-destinataire.json"
    options = {}
    if brouillon.is_file():
        try:
            options = json.loads(brouillon.read_text(encoding="utf-8"))
            if not isinstance(options, dict):
                options = {}
        except (OSError, ValueError):
            options = {}
    if args.destinataire is not None:
        adresse = args.destinataire.strip()
        if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", adresse):
            echec("Adresse de destinataire invalide.")
        options["destinataire"] = adresse
    if args.joindre is not None:
        options["pieces"] = args.joindre
    adresse = options.get("destinataire", "")
    if isinstance(adresse, str) and re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", adresse):
        p["email"] = adresse
    extras = []
    for rel in options.get("pieces", []):
        if not isinstance(rel, str) or not re.fullmatch(r"(?:estimations/documents|mandats|acquereurs/documents)/[A-Za-z0-9_.-]+\.pdf", rel):
            echec("Pièce jointe hors des documents autorisés.")
        piece = (workspace / rel).resolve()
        if workspace not in piece.parents or not piece.is_file():
            echec("Pièce jointe introuvable.")
        extras.append(piece)
    if args.destinataire is not None or args.joindre is not None:
        brouillon.parent.mkdir(parents=True, exist_ok=True)
        brouillon.write_text(json.dumps(options, ensure_ascii=False), encoding="utf-8")
    if not p["email"]:
        repondre({"success": False, "manque": "email",
                  "resume_oral": f"Je n'ai pas l'adresse mail de {p['qui']}. Quelle est-elle ?"}, code=1)
    pdf = trouver_pdf(genre, chemin, fiche, workspace)
    if not pdf:
        quoi = "l'avis de valeur" if genre == "estimations" else "le mandat validé"
        repondre({"success": False, "manque": "pdf",
                  "resume_oral": f"Je n'ai pas encore {quoi} en PDF : il faut d'abord le générer."}, code=1)
    pj = {"nom": pdf.name, "taille": pdf.stat().st_size, "chemin": pdf.relative_to(workspace).as_posix()}
    extras = [piece for piece in extras if piece != pdf]
    pjs_extra = [{"nom": piece.name, "taille": piece.stat().st_size,
                  "chemin": piece.relative_to(workspace).as_posix()} for piece in extras]

    ag = agence()
    expediteur = f"{ag.get('nom_commercial') or 'Votre agence'} <{ag.get('email') or 'agence@exemple.fr'}>"
    objet, corps_html, corps_texte = textes(genre, fiche, p, ag, chemin.name)
    config_envoi = envoi.reglages()
    if config_envoi.get('mode') == 'smtp' and config_envoi.get('smtp_expediteur'):
        expediteur = config_envoi['smtp_expediteur']
    if genre == 'estimations' and any(piece.parent.name == 'mandats' for piece in extras):
        objet = "Votre avis de valeur et votre mandat de vente"
        corps_html = corps_html.replace(e("vous trouverez ci-joint l'avis de valeur"), e("vous trouverez ci-joint l'avis de valeur et le mandat de vente"))
        corps_texte = corps_texte.replace("vous trouverez ci-joint l'avis de valeur", "vous trouverez ci-joint l'avis de valeur et le mandat de vente")
    maintenant = dt.datetime.now().astimezone()
    cartes = chemin.parent / "cartes"
    cartes.mkdir(parents=True, exist_ok=True)
    cible_carte = cartes / f"{chemin.stem}-mail.html"
    carte_rel = cible_carte.relative_to(workspace).as_posix()

    def dessiner(envoye=None):
        cible_carte.write_text(carte(genre=genre, nom=p["nom"], objet=objet, expediteur=expediteur,
                                     destinataire=p["email"], mail_html=corps_html, pj=pj,
                                     nom_fiche=chemin.name, envoye=envoye, pieces_extra=pjs_extra), "utf-8")

    quoi = GENRES[genre]["quoi"]
    signature = envoi.signature_apercu(p['email'], objet, corps_texte, [pdf, *extras])
    if args.apercu:
        options['signature_apercu'] = signature
        brouillon.parent.mkdir(parents=True, exist_ok=True)
        brouillon.write_text(json.dumps(options, ensure_ascii=False), encoding='utf-8')
        dessiner()
        repondre({"success": True, "apercu": True, "carte": carte_rel, "objet": objet,
                  "destinataire": p["email"], "piece_jointe": pj["chemin"],
                  "resume_oral": f"Voici le mail pour {p['qui']}, avec {quoi}"
                                 f"{'' if genre == 'mandats' else ' en PDF'}. Je l'envoie ?"})

    if config_envoi.get('reel') and (args.destinataire is not None or args.joindre is not None or options.get('signature_apercu') != signature):
        echec("Le destinataire ou les documents ont changé : affiche d'abord un nouvel aperçu avant confirmation.")
    msg = EmailMessage()
    msg["From"] = expediteur
    msg["To"] = p["email"]
    msg["Subject"] = objet
    msg["Date"] = format_datetime(maintenant)
    msg.set_content(corps_texte)
    msg.add_alternative(corps_html, subtype="html")
    msg.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name)
    for piece in extras:
        msg.add_attachment(piece.read_bytes(), maintype="application", subtype="pdf", filename=piece.name)
    envois = chemin.parent / "envois"
    envois.mkdir(parents=True, exist_ok=True)
    base = envois / f"{chemin.stem}-{maintenant:%Y%m%d-%H%M%S}"
    base.with_suffix(".eml").write_bytes(bytes(msg))
    resultat = envoi.envoyer(objet, corps_html, corps_texte, p["email"], [pdf, *extras])
    if resultat['envoye'] and config_envoi.get('reel'):
        options.pop('signature_apercu', None)
        brouillon.write_text(json.dumps(options, ensure_ascii=False), encoding='utf-8')
    base.with_suffix(".json").write_text(json.dumps(
        {"date": maintenant.isoformat(timespec="minutes"), "fiche": chemin.name, "objet": objet,
         "destinataire_prevu": p["email"], **resultat}, ensure_ascii=False, indent=2) + "\n", "utf-8")

    if resultat.get("simule"):
        dessiner({"titre": "Envoi simulé", "texte": "Simulation uniquement : aucun mail n'a été envoyé."})
        oral = "L'envoi est simulé : aucun mail n'a été envoyé."
    elif resultat["envoye"] and genre == "mandats":
        dessiner({"titre": "Mail envoyé" if config_envoi.get('reel') else "Mail envoyé en test",
                  "texte": f"Envoyé à {resultat['destinataire']} à {maintenant:%H} h {maintenant:%M}. "
                           "La signature électronique n'est pas disponible."})
        oral = f"Le mail est parti vers {resultat['destinataire']}. La signature électronique n'est pas disponible."
    elif resultat["envoye"]:
        dessiner({"titre": f"Envoyé à {maintenant:%H} h {maintenant:%M}",
                  "texte": f"Envoyé à {resultat['destinataire']}, avec {quoi} en PDF."})
        oral = f"Le mail est envoyé à {resultat['destinataire']}, avec {quoi} en PDF."
    else:
        dessiner({"titre": "Mail non envoyé", "texte": f"Le message est enregistré, mais l'envoi a échoué : {resultat['detail']}"})
        oral = f"Le mail pour {p['qui']} n'a pas été envoyé. Il reste enregistré."
    repondre({"success": True, "envoye": resultat["envoye"], "simule": bool(resultat.get("simule")), "carte": carte_rel,
              "fichier": base.with_suffix(".eml").relative_to(workspace).as_posix(), "resume_oral": oral})


if __name__ == "__main__":
    main()
