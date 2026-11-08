"""Anticipation : la carte d'un client cité est préparée en silence, affichée seulement sur un clic.

Fiches fictives dans un dossier temporaire : aucune donnée réelle.
"""

import asyncio
import json
import time

import pytest

import anticipation
from anticipation import Anticipateur, Index, deviner
from test_anti_echo import Speaker, dire  # noqa: F401
from test_robustesse_agent import session  # noqa: F401  (fixture)


def champ(v):
    return {"etat": "renseigne", "valeur": v}


def ecrire_fiche(dossier, nom, sorte, proprio, ville, numero=None):
    feature = {}
    if numero:
        feature = {"numero_mandat": champ(numero), "statut_mandat": champ("valide")}
    fiche = {"type_fiche": sorte, "proprietaires": [{"nom": champ(proprio[0]), "prenom": champ(proprio[1])}],
             "bien": {"ville": champ(ville)}, "feature": feature}
    chemin = dossier / f"{sorte}s" / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(fiche), "utf-8")
    return chemin


@pytest.fixture
def ws(tmp_path):
    ecrire_fiche(tmp_path, "2026-01-01-01.json", "mandat", ("Durand", "Paul"), "Colmar", numero=2)
    ecrire_fiche(tmp_path, "2026-01-02-01.json", "estimation", ("Durand", "Paul"), "Mulhouse")
    ecrire_fiche(tmp_path, "2026-01-03-01.json", "mandat", ("Martin", "Léa"), "Strasbourg")
    return tmp_path


def devine(ws, texte):
    r = deviner(texte, Index(ws).entites())
    return (r[0].fiche, r[1]) if r else None


def test_score(ws):
    assert devine(ws, "le mandat de monsieur Durand") == ("mandats/2026-01-01-01.json", 0.8)
    assert devine(ws, "mandat numéro deux") == ("mandats/2026-01-01-01.json", 1.0)
    assert devine(ws, "Durand à Mulhouse")[0] == "estimations/2026-01-02-01.json"
    assert devine(ws, "Paul Durand") is None         # prénom et nom sur deux fiches : ambigu
    assert devine(ws, "Durand") is None              # deux fiches : ambigu
    assert devine(ws, "Martin") is None              # nom seul : 0,7, sous le seuil
    assert devine(ws, "Paul") is None                # prénom seul
    assert devine(ws, "la maison est jolie") is None


def test_index_relu_quand_une_fiche_change(ws):
    index = Index(ws)
    assert len(index.entites()) == 3
    ecrire_fiche(ws, "2026-01-04-01.json", "estimation", ("Bernard", "Max"), "Colmar")
    assert len(index.entites()) == 4


# -- dans la session, avec un rendu factice (le vrai lance les scripts des skills)

@pytest.fixture
def jarvis(session, monkeypatch, ws):  # noqa: F811
    m, s = session
    s.speaker = Speaker("")
    s.anticipe = Anticipateur(ws)
    rendus, envoyes, page, affichages = [], [], [], []

    async def rendre(entite, sortie):
        rendus.append(entite.fiche)
        (ws / sortie).parent.mkdir(exist_ok=True)
        (ws / sortie).write_text(f"<p>{entite.titre} {len(rendus)}</p>", "utf-8")
        return True

    monkeypatch.setattr(s.anticipe, "_rendre", rendre)

    class Agent:
        busy = False

        async def send(self, phrase):
            envoyes.append(phrase)

    async def check_cartes():
        affichages.append(True)

    monkeypatch.setattr(m.HUB, "agent", Agent())
    monkeypatch.setattr(m.HUB, "_check_cartes", check_cartes)

    async def noter(payload):
        page.append(payload)

    s.send_json = noter
    return s, ws, rendus, page, affichages


def suggestions(page):
    return [p for p in page if p["type"] == "suggestion"]


def cartes(ws):
    return sorted(p.relative_to(ws).as_posix() for p in ws.glob("*/cartes/*"))


def test_phrase_adressee_pastille_sans_affichage(jarvis):
    s, ws, rendus, page, affichages = jarvis
    dire(s, "affiche", "le", "mandat", "de", "monsieur", "Durand")
    (sug,) = suggestions(page)
    assert sug["titre"] == "Mandat n° 2 · Durand, Colmar" and sug["id"]
    assert rendus == ["mandats/2026-01-01-01.json"]   # préparé une seule fois, pendant la phrase
    assert cartes(ws) == [] and affichages == []         # rien ne s'affiche tout seul


