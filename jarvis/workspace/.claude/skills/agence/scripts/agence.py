"""Le dossier de l'agence et la mémoire de l'AI OS, tenus par Jarvis.

Deux opérations, sans réseau, bibliothèque standard seulement :

- `ranger` recopie les documents produits par les fonctions (fiches, PDF de mandat,
  d'avis de valeur et de sélection, mails .eml) depuis le dossier de travail de
  Jarvis vers `data/agence/<année>/<type>/`, puis réécrit l'index de l'agence
  (`data/agence/index.md`, lisible, et `data/agence/index.json`). Le dossier de
  travail reste la source : rien n'y est déplacé ni effacé, et un document déjà
  rangé à l'identique n'est pas recopié.
- `memoriser` tient un fait utile par client dans `memory/clients.md`, au format
  de la mémoire de l'AI OS (une ligne par fait), par exemple
  « 04/11 Mme Bernard cherche un appartement, 3 pièces et plus, jusqu'à 250 000 €,
  balcon ». Le fait d'un client est remplacé, jamais dupliqué : la clé est sa fiche.

Le rangement ne vise que le vrai dossier de travail de Jarvis. Un autre dossier de
travail (celui des tests, par exemple) n'est rangé que si `JARVIS_AGENCE` (dossier
de l'agence) et `JARVIS_MEMOIRE` (dossier memory/) sont donnés. Une erreur ici ne
fait jamais échouer la fonction qui appelle : elle est rendue dans le résultat.

En ligne de commande, depuis jarvis/workspace :
    python .claude/skills/agence/scripts/agence.py ranger
Réponse : un JSON.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import pathlib
import shutil
import sys

# scripts/ -> agence/ -> skills/ -> .claude/ -> workspace/ -> jarvis/ -> projet
ICI = pathlib.Path(__file__).resolve().parent
WORKSPACE = ICI.parents[3]
PROJET = ICI.parents[5]

# (dossier du travail, motif, type rangé). L'ordre fixe l'ordre de l'index.
SOURCES = (
    ("acquereurs", "*.json", "acquereurs"),
    ("acquereurs/documents", "*-selection.pdf", "selections"),
    ("acquereurs/documents", "*-fiche.pdf", "fiches-acquereur"),
    ("acquereurs/envois", "*.eml", "mails"),
    ("mandats", "*.json", "mandats"),
    ("mandats", "mandat-*.pdf", "mandats"),
    ("estimations", "*.json", "estimations"),
    ("estimations/documents", "*-avis-de-valeur.pdf", "avis-de-valeur"),
)
LIBELLES = {"acquereurs": "Fiche acquéreur", "selections": "Sélection envoyée (PDF)",
            "fiches-acquereur": "Fiche acquéreur (PDF)", "mails": "Mail de sélection (.eml)",
            "mandats": "Mandat", "estimations": "Fiche d'estimation", "avis-de-valeur": "Avis de valeur (PDF)"}
CIVILITES = {"monsieur": "M.", "madame": "Mme"}


def dossiers(workspace: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path] | None:
    """(dossier de l'agence, dossier memory/), ou None si ce dossier de travail n'est pas rangé."""
    agence, memoire = os.environ.get("JARVIS_AGENCE"), os.environ.get("JARVIS_MEMOIRE")
    if agence and memoire:
        return pathlib.Path(agence).resolve(), pathlib.Path(memoire).resolve()
    if workspace.resolve() == WORKSPACE:
        return PROJET / "data" / "agence", PROJET / "memory"
    return None


def _empreinte(chemin: pathlib.Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def _lire(chemin: pathlib.Path) -> dict:
    try:
        donnees = json.loads(chemin.read_text("utf-8"))
        return donnees if isinstance(donnees, dict) else {}
    except (OSError, ValueError):
        return {}


def _valeur(bloc, cle):
    champ = (bloc or {}).get(cle) if isinstance(bloc, dict) else None
    return champ.get("valeur") if isinstance(champ, dict) and champ.get("etat") == "renseigne" else None


def _personne(p: dict) -> str:
    return " ".join(x for x in (CIVILITES.get(_valeur(p, "civilite"), ""), _valeur(p, "prenom") or "",
                                _valeur(p, "nom") or "") if x)


def client_de(fiche: dict) -> str:
    """Le nom du client d'une fiche (acquéreur, mandat ou estimation), ou une chaîne vide."""
    if fiche.get("contact"):
        return _personne(fiche["contact"])
    noms = [_personne(p) for p in fiche.get("proprietaires") or [] if isinstance(p, dict)]
    return " et ".join(n for n in noms if n)


def _client_du_document(nom: str, fiches: dict[str, str]) -> str:
    """Un PDF ou un .eml porte le nom de sa fiche en tête (« 2026-11-04-01-selection.pdf »)."""
    for souche in sorted(fiches, key=len, reverse=True):
        if nom.startswith(souche):
            return fiches[souche]
    return ""


def _registre_mandats(workspace: pathlib.Path) -> dict[str, str]:
    """PDF du mandat -> nom de sa fiche, d'après le registre du skill mandat (lu, jamais écrit)."""
    try:
        lignes = (workspace / "mandats" / "registre.csv").read_text("utf-8").splitlines()
    except OSError:
        return {}
    entete = lignes[0].split(";") if lignes else []
    if "fiche" not in entete or "pdf" not in entete:
        return {}
    i, j = entete.index("fiche"), entete.index("pdf")
    return {c[j]: pathlib.Path(c[i]).stem for c in (x.split(";") for x in lignes[1:]) if len(c) > max(i, j)}


def ranger(workspace: pathlib.Path = WORKSPACE) -> dict:
    """Recopie les documents du travail dans le dossier de l'agence et réécrit l'index."""
    cibles = dossiers(workspace)
    if not cibles:
        return {"range": False, "raison": "dossier de travail de test, non rangé"}
    agence = cibles[0]
    clients: dict[str, str] = {}
    pdf_mandats = _registre_mandats(workspace)
    copies, entrees = 0, []
    for dossier, motif, genre in SOURCES:
        for source in sorted((workspace / dossier).glob(motif)) if (workspace / dossier).is_dir() else []:
            if not source.is_file() or source.name.startswith("."):
                continue
            if source.suffix == ".json":
                fiche = _lire(source)
                if not fiche.get("type_fiche"):
                    continue
                client = client_de(fiche)
                clients[source.stem] = client
            else:
                fiche_du_pdf = pdf_mandats.get(source.name)
                client = (clients.get(fiche_du_pdf, "") if fiche_du_pdf
                          else _client_du_document(source.name, clients))
            annee = dt.date.fromtimestamp(source.stat().st_mtime).year
            cible = agence / str(annee) / genre / source.name
            if not cible.is_file() or _empreinte(cible) != _empreinte(source):
                cible.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, cible)
                copies += 1
            libelle = LIBELLES[genre] + (" (PDF)" if genre == "mandats" and source.suffix == ".pdf" else "")
            entrees.append({"type": genre, "libelle": libelle, "client": client,
                            "date": dt.datetime.fromtimestamp(source.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                            "fichier": cible.relative_to(agence).as_posix(),
                            "origine": source.relative_to(workspace).as_posix()})
    _ecrire_index(agence, entrees)
    return {"range": True, "copies": copies, "documents": len(entrees)}


def _ecrire_index(agence: pathlib.Path, entrees: list[dict]) -> None:
    agence.mkdir(parents=True, exist_ok=True)
    entrees = sorted(entrees, key=lambda x: (x["date"], x["fichier"]), reverse=True)
    (agence / "index.json").write_text(json.dumps(entrees, ensure_ascii=False, indent=2) + "\n", "utf-8")
    lignes = ["# Documents de l'agence", "",
              "Tenu par Jarvis (skill agence) : ne pas modifier à la main, il est réécrit à chaque rangement.",
              "Les originaux restent dans jarvis/workspace/, le dossier de travail de Jarvis.", "",
              "| Date | Document | Client | Fichier |", "|---|---|---|---|"]
    for x in entrees:
        lignes.append(f"| {x['date']} | {x['libelle']} | {x['client'] or 'non renseigné'} | [{x['fichier']}]({x['fichier']}) |")
    if not entrees:
        lignes.append("| | Aucun document pour l'instant | | |")
    (agence / "index.md").write_text("\n".join(lignes) + "\n", "utf-8")


ENTETE_MEMOIRE = """# Clients de l'agence

Un fait utile par client, tenu par Jarvis (skill agence). La fiche citée en fin de
ligne fait foi. Données fictives tant que le stockage chiffré n'est pas en place.

"""


def memoriser(workspace: pathlib.Path, cle: str, fait: str) -> dict:
    """Ajoute ou remplace le fait du client dont la fiche est `cle` dans memory/clients.md."""
    cibles = dossiers(workspace)
    if not cibles:
        return {"memorise": False, "raison": "dossier de travail de test, non mémorisé"}
    fichier = cibles[1] / "clients.md"
    marque = f"(`{cle}`)"
    ligne = f"- {dt.date.today().strftime('%d/%m')} {fait.strip().rstrip('.')} {marque}"
    try:
        lignes = fichier.read_text("utf-8").splitlines()
    except OSError:
        lignes = ENTETE_MEMOIRE.rstrip("\n").splitlines() + [""]
    lignes = [x for x in lignes if not x.endswith(marque)] + [ligne]
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text("\n".join(lignes) + "\n", "utf-8")
    return {"memorise": True, "fait": ligne[2:]}


def _sans_planter(operation, *args) -> dict:
    try:
        return operation(*args)
    except Exception as exc:  # le rangement ne doit jamais faire échouer la fonction
        return {"erreur": f"{exc.__class__.__name__} : {exc}"}


def apres(workspace: pathlib.Path, faits: list[tuple[str, str]] = ()) -> dict:
    """Appelé en fin de fonction : mémorise les faits donnés (clé, texte), puis range tout."""
    retour = {"memoire": [_sans_planter(memoriser, workspace, cle, fait) for cle, fait in faits if fait]}
    retour["rangement"] = _sans_planter(ranger, workspace)
    return retour


def main() -> None:
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = sys.argv[1:]
    workspace = WORKSPACE
    if "--workspace" in args:
        i = args.index("--workspace")
        workspace = pathlib.Path(args[i + 1]).resolve()
        del args[i:i + 2]
    if args != ["ranger"]:
        print(json.dumps({"success": False, "erreur": "usage : agence.py ranger"}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps({"success": True, **_sans_planter(ranger, workspace)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
