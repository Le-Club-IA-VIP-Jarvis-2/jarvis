#!/usr/bin/env python3
"""Tests du skill acquereur, sans clé ni réseau : python3 tests/test_rapprochement.py

- Flux Poliris : lecture (encodages, archive .zip, colonnes en plus ou en moins),
  conversion au format commun, rejet des locations, import « annule et remplace ».
- Rapprochement : chaque phrase de l'agent est traduite en critères selon les
  règles de SKILL.md (c'est le travail du modèle), puis passe dans le vrai
  rapprochement, sur le stock importé du flux de démonstration.
- Mandat du jour : un mandat de l'équipe apparaît dans les résultats, sans doublon.
- DVF : calcul des médianes, lecture depuis le cache, mode hors ligne, et aucune
  donnée individuelle dans le cache.
- Envoi et garde-fou, comme Jarvis les lance.

Le réseau est coupé pendant tous les tests (JARVIS_HORS_LIGNE et urlopen bloqué).
"""

from __future__ import annotations

import copy
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import zipfile

os.environ["JARVIS_HORS_LIGNE"] = "1"
os.environ.pop("JARVIS_FLUX_ANNONCES", None)

ICI = pathlib.Path(__file__).resolve().parent
SCRIPTS = ICI.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import dvf  # noqa: E402
from commun import DVF_GRAINE, FLUX_DEMO, PROJET, WORKSPACE, aujourd_hui, lire_json, valeur  # noqa: E402
from importer_flux import importer  # noqa: E402
from poliris import convertir, decouper, lire_source  # noqa: E402
from rapprochement import charger_biens, rapprocher, resume_oral  # noqa: E402


def _pas_de_reseau(*args, **kwargs):
    raise AssertionError("appel réseau pendant un test")


urllib.request.urlopen = _pas_de_reseau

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


def workspace_importe() -> pathlib.Path:
    ws = pathlib.Path(tempfile.mkdtemp())
    (ws / "acquereurs").mkdir()
    importer(ws, str(FLUX_DEMO))
    return ws


def ligne_poliris(valeurs: dict, nb_rangs: int = 329) -> str:
    champs = [""] * nb_rangs
    for rang, v in valeurs.items():
        champs[rang - 1] = str(v)
    return "!#".join(f'"{c}"' for c in champs)


# (phrase dite, fiche produite, biens qui correspondent dans l'ordre, pistes proches attendues)
PHRASES = [
    ("Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros",
     lire_json(EXEMPLES / "acquereur-01.json"),
     ["DEMO-01", "DEMO-05", "DEMO-14", "DEMO-02"], {"DEMO-03", "DEMO-04", "DEMO-08"}),
    ("Test surprise : une maison avec jardin à moins de 400 000",
     lire_json(EXEMPLES / "acquereur-02.json"),
     ["DEMO-10", "DEMO-09", "DEMO-13"], {"DEMO-12"}),
    ("Test surprise : un studio près de la gare",
     lire_json(EXEMPLES / "acquereur-03.json"),
     ["DEMO-06"], {"DEMO-07", "DEMO-08"}),
    ("Un couple cherche une maison d'au moins 4 pièces à Saint-Priest, budget 350 000",
     fiche({"types_bien": ["maison"], "pieces": {"minimum": 4}, "villes": ["Saint-Priest"],
            "budget_eur": {"maximum": 350000}}),
     ["DEMO-10"], set()),
    ("Investisseur, un T2 ou un studio à Lyon, 200 000 maximum",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 1, "maximum": 2},
            "villes": ["Lyon"], "budget_eur": {"maximum": 200000}}),
     ["DEMO-06", "DEMO-08"], set()),
    ("Un T4 à Bron avec garage, 250 000, ascenseur si possible",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 4}, "villes": ["Bron"],
            "budget_eur": {"maximum": 250000}}, {"parking": ["garage"], "ascenseur": True}, ["ascenseur"]),
     ["DEMO-05"], set()),
    ("Un 3 pièces à Lyon 3e, sans travaux, 260 000",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "villes": ["Lyon 3e"],
            "budget_eur": {"maximum": 260000}}, {"etats_general": ["neuf", "renove"]}),
     [], {"DEMO-14"}),
    ("Test surprise : une maison avec piscine",
     fiche({"types_bien": ["maison"]}, {"mots_cles": ["piscine"]}),
     ["DEMO-11"], {"DEMO-09", "DEMO-10", "DEMO-13"}),  # les autres maisons : piscine non mentionnée
    ("Un appartement avec terrasse et parking à Caluire, 280 000",
     fiche({"types_bien": ["appartement"], "villes": ["Caluire"], "budget_eur": {"maximum": 280000}},
           {"exterieur": ["terrasse"], "parking": True}),
     ["DEMO-04"], set()),
    ("Un terrain à Bron, 150 000",
     fiche({"types_bien": ["terrain"], "villes": ["Bron"], "budget_eur": {"maximum": 150000}}),
     [], {"DEMO-15"}),
]


