"""Tests de fiches.py. Depuis jarvis/ : python -m unittest test_fiches"""

import json
import pathlib
import tempfile
import unittest

from fiches import FicheError, FicheStore, StreamFilter, strip_blocks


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


if __name__ == "__main__":
    unittest.main()
