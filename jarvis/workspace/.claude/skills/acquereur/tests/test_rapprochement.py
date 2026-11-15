#!/usr/bin/env python3
"""Tests du skill acquereur, sans clé ni réseau : python tests/test_rapprochement.py

- Paquet Poliris : lecture (dossier, archive, encodages, 329 ou 334 colonnes), règles
  de structure du validateur, conversion au format commun, import « annule et remplace ».
- Stock : une agence, deux secteurs, prix cohérents avec DVF à plus ou moins 15 %.
- Rapprochement : 14 phrases d'agent traduites en critères selon SKILL.md (le travail
  du modèle), passées dans le vrai rapprochement sur le stock de démonstration.
- Mandat du jour, prix du secteur et tendance DVF (cache, hors ligne, agrégats seuls),
  repères des notaires dans le Haut-Rhin, envoi (fichier, Composio et SMTP simulés en
  local), garde-fou.

Le réseau est coupé pendant tous les tests (JARVIS_HORS_LIGNE et urlopen bloqué).
Le validateur Poliris d'origine (TypeScript) se lance à part : voir validation_poliris/.
"""

from __future__ import annotations

import base64
import copy
import datetime as dt
import http.server
import json
import os
import pathlib
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import zipfile

os.environ["JARVIS_HORS_LIGNE"] = "1"
for variable in ("JARVIS_FLUX_ANNONCES", "JARVIS_ENVOI", "JARVIS_ENVOI_DESTINATAIRE_TEST", "JARVIS_DEMO_ENVOI_SIMULE"):
    os.environ.pop(variable, None)

ICI = pathlib.Path(__file__).resolve().parent
SCRIPTS = ICI.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import dvf  # noqa: E402
import reperes  # noqa: E402
from commun import DVF_GRAINE, FLUX_DEMO, PROJET, WORKSPACE, aujourd_hui, lire_json, valeur  # noqa: E402
from importer_flux import importer  # noqa: E402
from poliris import convertir, decouper, lire_paquet  # noqa: E402
from rapprochement import charger_biens, contient, origine, rapprocher, resume_oral  # noqa: E402

_urlopen = urllib.request.urlopen


def _pas_de_reseau(req, *args, **kwargs):
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if url.startswith("http://127.0.0.1"):
        return _urlopen(req, *args, **kwargs)  # serveurs de test locaux
    raise AssertionError(f"appel réseau pendant un test : {url}")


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


def ligne_poliris(valeurs: dict, nb_rangs: int = 334) -> str:
    champs = [""] * nb_rangs
    for rang, v in valeurs.items():
        champs[rang - 1] = str(v)
    return "!#".join(f'"{c}"' for c in champs)


FRONTIERE = ["Saint-Louis", "Huningue", "Village-Neuf", "Hégenheim", "Blotzheim"]
T3_BALCON = ({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "budget_eur": {"maximum": 250000}},
             {"exterieur": ["balcon"]})
# (phrase dite, fiche produite, biens qui correspondent dans l'ordre, pistes proches attendues)
PHRASES = [
    ("Nouvel acheteur, il cherche un T3 avec balcon à 250 000 euros (sans secteur)", fiche(*T3_BALCON),
     ["LY-044", "LY-030", "HR-021", "HR-011", "HR-015", "HR-003"], {"HR-035", "LY-002", "LY-016"}),
    ("Le même, côté Lyon", fiche(T3_BALCON[0], {**T3_BALCON[1], "secteurs": ["Lyon"]}),
     ["LY-044", "LY-030", "LY-031", "LY-036", "LY-003", "LY-048"], {"LY-002", "LY-016", "LY-039"}),
    ("Une maison avec jardin à moins de 400 000, côté Haut-Rhin",
     fiche({"types_bien": ["maison"], "budget_eur": {"maximum": 400000}}, {"exterieur": ["jardin"], "secteurs": ["Haut-Rhin"]}),
     ["HR-024", "HR-019", "HR-030", "HR-006", "HR-040", "HR-027"], {"HR-012", "HR-037", "HR-050"}),
    ("Test surprise : un studio près de la gare",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 1, "maximum": 1}}, {"proximite": ["gare"]}),
     ["HR-032", "HR-001"], {"LY-001", "LY-014", "LY-053"}),
    ("Test surprise : une maison avec piscine", fiche({"types_bien": ["maison"]}, {"mots_cles": ["piscine"]}),
     ["HR-034", "HR-020", "HR-017", "LY-047", "LY-040", "LY-008"], {"HR-037", "HR-046", "HR-048"}),
    ("Un terrain viabilisé côté Haut-Rhin, 250 000 maximum",
     fiche({"types_bien": ["terrain"], "budget_eur": {"maximum": 250000}}, {"mots_cles": ["viabilisé"], "secteurs": ["Haut-Rhin"]}),
     ["HR-023", "HR-009", "HR-047"], {"HR-016", "HR-029", "HR-052"}),
    ("Un terrain non viabilisé", fiche({"types_bien": ["terrain"]}, {"mots_cles": ["non viabilisé"]}),
     ["HR-016", "HR-052", "HR-029", "LY-034"], {"HR-009", "HR-023", "HR-047"}),
    ("Test surprise : un loft", fiche({"types_bien": ["appartement"]}, {"mots_cles": ["loft"]}),
     ["HR-035", "LY-015"], {"HR-001", "HR-032", "HR-049"}),
    ("Un corps de ferme", fiche({"types_bien": ["maison"]}, {"mots_cles": ["corps de ferme"]}),
     ["HR-026", "LY-043"], {"HR-037", "HR-046", "HR-048"}),
    ("Un T2 dans le 6e à Lyon",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 2, "maximum": 2}, "villes": ["Lyon 6e"]}),
     ["LY-028", "LY-023"], {"LY-022", "LY-024", "LY-051"}),
    ("Une maison près de la frontière suisse, 450 000 maximum",
     fiche({"types_bien": ["maison"], "villes": FRONTIERE, "budget_eur": {"maximum": 450000}}),
     ["HR-019", "HR-006", "HR-012", "HR-007", "HR-014", "HR-022"], set()),
    ("Investisseur, un appartement à Mulhouse à moins de 100 000",
     fiche({"types_bien": ["appartement"], "villes": ["Mulhouse"], "budget_eur": {"maximum": 100000}}),
     ["HR-036", "HR-032", "HR-039"], set()),
    ("Un immeuble de rapport", fiche({"types_bien": ["immeuble"]}), ["HR-038", "LY-021"], set()),
    ("Un T3 à Caluire, 300 000 maximum",
     fiche({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "villes": ["Caluire-et-Cuire"],
            "budget_eur": {"maximum": 300000}}),
     ["LY-004", "LY-011", "LY-003", "LY-013", "LY-052"], {"LY-002", "LY-010"}),
]