class FluxPoliris(unittest.TestCase):
    def test_lecture_du_flux_de_demo(self):
        texte, encodage = lire_source(str(FLUX_DEMO))
        annonces = decouper(texte)
        self.assertEqual(len(annonces), 16)
        self.assertTrue(all(len(a) == 329 for a in annonces))

    def test_import(self):
        ws = workspace_importe()
        try:
            meta = lire_json(ws / "acquereurs" / "stock" / "_import.json")
            self.assertEqual(meta["biens_importes"], 15)
            self.assertEqual(meta["rejets"], ["DEMO-L01 : pas une vente (Location)"])
            self.assertEqual(meta["versions_format"], ["4.09"])
        finally:
            shutil.rmtree(ws)

    def test_conversion_fidele(self):
        ws = workspace_importe()
        try:
            f = lire_json(ws / "acquereurs" / "stock" / "DEMO-01.json")
            b = f["bien"]
            self.assertEqual((valeur(b, "type_bien"), valeur(b, "pieces"), valeur(b, "prix_vente_eur")),
                             ("appartement", 3, 245000))
            self.assertEqual(valeur(b, "exterieur"), {"present": True, "detail": "balcon de 6 m²"})
            self.assertEqual(valeur(b, "parking"), {"present": True, "detail": "box en sous-sol"})
            self.assertEqual(valeur(f["feature"], "numero_mandat"), "M-2026-101")
            # Poliris n'a pas de champ jardin : il est lu dans le descriptif.
            self.assertIn("jardin", valeur(lire_json(ws / "acquereurs" / "stock" / "DEMO-09.json")["bien"],
                                           "exterieur")["detail"])
            # Un champ vide dans le flux reste absent : DEMO-12 ne dit rien du stationnement.
            self.assertNotIn("parking", lire_json(ws / "acquereurs" / "stock" / "DEMO-12.json")["bien"])
            # Un « non » explicite du flux devient un non : DEMO-03 n'a pas d'extérieur.
            self.assertEqual(valeur(lire_json(ws / "acquereurs" / "stock" / "DEMO-03.json")["bien"],
                                    "exterieur"), {"present": False})
        finally:
            shutil.rmtree(ws)

    def test_encodage_windows_zip_et_colonnes(self):
        """Un export réel : Windows-1252, dans une archive, en version 4.11 à 334 colonnes."""
        ligne = ligne_poliris({1: "ag", 2: "VE950", 3: "vente", 4: "Maison/villa", 5: "69500",
                               6: "BRON", 11: "312000", 16: "98.5", 18: "4", 20: "Maison 4 pièces",
                               21: "Maison avec jardin clos et garage.", 301: "4.11"}, nb_rangs=334)
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            archive = tmp / "export.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("Annonces.csv", (ligne + "\r\n").encode("cp1252"))
                z.writestr("Config.txt", "Version=4.11")
            texte, encodage = lire_source(str(archive))
            self.assertEqual(encodage, "cp1252")
            f, motif = convertir(decouper(texte)[0], "2026-11-03")
            self.assertEqual(motif, "")
            self.assertEqual(valeur(f["bien"], "ville"), "Bron")
            self.assertEqual(valeur(f["bien"], "type_bien"), "maison")
            self.assertEqual(valeur(f["bien"], "surface_habitable_m2"), 98.5)
            self.assertEqual(valeur(f["bien"], "exterieur")["detail"], "jardin clos et garage")
            # Une ligne tronquée (ancienne version) reste lisible.
            court, _ = convertir(decouper(ligne_poliris({2: "X1", 3: "Vente", 4: "Appartement", 5: "69100",
                                                         6: "Villeurbanne", 11: "150000", 18: "2"}, 30))[0], "2026-11-03")
            self.assertEqual(valeur(court["bien"], "pieces"), 2)
        finally:
            shutil.rmtree(tmp)

    def test_annule_et_remplace(self):
        ws = workspace_importe()
        try:
            reduit = ws / "Annonces.csv"
            lignes = FLUX_DEMO.read_text("utf-8").splitlines()[:3]
            reduit.write_text("\r\n".join(lignes), "utf-8")
            importer(ws, str(reduit))
            restant = sorted(p.stem for p in (ws / "acquereurs" / "stock").glob("DEMO-*.json"))
            self.assertEqual(restant, ["DEMO-01", "DEMO-02", "DEMO-03"])
        finally:
            shutil.rmtree(ws)


