"""Moteur du mandat de vente, pour le skill Jarvis "mandat".

Deux commandes, lancées depuis `jarvis/workspace/` :

    python .claude/skills/mandat/scripts/mandat.py apercu mandats/<fichier>.json
    python .claude/skills/mandat/scripts/mandat.py valider mandats/<fichier>.json

`apercu` contrôle une fiche mandat, calcule les montants et rend le modèle
d'Amine en brouillon HTML. `valider` numérote au registre et produit le PDF.

`bien.prix_vente_eur` est le prix affiché, honoraires inclus. Le net vendeur
vaut ce prix moins les honoraires TTC, quelle que soit la partie qui les
supporte (`feature.honoraires_charge`).

On suppose un seul processus Jarvis à la fois : la concurrence entre deux
validations simultanées n'est pas traitée.
"""

import copy
import csv
import datetime
import hashlib
import json
import logging
import os
import re
import shutil
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from html import unescape
from io import BytesIO, StringIO
from pathlib import Path

# Dépendances tierces : si l'une manque, le module reste importable et
# `main` répond par une seule ligne de JSON au lieu d'une trace Python.
try:
    import jinja2
    from num2words import num2words
    from xhtml2pdf import pisa
except ImportError as _erreur_import:
    jinja2 = num2words = pisa = None
    DEPENDANCE_ABSENTE = _erreur_import.name or "inconnue"
else:
    DEPENDANCE_ABSENTE = None

# --- Filtres et mise en forme ----------------------------------------------
#
# Ces filtres sont enregistrés dans l'environnement Jinja2 du modèle d'Amine.
# Ils ne doivent jamais lever d'exception : une fiche incomplète contient des
# valeurs `jinja2.Undefined` (via `ChainableUndefined`), et le texte libre
# d'une fiche saisie à la voix peut contenir n'importe quoi. Sur une entrée
# inattendue, `lettres` et `euros` rendent une chaîne vide pour une valeur
# absente (`Undefined` ou `None`), ou la valeur convertie en texte si elle
# n'est pas un nombre. `date_longue` rend la valeur telle quelle (en texte)
# si elle n'est pas une date ISO valide.

MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def _absente(valeur) -> bool:
    """Vrai pour une valeur manquante : Undefined (et ses sous-classes) ou None."""
    return isinstance(valeur, jinja2.Undefined) or valeur is None


def _est_nombre(valeur) -> bool:
    """Vrai pour un entier ou un flottant, à l'exclusion des booléens."""
    return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)