class PaquetPoliris(unittest.TestCase):
    def test_paquet_de_demo(self):
        texte, encodage, config, photos = lire_paquet(str(FLUX_DEMO))
        annonces = decouper(texte)
        self.assertEqual(len(annonces), 105)
        self.assertEqual(config.get("Version"), "4.11")
        self.assertEqual((FLUX_DEMO / "Photos.cfg").read_text("utf-8").strip(), "Mode=FULL")
        self.assertEqual(len(photos), 105)

    def test_regles_du_validateur(self):
        """Les règles de structure de fabricevilhon/validateur-poliris, refaites en Python."""
        brut = (FLUX_DEMO / "Annonces.csv").read_bytes()
        self.assertTrue(brut.endswith(b"\r\n"))
        types_permis = {"appartement", "maison/villa", "terrain", "immeuble", "loft/atelier/surface"}
        refs = set()
        for ligne in brut.decode("utf-8").split("\r\n")[:-1]:
            champs = ligne.split("!#")
            self.assertEqual(len(champs), 334)
            self.assertTrue(all(len(c) >= 2 and c[0] == c[-1] == '"' for c in champs), "guillemets")
            v = [c[1:-1] for c in champs]
            for rang in (1, 2, 3, 4, 5, 6, 11, 18, 20, 21, 175, 301):  # obligatoires (validateur et spécification)
                self.assertTrue(v[rang - 1], f"rang {rang} vide pour {v[1]}")
            self.assertNotIn(" ", v[0])
            self.assertEqual(v[2], "vente")
            self.assertIn(v[3].lower(), types_permis)
            self.assertRegex(v[4], r"^\d{5}$")
            self.assertIn(v[176], set("ABCDEFG") | {"NS"})
            self.assertTrue(v[84].endswith(".jpg") and (FLUX_DEMO / v[84]).is_file(), "photo 1")
            self.assertTrue(all("|" not in c and "<" not in c for i, c in enumerate(v) if i not in (19, 20)))
            self.assertNotIn(v[1], refs)
            refs.add(v[1])
            self.assertTrue(v[297] and v[298], "latitude et longitude présentes, conformes au format")
            if v[18] and v[17]:
                self.assertLessEqual(int(v[18]), int(v[17]), "chambres <= pièces")

    def test_import(self):
        ws = workspace_importe()
        try:
            meta = lire_json(ws / "acquereurs" / "stock" / "_import.json")
            self.assertEqual((meta["biens_importes"], meta["rejets"]), (105, []))
            self.assertEqual(meta["identifiants_agence"], ["demo-hautrhin", "demo-lyon"])
            self.assertEqual(meta["versions_format"], ["4.11"])
            self.assertEqual(len(list((ws / "acquereurs" / "stock" / "photos").glob("*.jpg"))), 105)
        finally:
            shutil.rmtree(ws)

    def test_conversion(self):
        ws = workspace_importe()
        stock = ws / "acquereurs" / "stock"
        try:
            ferme = lire_json(stock / "HR-026.json")
            self.assertEqual(valeur(ferme["feature"], "sous_type_bien"), "corps de ferme")
            self.assertEqual(valeur(ferme["bien"], "type_bien"), "maison")
            self.assertNotIn("position", ferme["feature"])  # rangs 298 et 299 gardés dans le flux, non lus
            terrain = lire_json(stock / "LY-012.json")
            self.assertEqual(valeur(terrain["feature"], "autres_equipements"), ["constructible", "viabilisé"])
            self.assertEqual(terrain["bien"]["dpe"], {"etat": "sans_objet"})  # NS : non soumis
            loft = lire_json(stock / "HR-035.json")
            self.assertEqual(valeur(loft["bien"], "type_bien"), "appartement")
            self.assertEqual(valeur(lire_json(stock / "HR-003.json")["bien"], "parking")["detail"], "box fermé")
        finally:
            shutil.rmtree(ws)

    def test_export_reel_ancien_format(self):
        """Une archive en Windows-1252, en version 4.09 (329 colonnes), avec une location à écarter."""
        vente = ligne_poliris({1: "ag", 2: "VE950", 3: "vente", 4: "Maison/villa", 5: "69500", 6: "BRON",
                               11: "312000", 16: "98.5", 18: "4", 20: "Maison 4 pièces",
                               21: "Maison avec jardin clos et garage.", 301: "4.09"}, nb_rangs=329)
        location = ligne_poliris({1: "ag", 2: "LO1", 3: "location", 4: "Appartement", 5: "69100", 6: "Villeurbanne",
                                  11: "850", 18: "2", 20: "T2", 21: "Location"}, nb_rangs=329)
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            archive = tmp / "export.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("Annonces.csv", (vente + "\r\n" + location + "\r\n").encode("cp1252"))
            texte, encodage, _, _ = lire_paquet(str(archive))
            self.assertEqual(encodage, "cp1252")
            annonces = decouper(texte)
            f, motif = convertir(annonces[0], "2026-11-03")
            self.assertEqual((motif, valeur(f["bien"], "ville"), valeur(f["bien"], "surface_habitable_m2")), ("", "Bron", 98.5))
            self.assertEqual(valeur(f["bien"], "exterieur")["detail"], "jardin clos et garage")
            self.assertIsNone(convertir(annonces[1], "2026-11-03")[0])
        finally:
            shutil.rmtree(tmp)

    def test_annule_et_remplace(self):
        ws = workspace_importe()
        try:
            reduit = ws / "Annonces.csv"
            lignes = (FLUX_DEMO / "Annonces.csv").read_text("utf-8").splitlines()[:3]
            reduit.write_text("\r\n".join(lignes), "utf-8")
            importer(ws, str(reduit))
            self.assertEqual(sorted(p.stem for p in (ws / "acquereurs" / "stock").glob("HR-*.json")),
                             ["HR-001", "HR-002", "HR-003"])
        finally:
            shutil.rmtree(ws)


