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

# Les essais partent du réglage par défaut du code (mode fichier annoncé tel quel).
os.environ.pop("JARVIS_DEMO_ENVOI_SIMULE", None)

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
    def test_carte_carrousel_et_fiche_du_bien(self):
        res = self.rapprocher()
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn("À reprendre par Daniel", carte)
        self.assertIn('class="gros"', carte)            # prix en gros
        self.assertIn('class="badge stock"', carte)     # badge Stock agence
        self.assertIn("pastille ok", carte)             # critères respectés
        self.assertIn("Pistes proches", carte)
        self.assertIn('class="raison"', carte)          # raison de l'écart
        # Les biens défilent et s'ouvrent : chaque bien est un bouton, sa fiche est dans la carte.
        self.assertEqual(carte.count('class="carrousel"'), 2)                 # biens, puis pistes proches
        self.assertIn('role="button" tabindex="0" data-bien="LY-044"', carte)
        self.assertIn('id="bien-LY-044"', carte)
        self.assertIn("← Retour à la sélection", carte)
        self.assertIn('class="compteur" aria-live="polite">1 / 6', carte)
        self.assertIn("T3 avec balcon vue Saône", carte)                      # la description de la fiche du bien
        self.assertEqual(carte.count("<script"), 2)          # le carrousel, et la hauteur dite à la page
        self.assertNotIn("fetch(", carte)
        self.assertNotIn("data-jarvis-action", carte)        # pas de bouton vers Jarvis
        self.assertIn('type: "hauteur"', carte)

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
        # Le brouillon conserve désormais le destinataire séparément ; aucun
        # fichier de mail envoyé ne doit être créé pendant l'aperçu.
        self.assertFalse(list((self.ws / "acquereurs" / "envois").glob('*.eml')))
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
        carte = (self.ws / sortie["carte"]).read_text("utf-8")
        self.assertIn('data-jarvis-document="' + sortie["pdf"] + '"', carte)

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


ESTIMATION = SKILLS / "estimation-carte" / "scripts" / "carte_estimation.py"
R = lambda v: {"etat": "renseigne", "valeur": v}  # noqa: E731


def estimation(**bien) -> dict:
    return {"version_schema": 1, "type_fiche": "estimation", "statut_saisie": "brouillon", "cree_le": "2026-11-04",
            "proprietaires": [{"nom": R("Exemple"), "telephone": R("0600000001")}],
            "bien": {k: R(v) for k, v in bien.items()}, "feature": {"projet": R("Vendre")}}


class CarteEstimation(unittest.TestCase):
    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())
        (self.ws / "estimations").mkdir()

    def tearDown(self):
        shutil.rmtree(self.ws)

    def ecrire(self, fiche, nom="2026-11-04-01.json"):
        chemin = self.ws / "estimations" / nom
        chemin.write_text(json.dumps(fiche, ensure_ascii=False), "utf-8")
        return chemin

    def test_carte_sans_prix_n_invente_rien(self):
        chemin = self.ecrire(estimation(voie="19 rue des Vergers", code_postal="68300", ville="Saint-Louis",
                                        type_bien="appartement", surface_habitable_m2=68, pieces=3))
        avant = chemin.read_bytes()
        code, res = lancer(self.ws, ESTIMATION, "estimations/2026-11-04-01.json")
        self.assertEqual(code, 0, res)
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn("Pas encore de valeur", carte)
        self.assertNotIn("Valeur annoncée", carte)
        self.assertIn("notaires d&#x27;Alsace-Moselle", carte)     # prix du secteur, Haut-Rhin
        self.assertNotIn("pas un avis de valeur", carte)           # sans mise en garde
        self.assertIn('data-jarvis-action="preparer_mandat"', carte)
        self.assertIn('pastille manque">Taxe foncière', carte)      # manquant en orange
        self.assertIn("Brouillon", carte)
        self.assertEqual(chemin.read_bytes(), avant)                 # lecture seule
        self.assertEqual(res["obligatoires"], 22)                    # 17 + 5 pour un appartement

    def test_valeur_et_prix_au_m2(self):
        f = estimation(ville="Villeurbanne", type_bien="maison", surface_habitable_m2=100)
        f["feature"]["prix"] = R(320000)
        self.ecrire(f)
        _, res = lancer(self.ws, ESTIMATION, "estimations/2026-11-04-01.json")
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn(euros(320000), carte)
        self.assertIn(euros(3200) + "/m²", carte)
        self.assertEqual(res["obligatoires"], 18)                    # 17 + terrain

    def test_fourchette_sans_prix_au_m2(self):
        f = estimation(ville="Lyon", type_bien="appartement", surface_habitable_m2=70)
        f["feature"]["prix"] = R({"minimum": 240000, "maximum": 260000})
        self.ecrire(f)
        _, res = lancer(self.ws, ESTIMATION, "estimations/2026-11-04-01.json")
        carte = (self.ws / res["carte"]).read_text("utf-8")
        self.assertIn(f"{euros(240000)} à {euros(260000)}", carte)
        self.assertNotIn("/m²<small>", carte)

    @unittest.skipUnless(pdf_disponible(), "bibliothèques du mandat absentes")
    def test_avis_de_valeur_pdf(self):
        self.ecrire(estimation(ville="Lyon", type_bien="appartement"))
        code, res = lancer(self.ws, ESTIMATION, "estimations/2026-11-04-01.json", "--pdf")
        self.assertEqual(code, 0, res)
        self.assertTrue((self.ws / res["pdf"]).read_bytes().startswith(b"%PDF"))
        self.assertIn(f'data-jarvis-document="{res["pdf"]}"', (self.ws / res["carte"]).read_text("utf-8"))

    def test_hors_estimations_refuse(self):
        (self.ws / "x.json").write_text("{}", "utf-8")
        self.assertEqual(lancer(self.ws, ESTIMATION, "x.json")[0], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
