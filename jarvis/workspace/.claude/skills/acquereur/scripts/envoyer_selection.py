#!/usr/bin/env python3
"""Envoie (ou prépare) le mail de sélection pour l'acquéreur, après l'accord de l'agent.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python .claude/skills/acquereur/scripts/envoyer_selection.py acquereurs/2026-11-03-01.json --confirme
    ... --retirer 2            # sans le bien n° 2 de la carte
    ... --biens bien-04,bien-01  # exactement ces biens, pistes proches comprises

Par défaut (JARVIS_ENVOI=fichier), rien ne part : le mail est écrit en .eml et en
.html dans acquereurs/envois/. Avec JARVIS_ENVOI=composio ou smtp, il part
vraiment, mais toujours vers JARVIS_ENVOI_DESTINATAIRE_TEST, jamais vers
l'acquéreur (voir envoi.py). Une copie .eml est gardée dans tous les cas.
Sans --confirme, le script refuse : l'agent doit avoir dit oui à voix haute.

    ... --apercu               # rien ne part : la carte montre le mail avant le oui

Avec --apercu, le mail est préparé exactement comme pour l'envoi (objet,
destinataire, texte, biens, sélection en PDF) et affiché dans une carte avec
les boutons « Envoyer » et « Modifier ». Les biens retenus sont notés dans
feature.apercu_envoi : un --confirme sans --retirer ni --biens envoie alors
exactement ce qui a été montré, que l'accord vienne de la voix ou du bouton.
La sélection en PDF (acquereurs/documents/) est jointe au mail.
"""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import sys
from email.message import EmailMessage
from email.utils import format_datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import envoi  # noqa: E402
from carte import mail_html, mail_texte, nom_contact, photo_du_bien  # noqa: E402
from carte_mail import carte_mail_html  # noqa: E402
from documents_pdf import pdf_selection  # noqa: E402
from commun import (WORKSPACE, champ, echec, ecrire_json, lire_json, renseigne,  # noqa: E402
                    repondre, sortie_utf8, valeur)
from rapprochement import charger_biens, classer, lire_criteres, resume_criteres  # noqa: E402
from rapprocher import agence, dessiner  # noqa: E402
from clients import fait_memoire  # noqa: E402

def _expediteur() -> str:
    """L'agence des mandats, celle qui signe le mail (plus de « démonstration » visible, 06/11)."""
    try:
        from documents_pdf import agence as _ag
        a = _ag()
        return f"{a.get('nom_commercial') or 'Votre agence'} <{a.get('email') or 'agence@exemple.fr'}>"
    except Exception:
        return "Votre agence <agence@exemple.fr>"


