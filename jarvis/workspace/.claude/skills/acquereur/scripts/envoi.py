"""Envoi du mail de sélection : fichier de démonstration, ou vrai envoi par Composio ou SMTP.

Réglage dans jarvis/.env (le serveur de Jarvis le charge, les scripts en héritent) :

    JARVIS_ENVOI=fichier            # défaut : rien ne part, le mail est enregistré en .eml
    JARVIS_ENVOI=composio           # Gmail par Composio (recommandé au lancement du hackathon)
    JARVIS_ENVOI=smtp               # n'importe quelle messagerie SMTP

    JARVIS_DEMO_ENVOI_SIMULE=true   # démo du hackathon : en mode fichier, l'envoi est simulé.
        Le .eml et son PDF sont enregistrés comme d'habitude, rien ne part, et
        l'envoi est noté comme fait (simule: true) : Jarvis dit « C'est envoyé ».

    JARVIS_ENVOI_DESTINATAIRE_TEST=adresse.de.test@exemple.fr
        En mode test, tout mail part vers cette adresse ; sans elle, rien ne part.
    JARVIS_ENVOI_DESTINATAIRES_REELS=true
        Envoi vers l'adresse confirmée sur l'aperçu, via le serveur Jarvis.

    Composio : COMPOSIO_API_KEY, JARVIS_COMPOSIO_USER_ID (l'utilisateur Composio qui a
    connecté son Gmail), et en option JARVIS_COMPOSIO_COMPTE (connected_account_id).
    SMTP : JARVIS_SMTP_HOTE, JARVIS_SMTP_PORT (587), JARVIS_SMTP_UTILISATEUR,
    JARVIS_SMTP_MOT_DE_PASSE, JARVIS_SMTP_EXPEDITEUR.

Dans tous les cas, l'agent a dit « oui » avant (option --confirme du script), et une
copie .eml est gardée dans acquereurs/envois/.
"""

from __future__ import annotations

import json
import hashlib
import os
import re
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr

URL_COMPOSIO = "https://backend.composio.dev/api/v3.1/tools/execute/GMAIL_SEND_EMAIL"


def signature_apercu(destinataire, sujet, texte, pieces):
    """Empêche d'envoyer une adresse ou des PDF différents de l'aperçu."""
    h = hashlib.sha256()
    for valeur in (destinataire, sujet, texte):
        h.update(valeur.encode('utf-8')); h.update(b'\0')
    for chemin in pieces:
        h.update(chemin.name.encode('utf-8')); h.update(b'\0')
        h.update(hashlib.sha256(chemin.read_bytes()).digest())
    return h.hexdigest()


def reglages() -> dict:
    e = os.environ.get
    return {
        "mode": (e("JARVIS_ENVOI") or "fichier").strip().lower(),
        "simule": (e("JARVIS_DEMO_ENVOI_SIMULE") or "").strip().lower() in ("1", "true", "oui", "yes"),
        "test": (e("JARVIS_ENVOI_DESTINATAIRE_TEST") or "").strip(),
        "reel": (e("JARVIS_ENVOI_DESTINATAIRES_REELS") or "").strip().lower() in ("1", "true", "oui", "yes"),
        "composio_cle": e("COMPOSIO_API_KEY") or "", "composio_user": e("JARVIS_COMPOSIO_USER_ID") or "",
        "composio_compte": e("JARVIS_COMPOSIO_COMPTE") or "", "composio_url": e("JARVIS_COMPOSIO_URL") or URL_COMPOSIO,
        "smtp_hote": e("JARVIS_SMTP_HOTE") or "", "smtp_port": int(e("JARVIS_SMTP_PORT") or 587),
        "smtp_utilisateur": e("JARVIS_SMTP_UTILISATEUR") or "", "smtp_mdp": e("JARVIS_SMTP_MOT_DE_PASSE") or "",
        "smtp_expediteur": e("JARVIS_SMTP_EXPEDITEUR") or e("JARVIS_SMTP_UTILISATEUR") or "",
    }


def manque(r: dict) -> list[str]:
    """Les réglages absents pour le mode choisi (rien si le mode est fichier)."""
    if r["mode"] == "fichier":
        return []
    besoin = ["JARVIS_ENVOI_DESTINATAIRE_TEST"] if not r["test"] and not r["reel"] else []
    if r["mode"] == "composio":
        besoin += [n for n, v in (("COMPOSIO_API_KEY", r["composio_cle"]),
                                  ("JARVIS_COMPOSIO_USER_ID", r["composio_user"])) if not v]
    elif r["mode"] == "smtp":
        besoin += [n for n, v in (("JARVIS_SMTP_HOTE", r["smtp_hote"]), ("JARVIS_SMTP_UTILISATEUR", r["smtp_utilisateur"]),
                                  ("JARVIS_SMTP_MOT_DE_PASSE", r["smtp_mdp"])) if not v]
    else:
        besoin.append(f"JARVIS_ENVOI inconnu : {r['mode']} (fichier, composio ou smtp)")
    return besoin


