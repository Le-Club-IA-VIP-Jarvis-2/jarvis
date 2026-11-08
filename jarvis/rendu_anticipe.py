"""Rend la carte d'un mandat ou d'une estimation dans workspace/.anticipe/, sans effet de bord.

    python rendu_anticipe.py <mandat|estimation> <mandats/AAAA-MM-JJ-NN.json> <.anticipe/xxx.html>

Lancé par anticipation.py (cwd = le workspace). Reprend les fonctions de lecture et de
rendu des skills (voir_mandats.py, carte_estimation.py) sans passer par leur main() :
rien n'est écrit dans le dossier de l'agence ni dans la mémoire, aucun appel réseau.
"""

import pathlib
import sys

SKILLS = pathlib.Path(".claude", "skills").resolve()


def rendu_mandat(workspace: pathlib.Path, fiche: pathlib.Path) -> str:
    sys.path.insert(0, str(SKILLS / "lecture-mandats" / "scripts"))
    import voir_mandats as vm
    trouves = [m for m in vm.lire_mandats(workspace) if m["fiche"] == fiche.name]
    if not trouves:
        raise SystemExit(f"mandat introuvable : {fiche.name}")
    m = trouves[0]
    titre = f"Mandat n° {m['numero']}" if m["numero"] else f"Mandat de {m['proprietaires']}"
    return vm.carte(titre, "", trouves)


def rendu_estimation(workspace: pathlib.Path, fiche: pathlib.Path) -> str:
    sys.path.insert(0, str(SKILLS / "estimation-carte" / "scripts"))
    import carte_estimation as ce
    pdf = workspace / "estimations" / "documents" / f"{fiche.stem}-avis-de-valeur.pdf"
    pdf_rel = pdf.relative_to(workspace).as_posix() if pdf.is_file() else None
    return ce.carte_html(ce.lire_json(fiche), fiche.name, workspace, pdf_rel)


def main() -> None:
    sorte, fiche, sortie = sys.argv[1:4]
    workspace = pathlib.Path.cwd().resolve()
    dossier = {"mandat": "mandats", "estimation": "estimations"}[sorte]
    fiche = (workspace / fiche).resolve()
    sortie = (workspace / sortie).resolve()
    if fiche.parent != workspace / dossier or fiche.suffix != ".json" or not fiche.is_file():
        raise SystemExit("fiche refusée")
    if sortie.parent != workspace / ".anticipe" or sortie.suffix != ".html":
        raise SystemExit("sortie refusée")
    html = (rendu_mandat if sorte == "mandat" else rendu_estimation)(workspace, fiche)
    sortie.parent.mkdir(exist_ok=True)
    sortie.write_text(html, "utf-8")


if __name__ == "__main__":
    main()
