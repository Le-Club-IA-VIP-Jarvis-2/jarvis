#!/usr/bin/env python3
"""Tests du skill acquereur, sans clé ni réseau : python3 tests/test_rapprochement.py

Chaque phrase de l'agent est traduite en critères selon les règles de SKILL.md
(c'est le travail du modèle), puis passe dans le vrai rapprochement, sur les
15 biens fictifs de data/acquereurs/docs/exemples/biens/. On vérifie aussi les
fiches contre le format commun, l'envoi (refus sans accord, mail .eml) et le
garde-fou de Jarvis sur les commandes du skill.
"""

from __future__ import annotations

import copy
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ICI = pathlib.Path(__file__).resolve().parent
SCRIPTS = ICI.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from commun import BIENS_EXEMPLES, PROJET, WORKSPACE, lire_json  # noqa: E402
from rapprochement import charger_biens, rapprocher, resume_oral  # noqa: E402

EXEMPLES = PROJET / "data" / "acquereurs" / "docs" / "exemples"
R = lambda v: {"etat": "renseigne", "valeur": v}  # noqa: E731


def fiche(criteres: dict, complementaires: dict | None = None, souhaites: list | None = None) -> dict:
    f = {"version_schema": 1, "type_fiche": "acquereur", "statut_saisie": "brouillon",
         "cree_le": "2026-11-03", "criteres": {k: R(v) for k, v in criteres.items()}, "feature": {}}
    if complementaires:
        f["feature"]["criteres_complementaires"] = R(complementaires)
    if souhaites:
        f["feature"]["criteres_souhaites"] = R(souhaites)
    return f


# (phrase dite, fiche produite, biens qui correspondent dans l'ordre, pistes proches attendues)
PHRASES = [
    ("Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros",
     lire_json(EXEMPLES / "acquereur-01.json"),
     ["bien-01", "bien-05", "bien-14", "bien-02"], {"bien-03", "bien-04", "bien-08"}),
    ("Test surprise : une maison avec jardin à moins de 400 000",
     lire_json(EXEMPLES / "acquereur-02.json"),
     ["bien-10", "bien-09", "bien-13"], {"bien-12"}),
    ("Test surprise : un studio près de la gare",
     lire_json(EXEMPLES / "acquereur-03.json"),
     ["bien-06"], {"bien-07", "bien-08"}),
    ("Un couple cherche une maison d'au moins 4 pièces à Saint-Priest, budget 350 000",
     fiche({"types_bien": ["maison"], "pieces": {"minimum": 4}, "villes": ["Saint-Priest"],
            "budget_eur": {"maximum": 350000}}),
     ["bien-10"], set()),
    ("Investisseur, un T2 ou un studio à Lyon, 200 000 maximum",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 1, "maximum": 2},
            "villes": ["Lyon"], "budget_eur": {"maximum": 200000}}),
     ["bien-06", "bien-08"], set()),
    ("Un T4 à Bron avec garage, 250 000, ascenseur si possible",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 4}, "villes": ["Bron"],
            "budget_eur": {"maximum": 250000}}, {"parking": ["garage"], "ascenseur": True}, ["ascenseur"]),
     ["bien-05"], set()),
    ("Un 3 pièces à Lyon 3e, sans travaux, 260 000",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "villes": ["Lyon 3e"],
            "budget_eur": {"maximum": 260000}}, {"etats_general": ["neuf", "renove"]}),
     [], {"bien-14"}),
    ("Test surprise : une maison avec piscine",
     fiche({"types_bien": ["maison"]}, {"mots_cles": ["piscine"]}),
     ["bien-11"], {"bien-09", "bien-10", "bien-13"}),  # les autres maisons : piscine non mentionnée
    ("Un appartement avec terrasse et parking à Caluire, 280 000",
     fiche({"types_bien": ["appartement"], "villes": ["Caluire"], "budget_eur": {"maximum": 280000}},
           {"exterieur": ["terrasse"], "parking": True}),
     ["bien-04"], set()),
    ("Un terrain à Bron, 150 000",
     fiche({"types_bien": ["terrain"], "villes": ["Bron"], "budget_eur": {"maximum": 150000}}),
     [], {"bien-15"}),
]


class Rapprochement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vide = pathlib.Path(tempfile.mkdtemp())  # workspace sans mandat : seulement les exemples
        cls.biens, cls.avert = charger_biens(vide)
        shutil.rmtree(vide)

    def test_catalogue(self):
        self.assertEqual(len(self.biens), 15)
        self.assertEqual(self.avert, [])

    def test_phrases(self):
        for phrase, f, attendus, proches in PHRASES:
            with self.subTest(phrase=phrase):
                res = rapprocher(f, self.biens)
                self.assertEqual([r["ref"] for r in res["correspondants"]], attendus)
                self.assertEqual({r["ref"] for r in res["proches"]}, proches)
                self.assertEqual(res["avertissements"], [])
                oral = resume_oral(res)
                for interdit in (";", "—", "–", "€", "m²"):
                    self.assertNotIn(interdit, oral)

    def test_tolerance_budget(self):
        res = rapprocher(PHRASES[0][1], self.biens)
        b02 = next(r for r in res["correspondants"] if r["ref"] == "bien-02")
        self.assertIn("dans la marge", b02["alertes"][0])          # + 3 % : correspond
        b04 = next(r for r in res["proches"] if r["ref"] == "bien-04")
        self.assertIn("au-dessus du budget", b04["ecarts"][0])     # + 9 % : piste proche

    def test_souhait_ne_fait_jamais_ecarter(self):
        f = fiche({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "budget_eur": {"maximum": 250000}},
                  {"exterieur": ["balcon"]}, ["exterieur"])
        res = rapprocher(f, self.biens)
        refs = [r["ref"] for r in res["correspondants"]]
        self.assertIn("bien-03", refs)                  # pas d'extérieur, mais c'était un souhait
        self.assertLess(refs.index("bien-01"), refs.index("bien-03"))

    def test_information_absente_a_verifier(self):
        # bien-12 : parking « inconnu » dans sa fiche, ce n'est pas un « non ».
        f = fiche({"types_bien": ["maison"]}, {"parking": True})
        res = rapprocher(f, self.biens)
        b12 = next(r for r in res["correspondants"] if r["ref"] == "bien-12")
        self.assertIn("Parking à vérifier", b12["alertes"])

    def test_critere_inconnu_signale(self):
        f = fiche({"types_bien": ["maison"]}, {"piscine": True})
        res = rapprocher(f, self.biens)
        self.assertTrue(any("piscine" in a for a in res["avertissements"]))

    def test_aucun_resultat(self):
        f = fiche({"types_bien": ["immeuble"]})
        self.assertIn("Aucun bien", resume_oral(rapprocher(f, self.biens)))