class Stock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ws = workspace_importe()
        cls.biens, _ = charger_biens(cls.ws)
        cls.cache = dvf.lire_cache(cls.ws)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ws)

    def test_deux_secteurs(self):
        par_secteur = {}
        for b in self.biens:
            dep = valeur(b["bien"], "code_postal")[:2]
            par_secteur[dep] = par_secteur.get(dep, 0) + 1
        self.assertEqual(par_secteur, {"68": 52, "69": 53})
        types = {valeur(b["bien"], "type_bien") for b in self.biens}
        self.assertEqual(types, {"appartement", "maison", "terrain", "immeuble"})
        self.assertGreaterEqual(len({valeur(b["bien"], "dpe") for b in self.biens}), 7)  # A à G, et NS

    def test_prix_coherents_avec_dvf(self):
        """Secteur lyonnais : chaque prix au m² à plus ou moins 15 % de la médiane DVF."""
        compares = 0
        for b in self.biens:
            d = dvf.comparer(b, self.cache)
            if d and "ecart_pct" in d:
                compares += 1
                self.assertLessEqual(abs(d["ecart_pct"]), 15, b["_ref"])
            elif d and valeur(b["bien"], "code_postal").startswith("68"):
                self.assertEqual(d["sans_dvf"], "Haut-Rhin")
        self.assertGreaterEqual(compares, 45)


class Rapprochement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ws = workspace_importe()
        cls.biens, cls.avert = charger_biens(cls.ws)
        cls.cache = dvf.lire_cache(cls.ws)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ws)

    def test_phrases(self):
        for phrase, f, attendus, proches in PHRASES:
            with self.subTest(phrase=phrase):
                res = rapprocher(f, self.biens, self.cache)
                self.assertEqual([r["ref"] for r in res["correspondants"]], attendus)
                self.assertEqual({r["ref"] for r in res["proches"]}, proches)
                self.assertEqual(res["avertissements"], [])
                oral = resume_oral(res)
                for interdit in (";", "\u2014", "\u2013", "€", "m²", "%"):
                    self.assertNotIn(interdit, oral)

    def test_question_du_secteur(self):
        oral = resume_oral(rapprocher(PHRASES[0][1], self.biens, self.cache))
        self.assertIn("4 côté Haut-Rhin et 2 côté Lyon", oral)
        self.assertIn("Le premier est un appartement de 3 pièces de 70 mètres carrés à Fontaines-sur-Saône", oral)
        self.assertTrue(oral.endswith("Plutôt côté Lyon ou côté Haut-Rhin ?"))
        self.assertNotIn("Plutôt", resume_oral(rapprocher(PHRASES[1][1], self.biens, self.cache)))

    def test_reperes_absents_du_resume_oral(self):
        oral = resume_oral(rapprocher(PHRASES[-1][1], self.biens, self.cache))
        haut_rhin = resume_oral(rapprocher(PHRASES[2][1], self.biens, self.cache))
        for formule in ("prix médian", "secteur se vend", "pour cent sur un an", "euros le mètre carré"):
            self.assertNotIn(formule, haut_rhin + oral)

    def test_negation(self):
        self.assertTrue(contient("terrain viabilise", "viabilisé"))
        self.assertFalse(contient("terrain non viabilise", "viabilisé"))
        self.assertTrue(contient("terrain non viabilise", "non viabilisé"))
        self.assertFalse(contient("maison sans jardin", "jardin"))
        self.assertFalse(contient("t3 en rez de jardin", "jardin"))
        self.assertFalse(contient("pas de procedure en cours", "cour"))

    def test_locutions_des_annonces(self):
        """Le descriptif d'une annonce : « rez-de-jardin » et « procédure en cours » ne sont ni jardin ni cour."""
        b = {x["_ref"]: x for x in self.biens}
        self.assertEqual(valeur(b["HR-015"]["bien"], "exterieur")["detail"], "terrasse de 12 m²")
        self.assertEqual(valeur(b["HR-035"]["bien"], "exterieur"), {"present": False})  # 0 balcon, pas de terrasse

    def test_souhait_ne_fait_jamais_ecarter(self):
        f = fiche({"types_bien": ["appartement"], "pieces": {"minimum": 3}, "budget_eur": {"maximum": 250000},
                   "villes": ["Saint-Louis"]}, {"exterieur": ["balcon"]}, ["exterieur"])
        refs = [r["ref"] for r in rapprocher(f, self.biens)["correspondants"]]
        self.assertIn("HR-003", refs)

    def test_information_absente_a_verifier(self):
        b = next(x for x in self.biens if x["_ref"] == "HR-009")
        self.assertNotIn("ascenseur", b["bien"])  # un terrain : rien dit, rien inventé

    def test_aucun_resultat(self):
        res = rapprocher(fiche({"types_bien": ["local_commercial"]}), self.biens)
        self.assertIn("Aucun bien", resume_oral(res))