def arrondi_euro(valeur: float) -> int:
    """Arrondit un montant à l'euro le plus proche, le demi allant vers le haut."""
    return int(Decimal(str(valeur)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _entier(valeur):
    """Ramène un nombre (entier ou flottant) à un entier, en arrondissant les flottants."""
    return arrondi_euro(valeur) if isinstance(valeur, float) else valeur


def lettres(valeur) -> str:
    """Convertit un nombre en toutes lettres, en français, sans l'unité."""
    if _absente(valeur):
        return ""
    if not _est_nombre(valeur):
        return str(valeur)
    return num2words(_entier(valeur), lang="fr")


def euros(valeur) -> str:
    """Met en forme un montant en euros, avec espaces insécables et symbole €."""
    if _absente(valeur):
        return ""
    if not _est_nombre(valeur):
        return str(valeur)
    entier = _entier(valeur)
    signe = "-" if entier < 0 else ""
    chiffres = str(abs(entier))
    groupes = []
    while chiffres:
        groupes.append(chiffres[-3:])
        chiffres = chiffres[:-3]
    milliers = " ".join(reversed(groupes))
    return f"{signe}{milliers} €"


def date_longue(valeur) -> str:
    """Met en forme une date ISO (AAAA-MM-JJ) en texte long, sans locale système."""
    if _absente(valeur):
        return ""
    try:
        date = datetime.date.fromisoformat(str(valeur))
    except (ValueError, TypeError):
        return str(valeur)
    jour = "1er" if date.day == 1 else str(date.day)
    return f"{jour} {MOIS[date.month - 1]} {date.year}"


# --- Contrôle des champs obligatoires ---------------------------------------
#
# Les règles viennent de `data/mandats/docs/obligatoires.json` (spec d'Amine,
# §4), jamais en dur ici. Une fiche suit le format commun : un champ vaut
# soit `{"etat": "renseigne"|"sans_objet"|"inconnu", "valeur": ...}`, soit
# une valeur simple (dans les listes `etat_civil`, `situation_familiale` et
# `lots`, dont les éléments sont des dictionnaires de valeurs simples, sauf
# exception tolérée pour un sous-champ de lot).
#
# Principe : `_resoudre` descend dans la fiche segment par segment, en
# traversant un champ `{etat, valeur}` de façon transparente (uniquement
# s'il reste des segments à appliquer), puis classe le nœud final. Cette
# même fonction sert aussi bien à résoudre un chemin concret (une feuille)
# qu'à sonder l'état d'un conteneur de liste avant de l'expanser.

_MANQUANT, _INCONNU, _REMPLI = "manquant", "inconnu", "rempli"


def _refuser_constante(nom: str):
    """Refuse NaN, Infinity et -Infinity, que le JSON standard n'admet pas."""
    raise ValueError(f"Constante JSON refusée : {nom}.")


def charger_json(chemin: Path) -> dict:
    """Charge un fichier JSON en UTF-8, sans NaN ni Infinity.

    Les erreurs ne sont pas rattrapées ici : JSON invalide ou constante
    refusée lèvent une ValueError, un encodage invalide une
    UnicodeDecodeError (elle aussi une ValueError).
    """
    with open(chemin, "r", encoding="utf-8") as fichier:
        return json.load(fichier, parse_constant=_refuser_constante)


def charger_config(chemin: Path) -> dict:
    """Charge un fichier de configuration (réglages, obligatoires, agence).

    Un fichier illisible devient une `ErreurMandat` qui le nomme, pour ne
    pas le confondre avec une fiche illisible. Un fichier absent laisse
    remonter `FileNotFoundError`.
    """
    try:
        return charger_json(chemin)
    except ValueError:
        raise ErreurMandat(f"Configuration illisible : {chemin.name}.")


def _classer(noeud):
    """Classe un nœud final : rempli, inconnu ou manquant, avec sa valeur connue.

    Un champ `renseigne` dont la valeur est None, vide ou une liste vide
    compte comme manquant.
    """
    if isinstance(noeud, dict) and "etat" in noeud:
        etat = noeud["etat"]
        if etat == "renseigne":
            valeur = noeud.get("valeur")
            if valeur is None or valeur == "" or valeur == []:
                return (_MANQUANT, None)
            return (_REMPLI, valeur)
        if etat == "sans_objet":
            return (_REMPLI, None)
        if etat == "inconnu":
            return (_INCONNU, None)
        return (_MANQUANT, None)
    if isinstance(noeud, list):
        return (_REMPLI, noeud) if noeud else (_MANQUANT, None)
    if noeud is None or noeud == "":
        return (_MANQUANT, None)
    return (_REMPLI, noeud)


def _resoudre(fiche: dict, segments: list):
    """Descend dans `fiche` selon `segments` (clés et indices entiers mélangés).

    Avant d'appliquer un segment, un champ `{etat, valeur}` rencontré en
    cours de route est traversé si `renseigne` (on continue dans `valeur`),
    sinon la descente s'arrête net : `sans_objet` compte comme rempli,
    `inconnu` part dans les inconnus, tout le reste compte comme manquant.
    Renvoie (statut, valeur_connue_ou_None).
    """
    noeud = fiche
    for segment in segments:
        if isinstance(noeud, dict) and "etat" in noeud:
            etat = noeud["etat"]
            if etat == "renseigne":
                noeud = noeud.get("valeur")
            elif etat == "sans_objet":
                return (_REMPLI, None)
            elif etat == "inconnu":
                return (_INCONNU, None)
            else:
                return (_MANQUANT, None)
        if isinstance(segment, int):
            if not isinstance(noeud, list) or segment < 0 or segment >= len(noeud):
                return (_MANQUANT, None)
            noeud = noeud[segment]
        else:
            if not isinstance(noeud, dict) or segment not in noeud:
                return (_MANQUANT, None)
            noeud = noeud[segment]
    return _classer(noeud)


def _analyser_chemin(chemin: str):
    """Découpe un chemin de règle en segments.

    Sans `[]` : renvoie (segments_complets, None).
    Avec un `[]` (au plus un, dans nos règles) : renvoie (segments_avant,
    segments_apres), `segments_avant` désignant le conteneur à expanser.
    """
    morceaux = chemin.split(".")
    avant = []
    for indice, morceau in enumerate(morceaux):
        if morceau.endswith("[]"):
            avant.append(morceau[:-2])
            return avant, morceaux[indice + 1:]
        avant.append(morceau)
    return avant, None


def _formatter_chemin(segments: list) -> str:
    """Reconstruit un chemin concret en texte, par exemple `feature.lots[0].numero`."""
    parties = []
    for segment in segments:
        if isinstance(segment, int):
            parties[-1] = f"{parties[-1]}[{segment}]"
        else:
            parties.append(segment)
    return ".".join(parties)


def _indices_expansion(fiche: dict, segments_conteneur: list, listes_alignees: dict):
    """Calcule les indices à expanser pour un conteneur de liste.

    Pour un conteneur aligné (`listes_alignees`), le nombre d'éléments vient
    toujours de la liste de référence (par exemple `proprietaires`), sauf si
    le conteneur est `sans_objet` (aucun sous-chemin). Pour un conteneur
    ordinaire (par exemple `feature.lots`), le nombre d'éléments vient de sa
    propre liste si elle est renseignée, sinon aucun sous-chemin.
    """
    statut, valeur = _resoudre(fiche, segments_conteneur)
    chemin_conteneur = _formatter_chemin(segments_conteneur)
    if chemin_conteneur in listes_alignees:
        if statut == _REMPLI and valeur is None:
            return []
        segments_reference = listes_alignees[chemin_conteneur].split(".")
        statut_reference, valeur_reference = _resoudre(fiche, segments_reference)
        longueur = len(valeur_reference) if statut_reference == _REMPLI and isinstance(valeur_reference, list) else 0
        return list(range(longueur))
    if statut == _REMPLI and isinstance(valeur, list):
        return list(range(len(valeur)))
    return []


def _chemin_concret(chemin: str, indice):
    """Construit les segments d'un chemin (y compris `si.chemin`) pour un indice donné."""
    avant, apres = _analyser_chemin(chemin)
    if apres is None:
        return avant
    return avant + [indice] + apres


def _condition_verifiee(fiche: dict, condition: dict, indice) -> bool:
    """Évalue un `si` : vrai seulement si la valeur testée est connue et égale."""
    segments = _chemin_concret(condition["chemin"], indice)
    statut, valeur = _resoudre(fiche, segments)
    connue = statut == _REMPLI and valeur is not None
    return connue and valeur == condition["egal"]


def controler(fiche: dict, regles: dict) -> tuple[list[str], list[str]]:
    """Contrôle les champs obligatoires d'une fiche selon `regles`.

    Renvoie (manquants, inconnus), dans l'ordre des règles puis des indices,
    sans doublon.
    """
    listes_alignees = regles.get("listes_alignees", {})
    manquants: list[str] = []
    inconnus: list[str] = []
    deja_vus = set()

    for regle in regles.get("champs", []):
        chemin = regle["chemin"]
        si = regle.get("si")
        avant, apres = _analyser_chemin(chemin)

        if apres is None:
            chemins_a_tester = [(avant, None)]
        else:
            indices = _indices_expansion(fiche, avant, listes_alignees)
            chemins_a_tester = [(avant + [i] + apres, i) for i in indices]

        for segments, indice in chemins_a_tester:
            if si is not None and not _condition_verifiee(fiche, si, indice):
                continue
            statut, _ = _resoudre(fiche, segments)
            if statut == _REMPLI:
                continue
            chemin_str = _formatter_chemin(segments)
            if chemin_str in deja_vus:
                continue
            deja_vus.add(chemin_str)
            if statut == _INCONNU:
                inconnus.append(chemin_str)
            else:
                manquants.append(chemin_str)

    return manquants, inconnus


# --- Montants et alertes -----------------------------------------------------
#
# Les réglages viennent de `data/mandats/docs/reglages.json`, jamais en dur
# ici. `calculer` ne lit un montant que dans un champ {etat: "renseigne",
# valeur: nombre} : un champ absent, inconnu, sans objet ou dont la valeur
# n'est pas un nombre compte comme inconnu, sans jamais lever d'exception.
# Seule une base de pourcentage mal réglée dans `reglages.json` lève une
# ValueError, ce n'est pas un défaut de la fiche. Fonction pure : la fiche
# reçue n'est jamais modifiée.


def _montant_connu(fiche: dict, chemin: str):
    """Lit un montant numérique à `chemin` dans la fiche, ou None si inconnu."""
    statut, valeur = _resoudre(fiche, chemin.split("."))
    if statut == _REMPLI and _est_nombre(valeur):
        return valeur
    return None


def _libelle_base(base) -> str:
    """Nom en français de la base de calcul du pourcentage d'honoraires."""
    if base == "prix_affiche":
        return "le prix affiché"
    return "le prix net vendeur"


def _honoraires_sur_pourcentage(prix: float, pourcentage: float, reglages: dict) -> int:
    """Calcule le montant TTC des honoraires à partir d'un pourcentage et du prix.

    La base (prix affiché ou net vendeur) vient de `reglages`. Une base
    absente ou mal orthographiée est une erreur de configuration, pas une
    donnée manquante de la fiche : elle lève une ValueError.
    """
    base = reglages.get("base_pourcentage_honoraires")
    if base == "prix_affiche":
        brut = prix * pourcentage / 100
    elif base == "net_vendeur":
        brut = prix * pourcentage / (100 + pourcentage)
    else:
        raise ValueError(
            f"Base de pourcentage d'honoraires inconnue dans reglages.json : {base!r}."
        )
    return arrondi_euro(brut)


def _alerte_base_non_tranchee(reglages: dict) -> str:
    """Alerte rappelant que les honoraires viennent d'un pourcentage, base non tranchée."""
    libelle = _libelle_base(reglages.get("base_pourcentage_honoraires"))
    return (
        f"Honoraires calculés à partir du pourcentage sur {libelle} : "
        "base non tranchée, à confirmer."
    )


def _alerte_ecart_estimation(ecart_arrondi: float, seuil) -> str:
    """Alerte d'écart avec l'estimation, en français, avec virgule décimale."""
    signe = "+" if ecart_arrondi >= 0 else "-"
    valeur_texte = f"{abs(ecart_arrondi):.1f}".replace(".", ",")
    seuil_texte = f"{seuil:g}".replace(".", ",")
    return f"Prix éloigné de l'estimation de {signe}{valeur_texte} % (seuil {seuil_texte} %)."


def calculer(fiche: dict, reglages: dict) -> dict:
    """Calcule les honoraires TTC, le net vendeur et l'écart avec l'estimation.

    Renvoie {"honoraires_ttc_eur", "net_vendeur_eur", "ecart_estimation_pct",
    "alertes"}. Les trois premiers valent None si la donnée nécessaire est
    inconnue ; `alertes` est toujours une liste, vide s'il n'y a rien à
    signaler. Fonction pure : ne modifie jamais `fiche`.
    """
    prix = _montant_connu(fiche, "bien.prix_vente_eur")
    ttc_dicte = _montant_connu(fiche, "feature.honoraires_ttc_eur")
    pourcentage = _montant_connu(fiche, "feature.honoraires_pourcentage")
    estimation = _montant_connu(fiche, "feature.estimation_agent_eur")

    alertes: list[str] = []

    montant_pourcentage = None
    if prix is not None and pourcentage is not None:
        montant_pourcentage = _honoraires_sur_pourcentage(prix, pourcentage, reglages)

    honoraires_ttc_eur = None
    if ttc_dicte is not None:
        honoraires_ttc_eur = arrondi_euro(ttc_dicte)
        if montant_pourcentage is not None and abs(honoraires_ttc_eur - montant_pourcentage) > 1:
            alertes.append(
                "Honoraires TTC et pourcentage incohérents : le montant TTC est retenu."
            )
    elif montant_pourcentage is not None:
        honoraires_ttc_eur = montant_pourcentage
        alertes.append(_alerte_base_non_tranchee(reglages))

    net_vendeur_eur = None
    if prix is not None and honoraires_ttc_eur is not None:
        net_vendeur_eur = arrondi_euro(prix) - honoraires_ttc_eur

    ecart_estimation_pct = None
    if prix is not None and estimation is not None and estimation > 0:
        ecart_brut = (prix - estimation) / estimation * 100
        ecart_estimation_pct = round(ecart_brut, 1)
        seuil = reglages.get("seuil_alerte_estimation_pct")
        if seuil is not None and abs(ecart_brut) > seuil:
            alertes.append(_alerte_ecart_estimation(ecart_estimation_pct, seuil))

    return {
        "honoraires_ttc_eur": honoraires_ttc_eur,
        "net_vendeur_eur": net_vendeur_eur,
        "ecart_estimation_pct": ecart_estimation_pct,
        "alertes": alertes,
    }


# --- Rendu HTML et PDF -------------------------------------------------------
#
# Le script s'adapte au modèle d'Amine, pas l'inverse : il lui passe la fiche
# telle quelle (proprietaires, bien, feature), plus agence, brouillon et
# apercu, et enregistre les trois filtres. C'est le modèle qui affiche les
# champs manquants, en lisant lui-même `etat`. `rendre_html` force
# `autoescape=True` (quelle que soit l'extension du modèle) et
# `ChainableUndefined`, pour qu'un champ absent rende une chaîne vide au lieu
# de faire planter le rendu.
#
# Les journaux de xhtml2pdf et de reportlab sont réduits au silence une fois
# pour toutes ici, pour que la sortie standard ne contienne jamais que le
# JSON final (contrainte globale du projet).

logging.getLogger("xhtml2pdf").setLevel(logging.CRITICAL)
logging.getLogger("xhtml2pdf").propagate = False
logging.getLogger("reportlab").setLevel(logging.CRITICAL)
logging.getLogger("reportlab").propagate = False


def contexte(fiche: dict, agence: dict, brouillon: bool, montants: dict) -> dict:
    """Construit les variables passées au modèle (contrat avec le modèle d'Amine).

    `apercu` ne garde que les montants connus de `montants` : une valeur
    `None` (honoraires, net vendeur ou écart inconnus) est omise, parce que
    le modèle teste `apercu.x is defined` et afficherait sinon « None ».
    `alertes` est une liste, jamais None : elle est toujours gardée, même
    vide. Fonction pure : ne modifie ni `fiche`, ni `agence`, ni `montants`.
    """
    return {
        "proprietaires": fiche.get("proprietaires", []),
        "bien": fiche.get("bien", {}),
        "feature": fiche.get("feature", {}),
        "agence": agence,
        "brouillon": brouillon,
        "apercu": {cle: valeur for cle, valeur in montants.items() if valeur is not None},
    }


def rendre_html(contexte: dict, modele: Path) -> str:
    """Rend `modele` avec les variables de `contexte`, en HTML.

    Si `modele` est introuvable, laisse remonter `jinja2.TemplateNotFound`
    (traduit en message utilisateur par la commande appelante).
    """
    environnement = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(modele.parent)),
        autoescape=True,
        undefined=jinja2.ChainableUndefined,
    )
    environnement.filters["lettres"] = lettres
    environnement.filters["euros"] = euros
    environnement.filters["date_longue"] = date_longue
    gabarit = environnement.get_template(modele.name)
    return gabarit.render(**contexte)