EXPEDITEUR = _expediteur()
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def date_lisible(d: dt.datetime) -> str:
    """« 3 novembre à 10 h 12 »."""
    return f"{d.day} {MOIS[d.month - 1]} à {d.hour} h {d.minute:02d}"


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fiche")
    parser.add_argument("--confirme", action="store_true", help="l'agent a dit oui à l'envoi")
    parser.add_argument("--apercu", action="store_true", help="montrer le mail sans l'envoyer")
    parser.add_argument("--retirer", default="", help="rangs à retirer, par exemple 2,3")
    parser.add_argument("--biens", default="", help="références exactes à envoyer")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = parser.parse_args()

    if not args.confirme and not args.apercu:
        echec("Envoi refusé : demande d'abord à l'agent s'il veut envoyer la sélection.")
    if args.confirme and args.apercu:
        echec("Choisis --apercu (montrer le mail) ou --confirme (l'envoyer), pas les deux.")
    workspace = pathlib.Path(args.workspace).resolve()
    dossier = workspace / "acquereurs"
    chemin = (workspace / args.fiche).resolve()
    if chemin.parent != dossier or not chemin.exists():
        echec(f"Fiche acquéreur introuvable : {args.fiche}")
    fiche = lire_json(chemin)
    contact = fiche.get("contact") or {}
    if champ(contact, "email")[0] != "renseigne":
        echec("Adresse mail de l'acquéreur manquante.", manque="contact.email")

    selection = valeur(fiche.get("feature"), "selection")
    if not selection:
        echec("Aucune sélection : lance d'abord rapprocher.py.")

    # Les biens à envoyer : la sélection, moins les rangs retirés, ou une liste explicite.
    # Sans précision, un envoi reprend exactement les biens de l'aperçu montré.
    feature = fiche.setdefault("feature", {})
    apercu = valeur(feature, "apercu_envoi") or {}
    if args.confirme and not args.biens and not args.retirer and apercu.get("biens"):
        refs = list(apercu["biens"])
    elif args.biens:
        refs = [r.strip() for r in args.biens.split(",") if r.strip()]
    else:
        retirer = {int(x) for x in args.retirer.replace(" ", "").split(",") if x.isdigit()}
        refs = [ref for i, ref in enumerate(selection["correspondants"], 1) if i not in retirer]
    if not refs:
        echec("La sélection à envoyer est vide.")

    biens, _ = charger_biens(workspace)
    par_ref = {b["_ref"]: b for b in biens}
    for b in biens:  # un bien du stock devenu mandat garde sa référence d'annonce
        for alias in b.get("_alias", []):
            par_ref.setdefault(alias, b)
    inconnus = [r for r in refs if r not in par_ref]
    if inconnus:
        echec(f"Bien introuvable : {', '.join(inconnus)}")
    refs = list(dict.fromkeys(par_ref[r]["_ref"] for r in refs))  # jamais deux fois le même bien
    crit, souhaites, _ = lire_criteres(fiche)
    retenus = []
    for i, ref in enumerate(refs, 1):
        # classer() rend None pour un bien écarté : on l'envoie quand même si
        # l'agent l'a demandé explicitement, avec sa seule description.
        r = classer(par_ref[ref], crit, souhaites) or classer(par_ref[ref], {}, set())
        r["rang"] = i
        retenus.append(r)

    maintenant = dt.datetime.now().astimezone()
    n = len(retenus)
    for r in retenus:
        r["photo_data"] = photo_du_bien(workspace, r)
    nom = nom_contact(fiche)
    pdf = pdf_selection(workspace, chemin.name, nom, [c["texte"] for c in resume_criteres(fiche)], retenus)
    pj = ({"nom": pdf.name, "taille": pdf.stat().st_size, "chemin": pdf.relative_to(workspace).as_posix()}
          if pdf else None)
    msg = EmailMessage()
    msg["From"] = EXPEDITEUR
    msg["To"] = valeur(contact, "email")
    msg["Subject"] = f"Votre sélection de {n} bien{'s' if n > 1 else ''}"
    msg["Date"] = format_datetime(maintenant)
    corps_html, corps_texte = mail_html(fiche, retenus), mail_texte(fiche, retenus)
    msg["X-Jarvis-Demo"] = "copie locale, donnees fictives"
    msg.set_content(corps_texte)
    msg.add_alternative(corps_html, subtype="html")
    if pdf:
        msg.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name)

    reg = envoi.reglages()
    if reg["mode"] == "fichier" and reg["simule"]:
        note_envoi = ""  # démo du hackathon : l'envoi est simulé, comme s'il partait
    elif reg["mode"] == "fichier" or envoi.manque(reg):
        note_envoi = "Démonstration : rien ne part, le mail est enregistré en fichier."
    else:
        note_envoi = f"Envoi de test : il partira vers {reg['test']}, jamais vers l'acquéreur."

    def dessiner_mail(envoye=None):
        cartes = dossier / "cartes"
        cartes.mkdir(parents=True, exist_ok=True)
        (cartes / f"{chemin.stem}-mail.html").write_text(carte_mail_html(
            nom=nom, objet=msg["Subject"], expediteur=EXPEDITEUR, destinataire=valeur(contact, "email"),
            note_envoi=note_envoi, biens=retenus, mail_html=corps_html, pj=pj, nom_fiche=chemin.name,
            envoye=envoye), "utf-8")

    qui = nom.replace("M. ", "monsieur ", 1).replace("Mme ", "madame ", 1)
    qui = "l'acquéreur" if qui == "Acquéreur sans nom" else qui
    biens_txt = f"{n} bien{'s' if n > 1 else ''}"

    if args.apercu:
        feature["apercu_envoi"] = renseigne({"date": maintenant.isoformat(timespec="minutes"), "biens": refs,
                                             "objet": msg["Subject"], "destinataire": valeur(contact, "email")})
        ecrire_json(chemin, fiche)
        dessiner_mail()
        repondre({
            "success": True,
            "resume_oral": f"Voici le mail pour {qui}, avec {biens_txt} et la sélection en PDF. Je l'envoie ?",
            "apercu": True,
            "carte": f"acquereurs/cartes/{chemin.stem}-mail.html",
            "objet": msg["Subject"],
            "destinataire": valeur(contact, "email"),
            "biens": refs,
            "piece_jointe": pj["chemin"] if pj else None,
        })

    envois = dossier / "envois"
    envois.mkdir(parents=True, exist_ok=True)
    base = envois / f"{chemin.stem}-{maintenant:%Y%m%d-%H%M%S}"
    base.with_suffix(".eml").write_bytes(bytes(msg))
    base.with_suffix(".html").write_text(corps_html, "utf-8")
    resultat = envoi.envoyer(msg["Subject"], corps_html, corps_texte, valeur(contact, "email"))

    historique = valeur(feature, "envois", []) or []
    historique.append({"date": maintenant.isoformat(timespec="minutes"),
                       "date_lisible": date_lisible(maintenant), "biens": refs,
                       "destinataire": resultat["destinataire"], "destinataire_prevu": valeur(contact, "email"),
                       "mode": resultat["mode"], "envoye": resultat["envoye"], "detail": resultat["detail"],
                       "simule": bool(resultat.get("simule")),
                       "fichier": base.with_suffix(".eml").relative_to(workspace).as_posix(),
                       "piece_jointe": pj["chemin"] if pj else None})
    feature["envois"] = renseigne(historique)
    fiche["modifie_le"] = maintenant.date().isoformat()
    ecrire_json(chemin, fiche)

    # La carte acquéreur affiche maintenant l'état de l'envoi, puis la carte du
    # mail, dessinée en dernier, reste à l'écran avec l'état final (sans boutons).
    dessiner(fiche, chemin, workspace)
    eml = base.with_suffix(".eml").relative_to(workspace).as_posix()
    if resultat.get("simule"):
        etat = {"titre": f"Envoyé à {maintenant:%H} h {maintenant:%M}", "simule": True,
                "texte": f"Envoyé à {nom} ({resultat['destinataire']}), avec la sélection en PDF."}
    elif resultat["envoye"]:
        etat = {"titre": "Mail envoyé", "texte": f"Parti vers l'adresse de test {resultat['destinataire']}."}
    else:
        etat = {"titre": "Mail enregistré", "texte": "Prêt et enregistré."
                if resultat["detail"] == "mode fichier" else f"Non envoyé : {resultat['detail']}. Copie enregistrée."}
    dessiner_mail({**etat, "fichier": eml + (f" avec {pj['nom']}" if pj else "")})
    if resultat.get("simule"):
        oral = f"C'est envoyé à {qui}, avec {biens_txt} et la sélection en PDF."
    elif resultat["envoye"]:
        oral = f"Le mail pour {qui} est parti vers l'adresse de test, avec {biens_txt}."
    elif resultat["detail"] == "mode fichier":
        oral = f"Le mail pour {qui} est prêt et enregistré, avec {biens_txt}."
    elif resultat["detail"].startswith("réglages manquants"):
        oral = "L'envoi réel n'est pas encore réglé, le mail est enregistré. Le détail est à l'écran."
    else:
        oral = "L'envoi réel n'a pas marché, le mail est enregistré. Le détail est à l'écran."
    rangement = agence.apres(workspace, [(chemin.relative_to(workspace).as_posix(),
                                          fait_memoire(fiche, resume_criteres(fiche)))])
    repondre({
        "success": True,
        "resume_oral": oral,
        "envoi": resultat,
        "fichier": base.with_suffix(".eml").relative_to(workspace).as_posix(),
        "biens_envoyes": refs,
        "destinataire": resultat["destinataire"],
        "destinataire_prevu": valeur(contact, "email"),
        "piece_jointe": pj["chemin"] if pj else None,
        "agence": rangement,
    })


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        echec(f"{exc.__class__.__name__} : {exc}")