class ReperesNotaires(unittest.TestCase):
    """Haut-Rhin : repères publiés par les notaires d'Alsace-Moselle, à la place de DVF."""

    @classmethod
    def setUpClass(cls):
        cls.ws = workspace_importe()
        cls.stock = {b["_ref"]: b for b in charger_biens(cls.ws)[0]}
        cls.cache = dvf.lire_cache(cls.ws)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ws)

    def repere(self, ref):
        return dvf.comparer(self.stock[ref], self.cache)["repere"]

    def test_fichier_source(self):
        donnees = reperes.charger()
        self.assertTrue(donnees["url"].startswith("https://cir-colmar-metz.notaires.fr/"))
        self.assertEqual((donnees["publie_le"], donnees["periode_courte"]), ("2025-03-06", "ventes 2024"))
        self.assertEqual(donnees["reperes"]["appartement"]["departement"]["valeur"], 1810)

    def test_du_plus_precis_au_departement(self):
        self.assertEqual(self.repere("HR-036")["perimetre"], "commune de Mulhouse")      # commune publiée
        self.assertEqual(self.repere("HR-041")["perimetre"], "secteur de Mulhouse")      # Riedisheim : secteur
        voisin = self.repere("HR-011")                                                    # Huningue : rien de publié
        self.assertEqual((voisin["perimetre"], voisin["voisin"]), ("commune voisine de Saint-Louis", True))
        self.assertEqual(self.repere("HR-051")["perimetre"], "Haut-Rhin")                # Altkirch : département
        maison = self.repere("HR-006")
        self.assertEqual((maison["mesure"], maison["valeur"], maison["perimetre"]),
                         ("prix_vente", 343000, "secteur de Saint-Louis"))
        self.assertEqual(self.repere("HR-009")["libelle"], "terrains à bâtir")
        self.assertNotIn("repere", dvf.comparer(self.stock["LY-003"], self.cache))      # Lyon : DVF

    def test_prix_coherents_avec_les_reperes(self):
        """Appartements à plus ou moins 15 % du prix au m² du repère, maisons courantes à 25 % du prix médian."""
        for ref, b in self.stock.items():
            if not ref.startswith("HR-"):
                continue
            d = dvf.comparer(b, self.cache)
            if not d or not d.get("repere"):
                continue
            r, type_bien = d["repere"], valeur(b["bien"], "type_bien")
            with self.subTest(ref=ref):
                if type_bien == "appartement":
                    self.assertLessEqual(abs(d["prix_m2"] / r["valeur"] - 1), 0.15)
                elif type_bien == "maison" and valeur(b["bien"], "surface_habitable_m2") <= 140 and \
                        valeur(b["feature"], "sous_type_bien") not in ("villa", "corps de ferme", "maison alsacienne"):
                    self.assertLessEqual(abs(valeur(b["bien"], "prix_vente_eur") / r["valeur"] - 1), 0.25)


class MandatsDeLEquipe(unittest.TestCase):
    """Seul un mandat validé (numéro attribué par `valider`, saisie complète) est proposé.

    Fixtures : les 5 mandats fictifs d'Amine (origin/amine/mandats, data/mandats/docs/exemples/),
    copiés tels quels dans fixtures/mandats-amine/ : aucun n'a encore de numéro.
    """

    FIXTURES = ICI / "fixtures" / "mandats-amine"

    def setUp(self):
        self.ws = workspace_importe()
        (self.ws / "mandats").mkdir()

    def tearDown(self):
        shutil.rmtree(self.ws)

    def deposer(self, nom: str, fiche: dict) -> None:
        (self.ws / "mandats" / nom).write_text(json.dumps(fiche, ensure_ascii=False), "utf-8")

    def mandats_retenus(self) -> dict:
        return {b["_ref"]: b for b in charger_biens(self.ws)[0] if b["_source"] == "mandat"}

    def valide(self, nom: str, numero: str = "2026-001", **feature) -> dict:
        f = lire_json(self.FIXTURES / nom)
        f["feature"]["numero_mandat"] = R(numero)
        for cle, v in feature.items():
            f["feature"][cle] = R(v)
        return f

    def test_les_cinq_sans_numero_sont_ignores(self):
        for chemin in sorted(self.FIXTURES.glob("*.json")):
            shutil.copy(chemin, self.ws / "mandats" / chemin.name)
        self.assertEqual(len(list((self.ws / "mandats").glob("*.json"))), 5)
        self.assertEqual(self.mandats_retenus(), {})  # 01 et 03 sont « complete », mais sans numéro
        self.assertEqual(len(charger_biens(self.ws)[0]), 105)

    def test_mandat_valide_retenu_nouveau_mandat(self):
        self.deposer("m.json", self.valide("mandat-01-morel-couple-copropriete.json"))
        retenus = self.mandats_retenus()
        self.assertEqual(list(retenus), ["mandat-m"])
        res = rapprocher(fiche({"types_bien": ["appartement"], "villes": ["Lyon 3e"]}), charger_biens(self.ws)[0])
        r = next(x for x in res["correspondants"] + res["proches"] if x["ref"] == "mandat-m")
        self.assertEqual(r["origine"], "Nouveau mandat")  # cree_le n'est jamais utilisé

    def test_mandat_du_jour_seulement_avec_date_de_validation(self):
        hier = (dt.date.fromisoformat(aujourd_hui()) - dt.timedelta(days=1)).isoformat()
        self.deposer("a.json", self.valide("mandat-01-morel-couple-copropriete.json", "2026-001", valide_le=aujourd_hui()))
        self.deposer("b.json", self.valide("mandat-03-garnier-maison-sans-estimation.json", "2026-002", valide_le=hier))
        biens = {b["_ref"]: b for b in charger_biens(self.ws)[0]}
        self.assertEqual(origine(biens["mandat-a"]), "Mandat du jour")
        self.assertEqual(origine(biens["mandat-b"]), "Nouveau mandat")

    def test_numero_mais_incomplet_ignore(self):
        self.deposer("incomplet.json", self.valide("mandat-02-petit-meme-adresse.json"))     # a_completer
        self.deposer("brouillon.json", self.valide("mandat-04-roux-brouillon.json"))        # brouillon
        self.deposer("incoherent.json", self.valide("mandat-05-lambert-incoherences.json"))  # a_completer
        vide = self.valide("mandat-03-garnier-maison-sans-estimation.json", numero=" ")      # numéro vide
        self.deposer("vide.json", vide)
        self.assertEqual(self.mandats_retenus(), {})

    def test_doublon_avec_le_stock(self):
        """Un mandat validé déjà diffusé dans le flux (même numéro) n'apparaît qu'une fois."""
        stock = lire_json(self.ws / "acquereurs" / "stock" / "LY-003.json")
        mandat = copy.deepcopy(stock)
        mandat["statut_saisie"] = "complete"  # même numéro M-LY-103, version validée
        self.deposer("doublon.json", mandat)
        biens = charger_biens(self.ws)[0]
        self.assertEqual(len(biens), 105)
        refs = {b["_ref"] for b in biens}
        self.assertIn("mandat-doublon", refs)
        self.assertNotIn("LY-003", refs)

    def test_journal_en_mode_debug(self):
        shutil.copy(self.FIXTURES / "mandat-04-roux-brouillon.json", self.ws / "mandats" / "x.json")
        p = subprocess.run([sys.executable, "-c", "import sys, pathlib; sys.path.insert(0, sys.argv[1]); "
                            "import rapprochement; rapprochement.charger_biens(pathlib.Path(sys.argv[2]))",
                            str(SCRIPTS), str(self.ws)], capture_output=True, text=True,
                           env={**os.environ, "DEBUG": "true"})
        self.assertIn("mandat ignoré : x.json, pas de numéro de mandat", p.stderr)
        p = subprocess.run([sys.executable, "-c", "import sys, pathlib; sys.path.insert(0, sys.argv[1]); "
                            "import rapprochement; rapprochement.charger_biens(pathlib.Path(sys.argv[2]))",
                            str(SCRIPTS), str(self.ws)], capture_output=True, text=True,
                           env={**os.environ, "DEBUG": "false"})
        self.assertEqual(p.stderr, "")  # sans bruit par défaut