def ecrire_atomique(cible: Path, contenu: bytes) -> None:
    """Écrit `contenu` dans `cible` sans jamais laisser un fichier à moitié écrit.

    Passe par un fichier temporaire dans le même dossier que `cible` (pour
    que `os.replace` reste une opération atomique sur le même système de
    fichiers), écrit dans le fichier, le fait suivre sur le disque, puis le
    remplace à la place de `cible`. Le fichier écrit garde les droits de
    `cible` si elle existait, sinon reçoit 0644 (au lieu du 0600 de
    `mkstemp`). En cas d'erreur, le fichier temporaire est supprimé (au
    mieux) et c'est l'exception d'origine qui remonte.
    """
    descripteur, nom_temp = tempfile.mkstemp(
        prefix="." + cible.name, suffix=".tmp", dir=str(cible.parent)
    )
    chemin_temp = Path(nom_temp)
    try:
        try:
            fichier = os.fdopen(descripteur, "wb")
        except Exception:
            os.close(descripteur)
            raise
        with fichier:
            fichier.write(contenu)
            fichier.flush()
            os.fsync(fichier.fileno())
        _donner_droits(chemin_temp, cible)
        os.replace(chemin_temp, cible)
    except Exception:
        try:
            chemin_temp.unlink()
        except OSError:
            pass
        raise


