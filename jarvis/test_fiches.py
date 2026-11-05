"""Tests de fiches.py. Depuis jarvis/ : python -m unittest test_fiches"""

import json
import pathlib
import tempfile
import unittest

from fiches import FicheError, FicheStore, StreamFilter, checklist, strip_blocks

ROOT = pathlib.Path(__file__).resolve().parent
DATA = ROOT.parent / "data"
SPEC = json.loads((DATA / "estimations/docs/obligatoires.json").read_text("utf-8"))


def stream(text: str, size: int) -> tuple[str, list[str], bool]:
    flt, spoken, blocks = StreamFilter(), "", []
    for i in range(0, len(text), size):
        part, found, _ = flt.feed(text[i:i + size])
        spoken += part
        blocks += found
    rest, broken = flt.flush()
    return spoken + rest, blocks, broken


class FilterTest(unittest.TestCase):
    def test_block_never_spoken_whatever_the_chunks(self):
        text = 'C\'est noté. <fiche>{"type": "estimation"}</fiche> Quelle surface ?'
        for size in (1, 2, 3, 7, 1000):
            spoken, blocks, broken = stream(text, size)
            self.assertEqual(" ".join(spoken.split()), "C'est noté. Quelle surface ?")
            self.assertEqual(blocks, ['{"type": "estimation"}'])
            self.assertFalse(broken)

    def test_ordinary_text_is_kept(self):
        self.assertEqual(stream("Un prix < 300000 et <b>", 2)[0], "Un prix < 300000 et <b>")

    def test_unfinished_block_is_reported_and_silent(self):
        spoken, blocks, broken = stream('Noté. <fiche>{"type"', 4)
        self.assertEqual((spoken, blocks, broken), ("Noté. ", [], True))

    def test_strip_blocks(self):
        self.assertEqual(strip_blocks('Noté.<fiche>{}</fiche>'), "Noté.")
        self.assertEqual(strip_blocks('Noté.<fiche>{"a"'), "Noté.")


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.store = FicheStore(self.root)

    def apply(self, **order) -> dict:
        path = self.store.apply(json.dumps(order))
        return json.loads((self.root / path).read_text("utf-8"))

    def test_merges_turn_after_turn(self):
        self.apply(type="estimation", nouvelle=True, champs={"proprietaires.0.nom": "Test", "bien.pieces": 5})
        fiche = self.apply(type="estimation", champs={"bien.pieces": 4, "bien.dpe": {"etat": "inconnu"}})
        self.assertEqual(fiche["statut_saisie"], "brouillon")
        self.assertEqual(fiche["proprietaires"][0]["nom"]["valeur"], "Test")
        self.assertEqual(fiche["bien"]["pieces"], {"etat": "renseigne", "valeur": 4})
        self.assertEqual(fiche["bien"]["dpe"], {"etat": "inconnu"})
        self.assertEqual(len(list((self.root / "estimations").iterdir())), 1)

    def test_null_removes_a_field(self):
        self.apply(type="estimation", champs={"bien.pieces": 5})
        self.assertNotIn("pieces", self.apply(type="estimation", champs={"bien.pieces": None})["bien"])

    def test_nouvelle_starts_another_file(self):
        first = self.store.apply('{"type": "estimation", "nouvelle": true}')
        second = self.store.apply('{"type": "estimation", "nouvelle": true}')
        self.assertNotEqual(first, second)

    def test_resume(self):
        first = self.store.apply('{"type": "estimation", "champs": {"bien.pieces": 3}}')
        self.store.apply('{"type": "estimation", "nouvelle": true}')
        name = pathlib.Path(first).stem
        fiche = self.apply(type="estimation", reprendre=name, statut="complete")
        self.assertEqual(fiche["bien"]["pieces"]["valeur"], 3)
        self.assertEqual(fiche["statut_saisie"], "complete")

    def test_refusals_change_nothing(self):
        before = self.store.apply('{"type": "estimation", "champs": {"bien.pieces": 3}}')
        content = (self.root / before).read_text("utf-8")
        for block in ("", "pas du json", "[]", '{"type": "../../x"}',
                      '{"type": "estimation", "reprendre": "../../../x"}',
                      '{"type": "estimation", "statut": "n_importe"}',
                      '{"type": "estimation", "champs": {"version_schema": 2}}',
                      '{"type": "estimation", "champs": {"bien.a.b": 1}}',
                      '{"type": "estimation", "champs": {"../bien": 1}}',
                      '{"type": "estimation", "champs": {"bien.__class__": 1}}',
                      '{"type": "estimation", "champs": {"bien.dpe": {"etat": "faux"}}}'):
            with self.assertRaises(FicheError, msg=block):
                self.store.apply(block)
        self.assertEqual((self.root / before).read_text("utf-8"), content)
        self.assertEqual({p.name for p in self.root.iterdir()}, {"estimations"})