class PrixDuSecteur(unittest.TestCase):
    def test_comparaison_et_tendance_depuis_le_cache(self):
        cache = dvf.lire_cache(pathlib.Path(tempfile.gettempdir()) / "inexistant")  # cache versionné seul
        ws = workspace_importe()
        try:
            d = dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "LY-003.json"), cache)
            self.assertEqual((d["mediane_m2"], d["comparables"], d["zone"], d["periode"]),
                             (3800, "appartements de 3 pièces", "Caluire-et-Cuire", "juillet 2023 à juin 2026"))
            self.assertEqual(d["tendance"]["periode"], "juillet 2025 à juin 2026")
            self.assertGreaterEqual(min(d["tendance"]["ventes_recentes"], d["tendance"]["ventes_precedentes"]), 30)
            lyon6 = dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "LY-023.json"), cache)
            self.assertEqual(lyon6["zone"], "Lyon 6e")  # arrondissement, pas tout Lyon
            alsace = dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "HR-006.json"), cache)
            self.assertEqual(set(alsace), {"sans_dvf", "prix_m2", "repere"})
            self.assertIsNone(dvf.comparer(lire_json(ws / "acquereurs" / "stock" / "LY-012.json"), cache))  # terrain
        finally:
            shutil.rmtree(ws)

    def test_hors_ligne(self):
        f = {"bien": {"type_bien": R("maison"), "prix_vente_eur": R(300000), "surface_habitable_m2": R(100),
                      "code_postal": R("38000"), "ville": R("Grenoble")}}
        self.assertEqual(dvf.comparer(f, {"communes": {}, "codes": {}}), {"manquant": ("38000", "Grenoble")})
        self.assertFalse(dvf.lancer_en_arriere_plan(pathlib.Path(tempfile.gettempdir()), [("38000", "Grenoble")]))
        self.assertFalse(dvf.actualiser(pathlib.Path(tempfile.gettempdir()), [("38000", "Grenoble")])["success"])
        self.assertFalse(dvf.lancer_en_arriere_plan(pathlib.Path(tempfile.gettempdir()), [("68300", "Saint-Louis")]))

    def test_agregats_et_tendance(self):
        """Lignes DVF synthétiques : 36 mois de ventes, plusieurs lignes par vente."""
        lignes = []
        for i in range(72):  # deux ventes par mois de juillet 2023 à juin 2026, prix en hausse
            mois = 2023 * 12 + 6 + i // 2
            date = f"{mois // 12}-{mois % 12 + 1:02d}-15"
            base = {"id_mutation": f"m{i}", "date_mutation": date, "nature_mutation": "Vente",
                    "valeur_fonciere": str(150000 + 1000 * i), "id_parcelle": "p", "lot1_numero": str(i)}
            lignes.append({**base, "type_local": "Appartement", "surface_reelle_bati": "50", "nombre_pieces_principales": "3"})
            lignes.append({**base, "type_local": "Dépendance", "surface_reelle_bati": "", "nombre_pieces_principales": "0"})
        for typ in ("Appartement", "Appartement"):  # deux logements dans une vente : écartée
            lignes.append({"id_mutation": "lot", "date_mutation": "2026-01-10", "nature_mutation": "Vente",
                           "valeur_fonciere": "900000", "type_local": typ, "surface_reelle_bati": str(len(lignes))})
        lignes.append({"id_mutation": "ech", "date_mutation": "2026-01-10", "nature_mutation": "Echange",
                       "valeur_fonciere": "100000", "type_local": "Maison", "surface_reelle_bati": "100"})
        a = dvf.agreger(lignes)
        self.assertEqual(a["periode"], {"debut": "2023-07", "fin": "2026-06",
                                        "tendance_debut": "2025-07", "tendance_fin": "2026-06"})
        g = a["agregats"]["appartement"]["3"]
        self.assertEqual(g["ventes"], 72)
        self.assertEqual(g["tendance"]["ventes_recentes"], 24)          # moins de 30 : pas de tendance publiée
        self.assertTrue(g["tendance"]["insuffisant"])
        self.assertNotIn("maison", a["agregats"])                       # l'échange est exclu
        a30 = dvf.agreger(lignes * 2)                                   # chaque vente comptée deux fois...
        self.assertEqual(a30["agregats"]["appartement"]["3"]["ventes"], 72)  # ... mais dédoublonnée par mutation
        plus = [dict(l, id_mutation=l["id_mutation"] + "b") for l in lignes]
        g2 = dvf.agreger(lignes + plus)["agregats"]["appartement"]["3"]
        self.assertGreater(g2["tendance"]["evolution_pct"], 0)          # 48 et 48 ventes : tendance publiée

    def test_cache_sans_donnee_individuelle(self):
        texte = DVF_GRAINE.read_text("utf-8")
        for interdit in ("adresse", "id_mutation", "id_parcelle", "valeur_fonciere", "longitude", "lot1"):
            self.assertNotIn(interdit, texte)
        for commune in json.loads(texte)["communes"].values():
            for groupes in commune["agregats"].values():
                for g in groupes.values():
                    self.assertGreaterEqual(g["ventes"], dvf.MIN_VENTES)
                    self.assertLessEqual(set(g), {"mediane", "q1", "q3", "ventes", "tendance"})


