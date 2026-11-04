"""Affichage de la feature Acquéreurs : carte refaite, aperçu du mail, PDF, carte mandat.

Lancer depuis le skill : python -m pytest -q tests
"""

from __future__ import annotations

import copy
import email
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ICI = pathlib.Path(__file__).resolve().parent
SCRIPTS = ICI.parent / "scripts"
SKILLS = ICI.parents[1]
sys.path.insert(0, str(SCRIPTS))

from commun import PROJET, euros, lire_json  # noqa: E402
from documents_pdf import pdf_disponible  # noqa: E402
from importer_flux import importer  # noqa: E402
from commun import FLUX_DEMO  # noqa: E402

EXEMPLES = PROJET / "data" / "acquereurs" / "docs" / "exemples"
MANDAT = SKILLS / "mandat" / "scripts" / "mandat.py"
VOIR = SKILLS / "lecture-mandats" / "scripts" / "voir_mandats.py"
EXEMPLE_MANDAT = PROJET / "data" / "mandats" / "docs" / "exemples" / "mandat-01-morel-couple-copropriete.json"


def lancer(ws, script, *args, env=None):
    p = subprocess.run([sys.executable, str(script), *args, "--workspace", str(ws)], cwd=ws,
                       capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "JARVIS_HORS_LIGNE": "1", **(env or {})})
    return p.returncode, json.loads(p.stdout)


def mandat_valide(ws: pathlib.Path, nom="2026-11-04-01.json", prix=245000, ville="Caluire-et-Cuire", cp="69300"):
    """Un mandat fictif validé par le vrai circuit d'Amine (apercu puis valider)."""
    f = copy.deepcopy(lire_json(EXEMPLE_MANDAT))
    f["bien"]["prix_vente_eur"]["valeur"] = prix
    f["bien"]["ville"]["valeur"], f["bien"]["code_postal"]["valeur"] = ville, cp
    f["bien"]["exterieur"] = {"etat": "renseigne", "valeur": {"present": True, "detail": "balcon"}}
    for p in f["proprietaires"]:
        p["email"]["valeur"] = p["prenom"]["valeur"].split()[0].lower() + ".morel@exemple.fr"
    (ws / "mandats").mkdir(exist_ok=True)
    (ws / "mandats" / nom).write_text(json.dumps(f, ensure_ascii=False), "utf-8")
    env = {**os.environ, "MANDAT_WORKSPACE": str(ws)}
    for commande in ("apercu", "valider"):
        p = subprocess.run([sys.executable, str(MANDAT), commande, f"mandats/{nom}"], cwd=ws, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        assert json.loads(p.stdout)["ok"], p.stdout


class Base(unittest.TestCase):
    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())
        (self.ws / "acquereurs").mkdir()
        importer(self.ws, str(FLUX_DEMO))
        (self.ws / "acquereurs" / "nouveau.json").write_text(
            json.dumps(lire_json(EXEMPLES / "acquereur-01.json")), "utf-8")

    def tearDown(self):
        shutil.rmtree(self.ws)

    def rapprocher(self):
        code, res = lancer(self.ws, SCRIPTS / "rapprocher.py", "acquereurs/nouveau.json")
        self.assertEqual(code, 0, res)
        return res


class CarteAcquereur(Base):
    def test_carte_refaite_sans_script(self):
        res = self.rapprocher()
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn("À reprendre par Daniel", carte)
        self.assertIn('class="gros"', carte)            # prix en gros
        self.assertIn('class="badge stock"', carte)     # badge Stock agence
        self.assertIn("pastille ok", carte)             # critères respectés
        self.assertIn("Pistes proches", carte)
        self.assertIn('class="raison"', carte)          # raison de l'écart
        self.assertNotIn("<script", carte)               # pas de bouton, pas de script

    def test_mandat_du_jour_en_badge(self):
        mandat_valide(self.ws)
        res = self.rapprocher()
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn('class="badge jour">Mandat du jour', carte)
        self.assertIn("mandat-2026-11-04-01", [r["ref"] for r in res["correspondants"]])

    def test_classement_inchange(self):
        """L'affichage ajoute des champs, il ne change ni l'ordre ni le contenu."""
        res = self.rapprocher()
        self.assertEqual([r["ref"] for r in res["correspondants"]],
                         ["LY-044", "LY-030", "HR-021", "HR-011", "HR-015", "HR-003"])