class ChecklistTest(unittest.TestCase):
    @staticmethod
    def states(view: dict) -> dict:
        return {i["libelle"]: i["etat"] for c in view["cartes"] for i in c["champs"]}

    def test_counts_match_the_spec(self):
        def fiche(type_bien=None, rendu=None):
            f = {"bien": {}, "feature": {}}
            if type_bien:
                f["bien"]["type_bien"] = {"etat": "renseigne", "valeur": type_bien}
            if rendu:
                f["feature"]["mode_rendu"] = {"etat": "renseigne", "valeur": rendu}
            return f
        self.assertEqual(checklist(fiche(), SPEC)["total"], 17)
        self.assertEqual(checklist(fiche("terrain"), SPEC)["total"], 17)
        self.assertEqual(checklist(fiche("appartement"), SPEC)["total"], 22)
        self.assertEqual(checklist(fiche("maison"), SPEC)["total"], 18)
        self.assertEqual(checklist(fiche("maison", "mail"), SPEC)["total"], 19)

    def test_states(self):
        view = checklist({
            "proprietaires": [{"nom": {"etat": "renseigne", "valeur": "Test"}}],
            "bien": {"dpe": {"etat": "inconnu"},
                     "surface_habitable_m2": {"etat": "renseigne", "valeur": 72},
                     "code_postal": {"etat": "renseigne", "valeur": "05000"},
                     "parking": {"etat": "renseigne", "valeur": {"present": True, "detail": "box"}},
                     "exterieur": {"etat": "sans_objet"}},
        }, SPEC)
        states = self.states(view)
        self.assertEqual(states["Nom"], "fait")
        self.assertEqual(states["Classe DPE"], "inconnu")
        self.assertEqual(states["Code postal et ville"], "manquant")  # la ville manque
        self.assertEqual(states["Extérieur"], "fait")
        self.assertEqual(states["Téléphone"], "manquant")
        self.assertEqual(view["faits"], 4)
        values = {i["libelle"]: i["valeur"] for c in view["cartes"] for i in c["champs"]}
        self.assertEqual(values["Parking ou garage"], "oui · box")
        self.assertEqual(values["Surface habitable"], "72 m²")

    def test_skill_asks_for_every_card_field(self):
        skill = (ROOT / "workspace/.claude/skills/estimation/SKILL.md").read_text("utf-8")
        for card in SPEC["cartes"]:
            for item in card["champs"]:
                for key in item["cles"]:
                    name = key.replace("proprietaires.0.", "proprietaires[].")
                    self.assertIn(f"`{name}", skill)

    def test_store_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = FicheStore(pathlib.Path(tmp))
            self.assertIsNone(store.view(DATA))  # pas de cartes avant de demander une estimation
            store.apply('{"type": "estimation", "nouvelle": true}')
            self.assertEqual(store.view(DATA)["faits"], 0)  # elles apparaissent à la demande
            store.apply('{"type": "estimation", "champs": {"bien.pieces": 3}}')
            view = store.view(DATA)
            self.assertEqual(view["faits"], 1)
            self.assertTrue(view["nom"])
            store.apply('{"type": "mandat", "nouvelle": true}')
            self.assertIsNone(store.view(DATA))  # pas encore de liste pour les mandats

    def test_cards_leave_when_capture_ends(self):
        for statut in ("complete", "a_completer"):
            with tempfile.TemporaryDirectory() as tmp:
                store = FicheStore(pathlib.Path(tmp))
                path = store.apply('{"type": "estimation", "nouvelle": true}')
                store.apply(json.dumps({"type": "estimation", "statut": statut}))
                self.assertIsNone(store.view(DATA))
                fiche_id = pathlib.Path(path).stem
                store.apply(json.dumps({"type": "estimation", "reprendre": fiche_id}))
                self.assertIsNotNone(store.view(DATA))  # une fiche reprise les fait revenir


if __name__ == "__main__":
    unittest.main()