class Rapprochement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ws = workspace_importe()
        cls.biens, cls.avert = charger_biens(cls.ws)
        cls.cache = dvf.lire_cache(cls.ws)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ws)

    def test_catalogue(self):
        self.assertEqual(len(self.biens), 15)
        self.assertEqual(self.avert, [])
        self.assertTrue(all(b["_source"] == "stock" for b in self.biens))

    def test_phrases(self):
        for phrase, f, attendus, proches in PHRASES:
            with self.subTest(phrase=phrase):
                res = rapprocher(f, self.biens, self.cache)
                self.assertEqual([r["ref"] for r in res["correspondants"]], attendus)
                self.assertEqual({r["ref"] for r in res["proches"]}, proches)
                self.assertEqual(res["avertissements"], [])
                oral = resume_oral(res)
                for interdit in (";", "—", "–", "€", "m²"):
                    self.assertNotIn(interdit, oral)

    def test_tolerance_budget(self):
        res = rapprocher(PHRASES[0][1], self.biens)
        b02 = next(r for r in res["correspondants"] if r["ref"] == "DEMO-02")
        self.assertIn("dans la marge", b02["alertes"][0])          # + 3 % : correspond
        b04 = next(r for r in res["proches"] if r["ref"] == "DEMO-04")
        self.assertIn("au-dessus du budget", b04["ecarts"][0])     # + 9 % : piste proche

    def test_souhait_ne_fait_jamais_ecarter(self):
        f = fiche({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "budget_eur": {"maximum": 250000}},
                  {"exterieur": ["balcon"]}, ["exterieur"])
        refs = [r["ref"] for r in rapprocher(f, self.biens)["correspondants"]]
        self.assertIn("DEMO-03", refs)
        self.assertLess(refs.index("DEMO-01"), refs.index("DEMO-03"))

    def test_information_absente_a_verifier(self):
        res = rapprocher(fiche({"types_bien": ["maison"]}, {"parking": True}), self.biens)
        b12 = next(r for r in res["correspondants"] if r["ref"] == "DEMO-12")
        self.assertIn("Parking à vérifier", b12["alertes"])

    def test_critere_inconnu_signale(self):
        res = rapprocher(fiche({"types_bien": ["maison"]}, {"piscine": True}), self.biens)
        self.assertTrue(any("piscine" in a for a in res["avertissements"]))

    def test_aucun_resultat(self):
        self.assertIn("Aucun bien", resume_oral(rapprocher(fiche({"types_bien": ["immeuble"]}), self.biens)))


class MandatDuJour(unittest.TestCase):
    """L'histoire de la démo : on estime, on fait le mandat, on trouve l'acheteur."""

    def test_mandat_present_et_sans_doublon(self):
        ws = workspace_importe()
        try:
            (ws / "mandats").mkdir()
            mandat = copy.deepcopy(lire_json(ws / "acquereurs" / "stock" / "DEMO-01.json"))
            mandat["cree_le"] = aujourd_hui()
            mandat["bien"]["prix_vente_eur"]["valeur"] = 239000
            (ws / "mandats" / f"{aujourd_hui()}-01.json").write_text(json.dumps(mandat), "utf-8")
            nouveau = {"version_schema": 1, "type_fiche": "mandat", "statut_saisie": "complete",
                       "cree_le": aujourd_hui(), "bien": {
                           "ville": R("Villeurbanne"), "code_postal": R("69100"), "type_bien": R("appartement"),
                           "pieces": R(3), "surface_habitable_m2": R(66), "prix_vente_eur": R(248000),
                           "exterieur": R({"present": True, "detail": "balcon"})}}
            (ws / "mandats" / f"{aujourd_hui()}-02.json").write_text(json.dumps(nouveau), "utf-8")
            biens, _ = charger_biens(ws)
            self.assertEqual(len(biens), 16)  # 15 du stock + 2 mandats - 1 doublon (même n° de mandat)
            res = rapprocher(PHRASES[0][1], biens, dvf.lire_cache(ws))
            par_ref = {r["ref"]: r for r in res["correspondants"]}
            self.assertNotIn("DEMO-01", par_ref)
            for ref in (f"mandat-{aujourd_hui()}-01", f"mandat-{aujourd_hui()}-02"):
                self.assertEqual(par_ref[ref]["origine"], "Mandat du jour")
            self.assertEqual(par_ref[f"mandat-{aujourd_hui()}-02"]["dvf"]["mediane_m2"], 3530)
        finally:
            shutil.rmtree(ws)


