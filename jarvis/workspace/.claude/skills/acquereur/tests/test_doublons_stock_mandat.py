#!/usr/bin/env python3
"""Un bien à la fois dans le stock et dans un mandat validé ne sort qu'une fois.

python tests/test_doublons_stock_mandat.py (sans réseau).
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

os.environ["JARVIS_HORS_LIGNE"] = "1"
ICI = pathlib.Path(__file__).resolve().parent
SCRIPTS = ICI.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from commun import FLUX_DEMO, aujourd_hui, lire_json  # noqa: E402
from importer_flux import importer  # noqa: E402
from rapprochement import charger_biens, meme_bien, rapprocher  # noqa: E402

R = lambda v: {"etat": "renseigne", "valeur": v}  # noqa: E731


def mandat_depuis(stock: dict, **bien) -> dict:
    """Le mandat validé du même bien, tel que le skill mandat l'écrit : SANS la référence
    de l'annonce, avec son propre numéro, l'adresse écrite autrement."""
    m = copy.deepcopy(stock)
    m["statut_saisie"] = "complete"
    m["feature"] = {"numero_mandat": R("2026-042"), "valide_le": R(aujourd_hui()), "type_mandat": R("simple")}
    for cle, v in bien.items():
        m["bien"][cle] = R(v)
    return m


class Doublons(unittest.TestCase):
    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())
        (self.ws / "acquereurs").mkdir()
        (self.ws / "mandats").mkdir()
        importer(self.ws, str(FLUX_DEMO))
        self.stock = lire_json(self.ws / "acquereurs" / "stock" / "LY-018.json")  # 14 impasse des Lilas, 69004

    def tearDown(self):
        shutil.rmtree(self.ws)

    def deposer(self, nom, fiche):
        chemin = self.ws / "mandats" / nom
        chemin.write_text(json.dumps(fiche, ensure_ascii=False), "utf-8")
        return chemin

    def refs(self):
        return [b["_ref"] for b in charger_biens(self.ws)[0]]

    def test_meme_adresse_surface_et_prix_proches(self):
        m = mandat_depuis(self.stock, voie="14, Imp. des Lilas", surface_habitable_m2=91.5, prix_vente_eur=455000)
        chemin = self.deposer("2026-11-04-01.json", m)
        avant = hashlib.sha256(chemin.read_bytes()).hexdigest()
        refs = self.refs()
        self.assertIn("mandat-2026-11-04-01", refs)
        self.assertNotIn("LY-018", refs)
        self.assertEqual(len(refs), 105)  # 105 annonces, une remplacée par son mandat
        # Une seule ligne sur la carte, avec le badge du mandat et la photo de l'annonce.
        acq = {"type_fiche": "acquereur", "criteres": {"types_bien": R(["appartement"]), "villes": R(["Lyon 4e"]),
                                                        "pieces": R({"minimum": 4})}}
        res = rapprocher(acq, charger_biens(self.ws)[0])
        lignes = [r for r in res["correspondants"] + res["proches"] if "Lilas" in json.dumps(r, ensure_ascii=False)
                  or r["ref"] in ("LY-018", "mandat-2026-11-04-01")]
        self.assertEqual([r["ref"] for r in lignes], ["mandat-2026-11-04-01"])
        self.assertIn(lignes[0]["origine"], ("Nouveau mandat", "Mandat du jour"))
        self.assertEqual(lignes[0]["photo"], "LY-018-1.jpg")
        # La fiche de mandat n'est jamais modifiée.
        self.assertEqual(hashlib.sha256(chemin.read_bytes()).hexdigest(), avant)

    def test_par_la_reference_du_bien(self):
        m = mandat_depuis(self.stock, voie="Autre adresse saisie", prix_vente_eur=400000)
        m["feature"]["reference_annonce"] = R("ly-018")
        self.deposer("a.json", m)
        self.assertNotIn("LY-018", self.refs())

    def test_autre_bien_meme_immeuble_garde(self):
        # Même adresse mais autre étage : deux lots, deux biens.
        self.deposer("b.json", mandat_depuis(self.stock, etage=2))
        self.assertIn("LY-018", self.refs())
        # Même adresse mais prix très différent : pas le même bien.
        self.deposer("c.json", mandat_depuis(self.stock, prix_vente_eur=300000))
        refs = self.refs()
        self.assertIn("LY-018", refs)
        self.assertEqual(len(refs), 107)

    def test_meme_bien_regles(self):
        s = {**self.stock, "_ref": "LY-018", "_source": "stock"}
        self.assertTrue(meme_bien(mandat_depuis(self.stock, voie="14 impasse des lilas"), s))
        self.assertFalse(meme_bien(mandat_depuis(self.stock, code_postal="69001"), s))
        self.assertFalse(meme_bien(mandat_depuis(self.stock, surface_habitable_m2=70), s))

    def test_envoi_par_la_reference_du_stock(self):
        self.deposer("2026-11-04-01.json", mandat_depuis(self.stock))
        acq = {"version_schema": 1, "type_fiche": "acquereur", "statut_saisie": "brouillon",
               "contact": {"nom": R("Dupont"), "email": R("dupont@demo.invalid")},
               "criteres": {"types_bien": R(["appartement"]), "villes": R(["Lyon 4e"])}}
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(acq), "utf-8")
        lancer = lambda script, *a: json.loads(subprocess.run(  # noqa: E731
            [sys.executable, str(SCRIPTS / script), *a, "--workspace", str(self.ws)], cwd=self.ws,
            capture_output=True, text=True, encoding="utf-8").stdout)
        res = lancer("rapprocher.py", "acquereurs/nouveau.json")
        envoi = lancer("envoyer_selection.py", res["fiche"], "--confirme", "--biens",
                       "LY-018,mandat-2026-11-04-01")
        self.assertTrue(envoi["success"], envoi)
        self.assertEqual(envoi["envoi"]["mode"], "fichier")
        f = lire_json(self.ws / res["fiche"])
        self.assertEqual(f["feature"]["envois"]["valeur"][-1]["biens"], ["mandat-2026-11-04-01"])  # une fois


if __name__ == "__main__":
    unittest.main(verbosity=2)