def _donner_droits(chemin_temp: Path, cible: Path) -> None:
    """Copie les droits de `cible` sur le temporaire, ou 0644 si elle n'existe pas.

    Sans effet là où les droits POSIX n'existent pas (Windows) : les erreurs
    sont ignorées.
    """
    try:
        if cible.exists():
            shutil.copymode(cible, chemin_temp)
        else:
            os.chmod(chemin_temp, 0o644)
    except OSError:
        pass


def ecrire_pdf(html: str, cible: Path) -> None:
    """Produit un PDF à partir du HTML rendu, puis l'écrit atomiquement dans `cible`."""
    tampon = BytesIO()
    resultat = pisa.CreatePDF(html, dest=tampon, encoding="utf-8")
    if resultat.err:
        raise RuntimeError("Le PDF n'a pas pu être produit.")
    ecrire_atomique(cible, tampon.getvalue())


# --- Chemins et réglages ------------------------------------------------------
#
# Deux racines bien séparées : la configuration (reglages.json,
# obligatoires.json) se trouve toujours dans le dépôt, jamais dans le
# workspace. Le workspace (où vivent les fiches, les brouillons, les PDF et
# le registre) vaut `MANDAT_WORKSPACE` pendant les tests, sinon le vrai
# dossier `jarvis/workspace/` du dépôt. `charger_reglages` ne transforme pas
# les chemins qu'il lit : c'est au point d'usage (`apercu`) de les résoudre.


def racine_depot() -> Path:
    """Racine du dépôt, calculée depuis l'emplacement de ce script."""
    return Path(__file__).resolve().parents[6]


def dossier_workspace() -> Path:
    """Dossier des fiches, brouillons, PDF et registre.

    Vaut `MANDAT_WORKSPACE` si la variable d'environnement est définie et
    non vide (réservé aux tests), sinon `jarvis/workspace/` dans le dépôt.
    """
    variable = os.environ.get("MANDAT_WORKSPACE", "")
    if variable:
        return Path(variable)
    return Path(__file__).resolve().parents[4]


def _dossier_config() -> Path:
    """Dossier de configuration (reglages.json, obligatoires.json), dans le dépôt."""
    return racine_depot() / "data" / "mandats" / "docs"


def charger_reglages() -> dict:
    """Charge `reglages.json` tel quel, sans résoudre les chemins qu'il contient."""
    return charger_config(_dossier_config() / "reglages.json")


