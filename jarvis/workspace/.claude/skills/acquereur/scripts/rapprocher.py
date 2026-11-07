#!/usr/bin/env python3
"""Cherche les biens qui correspondent à une fiche acquéreur et dessine sa carte.

Usage, depuis le dossier de travail de Jarvis (jarvis/workspace) :
    python .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json
    python .claude/skills/acquereur/scripts/rapprocher.py --client "Dupont"

- Un même client garde une seule fiche : avant d'en créer une, le script cherche
  une fiche existante par téléphone, puis par mail, puis par nom et prénom. Il la
  reprend et met à jour ses critères (historique des envois gardé), ou, en cas de
  doute, répond « ambigu » avec la question à poser. Ensuite : --reprendre <fiche>
  pour la fiche choisie, --nouvelle si c'est quelqu'un d'autre.

- Une fiche nommée « nouveau.json » reçoit son nom définitif, AAAA-MM-JJ-NN.json :
  Jarvis n'a pas à chercher le prochain numéro libre.
- Les biens viennent du stock de l'agence (importé de son flux Poliris, réimporté
  ici si le fichier du flux a changé) et des mandats de l'équipe.
- Le prix du secteur (DVF) est lu dans le cache, sans réseau. Une commune absente
  du cache est calculée en arrière-plan, pour la recherche suivante.
- La sélection est enregistrée dans la fiche (feature.selection), la carte dans
  acquereurs/cartes/<fiche>.html.
- Réponse : un JSON sur la sortie standard, avec resume_oral à lire tel quel.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import dvf  # noqa: E402
import clients  # noqa: E402
from carte import carte_html, photo_du_bien, photo_en_ligne  # noqa: E402
from importer_flux import dossier_stock, importer, source_par_defaut, stock_a_jour  # noqa: E402
from commun import (WORKSPACE, aujourd_hui, champ, echec, ecrire_json, lire_json,  # noqa: E402
                    renseigne, repondre, sortie_utf8, valeur)
from rapprochement import (charger_biens, phrase_repere, rapprocher, resume_criteres, resume_oral,  # noqa: E402
                            tendance_orale)

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "agence" / "scripts"))
import agence  # noqa: E402  (dossier de l'agence et mémoire de l'AI OS)

NOM_DEFINITIF = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{2}$")

# Champs obligatoires d'une fiche acquéreur (data/acquereurs/docs/spec.md).
OBLIGATOIRES = [("contact", "nom"), ("contact", "telephone"), ("criteres", "types_bien"),
                ("criteres", "budget_eur"), ("criteres", "villes")]


def nom_libre(dossier: pathlib.Path) -> pathlib.Path:
    """Le prochain AAAA-MM-JJ-NN.json libre du jour."""
    jour = aujourd_hui()
    for n in range(1, 100):
        chemin = dossier / f"{jour}-{n:02d}.json"
        if not chemin.exists():
            return chemin
    raise RuntimeError("plus de 99 fiches aujourd'hui")


def manquants(fiche: dict) -> list[str]:
    """Les champs obligatoires jamais abordés. Un champ « inconnu » ne bloque pas."""
    return [f"{bloc}.{cle}" for bloc, cle in OBLIGATOIRES if champ(fiche.get(bloc), cle)[0] == "absent"]


def dessiner(fiche: dict, chemin: pathlib.Path, workspace: pathlib.Path, avert: list | None = None):
    """Rapproche, enregistre la sélection, puis écrit la carte. Renvoie (res, carte)."""
    dossier = workspace / "acquereurs"
    biens, avert_biens = charger_biens(workspace)
    res = rapprocher(fiche, biens, dvf.lire_cache(workspace))
    res["avertissements"] = (avert or []) + avert_biens + res["avertissements"]
    manquants_dvf = sorted({r["dvf"]["manquant"] for r in res["correspondants"] + res["proches"]
                            if r["dvf"] and "manquant" in r["dvf"]})
    for r in res["correspondants"] + res["proches"]:
        if r["dvf"] and "manquant" in r["dvf"]:
            r["dvf"] = {"en_cours": True}
    dvf.lancer_en_arriere_plan(workspace, manquants_dvf)

    # Une nouvelle recherche (ou un envoi fait) périme l'aperçu du mail : le
    # prochain envoi repartira de la nouvelle sélection, après un nouvel aperçu.
    fiche.setdefault("feature", {}).pop("apercu_envoi", None)
    fiche["feature"]["selection"] = renseigne({
        "date": aujourd_hui(),
        "correspondants": [r["ref"] for r in res["correspondants"]],
        "proches": [r["ref"] for r in res["proches"]],
    })
    ecrire_json(chemin, fiche)

    fiches_biens = {b.get("_ref"): b for b in biens}
    for r in res["correspondants"] + res["proches"]:
        r["photo_data"] = photo_du_bien(workspace, r)
        # Pour la fiche complète du bien dans la carte : sa fiche et toutes ses photos.
        r["fiche_bien"] = fiches_biens.get(r["ref"])
        photos = valeur((r["fiche_bien"] or {}).get("feature"), "photos", []) or []
        r["photos_data"] = [x for x in (photo_en_ligne(workspace, nom) for nom in photos[:6]) if x]
    carte = dossier / "cartes" / f"{chemin.stem}.html"
    carte.parent.mkdir(parents=True, exist_ok=True)
    carte.write_text(carte_html(fiche, res, chemin.name), "utf-8")
    return res, carte


def main() -> None:
    sortie_utf8()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("fiche", nargs="?", help="fiche acquéreur, par exemple acquereurs/nouveau.json")
    parser.add_argument("--client", help="retrouver la fiche d'un client par son nom, son numéro ou son mail")
    parser.add_argument("--reprendre", help="la fiche existante à mettre à jour avec acquereurs/nouveau.json")
    parser.add_argument("--nouvelle", action="store_true", help="créer une nouvelle fiche, même si un homonyme existe")
    parser.add_argument("--workspace", default=str(WORKSPACE), help=argparse.SUPPRESS)
    parser.add_argument("--sans-import", action="store_true", help="ne pas réimporter le flux")
    args = parser.parse_args()

    workspace = pathlib.Path(args.workspace).resolve()
    dossier = workspace / "acquereurs"
    reprise = None  # « monsieur Dupont » quand une fiche existante est reprise
    if args.client:
        trouvees = clients.chercher_texte(args.client, clients.fiches_existantes(dossier))
        if not trouvees:
            repondre({"success": True, "aucune_fiche": True,
                      "resume_oral": f"Je ne trouve pas de fiche pour {args.client}. C'est un nouvel acquéreur ?"})
        if len(trouvees) > 1:
            repondre({"success": True, "ambigu": True,
                      "candidats": [clients.decrire(c, f) for c, f in trouvees],
                      "resume_oral": clients.question(trouvees)})
        args.fiche = f"acquereurs/{trouvees[0][0].name}"
        reprise = clients.appellation(trouvees[0][1])
    if not args.fiche:
        echec("Donne la fiche acquéreur, ou --client.")
    chemin = (workspace / args.fiche).resolve() if not pathlib.Path(args.fiche).is_absolute() \
        else pathlib.Path(args.fiche).resolve()
    if chemin.parent != dossier:
        echec("La fiche doit être dans le dossier acquereurs du dossier de travail.")
    if not chemin.exists():
        echec(f"Fiche introuvable : {args.fiche}")
    try:
        fiche = lire_json(chemin)
    except ValueError as exc:
        echec(f"Fiche illisible, JSON invalide : {exc}")
    if fiche.get("type_fiche") != "acquereur":
        echec("type_fiche doit valoir « acquereur ».")
    if not isinstance(fiche.get("criteres"), dict) and not (fiche.get("feature") or {}).get("criteres_complementaires"):
        echec("La fiche n'a aucun critère de recherche.")

    # Un même client, une seule fiche : on cherche avant de créer.
    if not NOM_DEFINITIF.match(chemin.stem):
        existantes = clients.fiches_existantes(dossier)
        if args.reprendre:
            cible = (workspace / args.reprendre).resolve()
            choix = [(c, f) for c, f in existantes if c == cible]
            if not choix:
                echec(f"Fiche à reprendre introuvable : {args.reprendre}")
            statut = "trouvee"
        elif args.nouvelle:
            statut, choix = "aucune", []
        else:
            statut, choix = clients.chercher(fiche, existantes)
        if statut == "ambigu":
            # Rien n'est écrit : Jarvis pose la question, puis relance avec --reprendre ou --nouvelle.
            repondre({"success": True, "ambigu": True, "fiche": chemin.relative_to(workspace).as_posix(),
                      "candidats": [clients.decrire(c, f) for c, f in choix],
                      "resume_oral": clients.question(choix)})
        if statut == "trouvee":
            ancien, chemin = chemin, choix[0][0]
            fiche = clients.fusionner(lire_json(chemin), fiche)
            ancien.unlink()
            reprise = clients.appellation(fiche)
        else:
            # Nom définitif pour une nouvelle fiche, sans donnée personnelle dans le nom.
            ancien, chemin = chemin, nom_libre(dossier)
            ancien.rename(chemin)

    fiche.setdefault("version_schema", 1)
    fiche.setdefault("statut_saisie", "brouillon")
    fiche.setdefault("cree_le", aujourd_hui())
    fiche["modifie_le"] = aujourd_hui()

    # Stock : réimport si le flux local a changé (quelques millisecondes). Une URL
    # n'est téléchargée que si le stock n'existe pas encore : sinon, importer_flux.py.
    source, avert = source_par_defaut(), []
    distant = re.match(r"^https?://", source) is not None
    if not args.sans_import and not stock_a_jour(workspace, source) \
            and (not distant or not dossier_stock(workspace).is_dir()):
        try:
            importer(workspace, source)
        except (OSError, ValueError) as exc:
            avert.append(f"Flux d'annonces illisible, stock précédent utilisé : {exc}")

    res, carte = dessiner(fiche, chemin, workspace, avert)

    def compact(r):
        c = {k: r[k] for k in ("rang", "ref", "origine", "secteur_agence", "titre_oral", "prix", "alertes", "ecarts")}
        d = r["dvf"] or {}
        if "mediane_m2" in d:
            t = d.get("tendance") or {}
            c["prix_secteur"] = f"{d['prix_m2']} euros le m2, le secteur se vend autour de {d['mediane_m2']} euros le m2"
            c["tendance_secteur"] = (tendance_orale(t).lstrip(", ")
                                     if "evolution_pct" in t else "pas assez de ventes récentes pour une tendance")
        elif d.get("sans_dvf"):
            # Pas de DVF en Alsace-Moselle : la phrase du repère des notaires, prête à être dite.
            c["prix_secteur"] = (phrase_repere(d).strip() if d.get("repere") else
                                 "prix du secteur indisponible : pas de ventes publiques en Alsace-Moselle")
        return c

    rel = chemin.relative_to(workspace).as_posix()
    rangement = agence.apres(workspace, [(rel, clients.fait_memoire(fiche, resume_criteres(fiche)))])
    repondre({
        "success": True,
        "fiche": rel,
        "carte": carte.relative_to(workspace).as_posix(),
        "secteurs_trouves": sorted({r["secteur_agence"] for r in res["correspondants"]}),
        "resume_oral": (f"Je retrouve la fiche de {reprise}. " if reprise else "") + resume_oral(res),
        "fiche_reprise": bool(reprise),
        "correspondants": [compact(r) for r in res["correspondants"]],
        "proches": [compact(r) for r in res["proches"]],
        "nb_biens_parcourus": res["nb_biens_parcourus"],
        "champs_obligatoires_manquants": manquants(fiche),
        "email_connu": champ(fiche.get("contact"), "email")[0] == "renseigne",
        "avertissements": res["avertissements"],
        "agence": rangement,
    })


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # toujours une réponse JSON lisible par Jarvis
        echec(f"{exc.__class__.__name__} : {exc}")