class PrixDuSecteur(unittest.TestCase):
    def test_comparaison_depuis_le_cache(self):
        cache = dvf.lire_cache(pathlib.Path(tempfile.gettempdir()) / "inexistant")  # cache versionné seul
        ws = workspace_importe()
        try:
            d = dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "DEMO-01.json"), cache)
            self.assertEqual((d["prix_m2"], d["comparables"], d["zone"], d["periode"]),
                             (3600, "appartements de 3 pièces", "Villeurbanne", "2023 à 2025"))
            self.assertGreaterEqual(d["ventes"], dvf.MIN_VENTES_PIECES)
            lyon = dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "DEMO-06.json"), cache)
            self.assertEqual(lyon["zone"], "Lyon 3e")  # arrondissement, pas tout Lyon
            self.assertIsNone(dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "DEMO-15.json"), cache))
        finally:
            shutil.rmtree(ws)

    def test_commune_absente_signalee_sans_reseau(self):
        f = {"bien": {"type_bien": R("maison"), "prix_vente_eur": R(300000), "surface_habitable_m2": R(100),
                      "code_postal": R("38000"), "ville": R("Grenoble")}}
        self.assertEqual(dvf.comparer(f, {"communes": {}, "codes": {}}), {"manquant": ("38000", "Grenoble")})
        self.assertFalse(dvf.lancer_en_arriere_plan(pathlib.Path(tempfile.gettempdir()), [("38000", "Grenoble")]))
        self.assertFalse(dvf.actualiser(pathlib.Path(tempfile.gettempdir()), [("38000", "Grenoble")])["success"])

    def test_agregats(self):
        """Lignes DVF synthétiques : une vente par logement, plusieurs lignes par vente."""
        lignes = []
        for i in range(12):  # 12 appartements de 3 pièces, 50 m², de 150 000 à 205 000 €
            base = {"id_mutation": f"m{i}", "nature_mutation": "Vente", "valeur_fonciere": str(150000 + 5000 * i),
                    "id_parcelle": "p", "lot1_numero": str(i)}
            lignes.append({**base, "type_local": "Appartement", "surface_reelle_bati": "50",
                           "nombre_pieces_principales": "3"})
            lignes.append({**base, "type_local": "Dépendance", "surface_reelle_bati": "",
                           "nombre_pieces_principales": "0"})
        # Écartées : deux logements dans une vente, un local commercial, un échange.
        for typ in ("Appartement", "Appartement"):
            lignes.append({"id_mutation": "lot", "nature_mutation": "Vente", "valeur_fonciere": "900000",
                           "type_local": typ, "surface_reelle_bati": str(len(lignes)), "id_parcelle": "p"})
        lignes.append({"id_mutation": "mix", "nature_mutation": "Vente", "valeur_fonciere": "1",
                       "type_local": "Local industriel. commercial ou assimilé", "surface_reelle_bati": "80"})
        lignes.append({"id_mutation": "ech", "nature_mutation": "Echange", "valeur_fonciere": "100000",
                       "type_local": "Maison", "surface_reelle_bati": "100", "nombre_pieces_principales": "4"})
        a = dvf.agreger(lignes)
        self.assertEqual(set(a), {"appartement"})                 # aucune maison : l'échange est exclu
        self.assertEqual(a["appartement"]["3"]["ventes"], 12)
        self.assertEqual(a["appartement"]["3"]["mediane"], 3550)  # (177 500 / 50), arrondi à 10 €
        # Moins de 10 ventes : rien n'est publié.
        self.assertEqual(dvf.agreger(lignes[:18]), {})

    def test_cache_sans_donnee_individuelle(self):
        texte = DVF_GRAINE.read_text("utf-8")
        for interdit in ("adresse", "id_mutation", "id_parcelle", "valeur_fonciere", "longitude", "lot1"):
            self.assertNotIn(interdit, texte)
        donnees = json.loads(texte)
        for commune in donnees["communes"].values():
            for groupes in commune["agregats"].values():
                for g in groupes.values():
                    self.assertEqual(set(g), {"mediane", "q1", "q3", "ventes"})
                    self.assertGreaterEqual(g["ventes"], dvf.MIN_VENTES)