# ------------------------------------------------------------------ envoi simulé

class _ServeurComposio(http.server.BaseHTTPRequestHandler):
    recu: list = []

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _ServeurComposio.recu.append({"cle": self.headers.get("x-api-key"), "chemin": self.path, "corps": corps})
        reponse = json.dumps({"successful": True, "error": None, "data": {}, "log_id": "log_test"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(reponse)

    def log_message(self, *args):
        pass


class _ServeurSMTP(socketserver.StreamRequestHandler):
    recu: list = []

    def handle(self):
        ecrire = lambda t: self.wfile.write((t + "\r\n").encode())  # noqa: E731
        ecrire("220 test")
        donnees, enveloppe = None, {}
        while True:
            ligne = self.rfile.readline().decode().rstrip("\r\n")
            if donnees is not None:
                if ligne == ".":
                    _ServeurSMTP.recu.append({**enveloppe, "message": "\n".join(donnees)})
                    donnees = None
                    ecrire("250 ok")
                else:
                    donnees.append(ligne)
                continue
            commande = ligne.upper()
            if commande.startswith("EHLO"):
                self.wfile.write(b"250-test\r\n250 AUTH PLAIN\r\n")
            elif commande.startswith("AUTH PLAIN"):
                enveloppe["auth"] = base64.b64decode(ligne.split()[-1]).decode()
                ecrire("235 ok")
            elif commande.startswith("MAIL FROM"):
                ecrire("250 ok")
            elif commande.startswith("RCPT TO"):
                enveloppe["rcpt"] = ligne.split(":", 1)[1].strip()
                ecrire("250 ok")
            elif commande == "DATA":
                donnees = []
                ecrire("354 go")
            elif commande == "QUIT":
                ecrire("221 bye")
                return
            else:
                ecrire("250 ok")


class Envoi(unittest.TestCase):
    def setUp(self):
        self.ws = workspace_importe()
        f = copy.deepcopy(lire_json(EXEMPLES / "acquereur-01.json"))
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(f), "utf-8")
        _, self.res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")

    def tearDown(self):
        shutil.rmtree(self.ws)

    def lancer(self, script, *args, env=None):
        p = subprocess.run([sys.executable, str(SCRIPTS / script), *args, "--workspace", str(self.ws)],
                           cwd=self.ws, capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "JARVIS_HORS_LIGNE": "1", **(env or {})})
        return p.returncode, json.loads(p.stdout)

    def test_sans_accord_rien_ne_part(self):
        code, _ = self.lancer("envoyer_selection.py", self.res["fiche"], env={"JARVIS_ENVOI": "smtp"})
        self.assertEqual(code, 1)
        self.assertFalse((self.ws / "acquereurs" / "envois").exists())

    def test_reel_selection_adresse_confirmee(self):
        serveur = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _ServeurSMTP)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        try:
            _ServeurSMTP.recu = []
            env = {"JARVIS_ENVOI": "smtp", "JARVIS_ENVOI_DESTINATAIRES_REELS": "true",
                   "JARVIS_ENVOI_DESTINATAIRE_TEST": "ancien@demo.invalid", "JARVIS_SMTP_HOTE": "127.0.0.1",
                   "JARVIS_SMTP_PORT": str(serveur.server_address[1]),
                   "JARVIS_SMTP_UTILISATEUR": "agence@demo.invalid", "JARVIS_SMTP_MOT_DE_PASSE": "fictif"}
            self.assertNotEqual(self.lancer("envoyer_selection.py", self.res['fiche'], '--confirme', env=env)[0], 0)
            self.assertEqual(self.lancer("envoyer_selection.py", self.res['fiche'], '--apercu', env=env)[0], 0)
            code, resultat = self.lancer("envoyer_selection.py", self.res['fiche'], '--confirme', env=env)
            self.assertEqual(code, 0, resultat)
            self.assertTrue(resultat['envoi']['envoye'])
            self.assertEqual(_ServeurSMTP.recu[0]['rcpt'], '<acquereur.exemple@demo.invalid>')
            self.assertNotEqual(self.lancer("envoyer_selection.py", self.res['fiche'], '--confirme', env=env)[0], 0)
            self.assertEqual(len(_ServeurSMTP.recu), 1)
        finally:
            serveur.shutdown()

    def test_mode_fichier_par_defaut(self):
        code, envoi = self.lancer("envoyer_selection.py", self.res["fiche"], "--confirme", "--retirer", "3")
        self.assertEqual((code, envoi["envoi"]["mode"], envoi["envoi"]["envoye"]), (0, "fichier", False))
        self.assertIn("prêt et enregistré", envoi["resume_oral"])
        self.assertIn("To: acquereur.exemple@demo.invalid", (self.ws / envoi["fichier"]).read_text("utf-8"))

    def test_destinataire_independant_fiche_et_selection_jointes(self):
        from email import policy
        from email.parser import BytesParser
        ident = pathlib.Path(self.res['fiche']).stem
        code, fiche_pdf = self.lancer('fiche_pdf.py', self.res['fiche'])
        self.assertEqual(code, 0, fiche_pdf)
        chemin = self.ws / self.res['fiche']
        contact_avant = lire_json(chemin)['contact']
        serveur = socketserver.ThreadingTCPServer(('127.0.0.1', 0), _ServeurSMTP)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        try:
            _ServeurSMTP.recu = []
            env = {'JARVIS_ENVOI': 'smtp', 'JARVIS_ENVOI_DESTINATAIRES_REELS': 'true',
                   'JARVIS_SMTP_HOTE': '127.0.0.1', 'JARVIS_SMTP_PORT': str(serveur.server_address[1]),
                   'JARVIS_SMTP_UTILISATEUR': 'agence@demo.invalid', 'JARVIS_SMTP_MOT_DE_PASSE': 'fictif'}
            code, apercu = self.lancer('envoyer_selection.py', self.res['fiche'], '--apercu',
                                      '--destinataire', 'collegue@demo.invalid', '--joindre', fiche_pdf['pdf'], env=env)
            self.assertEqual(code, 0, apercu)
            self.assertEqual(apercu['destinataire'], 'collegue@demo.invalid')
            self.assertEqual(len(apercu['pieces_jointes']), 2)
            carte = (self.ws / apercu['carte']).read_text('utf8')
            self.assertIn('collegue@demo.invalid', carte)
            self.assertIn(fiche_pdf['pdf'], carte)
            self.assertIn(f'{ident}-selection.pdf', carte)
            self.assertIn('data-jarvis-action="envoyer"', carte)
            self.assertEqual(_ServeurSMTP.recu, [])
            # Une pièce modifiée après l'aperçu invalide l'accord.
            pdf = self.ws / fiche_pdf['pdf']
            original = pdf.read_bytes()
            pdf.write_bytes(original + b'\nmodifie')
            self.assertNotEqual(self.lancer('envoyer_selection.py', self.res['fiche'], '--confirme', env=env)[0], 0)
            self.assertEqual(_ServeurSMTP.recu, [])
            pdf.write_bytes(original)
            code, resultat = self.lancer('envoyer_selection.py', self.res['fiche'], '--confirme', env=env)
            self.assertEqual(code, 0, resultat)
            self.assertTrue(resultat['envoi']['envoye'])
            self.assertEqual(len(_ServeurSMTP.recu), 1)
            self.assertEqual(_ServeurSMTP.recu[0]['rcpt'], '<collegue@demo.invalid>')
            message = BytesParser(policy=policy.default).parsebytes((self.ws / resultat['fichier']).read_bytes())
            self.assertEqual(message['To'], 'collegue@demo.invalid')
            self.assertEqual(len(list(message.iter_attachments())), 2)
            self.assertEqual(lire_json(chemin)['contact'], contact_avant)
            self.assertNotEqual(self.lancer('envoyer_selection.py', self.res['fiche'], '--confirme', env=env)[0], 0)
            self.assertEqual(len(_ServeurSMTP.recu), 1)
        finally:
            serveur.shutdown()

    def test_vrai_envoi_sans_adresse_de_test_refuse(self):
        code, envoi = self.lancer("envoyer_selection.py", self.res["fiche"], "--confirme",
                                  env={"JARVIS_ENVOI": "composio", "COMPOSIO_API_KEY": "cle", "JARVIS_COMPOSIO_USER_ID": "u"})
        self.assertFalse(envoi["envoi"]["envoye"])
        self.assertIn("JARVIS_ENVOI_DESTINATAIRE_TEST", envoi["envoi"]["detail"])

    def test_composio_vers_l_adresse_de_test(self):
        serveur = http.server.HTTPServer(("127.0.0.1", 0), _ServeurComposio)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        try:
            _ServeurComposio.recu = []
            code, envoi = self.lancer("envoyer_selection.py", self.res["fiche"], "--confirme", env={
                "JARVIS_ENVOI": "composio", "COMPOSIO_API_KEY": "cle-test", "JARVIS_COMPOSIO_USER_ID": "agence-demo",
                "JARVIS_ENVOI_DESTINATAIRE_TEST": "test@demo.invalid",
                "JARVIS_COMPOSIO_URL": f"http://127.0.0.1:{serveur.server_port}/api/v3.1/tools/execute/GMAIL_SEND_EMAIL"})
            # L'ancien appel Composio envoyait le texte sans le PDF annoncé.
            # Tant que le téléversement des pièces jointes n'est pas branché,
            # un envoi incomplet doit être refusé et rester enregistré en local.
            self.assertFalse(envoi["envoi"]["envoye"], envoi)
            self.assertEqual(_ServeurComposio.recu, [])
            self.assertIn("pièces jointes", envoi["envoi"]["detail"])
        finally:
            serveur.shutdown()

    def test_smtp_vers_l_adresse_de_test(self):
        serveur = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _ServeurSMTP)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        try:
            _ServeurSMTP.recu = []
            code, envoi = self.lancer("envoyer_selection.py", self.res["fiche"], "--confirme", env={
                "JARVIS_ENVOI": "smtp", "JARVIS_SMTP_HOTE": "127.0.0.1", "JARVIS_SMTP_PORT": str(serveur.server_address[1]),
                "JARVIS_SMTP_UTILISATEUR": "agence@demo.invalid", "JARVIS_SMTP_MOT_DE_PASSE": "mdp",
                "JARVIS_ENVOI_DESTINATAIRE_TEST": "test@demo.invalid"})
            self.assertTrue(envoi["envoi"]["envoye"], envoi)
            self.assertEqual(_ServeurSMTP.recu[0]["rcpt"], "<test@demo.invalid>")
            self.assertIn("[TEST Jarvis]", _ServeurSMTP.recu[0]["message"])
            self.assertIn("Content-Type: application/pdf", _ServeurSMTP.recu[0]["message"])
        finally:
            serveur.shutdown()

    def test_echec_reel_repli_fichier(self):
        code, envoi = self.lancer("envoyer_selection.py", self.res["fiche"], "--confirme", env={
            "JARVIS_ENVOI": "smtp", "JARVIS_SMTP_HOTE": "127.0.0.1", "JARVIS_SMTP_PORT": "9",
            "JARVIS_SMTP_UTILISATEUR": "a", "JARVIS_SMTP_MOT_DE_PASSE": "b", "JARVIS_ENVOI_DESTINATAIRE_TEST": "t@demo.invalid"})
        self.assertEqual(code, 0)
        self.assertFalse(envoi["envoi"]["envoye"])
        self.assertIn("n'a pas marché", envoi["resume_oral"])
        self.assertTrue((self.ws / envoi["fichier"]).exists())

    def test_envoi_sans_mail(self):
        (self.ws / "acquereurs" / "nouveau.json").write_text(json.dumps(lire_json(EXEMPLES / "acquereur-02.json")), "utf-8")
        _, res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")
        code, refus = self.lancer("envoyer_selection.py", res["fiche"], "--confirme")
        self.assertEqual((code, refus.get("manque")), (1, "contact.email"))


