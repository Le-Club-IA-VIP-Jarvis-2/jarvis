"""Compare les règles locales et Jev sur un corpus de phrases étiquetées à la main.

    python jev_comparer.py .tmp/corpus.jsonl                       # règles seules
    python jev_comparer.py .tmp/corpus.jsonl --jev-url http://127.0.0.1:8807/v1/systemone  # faux Jev
    TYPESAFE_API_KEY=... python jev_comparer.py .tmp/corpus.jsonl --appel-reel           # vrai Jev

Une ligne JSON par phrase : {"phrase": "...", "adresse": true, "intention": "afficher_mandat"}
(« intention » facultative : afficher_mandat, liste_mandats, afficher_estimation ou autre).
Le corpus contient des propos réels : il reste hors du dépôt (.tmp/). Les phrases partent
masquées (noms, villes, numéros de l'index des fiches), et seulement avec --appel-reel.

Sortie : un tableau Markdown, pour le tri et pour l'intention : justesse, latence (médiane
et 95e centile), coût par heure (jetons d'entrée × 42 $ par milliard).
"""

import argparse
import asyncio
import json
import os
import pathlib
import statistics
import sys
import time

from adresse import classer, normalize
from anticipation import Index
from jev import URL, Jev, SEUIL_INTENTION, SEUIL_TRI, masquer

PRIX_PAR_JETON = 42 / 1e9   # dollars, jetons d'entrée ; la sortie est gratuite


def intention_locale(phrase: str) -> str:
    """Ce que les mots seuls disent de la demande, sans index ni modèle."""
    mots = normalize(phrase).split()
    if "mandats" in mots:
        return "liste_mandats"
    if "mandat" in mots:
        return "afficher_mandat"
    if "estimation" in mots or "avis" in mots:
        return "afficher_estimation"
    return "autre"


def centile(valeurs: list[float], p: float) -> float:
    if not valeurs:
        return 0.0
    rangees = sorted(valeurs)
    return rangees[min(len(rangees) - 1, round(p * (len(rangees) - 1)))]


def ligne(nom: str, justes: int, total: int, durees: list[float], jetons: int | None, par_heure: int) -> str:
    cout = "0" if jetons is None else f"{jetons / max(total, 1) * par_heure * PRIX_PAR_JETON:.6f} $"
    return (f"| {nom} | {justes}/{total} ({justes / max(total, 1):.0%}) "
            f"| {statistics.median(durees) * 1000 if durees else 0:.1f} ms "
            f"| {centile(durees, 0.95) * 1000:.1f} ms | {cout} |")


async def comparer(corpus: list[dict], jev: Jev | None, entites, par_heure: int) -> str:
    tri = {"regles": [0, []], "regles_jev": [0, []]}
    intent = {"regles": [0, []], "jev": [0, []]}
    n_intent = 0
    jetons_tri = jetons_intent = 0
    for item in corpus:
        phrase, attendu = item["phrase"], bool(item["adresse"])
        debut = time.perf_counter()
        decision, _ = classer(phrase, fenetre_ouverte=False)
        duree = time.perf_counter() - debut
        tri["regles"][0] += (decision == "adresse") == attendu   # incertain : non envoyé (« Avec du monde »)
        tri["regles"][1].append(duree)
        if jev:
            avant = jev.jetons
            if decision == "incertain":
                avis = await jev.trier(masquer(phrase, entites))
                duree += jev.durees[-1]
                if avis and avis[1] >= SEUIL_TRI:
                    decision = avis[0]
            jetons_tri += jev.jetons - avant
            tri["regles_jev"][0] += (decision == "adresse") == attendu
            tri["regles_jev"][1].append(duree)
        if item.get("intention"):
            n_intent += 1
            debut = time.perf_counter()
            locale = intention_locale(phrase)
            intent["regles"][1].append(time.perf_counter() - debut)
            intent["regles"][0] += locale == item["intention"]
            if jev:
                avant = jev.jetons
                avis = await jev.intention(masquer(phrase, entites))
                choix = avis[0] if avis and avis[1] >= SEUIL_INTENTION else "autre"
                intent["jev"][0] += choix == item["intention"]
                intent["jev"][1].append(jev.durees[-1])
                jetons_intent += jev.jetons - avant
    tete = "| Méthode | Justes | Latence médiane | 95e centile | Coût par heure |\n|---|---|---|---|---|"
    lignes = ["## Tri : adressée ou pas", tete,
              ligne("Règles locales", tri["regles"][0], len(corpus), tri["regles"][1], None, par_heure)]
    if jev:
        lignes.append(ligne("Règles, puis Jev si incertain", tri["regles_jev"][0], len(corpus),
                            tri["regles_jev"][1], jetons_tri, par_heure))
    if n_intent:
        lignes += ["", "## Intention (chemin rapide)", tete,
                   ligne("Mots seuls", intent["regles"][0], n_intent, intent["regles"][1], None, par_heure)]
        if jev:
            lignes.append(ligne("Jev", intent["jev"][0], n_intent, intent["jev"][1], jetons_intent, par_heure))
    lignes += ["", f"Coût par heure calculé pour {par_heure} phrases par heure."]
    return "\n".join(lignes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("corpus", type=pathlib.Path)
    parser.add_argument("--jev-url", help="un faux Jev local (aucune clé nécessaire)")
    parser.add_argument("--appel-reel", action="store_true", help="appelle le vrai Jev (TYPESAFE_API_KEY)")
    parser.add_argument("--phrases-par-heure", type=int, default=120)
    parser.add_argument("--workspace", type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parent / "workspace")
    args = parser.parse_args()
    corpus = [json.loads(l) for l in args.corpus.read_text("utf-8").splitlines() if l.strip()]
    jev = None
    if args.appel_reel:
        cle = os.environ.get("TYPESAFE_API_KEY", "").strip()
        if not cle:
            sys.exit("--appel-reel : TYPESAFE_API_KEY est vide")
        jev = Jev(cle, url=URL)
    elif args.jev_url:
        jev = Jev("faux", url=args.jev_url)

    async def lancer():
        try:
            return await comparer(corpus, jev, Index(args.workspace).entites(), args.phrases_par_heure)
        finally:
            if jev:
                await jev.close()

    print(asyncio.run(lancer()))


if __name__ == "__main__":
    main()
