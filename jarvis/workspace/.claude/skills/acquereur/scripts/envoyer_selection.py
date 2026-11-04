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
from carte import mail_html, mail_texte, nom_contact  # noqa: E402
from commun import (WORKSPACE, champ, echec, ecrire_json, lire_json, renseigne,  # noqa: E402
                    repondre, sortie_utf8, valeur)
from rapprochement import charger_biens, classer, lire_criteres  # noqa: E402
from rapprocher import dessiner  # noqa: E402

EXPEDITEUR = "Agence de démonstration <agence@demo.invalid>"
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
    parser.add_argument("--retirer", default="", help="rangs à retirer, par exemple 2,3")
    parser.add_argument("--biens", default="", help="références exactes à envoyer")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    args = parser.parse_args()

    if not args.confirme:
        echec("Envoi refusé : demande d'abord à l'agent s'il veut envoyer la sélection.")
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
    if args.biens:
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
    msg = EmailMessage()
    msg["From"] = EXPEDITEUR
    msg["To"] = valeur(contact, "email")
    msg["Subject"] = f"Votre sélection de {n} bien{'s' if n > 1 else ''}"
    msg["Date"] = format_datetime(maintenant)
    corps_html, corps_texte = mail_html(fiche, retenus), mail_texte(fiche, retenus)
    msg["X-Jarvis-Demo"] = "copie locale, donnees fictives"
    msg.set_content(corps_texte)
    msg.add_alternative(corps_html, subtype="html")

    envois = dossier / "envois"
    envois.mkdir(parents=True, exist_ok=True)
    base = envois / f"{chemin.stem}-{maintenant:%Y%m%d-%H%M%S}"
    base.with_suffix(".eml").write_bytes(bytes(msg))
    base.with_suffix(".html").write_text(corps_html, "utf-8")
    resultat = envoi.envoyer(msg["Subject"], corps_html, corps_texte, valeur(contact, "email"))

    feature = fiche.setdefault("feature", {})
    historique = valeur(feature, "envois", []) or []
    historique.append({"date": maintenant.isoformat(timespec="minutes"),
                       "date_lisible": date_lisible(maintenant), "biens": refs,
                       "destinataire": resultat["destinataire"], "destinataire_prevu": valeur(contact, "email"),
                       "mode": resultat["mode"], "envoye": resultat["envoye"], "detail": resultat["detail"],
                       "fichier": base.with_suffix(".eml").relative_to(workspace).as_posix()})
    feature["envois"] = renseigne(historique)
    fiche["modifie_le"] = maintenant.date().isoformat()
    ecrire_json(chemin, fiche)

    # La carte affiche maintenant l'état de l'envoi.
    dessiner(fiche, chemin, workspace)

    # À l'oral, « monsieur Exemple » plutôt que « M. Exemple ».
    qui = nom_contact(fiche).replace("M. ", "monsieur ", 1).replace("Mme ", "madame ", 1)
    qui = "l'acquéreur" if qui == "Acquéreur sans nom" else qui
    biens_txt = f"{n} bien{'s' if n > 1 else ''}"
    if resultat["envoye"]:
        oral = f"Le mail pour {qui} est parti vers l'adresse de test, avec {biens_txt}."
    elif resultat["detail"] == "mode fichier":
        oral = f"Le mail pour {qui} est prêt avec {biens_txt}. En démonstration, il est enregistré sans partir pour de vrai."
    elif resultat["detail"].startswith("réglages manquants"):
        oral = "L'envoi réel n'est pas encore réglé, le mail est enregistré. Le détail est à l'écran."
    else:
        oral = "L'envoi réel n'a pas marché, le mail est enregistré. Le détail est à l'écran."
    repondre({
        "success": True,
        "resume_oral": oral,
        "envoi": resultat,
        "fichier": base.with_suffix(".eml").relative_to(workspace).as_posix(),
        "biens_envoyes": refs,
        "destinataire": resultat["destinataire"],
        "destinataire_prevu": valeur(contact, "email"),
    })


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        echec(f"{exc.__class__.__name__} : {exc}")