class Scripts(unittest.TestCase):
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

    def test_parcours(self):
        (self.ws / "acquereurs" / "nouveau.json").write_text(
            json.dumps(fiche(*T3_BALCON)), "utf-8")
        code, res = self.lancer("rapprocher.py", "acquereurs/nouveau.json")  # importe le paquet tout seul
        self.assertEqual(code, 0, res)
        self.assertTrue((self.ws / "acquereurs" / "stock" / "HR-001.json").exists())
        self.assertRegex(res["fiche"], r"^acquereurs/\d{4}-\d{2}-\d{2}-01\.json$")
        self.assertEqual(res["secteurs_trouves"], ["Haut-Rhin", "Lyon"])
        carte = (self.ws / res["carte"]).read_text("utf-8")
        for attendu in ("Stock agence", "data:image/jpeg;base64", "Secteur : <b>", "notaires d&#x27;Alsace-Moselle"):
            self.assertIn(attendu, carte)
        for interdit in ("pas un prix du quartier", "livre foncier", "à l&#x27;échelle", "Voir sur le plan", "plan.vue",
                         "fetch(", "XMLHttpRequest"):
            self.assertNotIn(interdit, carte)
        self.assertEqual(carte.count("<script"), 2)  # le carrousel et la fiche du bien, puis la hauteur de la carte

    def test_importer_flux(self):
        code, res = self.lancer("importer_flux.py")
        self.assertEqual((code, res["biens_importes"]), (0, 105), res)
        self.assertEqual(res["resume_oral"], "Stock mis à jour : 105 biens en vente.")

    def test_fiche_hors_dossier_refusee(self):
        (self.ws / "x.json").write_text("{}", "utf-8")
        self.assertEqual(self.lancer("rapprocher.py", "x.json")[0], 1)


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
            self.assertEqual(len(fiches), 108)
            for chemin in fiches:
                with self.subTest(fiche=chemin.name):
                    self.assertEqual([e.message for e in valide.iter_errors(lire_json(chemin))], [])
            for _, f, _, _ in PHRASES:
                self.assertEqual([e.message for e in valide.iter_errors(f)], [])
        finally:
            shutil.rmtree(ws)