def _chemin_reglage(valeur: str) -> Path:
    """Résout un chemin de `reglages.json` (modele, agence) contre la racine du dépôt.

    Un chemin déjà absolu est utilisé tel quel : les tests y passent le
    modèle et l'agence de test, hors du dépôt.
    """
    chemin = Path(valeur)
    return chemin if chemin.is_absolute() else racine_depot() / chemin


# --- Interface en ligne de commande -------------------------------------------
#
# `main` ne lève jamais d'exception : toute erreur attendue ou non est
# traduite en un message court, en français, dans le JSON de sortie. La
# sortie standard ne contient jamais que cette seule ligne de JSON, jamais
# de trace Python (contrainte globale du projet).


class ErreurMandat(Exception):
    """Refus attendu (fiche hors cadre, extension invalide, etc.), message court en français."""


def fiche_autorisee(arg: str, workspace: Path) -> Path:
    """Résout `arg` en chemin de fiche, et refuse tout ce qui sort du cadre.

    `arg` est résolu contre le dossier courant (comme le ferait un shell),
    en suivant les liens symboliques. Le résultat doit se trouver
    directement dans `workspace/mandats/` (pas dans un sous-dossier, qui
    aurait son propre registre et ses propres numéros), avoir l'extension
    `.json`, et exister. Ne charge jamais le contenu du fichier.
    """
    brut = Path(arg)
    chemin = (brut if brut.is_absolute() else Path.cwd() / brut).resolve()
    dossier_mandats = (workspace / "mandats").resolve()

    try:
        a_l_interieur = chemin.relative_to(dossier_mandats) != Path(".")
    except ValueError:
        a_l_interieur = False
    if not a_l_interieur:
        raise ErreurMandat("Fiche refusée : elle doit se trouver dans mandats/.")
    if chemin.parent != dossier_mandats:
        raise ErreurMandat("La fiche doit être directement dans mandats/.")

    if chemin.suffix != ".json":
        raise ErreurMandat("Fiche refusée : l'extension doit être .json.")

    if not chemin.is_file():
        raise ErreurMandat(f"Fiche introuvable : {chemin.name}.")

    return chemin


def _charger_fiche_mandat(fiche_path: Path) -> dict:
    """Charge une fiche JSON et refuse tout ce qui n'est pas un mandat.

    Partagé par `apercu` et `valider` : ni l'un ni l'autre ne doit traiter
    une fiche d'une autre feature (par exemple une estimation). Une fiche
    illisible (encodage, JSON invalide, NaN, structure inattendue) devient
    une `ErreurMandat` au message court en français.
    """
    try:
        fiche = charger_json(fiche_path)
    except UnicodeDecodeError:
        raise ErreurMandat("Fiche illisible : encodage non UTF-8.")
    except ValueError:
        raise ErreurMandat("Fiche illisible : le JSON est invalide.")
    if not isinstance(fiche, dict):
        raise ErreurMandat("Fiche illisible : format inattendu.")
    for cle in ("feature", "bien"):
        if cle in fiche and not isinstance(fiche[cle], dict):
            raise ErreurMandat("Fiche illisible : format inattendu.")
    if fiche.get("type_fiche") != "mandat":
        raise ErreurMandat("Fiche refusée : ce n'est pas un mandat.")
    return fiche


def apercu(fiche_path: Path, reglages: dict) -> dict:
    """Contrôle une fiche, calcule les montants et rend le brouillon HTML.

    N'écrit jamais la fiche elle-même : seul le brouillon
    `<stem>-brouillon.html`, à côté d'elle, est produit. Renvoie
    {"ok", "manquants", "inconnus", "honoraires_ttc_eur", "net_vendeur_eur",
    "ecart_estimation_pct", "alertes"}.
    """
    fiche = _charger_fiche_mandat(fiche_path)

    regles = charger_config(_dossier_config() / "obligatoires.json")
    manquants, inconnus = controler(fiche, regles)
    montants = calculer(fiche, reglages)
    alerte_ville = _carte("alerte_commune", fiche, fiche_path.parent)
    if alerte_ville:
        montants["alertes"].append(alerte_ville)

    agence = charger_config(_chemin_reglage(reglages["agence"]))
    html = rendre_html(
        contexte(fiche, agence, True, montants), _chemin_reglage(reglages["modele"])
    )
    cible_brouillon = fiche_path.parent / f"{fiche_path.stem}-brouillon.html"
    ecrire_atomique(cible_brouillon, html.encode("utf-8"))

    resultat = {
        "ok": True,
        "manquants": manquants,
        "inconnus": inconnus,
        "honoraires_ttc_eur": montants["honoraires_ttc_eur"],
        "net_vendeur_eur": montants["net_vendeur_eur"],
        "ecart_estimation_pct": montants["ecart_estimation_pct"],
        "alertes": montants["alertes"],
    }
    _carte("ecrire_carte", fiche_path, resultat)
    return resultat


def _carte(fonction: str, *arguments):
    """Appelle carte_mandat.<fonction> (carte à l'écran, contrôle de la ville).

    Proposition de Cindy : si le module manque ou échoue, le mandat continue
    exactement comme avant, sans carte ni alerte.
    """
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import carte_mandat
        return getattr(carte_mandat, fonction)(*arguments)
    except Exception:
        return None


# --- Registre et validation (commande `valider`) ----------------------------
#
# Le registre (`registre.csv`, à côté des fiches) attribue un numéro à
# chaque mandat validé, avec l'empreinte (SHA-256) de la fiche telle
# qu'elle était juste avant sa numérotation. Il suit trois cas, dans cet
# ordre : une fiche déjà numérotée (numéro entier >= 1, connu du registre
# pour ce nom de fiche, même empreinte) renvoie son numéro sans rien écrire
# (hormis le PDF, s'il manque), et elle est refusée si son contenu a changé ; si une ligne du registre désigne cette fiche et qu'aucune
# autre fiche du dossier ne porte ce numéro, la fiche doit avoir la même
# empreinte (plantage entre l'écriture du registre et celle de la fiche) :
# ce numéro est alors repris sans nouvelle ligne, sinon la fiche a été
# réécrite après sa validation et elle est refusée ; enfin le numéro vaut
# max(registre) + 1. L'écriture sur le disque se fait dans cet ordre : le
# PDF, puis le registre, puis la fiche, pour qu'un plantage en cours de
# route laisse toujours une fiche non numérotée tant que le registre ne la
# connaît pas.