def test_pas_adressee_ni_pastille_ni_rendu(jarvis):
    s, _, rendus, page, _ = jarvis
    dire(s, "Muriel,", "le", "mandat", "Durand", "est", "signé")
    assert suggestions(page) == [] and rendus == []


def test_incertaine_hors_fenetre_pas_de_pastille(jarvis):
    s, _, _, page, _ = jarvis
    dire(s, "le", "mandat", "de", "monsieur", "Durand", "est", "signé")
    assert suggestions(page) == []


def test_accepter_copie_et_affiche(jarvis):
    s, ws, _, page, affichages = jarvis
    dire(s, "affiche", "le", "mandat", "de", "monsieur", "Durand")
    ident = suggestions(page)[0]["id"]
    asyncio.run(s.on_command({"type": "suggestion_ok", "id": ident}))
    assert cartes(ws) == ["lecture_mandats/cartes/mandats.html"]
    assert affichages == [True]


def test_id_inconnu_refuse(jarvis):
    s, ws, _, page, affichages = jarvis
    asyncio.run(s.on_command({"type": "suggestion_ok", "id": "inconnu"}))
    asyncio.run(s.on_command({"type": "suggestion_ok", "id": ["pas", "un", "texte"]}))
    assert cartes(ws) == [] and affichages == []
    assert [p["type"] for p in page] == ["suggestion_perimee", "suggestion_perimee"]


def test_fiche_modifiee_nouveau_rendu(jarvis):
    s, ws, rendus, page, _ = jarvis

    async def scenario():
        await s.on_command({"type": "say", "text": "affiche l'estimation de Paul Durand"})
        ident = suggestions(page)[0]["id"]
        await asyncio.sleep(0.01)
        time.sleep(0.01)
        ecrire_fiche(ws, "2026-01-02-01.json", "estimation", ("Durand", "Paul"), "Mulhouse")
        await s.on_command({"type": "suggestion_ok", "id": ident})

    asyncio.run(scenario())
    assert rendus == ["estimations/2026-01-02-01.json"] * 2
    assert (ws / "estimations/cartes/2026-01-02-01.html").read_text("utf-8").endswith("2</p>")


def test_rien_hors_de_anticipe_avant_le_clic(jarvis):
    s, ws, _, _, _ = jarvis
    avant = {p for p in ws.rglob("*")}
    dire(s, "affiche", "le", "mandat", "de", "monsieur", "Durand")
    nouveaux = {p.relative_to(ws).as_posix() for p in ws.rglob("*")} - {p.relative_to(ws).as_posix() for p in avant}
    assert nouveaux and all(n.startswith(".anticipe") for n in nouveaux)


def test_gardes_au_plus_dix(ws, monkeypatch):
    a = Anticipateur(ws)

    async def rendre(entite, sortie):
        (ws / sortie).parent.mkdir(exist_ok=True)
        (ws / sortie).write_text("x", "utf-8")
        return True

    monkeypatch.setattr(a, "_rendre", rendre)

    async def scenario():
        for i in range(12):
            ecrire_fiche(ws, f"2026-02-{i + 1:02d}-01.json", "estimation", (f"Nom{i}", "X"), "Colmar")
        for e in Index(ws).entites():
            a.precharger(e)
            await asyncio.sleep(0)
        await asyncio.sleep(0.01)

    asyncio.run(scenario())
    assert len(a.rendus) == anticipation.GARDES
    assert len(list((ws / ".anticipe").glob("*.html"))) == anticipation.GARDES


def test_rendu_annule_tue_le_processus(ws, monkeypatch, tmp_path_factory):
    lent = tmp_path_factory.mktemp("lent") / "lent.py"
    lent.write_text("import time\ntime.sleep(30)\n")
    monkeypatch.setattr(anticipation, "SCRIPT", lent)
    a = Anticipateur(ws)
    debut = time.monotonic()

    async def scenario():
        a.precharger(Index(ws).entites()[0])
        await asyncio.sleep(0.3)

    asyncio.run(scenario())                # la boucle annule le rendu en partant : processus tué
    assert time.monotonic() - debut < 10
