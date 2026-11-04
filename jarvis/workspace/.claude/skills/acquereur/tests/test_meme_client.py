#!/usr/bin/env python3
"""Un même client, une seule fiche : M. Dupont dans deux demandes reste une seule fiche.

python tests/test_meme_client.py (sans réseau, comme test_rapprochement.py).
"""

from __future__ import annotations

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

import clients  # noqa: E402

R = lambda v: {"etat": "renseigne", "valeur": v}  # noqa: E731


def demande(contact: dict, **criteres) -> dict:
    return {"version_schema": 1, "type_fiche": "acquereur", "statut_saisie": "brouillon",
            "contact": {k: R(v) for k, v in contact.items()},
            "criteres": {k: R(v) for k, v in criteres.items()}}


DUPONT = {"civilite": "monsieur", "nom": "Dupont", "telephone": "06 12 34 56 78"}
T3_LYON = dict(types_bien=["appartement"], pieces={"minimum": 3}, budget_eur={"maximum": 250000},
               villes=["Lyon 4e"])


class MemeClient(unittest.TestCase):
    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())
        (self.ws / "acquereurs").mkdir()

    def tearDown(self):
        shutil.rmtree(self.ws)

    def lancer(self, *args):
        p = subprocess.run([sys.executable, str(SCRIPTS / "rapprocher.py"), *args, "--workspace", str(self.ws)],
                           cwd=self.ws, capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "JARVIS_HORS_LIGNE": "1"})
        return p.returncode, json.loads(p.stdout)

    def nouvelle(self, fiche: dict, *args):
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(fiche, ensure_ascii=False), "utf-8")
        return self.lancer("acquereurs/nouveau.json", *args)

    def fiches(self):
        return sorted(p.name for p in (self.ws / "acquereurs").glob("*.json"))

    def lire(self, rel):
        return json.loads((self.ws / rel).read_text("utf-8"))

    def test_deux_demandes_une_fiche(self):
        code, r1 = self.nouvelle(demande(DUPONT, **T3_LYON))
        self.assertEqual(code, 0, r1)
        self.assertFalse(r1["fiche_reprise"])
        # Historique d'un envoi, écrit par envoyer_selection.py.
        f = self.lire(r1["fiche"])
        f["feature"]["envois"] = R([{"date": "2026-11-04T10:00", "biens": ["LY-018"]}])
        (self.ws / r1["fiche"]).write_text(json.dumps(f), "utf-8")

        # 2e demande : même numéro écrit autrement, nom en minuscules sans civilité, budget relevé.
        code, r2 = self.nouvelle(demande({"nom": "dupont", "telephone": "+33 6 12 34 56 78"},
                                         budget_eur={"maximum": 270000}))
        self.assertEqual(code, 0, r2)
        self.assertEqual(r2["fiche"], r1["fiche"])
        self.assertTrue(r2["fiche_reprise"])
        self.assertTrue(r2["resume_oral"].startswith("Je retrouve la fiche de monsieur Dupont."))
        self.assertEqual(self.fiches(), [pathlib.Path(r1["fiche"]).name])  # nouveau.json consommé
        f = self.lire(r2["fiche"])
        self.assertEqual(f["criteres"]["budget_eur"]["valeur"], {"maximum": 270000})
        self.assertEqual(f["criteres"]["villes"]["valeur"], ["Lyon 4e"])          # critère non redit : gardé
        self.assertEqual(f["contact"]["civilite"]["valeur"], "monsieur")
        self.assertEqual(f["feature"]["envois"]["valeur"][0]["biens"], ["LY-018"])  # historique gardé
        self.assertEqual(f["feature"]["historique_criteres"]["valeur"][0]["criteres"]["budget_eur"]["valeur"],
                         {"maximum": 250000})

    def test_par_mail_puis_par_nom_sans_accents(self):
        self.nouvelle(demande({"nom": "Hélène", "prenom": "Bérénice", "email": "B.Helene@Demo.invalid"}, **T3_LYON))
        code, r = self.nouvelle(demande({"email": "b.helene@demo.invalid"}, budget_eur={"maximum": 300000}))
        self.assertTrue(r["fiche_reprise"], r)
        code, r = self.nouvelle(demande({"nom": "HELENE", "prenom": "berenice"}, **T3_LYON))
        self.assertTrue(r["fiche_reprise"], r)
        self.assertEqual(len(self.fiches()), 1)

    def test_homonymes_question(self):
        self.nouvelle(demande({"nom": "Dupont", "prenom": "Jean", "telephone": "0611111111"}, **T3_LYON))
        self.nouvelle(demande({"nom": "Dupont", "prenom": "Marc", "telephone": "0622222222"}, **T3_LYON))
        self.assertEqual(len(self.fiches()), 2)  # prénoms différents : deux personnes
        code, r = self.nouvelle(demande({"civilite": "monsieur", "nom": "Dupont"}, **T3_LYON))
        self.assertTrue(r["ambigu"], r)
        self.assertEqual(len(r["candidats"]), 2)
        self.assertIn("Laquelle", r["resume_oral"])
        self.assertIn("nouveau.json", self.fiches())  # rien d'écrit en attendant la réponse
        # « C'est Jean » : Jarvis relance sur la fiche choisie.
        jean = next(c["fiche"] for c in r["candidats"] if "1111" in c["description"])
        code, r = self.lancer("acquereurs/nouveau.json", "--reprendre", jean)
        self.assertEqual((code, r["fiche"], r["fiche_reprise"]), (0, jean, True))
        self.assertEqual(len(self.fiches()), 2)

    def test_meme_nom_autre_numero_nouvelle_fiche(self):
        self.nouvelle(demande({"nom": "Dupont", "telephone": "0611111111"}, **T3_LYON))
        code, r = self.nouvelle(demande({"nom": "Dupont", "telephone": "0633333333"}, **T3_LYON))
        self.assertFalse(r["fiche_reprise"])
        self.assertEqual(len(self.fiches()), 2)

    def test_meme_numero_autre_nom_question(self):
        self.nouvelle(demande({"nom": "Dupont", "telephone": "0611111111"}, **T3_LYON))
        code, r = self.nouvelle(demande({"nom": "Martin", "telephone": "0611111111"}, **T3_LYON))
        self.assertTrue(r["ambigu"])
        self.assertIn("même personne", r["resume_oral"])
        code, r = self.lancer("acquereurs/nouveau.json", "--nouvelle")
        self.assertFalse(r["fiche_reprise"])
        self.assertEqual(len(self.fiches()), 2)

    def test_retrouver_par_le_nom(self):
        self.nouvelle(demande(DUPONT, **T3_LYON))
        code, r = self.lancer("--client", "monsieur Dupont")
        self.assertEqual(code, 0, r)
        self.assertTrue(r["resume_oral"].startswith("Je retrouve la fiche de monsieur Dupont."))
        code, r = self.lancer("--client", "Durand")
        self.assertTrue(r["aucune_fiche"])

    def test_normalisation(self):
        self.assertEqual(clients.telephone(demande({"telephone": "0033 6.12.34.56.78"})), "0612345678")
        self.assertEqual(clients.nom(demande({"nom": "  Le Gall-Hélou "})), "le gall helou")


if __name__ == "__main__":
    unittest.main(verbosity=2)
