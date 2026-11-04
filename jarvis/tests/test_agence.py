"""Le dossier de l'agence et la mémoire de l'AI OS (skill agence)."""
import json
import pathlib
import sys

import pytest

JARVIS = pathlib.Path(__file__).resolve().parents[1]
SKILLS = JARVIS / "workspace" / ".claude" / "skills"
PROJET = JARVIS.parent
sys.path.insert(0, str(SKILLS / "agence" / "scripts"))

import agence  # noqa: E402

R = lambda v: {"etat": "renseigne", "valeur": v}  # noqa: E731
ACQUEREUR = {"version_schema": 1, "type_fiche": "acquereur", "statut_saisie": "brouillon",
             "contact": {"civilite": R("madame"), "prenom": R("Sophie"), "nom": R("Bernard"),
                         "telephone": R("0600000401")},
             "criteres": {"types_bien": R(["appartement"]), "pieces": R({"minimum": 3}),
                          "budget_eur": R({"maximum": 250000})},
             "feature": {"criteres_complementaires": R({"exterieur": ["balcon"]})}}


@pytest.fixture
def lieux(tmp_path, monkeypatch):
    ws, ag, mem = tmp_path / "workspace", tmp_path / "agence", tmp_path / "memory"
    (ws / "acquereurs" / "documents").mkdir(parents=True)
    (ws / "acquereurs" / "envois").mkdir()
    (ws / "estimations" / "documents").mkdir(parents=True)
    (ws / "mandats").mkdir()
    (ws / "acquereurs" / "2026-11-04-01.json").write_text(json.dumps(ACQUEREUR), "utf-8")
    (ws / "acquereurs" / "documents" / "2026-11-04-01-selection.pdf").write_bytes(b"%PDF-1.4 faux")
    (ws / "acquereurs" / "envois" / "2026-11-04-01-20261104-120000.eml").write_text("Subject: test\n", "utf-8")
    (ws / "acquereurs" / "envois" / "2026-11-04-01-20261104-120000.html").write_text("<p>copie</p>", "utf-8")
    (ws / "mandats" / "mandat-0001.pdf").write_bytes(b"%PDF-1.4 mandat")
    (ws / "mandats" / "m.json").write_text(json.dumps({"type_fiche": "mandat", "proprietaires": [
        {"civilite": R("monsieur"), "nom": R("Morel")}]}), "utf-8")
    (ws / "mandats" / "registre.csv").write_text("numero_mandat;valide_le;fiche;pdf;empreinte\n"
                                                 "1;2026-11-04;m.json;mandat-0001.pdf;x\n", "utf-8")
    (ws / "acquereurs" / ".env").write_text("SECRET=1\n", "utf-8")
    monkeypatch.setenv("JARVIS_AGENCE", str(ag))
    monkeypatch.setenv("JARVIS_MEMOIRE", str(mem))
    return ws, ag, mem


def test_ranger_recopie_par_annee_et_type_avec_index(lieux):
    ws, ag, _ = lieux
    res = agence.ranger(ws)
    assert res == {"range": True, "copies": 5, "documents": 5}
    annee = next(p.name for p in ag.iterdir() if p.is_dir())
    for chemin in ("acquereurs/2026-11-04-01.json", "selections/2026-11-04-01-selection.pdf",
                   "mails/2026-11-04-01-20261104-120000.eml", "mandats/mandat-0001.pdf"):
        assert (ag / annee / chemin).is_file(), chemin
    index = json.loads((ag / "index.json").read_text("utf-8"))
    assert {x["client"] for x in index if x["origine"].startswith("acquereurs/")} == {"Mme Sophie Bernard"}
    texte = (ag / "index.md").read_text("utf-8")
    assert "| Sélection envoyée (PDF) | Mme Sophie Bernard |" in texte
    assert "| Mandat (PDF) | M. Morel |" in texte  # le PDF retrouve son client par le registre du mandat
    # Les originaux restent dans le dossier de travail, et ni .env, ni copie HTML, ni registre ne sont rangés.
    assert (ws / "acquereurs" / "2026-11-04-01.json").is_file()
    assert not list(ag.rglob(".env*")) and not list(ag.rglob("*.html")) and not list(ag.rglob("*.csv"))


def test_ranger_deux_fois_ne_recopie_rien(lieux):
    ws, _, _ = lieux
    agence.ranger(ws)
    assert agence.ranger(ws)["copies"] == 0


def test_un_seul_fait_par_client(lieux):
    ws, _, mem = lieux
    agence.memoriser(ws, "acquereurs/2026-11-04-01.json", "Mme Sophie Bernard cherche : appartement")
    agence.memoriser(ws, "acquereurs/2026-11-04-01.json", "Mme Sophie Bernard cherche : maison.")
    agence.memoriser(ws, "mandats/m.json", "M. et Mme Morel : mandat n° 1 validé")
    lignes = [x for x in (mem / "clients.md").read_text("utf-8").splitlines() if x.startswith("- ")]
    assert len(lignes) == 2
    assert lignes[0].endswith("Mme Sophie Bernard cherche : maison (`acquereurs/2026-11-04-01.json`)")


def test_dossier_de_test_sans_reglage_jamais_range(tmp_path, monkeypatch):
    monkeypatch.delenv("JARVIS_AGENCE", raising=False)
    monkeypatch.delenv("JARVIS_MEMOIRE", raising=False)
    assert agence.ranger(tmp_path)["range"] is False
    assert agence.memoriser(tmp_path, "x.json", "fait")["memorise"] is False
    assert not (PROJET / "memory" / "clients.md").exists() or "x.json" not in (PROJET / "memory" / "clients.md").read_text("utf-8")


def test_une_erreur_ne_fait_pas_echouer_la_fonction(lieux, monkeypatch):
    ws, _, _ = lieux
    monkeypatch.setattr(agence, "ranger", lambda w: 1 / 0)
    res = agence.apres(ws, [("acquereurs/2026-11-04-01.json", "fait")])
    assert "erreur" in res["rangement"] and res["memoire"][0]["memorise"] is True


def test_seul_le_dossier_agence_est_ouvert_en_ecriture():
    reglages = json.loads((JARVIS / "workspace" / ".claude" / "settings.json").read_text("utf-8"))
    ecritures = [r for r in reglages["permissions"]["allow"] if r.startswith(("Edit(", "Write("))]
    assert ecritures == ["Edit(../../data/agence/**)"]
    assert "Edit(../../data/agence/**/.env)" in reglages["permissions"]["deny"]