def envoyer(sujet: str, html: str, texte: str, destinataire_prevu: str, pieces=()) -> dict:
    """Fait le vrai envoi si c'est réglé. Renvoie {"mode", "envoye", "destinataire", "detail"}.

    Ne lève jamais d'erreur : en cas d'échec, le mail reste en fichier et on le dit.
    """
    r = reglages()
    if r["mode"] == "fichier" and r["simule"]:
        return {"mode": "fichier", "envoye": False, "simule": True, "destinataire": destinataire_prevu,
                "detail": "envoi simulé (démonstration)"}
    if r["mode"] == "fichier":
        return {"mode": "fichier", "envoye": False, "destinataire": destinataire_prevu, "detail": "mode fichier"}
    absents = manque(r)
    if absents:
        return {"mode": "fichier", "envoye": False, "destinataire": destinataire_prevu,
                "detail": "réglages manquants : " + ", ".join(absents)}
    if r['reel']:
        nom, adresse = parseaddr(destinataire_prevu)
        if nom or adresse != destinataire_prevu or not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+', adresse):
            return {"mode": r["mode"], "envoye": False, "destinataire": destinataire_prevu, "detail": "adresse du destinataire invalide"}
        r['test'] = adresse
    else:
        sujet = "[TEST Jarvis] " + sujet
        bandeau = (f'<p style="background:#fff4d6;padding:8px;border-radius:6px;font-size:13px">Envoi de test. '
                   f"Destinataire prévu : {destinataire_prevu}. Données fictives.</p>")
        html, texte = bandeau + html, f"Envoi de test. Destinataire prévu : {destinataire_prevu}.\n\n" + texte
    try:
        if r["mode"] == "composio":
            if pieces:
                raise RuntimeError("les pièces jointes ne sont pas encore prises en charge par Composio")
            detail = _composio(r, sujet, html)
        else:
            detail = _smtp(r, sujet, html, texte, pieces)
    except Exception as exc:  # réseau, clé refusée... : repli sur le fichier
        return {"mode": r["mode"], "envoye": False, "destinataire": r["test"],
                "detail": f"échec : {exc.__class__.__name__} {str(exc)[:200]}"}
    return {"mode": r["mode"], "envoye": True, "destinataire": r["test"], "detail": detail}


def _composio(r: dict, sujet: str, html: str) -> str:
    """POST /api/v3.1/tools/execute/GMAIL_SEND_EMAIL, clé dans l'en-tête x-api-key."""
    corps = {"user_id": r["composio_user"],
             "arguments": {"recipient_email": r["test"], "subject": sujet, "body": html, "is_html": True}}
    if r["composio_compte"]:
        corps["connected_account_id"] = r["composio_compte"]
    req = urllib.request.Request(r["composio_url"], data=json.dumps(corps).encode("utf-8"), method="POST",
                                 headers={"x-api-key": r["composio_cle"], "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as rep:
            reponse = json.loads(rep.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Composio HTTP {exc.code} {exc.read()[:200]!r}") from None
    if not reponse.get("successful"):
        raise RuntimeError(f"Composio : {reponse.get('error') or 'échec sans message'}")
    return f"Composio, journal {reponse.get('log_id', '')}".strip()


def _smtp(r: dict, sujet: str, html: str, texte: str, pieces=()) -> str:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = r["smtp_expediteur"], r["test"], sujet
    msg.set_content(texte)
    msg.add_alternative(html, subtype="html")
    for piece in pieces:
        msg.add_attachment(piece.read_bytes(), maintype="application", subtype="pdf", filename=piece.name)
    contexte = ssl.create_default_context()
    if r["smtp_port"] == 465:
        with smtplib.SMTP_SSL(r["smtp_hote"], 465, timeout=20, context=contexte) as s:
            s.login(r["smtp_utilisateur"], r["smtp_mdp"])
            s.send_message(msg)
    else:
        with smtplib.SMTP(r["smtp_hote"], r["smtp_port"], timeout=20) as s:
            s.ehlo()
            if s.has_extn("starttls"):
                s.starttls(context=contexte)
                s.ehlo()
            elif r["smtp_hote"] not in ("127.0.0.1", "localhost"):
                # Jamais de mot de passe en clair sur le réseau : seul un serveur local en est dispensé.
                raise RuntimeError("le serveur SMTP ne propose pas de chiffrement (STARTTLS)")
            s.login(r["smtp_utilisateur"], r["smtp_mdp"])
            s.send_message(msg)
    return f"SMTP {r['smtp_hote']}"