_COLONNES_REGISTRE = ["numero_mandat", "valide_le", "fiche", "pdf", "empreinte"]
# Registre écrit avant l'ajout de l'empreinte : encore lisible, mais ses
# lignes ne permettent aucune reprise.
_COLONNES_REGISTRE_SANS_EMPREINTE = ["numero_mandat", "valide_le", "fiche", "pdf"]


# Champs que `valider` écrit lui-même : ils sont exclus de l'empreinte, pour
# qu'une fiche ait la même empreinte avant et après sa numérotation.
_CHAMPS_DE_VALIDATION = ("numero_mandat", "statut_mandat", "valide_le")
_CLES_DE_VALIDATION = ("statut_saisie", "modifie_le")


def empreinte_fiche(fiche: dict) -> str:
    """SHA-256 du JSON canonique de la fiche (clés triées, sans espaces).

    Les champs écrits par la validation (numéro, statut du mandat, date de
    validation, statut de saisie, date de modification) n'y entrent pas.
    """
    contenu = {cle: valeur for cle, valeur in fiche.items() if cle not in _CLES_DE_VALIDATION}
    if isinstance(contenu.get("feature"), dict):
        contenu["feature"] = {
            cle: valeur for cle, valeur in contenu["feature"].items()
            if cle not in _CHAMPS_DE_VALIDATION
        }
    canonique = json.dumps(contenu, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


def lire_registre(chemin: Path) -> list[dict]:
    """Lit le registre (colonnes numero_mandat;valide_le;fiche;pdf;empreinte), en UTF-8.

    Renvoie une liste vide si le fichier n'existe pas encore. Tolère le BOM
    qu'Excel ajoute parfois (`utf-8-sig`). Un registre modifié à la main et
    devenu illisible (mauvais délimiteur, colonne manquante, numéro de
    mandat vide ou non entier, encodage invalide) lève une `ErreurMandat`
    avec un message court en français, plutôt qu'une exception brute.
    """
    if not chemin.is_file():
        return []
    try:
        with open(chemin, "r", encoding="utf-8-sig", newline="") as fichier:
            lecteur = csv.DictReader(fichier, delimiter=";")
            entetes = lecteur.fieldnames
            lignes = list(lecteur)
    except UnicodeDecodeError:
        raise ErreurMandat("Registre illisible : encodage invalide.")

    if entetes is None:
        return []
    if set(entetes) not in (set(_COLONNES_REGISTRE), set(_COLONNES_REGISTRE_SANS_EMPREINTE)):
        raise ErreurMandat("Registre illisible : colonnes inattendues.")

    for ligne in lignes:
        numero = ligne.get("numero_mandat")
        if not numero or not re.fullmatch(r"[0-9]+", numero):
            raise ErreurMandat("Registre illisible : numéro de mandat invalide.")
        if ligne.get("empreinte") is None:
            ligne["empreinte"] = ""

    return lignes


def _ecrire_registre(chemin: Path, lignes: list[dict]) -> None:
    """Réécrit tout le registre (en-tête puis `lignes`), atomiquement."""
    tampon = StringIO()
    redacteur = csv.writer(tampon, delimiter=";", lineterminator="\n")
    redacteur.writerow(_COLONNES_REGISTRE)
    for ligne in lignes:
        redacteur.writerow([ligne[colonne] for colonne in _COLONNES_REGISTRE])
    ecrire_atomique(chemin, tampon.getvalue().encode("utf-8"))


def libelles_manquants(html: str, marqueur: str) -> list[str]:
    """Libellés que le modèle affiche encore comme manquants, sans doublon.

    `marqueur` est l'attribut que le modèle pose sur un champ manquant (par
    exemple `class="manque"`) ; le libellé est le texte qui suit, jusqu'à la
    balise suivante.
    """
    libelles = []
    for brut in re.findall(re.escape(marqueur) + r"[^>]*>([^<]*)", html):
        libelle = unescape(brut).strip()
        if libelle and libelle not in libelles:
            libelles.append(libelle)
    return libelles


def _photo_couverture(fiche: dict, cle: str) -> str | None:
    """La photo d'illustration du type de bien, en base64, la même que sur la carte du mandat.

    Avant, tous les PDF avaient la même photo de couverture. None (photo fixe du
    modèle) si le type de bien est inconnu ou si les photos sont introuvables.
    """
    champ = fiche.get("bien", {}).get("type_bien")
    type_bien = champ.get("valeur") if isinstance(champ, dict) and champ.get("etat") == "renseigne" else None
    if not type_bien:
        return None
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "acquereur" / "scripts"))
        from gabarit_carte import photo_illustration
        photo = photo_illustration(type_bien, cle)
    except Exception:
        return None
    prefixe = "data:image/jpeg;base64,"
    return photo[len(prefixe):] if photo and photo.startswith(prefixe) else None


def _rendre_pdf_definitif(fiche: dict, reglages: dict, cible_pdf: Path, cle: str = "") -> None:
    """Calcule les montants, rend le modèle en définitif et produit le PDF.

    Refuse avant toute écriture si le rendu affiche encore un champ manquant
    (marqueur `marqueur_manquant` de reglages.json) : une faute dans le
    modèle ne doit pas donner un mandat numéroté avec un trou.
    """
    montants = calculer(fiche, reglages)
    agence = charger_config(_chemin_reglage(reglages["agence"]))
    variables = contexte(fiche, agence, False, montants)
    variables["photo_couverture"] = _photo_couverture(fiche, cle)
    html = rendre_html(variables, _chemin_reglage(reglages["modele"]))
    marqueur = reglages.get("marqueur_manquant")
    if marqueur:
        libelles = libelles_manquants(html, marqueur)
        if libelles:
            raise ErreurMandat(
                f"Le modèle affiche des champs manquants : {', '.join(libelles)}."
            )
    ecrire_pdf(html, cible_pdf)