class FormatCommun(unittest.TestCase):
    def test_fiches_conformes_au_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema non installé")
        valide = jsonschema.Draft202012Validator(lire_json(PROJET / "data" / "schema" / "commun.schema.json"))
        ws = workspace_importe()
        try:
            fiches = [p for p in sorted((ws / "acquereurs" / "stock").glob("*.json")) if not p.name.startswith("_")]
            fiches += sorted(EXEMPLES.glob("acquereur-*.json"))
            self.assertEqual(len(fiches), 18)
            for chemin in fiches:
                with self.subTest(fiche=chemin.name):
                    self.assertEqual([e.message for e in valide.iter_errors(lire_json(chemin))], [])
            for _, f, _, _ in PHRASES:
                self.assertEqual([e.message for e in valide.iter_errors(f)], [])
        finally:
            shutil.rmtree(ws)


class Scripts(unittest.TestCase):
    """Les scripts, lancés comme Jarvis le fait, dans un dossier de travail jetable."""

    def setUp(self):
        self.ws = pathlib.Path(tempfile.mkdtemp())
        (self.ws / "acquereurs").mkdir()

    def tearDown(self):
        shutil.rmtree(self.ws)

    def lancer(self, script, *args):
        p = subprocess.run([sys.executable, str(SCRIPTS / script), *args, "--workspace", str(self.ws)],
                           cwd=self.ws, capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "JARVIS_HORS_LIGNE": "1"})
        return p.returncode, json.loads(p.stdout)

    def test_parcours_complet(self):
        f = copy.deepcopy(lire_json(EXEMPLES / "acquereur-01.json"))
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(f), "utf-8")
        code, res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")  # importe le flux tout seul
        self.assertEqual(code, 0, res)
        self.assertTrue((self.ws / "acquereurs" / "stock" / "DEMO-01.json").exists())
        self.assertRegex(res["fiche"], r"^acquereurs/\d{4}-\d{2}-\d{2}-01\.json$")
        self.assertEqual(res["champs_obligatoires_manquants"], ["criteres.villes"])
        self.assertEqual(res["correspondants"][0]["origine"], "Stock agence")
        self.assertIn("secteur 3530 euros le m2", res["correspondants"][0]["prix_secteur"])
        self.assertIn("le secteur se vend autour de 3 500", res["resume_oral"])
        carte = (self.ws / res["carte"]).read_text("utf-8")
        for attendu in ("Stock agence", "source DVF, ventes 2023 à 2025", "secteur <b>3"):
            self.assertIn(attendu, carte)
        self.assertNotIn("<script", carte)

        code, _ = self.lancer("envoyer_selection.py", res["fiche"])
        self.assertEqual(code, 1)                       # sans --confirme : rien
        self.assertFalse((self.ws / "acquereurs" / "envois").exists())
        code, envoi = self.lancer("envoyer_selection.py", res["fiche"], "--confirme", "--retirer", "3")
        self.assertEqual(code, 0, envoi)
        self.assertEqual(envoi["biens_envoyes"], ["DEMO-01", "DEMO-05", "DEMO-02"])
        eml = (self.ws / envoi["fichier"]).read_text("utf-8")
        self.assertIn("To: acquereur.exemple@demo.invalid", eml)
        self.assertIn("Sélection préparée pour", (self.ws / res["carte"]).read_text("utf-8"))

    def test_importer_flux(self):
        code, res = self.lancer("importer_flux.py")
        self.assertEqual((code, res["biens_importes"]), (0, 15), res)
        self.assertEqual(res["resume_oral"], "Stock mis à jour : 15 biens en vente.")

    def test_envoi_sans_mail(self):
        (self.ws / "acquereurs" / "nouveau.json").write_text(
            json.dumps(lire_json(EXEMPLES / "acquereur-02.json")), "utf-8")
        _, res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")
        code, refus = self.lancer("envoyer_selection.py", res["fiche"], "--confirme")
        self.assertEqual((code, refus.get("manque")), (1, "contact.email"))

    def test_fiche_hors_dossier_refusee(self):
        (self.ws / "x.json").write_text("{}", "utf-8")
        code, _ = self.lancer("rapprocher.py", "x.json")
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
            "python3 .claude/skills/acquereur/scripts/importer_flux.py",
            "grep -il exemple acquereurs/*.json",
        ):
            with self.subTest(commande=commande):
                self.assertEqual(self.verdict(commande), 0)

    def test_regles_settings(self):
        regles = lire_json(WORKSPACE / ".claude" / "settings.json")["permissions"]["allow"]
        for py in ("python3", "python"):
            for script in ("rapprocher.py", "envoyer_selection.py", "importer_flux.py"):
                self.assertIn(f"Bash({py} .claude/skills/acquereur/scripts/{script}:*)", regles)


if __name__ == "__main__":
    unittest.main(verbosity=2)