class FormatCommun(unittest.TestCase):
    def test_fiches_conformes_au_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema non installé")
        schema = lire_json(PROJET / "data" / "schema" / "commun.schema.json")
        valide = jsonschema.Draft202012Validator(schema)
        fiches = sorted(BIENS_EXEMPLES.glob("*.json")) + sorted(EXEMPLES.glob("acquereur-*.json"))
        self.assertEqual(len(fiches), 18)
        for chemin in fiches:
            with self.subTest(fiche=chemin.name):
                self.assertEqual([e.message for e in valide.iter_errors(lire_json(chemin))], [])
        for _, f, _, _ in PHRASES:
            self.assertEqual([e.message for e in valide.iter_errors(f)], [])


class Scripts(unittest.TestCase):
    """Les deux scripts, lancés comme Jarvis le fait, dans un dossier de travail jetable."""

    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())
        (self.ws / "acquereurs").mkdir()

    def tearDown(self):
        shutil.rmtree(self.ws)

    def lancer(self, script, *args):
        p = subprocess.run([sys.executable, str(SCRIPTS / script), *args, "--workspace", str(self.ws)],
                           cwd=self.ws, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, json.loads(p.stdout)

    def test_parcours_complet(self):
        f = copy.deepcopy(lire_json(EXEMPLES / "acquereur-01.json"))
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(f), "utf-8")
        code, res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")
        self.assertEqual(code, 0, res)
        self.assertRegex(res["fiche"], r"^acquereurs/\d{4}-\d{2}-\d{2}-01\.json$")
        self.assertFalse((self.ws / "acquereurs" / "nouveau.json").exists())
        self.assertTrue((self.ws / res["carte"]).exists())
        self.assertEqual(res["champs_obligatoires_manquants"], ["criteres.villes"])

        code, refus = self.lancer("envoyer_selection.py", res["fiche"])
        self.assertEqual(code, 1)                       # sans --confirme : rien
        self.assertFalse((self.ws / "acquereurs" / "envois").exists())

        code, envoi = self.lancer("envoyer_selection.py", res["fiche"], "--confirme", "--retirer", "3")
        self.assertEqual(code, 0, envoi)
        self.assertEqual(envoi["biens_envoyes"], ["bien-01", "bien-05", "bien-02"])
        eml = (self.ws / envoi["fichier"]).read_text("utf-8")
        self.assertIn("To: acquereur.exemple@demo.invalid", eml)
        self.assertIn("X-Jarvis-Demo", eml)
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn("Sélection préparée pour", carte)
        self.assertNotIn("<script", carte)

    def test_envoi_sans_mail(self):
        f = copy.deepcopy(lire_json(EXEMPLES / "acquereur-02.json"))
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(f), "utf-8")
        _, res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")
        code, refus = self.lancer("envoyer_selection.py", res["fiche"], "--confirme")
        self.assertEqual((code, refus.get("manque")), (1, "contact.email"))

    def test_fiche_hors_dossier_refusee(self):
        (self.ws / "x.json").write_text("{}", "utf-8")
        code, res = self.lancer("rapprocher.py", "x.json")
        self.assertEqual(code, 1)


class GardeFou(unittest.TestCase):
    """Le garde-fou de Jarvis ne doit pas bloquer les commandes du skill."""

    HOOK = WORKSPACE / ".claude" / "hooks" / "rester_dans_le_projet.py"

    def verdict(self, commande: str) -> int:
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(WORKSPACE)})
        return subprocess.run([sys.executable, "-I", str(self.HOOK)], input=payload,
                              capture_output=True, text=True).returncode

    def test_commandes_du_skill(self):
        for commande in (
            "python3 .claude/skills/acquereur/scripts/rapprocher.py acquereurs/nouveau.json",
            "python .claude/skills/acquereur/scripts/envoyer_selection.py acquereurs/2026-11-03-01.json --confirme --retirer 2",
            "grep -il exemple acquereurs/*.json",
        ):
            with self.subTest(commande=commande):
                self.assertEqual(self.verdict(commande), 0)

    def test_regles_settings(self):
        regles = lire_json(WORKSPACE / ".claude" / "settings.json")["permissions"]["allow"]
        for py in ("python3", "python"):
            for script in ("rapprocher.py", "envoyer_selection.py"):
                self.assertIn(f"Bash({py} .claude/skills/acquereur/scripts/{script}:*)", regles)


if __name__ == "__main__":
    unittest.main(verbosity=2)