class Apercu(Base):
    def test_apercu_puis_envoi_identique(self):
        res = self.rapprocher()
        code, ap = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--apercu", "--retirer", "2")
        self.assertEqual(code, 0, ap)
        self.assertTrue(ap["resume_oral"].endswith("Je l'envoie ?"))
        self.assertFalse((self.ws / "acquereurs" / "envois").exists())   # rien n'est parti
        carte = (self.ws / ap["carte"]).read_text("utf-8")
        for attendu in ('data-jarvis-action="envoyer"', 'data-jarvis-action="modifier"', "<script",
                        "Votre sélection de 5 biens", "acquereur.exemple@demo.invalid", "rien ne part"):
            self.assertIn(attendu, carte)
        # Le oui (vocal ou bouton) lance --confirme seul : il envoie exactement l'aperçu.
        code, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme")
        self.assertEqual(envoi["biens_envoyes"], ap["biens"])
        carte = (self.ws / ap["carte"]).read_text("utf-8")
        self.assertIn("Mail enregistré", carte)
        self.assertNotIn('data-jarvis-action="envoyer"', carte)   # plus de bouton après l'envoi
        fiche = lire_json(self.ws / res["fiche"])
        self.assertNotIn("apercu_envoi", fiche["feature"])        # aperçu consommé

    def test_nouvelle_recherche_perime_l_apercu(self):
        res = self.rapprocher()
        lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--apercu", "--retirer", "1")
        lancer(self.ws, SCRIPTS / "rapprocher.py", res["fiche"])
        _, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme")
        self.assertEqual(len(envoi["biens_envoyes"]), 6)

    def test_apercu_et_confirme_ensemble_refuse(self):
        res = self.rapprocher()
        code, _ = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--apercu", "--confirme")
        self.assertEqual(code, 1)


@unittest.skipUnless(pdf_disponible(), "bibliothèques du mandat absentes")
class Pdf(Base):
    def test_pdf_joint_au_eml(self):
        res = self.rapprocher()
        _, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme")
        msg = email.message_from_bytes((self.ws / envoi["fichier"]).read_bytes())
        pieces = [p for p in msg.walk() if p.get_content_type() == "application/pdf"]
        self.assertEqual(len(pieces), 1)
        self.assertTrue(pieces[0].get_payload(decode=True).startswith(b"%PDF"))
        self.assertEqual(pieces[0].get_filename(), pathlib.Path(envoi["piece_jointe"]).name)

    def test_fiche_imprimable(self):
        res = self.rapprocher()
        code, sortie = lancer(self.ws, SCRIPTS / "fiche_pdf.py", res["fiche"])
        self.assertEqual(code, 0, sortie)
        self.assertTrue((self.ws / sortie["pdf"]).read_bytes().startswith(b"%PDF"))

    def test_modeles_declares_dans_data(self):
        reglages = lire_json(PROJET / "data" / "acquereurs" / "docs" / "reglages.json")
        for cle in ("modele_selection", "modele_fiche", "agence"):
            self.assertTrue((PROJET / reglages[cle]).is_file(), cle)


class CarteMandat(unittest.TestCase):
    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.ws)

    def test_mandats_du_jour(self):
        mandat_valide(self.ws)
        avant = {p.name: p.read_bytes() for p in (self.ws / "mandats").iterdir()}
        code, res = lancer(self.ws, VOIR, "--jour")
        self.assertEqual(code, 0, res)
        self.assertIn("numéro 1", res["resume_oral"])
        carte = (self.ws / res["carte"]).read_text("utf-8")
        for attendu in ("n° 1", euros(245000), "Honoraires TTC", euros(15000), "Validé le",
                        'data-jarvis-document="mandats/mandat-0001.pdf"'):
            self.assertIn(attendu, carte)
        # Lecture seule : mandats/ est inchangé, la carte est ailleurs.
        self.assertEqual(avant, {p.name: p.read_bytes() for p in (self.ws / "mandats").iterdir()})
        self.assertTrue(res["carte"].startswith("lecture_mandats/cartes/"))

    def test_par_nom_et_brouillon(self):
        mandat_valide(self.ws)
        brouillon = lire_json(EXEMPLE_MANDAT)
        brouillon["statut_saisie"] = "brouillon"
        for p in brouillon["proprietaires"]:
            p["nom"]["valeur"] = "Petit"
        (self.ws / "mandats" / "2026-11-04-02.json").write_text(json.dumps(brouillon), "utf-8")
        _, res = lancer(self.ws, VOIR, "--nom", "morel")
        self.assertEqual([m["numero"] for m in res["mandats"]], [1])
        _, res = lancer(self.ws, VOIR, "--nom", "Petit")
        self.assertEqual(res["mandats"][0]["statut"], "Brouillon")
        self.assertIsNone(res["mandats"][0]["pdf"])

    def test_aucun_mandat(self):
        _, res = lancer(self.ws, VOIR, "--jour")
        self.assertIn("Aucun mandat", res["resume_oral"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