class GardeFou(unittest.TestCase):
    HOOK = WORKSPACE / ".claude" / "hooks" / "rester_dans_le_projet.py"
    SCRIPTS_DU_SKILL = ("rapprocher.py", "envoyer_selection.py", "importer_flux.py")

    def verdict(self, commande: str) -> int:
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(WORKSPACE)})
        return subprocess.run([sys.executable, "-I", str(self.HOOK)], input=payload,
                              capture_output=True, text=True).returncode

    def test_commandes_du_skill(self):
        for script in self.SCRIPTS_DU_SKILL:
            with self.subTest(script=script):
                self.assertEqual(self.verdict(f"python .claude/skills/acquereur/scripts/{script} acquereurs/x.json"), 0)
        self.assertEqual(self.verdict("grep -il exemple acquereurs/*.json"), 0)

    def test_regles_settings(self):
        regles = lire_json(WORKSPACE / ".claude" / "settings.json")["permissions"]["allow"]
        self.assertIn("Skill(acquereur)", regles)
        for script in self.SCRIPTS_DU_SKILL:  # python seul, règle de Brian (venv de Jarvis)
            self.assertIn(f"Bash(python .claude/skills/acquereur/scripts/{script}:*)", regles)
            self.assertNotIn(f"Bash(python3 .claude/skills/acquereur/scripts/{script}:*)", regles)


if __name__ == "__main__":
    unittest.main(verbosity=2)