def _numero_deja_attribue_ailleurs(dossier: Path, nom_fiche: str, numero: int) -> bool:
    """Vrai si une autre fiche du dossier porte déjà ce numéro de mandat.

    Sert à détecter une ligne de registre devenue périmée : si `nom_fiche`
    a été renommée puis remplacée par une nouvelle fiche du même nom, la
    ligne qui la désignait encore pointe en réalité vers l'ancienne fiche,
    identifiable par son propre `feature.numero_mandat`. Une ancienne fiche
    supprimée ou déplacée hors du dossier n'est plus visible ici : c'est
    pourquoi `valider` ne reprend que la dernière ligne du registre.
    """
    for chemin in dossier.glob("*.json"):
        if chemin.name == nom_fiche:
            continue
        try:
            autre = charger_json(chemin)
        except (ValueError, OSError):
            continue
        if not isinstance(autre, dict):
            continue
        feature = autre.get("feature")
        if not isinstance(feature, dict):
            continue
        numero_autre = feature.get("numero_mandat")
        if not isinstance(numero_autre, dict):
            continue
        if numero_autre.get("etat") == "renseigne" and numero_autre.get("valeur") == numero:
            return True
    return False


def valider(fiche_path: Path, reglages: dict) -> dict:
    """Numérote une fiche au registre et produit son PDF définitif.

    Idempotent : revalider une fiche déjà numérotée et inchangée renvoie le
    même numéro sans toucher au registre ni à la fiche, en ne régénérant le
    PDF que s'il a disparu ; si son contenu a changé depuis la validation
    (empreinte différente), elle est refusée. Un numéro déjà présent dans la fiche doit être un entier
    >= 1 et figurer au registre pour ce nom de fiche, sinon la fiche est
    refusée. Une fiche que le registre connaît déjà, mais dont l'empreinte
    a changé (fiche réécrite sans son numéro), est refusée sans rien écrire.
    Renvoie {"ok": True, "numero_mandat": N}, ou {"ok": False, "manquants",
    "inconnus"} si des obligatoires manquent ou si le prix et les honoraires
    ne permettent pas de calculer les montants (rien n'est écrit dans ce
    cas).
    """
    fiche = _charger_fiche_mandat(fiche_path)
    registre_path = fiche_path.parent / "registre.csv"

    numero_existant = fiche.get("feature", {}).get("numero_mandat")
    if isinstance(numero_existant, dict) and numero_existant.get("etat") == "renseigne":
        numero = numero_existant.get("valeur")
        if not isinstance(numero, int) or isinstance(numero, bool) or numero < 1:
            raise ErreurMandat("Numéro de mandat invalide dans la fiche.")
        lignes_du_mandat = [
            ligne for ligne in lire_registre(registre_path)
            if int(ligne["numero_mandat"]) == numero and ligne["fiche"] == fiche_path.name
        ]
        if not lignes_du_mandat:
            raise ErreurMandat("Numéro de mandat absent du registre : fiche refusée.")
        if lignes_du_mandat[-1]["empreinte"] != empreinte_fiche(fiche):
            raise ErreurMandat(
                f"Ce mandat a déjà été validé sous le numéro {numero} : il ne peut plus être modifié."
            )
        cible_pdf = fiche_path.parent / f"mandat-{numero:04d}.pdf"
        if not cible_pdf.is_file():
            _rendre_pdf_definitif(fiche, reglages, cible_pdf, fiche_path.name)
        return {"ok": True, "numero_mandat": numero}

    # Dernière ligne du registre qui désigne encore cette fiche. Une ligne
    # dont le numéro est porté par une autre fiche du dossier (l'ancienne,
    # renommée) est périmée et ignorée.
    lignes = lire_registre(registre_path)
    ligne_existante = None
    for ligne in reversed(lignes):
        if ligne["fiche"] == fiche_path.name and not _numero_deja_attribue_ailleurs(
            fiche_path.parent, fiche_path.name, int(ligne["numero_mandat"])
        ):
            ligne_existante = ligne
            break
    if ligne_existante is not None and ligne_existante["empreinte"] != empreinte_fiche(fiche):
        raise ErreurMandat(
            f"Ce mandat a déjà été validé sous le numéro {int(ligne_existante['numero_mandat'])} : "
            "il ne peut plus être modifié."
        )

    regles = charger_config(_dossier_config() / "obligatoires.json")
    manquants, inconnus = controler(fiche, regles)
    montants = calculer(fiche, reglages)
    if montants["honoraires_ttc_eur"] is None and "feature.honoraires_ttc_eur" not in manquants:
        manquants.append("feature.honoraires_ttc_eur")
    if (
        montants["net_vendeur_eur"] is None
        and _montant_connu(fiche, "bien.prix_vente_eur") is None
        and "bien.prix_vente_eur" not in manquants
    ):
        manquants.append("bien.prix_vente_eur")
    if manquants or inconnus:
        return {"ok": False, "manquants": manquants, "inconnus": inconnus}

    aujourdhui = datetime.date.today().isoformat()
    if ligne_existante is not None:
        numero = int(ligne_existante["numero_mandat"])
        valide_le = ligne_existante["valide_le"]
    else:
        numero = max((int(ligne["numero_mandat"]) for ligne in lignes), default=0) + 1
        valide_le = aujourdhui

    fiche_numerotee = copy.deepcopy(fiche)
    fiche_numerotee.setdefault("feature", {})
    fiche_numerotee["feature"]["numero_mandat"] = {"etat": "renseigne", "valeur": numero}
    fiche_numerotee["feature"]["statut_mandat"] = {"etat": "renseigne", "valeur": "valide"}
    fiche_numerotee["feature"]["valide_le"] = {"etat": "renseigne", "valeur": valide_le}
    fiche_numerotee["statut_saisie"] = "complete"
    fiche_numerotee["modifie_le"] = aujourdhui

    cible_pdf = fiche_path.parent / f"mandat-{numero:04d}.pdf"
    # En reprise, un PDF déjà produit pour ce contenu n'est jamais réécrit.
    if ligne_existante is None or not cible_pdf.is_file():
        _rendre_pdf_definitif(fiche_numerotee, reglages, cible_pdf, fiche_path.name)

    if ligne_existante is None:
        lignes.append({
            "numero_mandat": str(numero),
            "valide_le": valide_le,
            "fiche": fiche_path.name,
            "pdf": cible_pdf.name,
            "empreinte": empreinte_fiche(fiche),
        })
        _ecrire_registre(registre_path, lignes)

    contenu_fiche = json.dumps(fiche_numerotee, ensure_ascii=False, indent=2) + "\n"
    ecrire_atomique(fiche_path, contenu_fiche.encode("utf-8"))

    _carte("ecrire_carte", fiche_path, {"numero_mandat": numero, **montants})
    return {"ok": True, "numero_mandat": numero}


# Classe d'exception du modèle introuvable, ou une classe jamais levée si
# jinja2 manque (pour que la clause `except` de `main` reste valide).
_TemplateNotFound = jinja2.TemplateNotFound if jinja2 is not None else type("_Jamais", (Exception,), {})


def main(argv: list[str], reglages: dict | None = None) -> int:
    """Point d'entrée de la ligne de commande : `<apercu|valider> mandats/<fichier>.json`.

    Imprime exactement une ligne de JSON sur la sortie standard, et renvoie
    0 si `ok` vaut vrai, sinon 1. N'utilise pas `argparse`, qui écrirait
    lui-même sur stderr et quitterait avec son propre code : on garde la
    main sur la sortie. Une dépendance absente donne elle aussi une ligne
    de JSON, et aucune trace Python n'est imprimée.
    """
    try:
        if DEPENDANCE_ABSENTE is not None:
            raise ErreurMandat(
                f"Dépendances du mandat absentes : {DEPENDANCE_ABSENTE}. "
                "Installer requirements.txt du skill."
            )
        if reglages is None:
            reglages = charger_reglages()

        options_classement = {}
        argv = list(argv)
        for drapeau, cle in (("--dossier", "dossier"), ("--sous-dossier", "sous_dossier"), ("--nom-pdf", "nom_pdf")):
            if drapeau in argv:
                index = argv.index(drapeau)
                if index + 1 >= len(argv):
                    raise ErreurMandat("Un nom manque après " + drapeau)
                options_classement[cle] = argv[index + 1]
                del argv[index:index + 2]
        export_brouillon = len(argv) == 3 and argv[0] == "apercu" and argv[2] == "--pdf"
        if (len(argv) != 2 and not export_brouillon) or argv[0] not in {"apercu", "valider", "ranger"}:
            raise ErreurMandat("Usage : mandat.py <apercu|valider> mandats/<fichier>.json")

        commande, arg_fiche = argv[:2]
        chemin_fiche = fiche_autorisee(arg_fiche, dossier_workspace())

        if commande == "apercu":
            resultat = apercu(chemin_fiche, reglages)
            if export_brouillon:
                html = chemin_fiche.with_name(chemin_fiche.stem + "-brouillon.html").read_text("utf-8")
                html = re.sub(r'(<body[^>]*>)', r'\1<div style="color:#a00000;font-size:18pt;font-weight:bold;text-align:center;padding:12pt">BROUILLON — DOCUMENT NON VALIDÉ</div>', html, count=1, flags=re.I)
                pdf = chemin_fiche.with_name(chemin_fiche.stem + "-brouillon.pdf")
                ecrire_pdf(html, pdf)
                resultat["pdf_brouillon"] = "mandats/" + pdf.name
                _carte("ecrire_carte", chemin_fiche, resultat)
        elif commande == "valider":
            resultat = valider(chemin_fiche, reglages)
        else:
            resultat = {"ok": True}
        if resultat.get("ok") and (export_brouillon or commande in {"valider", "ranger"}):
            fiche = _charger_fiche_mandat(chemin_fiche)
            numero = fiche.get("feature", {}).get("numero_mandat", {}).get("valeur")
            pdf = chemin_fiche.parent / (f"mandat-{numero:04d}.pdf" if isinstance(numero, int) and not isinstance(numero, bool)
                                         else chemin_fiche.stem + "-brouillon.pdf")
            sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
            from classement_pdf import ranger as ranger_personnalise
            destination = ranger_personnalise(dossier_workspace(), fiche, pdf, "mandat-" + chemin_fiche.stem, options_classement)
            resultat["rangement"] = {"range": True, "chemin": destination.relative_to(dossier_workspace().resolve()).as_posix()}
    except ErreurMandat as erreur:
        resultat = {"ok": False, "erreur": str(erreur)}
    except json.JSONDecodeError:
        resultat = {"ok": False, "erreur": "Fiche illisible : le JSON est invalide."}
    except _TemplateNotFound:
        resultat = {"ok": False, "erreur": f"Modèle introuvable : {reglages['modele']}"}
    except FileNotFoundError as erreur:
        nom = Path(erreur.filename).name if erreur.filename else str(erreur)
        resultat = {"ok": False, "erreur": f"Fichier introuvable : {nom}"}
    except ValueError as erreur:
        resultat = {"ok": False, "erreur": str(erreur)}
    except Exception as erreur:
        resultat = {"ok": False, "erreur": f"Erreur inattendue ({type(erreur).__name__})."}

    try:
        sortie = json.dumps(resultat, ensure_ascii=False)
    except (TypeError, ValueError):
        resultat = {"ok": False, "erreur": "Erreur inattendue (sortie illisible)."}
        sortie = json.dumps(resultat, ensure_ascii=False)

    print(sortie)
    return 0 if resultat["ok"] else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
