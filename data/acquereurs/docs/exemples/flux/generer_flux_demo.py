#!/usr/bin/env python3
"""Génère le paquet Poliris de démonstration : une agence fictive, deux secteurs.

    python data/acquereurs/docs/exemples/flux/generer_flux_demo.py

Écrit dans ce dossier, comme le paquet que les logiciels d'agence envoient aux
portails (spécification SeLoger 4.09, colonnes de la 4.11) :
- Annonces.csv : 334 rangs, champs entre guillemets séparés par !#, lignes CRLF, UTF-8 ;
- Config.txt et Photos.cfg (Mode=FULL) ;
- une illustration JPEG par annonce (dessin de démonstration, pas une vraie photo).

Les biens, les adresses et les textes sont FICTIFS. Seules les communes sont réelles.
- Secteur lyonnais : le prix suit la médiane DVF de la commune (cache dvf-cache.json),
  multipliée par un facteur choisi entre 0,87 et 1,13, donc à plus ou moins 15 %.
- Haut-Rhin : DVF ne couvre pas l'Alsace-Moselle (livre foncier). Le prix suit les
  repères des notaires d'Alsace-Moselle (reperes-notaires-haut-rhin.json, ventes 2024) :
  appartements au prix au m² du repère, à plus ou moins 13 % ; maisons courantes
  (140 m² au plus) autour du prix de vente médian, à plus ou moins 25 % ; grandes
  maisons et biens atypiques (villa, corps de ferme) hors du profil médian, au prorata
  de la surface ; terrains d'après la médiane départementale, selon la surface et le secteur.
- Positions (rangs 298 et 299) : centre approximatif d'un quartier réel, jamais une adresse.
"""

from __future__ import annotations

import json
import math
import pathlib
import random

ICI = pathlib.Path(__file__).resolve().parent
CACHE_DVF = ICI.parent / "dvf-cache.json"
REPERES_NOTAIRES = ICI.parent / "reperes-notaires-haut-rhin.json"
NB_RANGS = 334
AGENCES = {"68": "demo-hautrhin", "69": "demo-lyon"}  # une agence, deux identifiants (un par secteur)

# Centres des communes (API Découpage administratif, geo.api.gouv.fr), code INSEE.
COMMUNES = {
    "Saint-Louis": ("68300", "68297", 47.5986, 7.5430), "Huningue": ("68330", "68149", 47.5882, 7.5798),
    "Village-Neuf": ("68128", "68349", 47.6118, 7.5693), "Hégenheim": ("68220", "68126", 47.5607, 7.5275),
    "Blotzheim": ("68730", "68042", 47.6051, 7.4906), "Bartenheim": ("68870", "68021", 47.6347, 7.4910),
    "Sierentz": ("68510", "68309", 47.6639, 7.4670), "Kembs": ("68680", "68163", 47.6742, 7.4977),
    "Mulhouse": ("68100", "68224", 47.7526, 7.3255), "Riedisheim": ("68400", "68271", 47.7393, 7.3636),
    "Rixheim": ("68170", "68278", 47.7445, 7.4063), "Illzach": ("68110", "68154", 47.7760, 7.3622),
    "Kingersheim": ("68260", "68166", 47.7888, 7.3117), "Wittenheim": ("68270", "68376", 47.8114, 7.3084),
    "Altkirch": ("68130", "68004", 47.6206, 7.2445),
    "Caluire-et-Cuire": ("69300", "69034", 45.7986, 4.8494), "Lyon 4e": ("69004", "69384", 45.7805, 4.8260),
    "Lyon 6e": ("69006", "69386", 45.7753, 4.8548), "Rillieux-la-Pape": ("69140", "69286", 45.8265, 4.8950),
    "Sathonay-Camp": ("69580", "69292", 45.8255, 4.8792), "Sathonay-Village": ("69580", "69293", 45.8394, 4.8858),
    "Fontaines-sur-Saône": ("69270", "69088", 45.8268, 4.8537),
}
# Quartiers : décalage approximatif (mètres vers l'est, vers le nord) depuis le centre de la commune.
QUARTIERS = {
    "Saint-Louis": {"centre-ville": (0, 0), "Bourgfelden": (-1200, -300), "Neuweg": (200, 1200), "quartier de la gare": (500, 100)},
    "Huningue": {"centre": (0, 0), "bords du Rhin": (500, 100)},
    "Village-Neuf": {"centre": (0, 0), "rive du Rhin": (600, 0)},
    "Hégenheim": {"centre": (0, 0)}, "Blotzheim": {"centre": (0, 0), "haut du village": (-500, 400)},
    "Bartenheim": {"centre": (0, 0)}, "Sierentz": {"centre": (0, 0)}, "Kembs": {"centre": (0, 0), "bords du canal": (700, 0)},
    "Mulhouse": {"centre historique": (0, 0), "Rebberg": (300, -1100), "Dornach": (-2400, -100), "Fonderie": (-800, -600), "Europe": (-400, 300)},
    "Riedisheim": {"centre": (0, 0), "coteaux": (300, -500)}, "Rixheim": {"centre": (0, 0)},
    "Illzach": {"centre": (0, 0)}, "Kingersheim": {"centre": (0, 0)}, "Wittenheim": {"centre": (0, 0)},
    "Altkirch": {"ville haute": (0, 0), "bords de l'Ill": (-300, -250)},
    "Caluire-et-Cuire": {"Montessuy": (-150, -350), "Saint-Clair": (900, -700), "Vassieux": (500, 600), "Cuire le Haut": (-200, -300)},
    "Lyon 4e": {"plateau de la Croix-Rousse": (0, 0), "Gros Caillou": (500, -300), "Serin": (-700, 0)},
    "Lyon 6e": {"Brotteaux": (200, -400), "Foch": (-400, 0), "parc de la Tête d'Or": (300, 500)},
    "Rillieux-la-Pape": {"centre": (0, 0), "Crépieux": (-900, -1300)}, "Sathonay-Camp": {"centre": (0, 0)},
    "Sathonay-Village": {"centre": (0, 0)}, "Fontaines-sur-Saône": {"centre": (0, 0), "bords de Saône": (-400, 0)},
}
# Terrains du Haut-Rhin : coefficient appliqué à la médiane départementale des notaires,
# selon le secteur (frontière suisse plus chère, Sundgau moins cher). Choix de la démo.
TERRAIN_SECTEUR_HAUT_RHIN = {"Saint-Louis": 1.6, "Mulhouse": 1.2, "Dannemarie-Altkirch": 0.8}
TAILLE_MAISON_MEDIANE = 115  # m², hypothèse de la démo pour la maison « médiane » (5 pièces, la plus vendue)
TERRAIN_LYON = {"Rillieux-la-Pape": 450, "Fontaines-sur-Saône": 600, "Sathonay-Village": 650, "Caluire-et-Cuire": 900}
DPE_CONSO = {"A": 60, "B": 95, "C": 145, "D": 215, "E": 290, "F": 375, "G": 470}
DPE_GES = {"A": "A", "B": "B", "C": "C", "D": "D", "E": "E", "F": "F", "G": "G"}

# ------------------------------------------------------------------ le portefeuille
# t : a (appartement), m (maison), t (terrain), i (immeuble), l (loft). p : pièces. s : surface.
# ext : balcon, terrasse, jardin, cour, loggia ou None. park : box, garage, place, double ou None.
# etat : renove, travaux, recent, neuf, bon. f : facteur de prix (0,87 à 1,13).
B = [
    # ---------------- Haut-Rhin : frontière suisse
    dict(c="Saint-Louis", q="quartier de la gare", t="a", p=1, s=27, et=2, ne=4, asc=True, dpe="D", etat="renove", f=1.04, an=1972,
         acc="Studio rénové à 3 minutes à pied de la gare, idéal frontalier", atouts="cuisine équipée, double vitrage, Bâle à 10 minutes en train"),
    dict(c="Saint-Louis", q="quartier de la gare", t="a", p=2, s=46, et=3, ne=5, asc=True, ext="balcon", sfb=5, park="place", dpe="C", etat="bon", f=1.00, an=1995,
         acc="T2 lumineux à deux pas de la gare, Bâle à 10 minutes en train", atouts="balcon exposé sud, place de parking en sous-sol"),
    dict(c="Saint-Louis", q="Bourgfelden", t="a", p=3, s=68, et=1, ne=3, asc=False, ext="balcon", sfb=7, park="box", cave=True, dpe="D", etat="bon", f=0.96, an=1988,
         acc="Appartement 3 pièces au calme dans petite copropriété", atouts="balcon, box fermé, cave"),
    dict(c="Saint-Louis", q="Neuweg", t="a", p=4, s=86, et=4, ne=5, asc=True, ext="terrasse", sft=18, park="place", dpe="B", etat="recent", f=1.08, an=2019,
         acc="Grand T4 récent avec terrasse de 18 m², frontière suisse à 5 minutes", atouts="terrasse sans vis-à-vis, deux salles d'eau, parking"),
    dict(c="Saint-Louis", q="centre-ville", t="a", p=5, s=112, et=2, ne=3, asc=False, cave=True, dpe="E", etat="travaux", f=0.88, an=1925,
         acc="Appartement familial de 5 pièces à rafraîchir, beaux volumes", atouts="parquet, moulures, cave", dup=False),
    dict(c="Saint-Louis", q="Bourgfelden", t="m", p=5, s=118, ter=520, ext="jardin", park="garage", dpe="D", etat="bon", f=1.00, an=1978,
         acc="Maison familiale sur 5 ares, quartier résidentiel", atouts="jardin clos et arboré, garage, sous-sol complet"),
    dict(c="Saint-Louis", q="Neuweg", t="m", st="maison jumelée", p=4, s=96, ter=310, ext="jardin", park="place", dpe="C", etat="recent", f=1.05, an=2015,
         acc="Maison jumelée récente, prête à vivre", atouts="jardin, pompe à chaleur, deux places de stationnement"),
    dict(c="Saint-Louis", q="quartier de la gare", t="a", st="Duplex", p=4, s=94, et=3, ne=4, asc=True, ext="loggia", park="box", dpe="C", etat="renove", f=1.02, an=1990, dup=True,
         acc="Duplex atypique sous les toits, poutres apparentes", atouts="loggia, mezzanine, box"),
    dict(c="Saint-Louis", q="Bourgfelden", t="t", ter=640, viab=True, f=1.0,
         acc="Terrain à bâtir viabilisé, libre de constructeur", atouts="exposition sud, façade de 18 m"),
    dict(c="Huningue", q="bords du Rhin", t="a", p=2, s=52, et=5, ne=6, asc=True, ext="balcon", sfb=8, park="box", dpe="B", etat="recent", f=1.06, an=2020,
         acc="T2 avec vue sur le Rhin, passerelle vers l'Allemagne à pied", atouts="balcon vue Rhin, box, résidence sécurisée"),
    dict(c="Huningue", q="centre", t="a", p=3, s=71, et=2, ne=4, asc=True, ext="balcon", sfb=6, park="place", cave=True, dpe="C", etat="bon", f=0.98, an=2002,
         acc="T3 traversant en centre-ville, frontaliers bienvenus", atouts="balcon, cave, place de parking"),
    dict(c="Huningue", q="centre", t="m", st="maison de ville", p=5, s=124, ter=210, ext="cour", park="garage", dpe="E", etat="renove", f=0.94, an=1930,
         acc="Maison de ville rénovée avec cour intérieure", atouts="cour, garage, grenier aménageable"),
    dict(c="Huningue", q="bords du Rhin", t="a", p=4, s=98, et=6, ne=6, asc=True, ext="terrasse", sft=35, park="double", dpe="A", etat="neuf", f=1.12, an=2025,
         acc="Penthouse neuf, terrasse de 35 m² face au Rhin", atouts="terrasse panoramique, deux places en sous-sol, logement basse consommation"),
    dict(c="Village-Neuf", q="centre", t="m", p=4, s=102, ter=450, ext="jardin", park="garage", dpe="D", etat="bon", f=0.99, an=1984,
         acc="Maison individuelle de plain-pied, quartier calme", atouts="jardin arboré, garage, véranda"),
    dict(c="Village-Neuf", q="rive du Rhin", t="a", p=3, s=64, et=1, ne=3, asc=True, ext="terrasse", sft=12, park="place", dpe="B", etat="recent", f=1.03, an=2021,
         acc="T3 en rez-de-jardin dans résidence récente", atouts="terrasse et jardinet privatif, parking"),
    dict(c="Village-Neuf", q="centre", t="t", ter=480, viab=False, f=0.95,
         acc="Terrain constructible non viabilisé", atouts="raccordements à prévoir en limite de propriété"),
    dict(c="Hégenheim", q="centre", t="m", st="villa", p=7, s=210, ter=1100, ext="jardin", park="double", dpe="B", etat="recent", f=1.10, an=2012, piscine=True,
         acc="Villa contemporaine d'architecte avec piscine, à 5 minutes de Bâle", atouts="jardin paysager avec piscine chauffée, double garage, domotique"),
    dict(c="Hégenheim", q="centre", t="a", p=2, s=48, et=1, ne=2, asc=False, ext="jardin", park="place", dpe="C", etat="bon", f=1.00, an=2008,
         acc="T2 avec jardin privatif dans petite résidence", atouts="jardin de 40 m², place de parking"),
    dict(c="Hégenheim", q="centre", t="m", p=5, s=135, ter=680, ext="jardin", park="garage", dpe="D", etat="bon", f=0.97, an=1992,
         acc="Maison familiale proche école et douane", atouts="jardin, garage, sous-sol"),
    dict(c="Blotzheim", q="haut du village", t="m", st="villa", p=6, s=185, ter=920, ext="jardin", park="double", dpe="C", etat="renove", f=1.08, an=1998, piscine=True,
         acc="Villa haut de gamme proche golf et aéroport", atouts="jardin avec piscine, double garage, suite parentale"),
    dict(c="Blotzheim", q="centre", t="a", p=3, s=72, et=2, ne=3, asc=True, ext="balcon", sfb=9, park="box", dpe="B", etat="recent", f=1.02, an=2018,
         acc="T3 récent avec grand balcon, vue dégagée", atouts="balcon de 9 m², box, ascenseur"),
    dict(c="Blotzheim", q="centre", t="m", st="maison alsacienne", p=5, s=140, ter=600, ext="cour", park="garage", dpe="F", etat="travaux", f=0.88, an=1850,
         acc="Ancienne maison alsacienne à colombages à restaurer", atouts="cour, grange attenante, cachet préservé"),
    dict(c="Blotzheim", q="haut du village", t="t", ter=760, viab=True, f=1.05,
         acc="Terrain à bâtir viabilisé dans lotissement récent", atouts="vue dégagée sur la campagne, sans servitude"),
    dict(c="Bartenheim", q="centre", t="m", p=5, s=128, ter=700, ext="jardin", park="garage", dpe="D", etat="bon", f=1.00, an=1990,
         acc="Maison individuelle sur 7 ares", atouts="jardin clos, garage double longueur, atelier"),
    dict(c="Bartenheim", q="centre", t="a", p=2, s=50, et=1, ne=2, asc=False, ext="balcon", sfb=4, park="place", dpe="D", etat="bon", f=0.97, an=2000,
         acc="T2 au calme proche gare TER", atouts="balcon, place de parking"),
    dict(c="Bartenheim", q="centre", t="m", st="corps de ferme", p=8, s=260, ter=2400, ext="cour", park="double", dpe="E", etat="travaux", f=0.90, an=1880,
         acc="Corps de ferme avec dépendances, projet familial ou gîte", atouts="grange, cour pavée, verger de 20 ares"),
    dict(c="Sierentz", q="centre", t="m", p=4, s=105, ter=480, ext="jardin", park="garage", dpe="C", etat="renove", f=1.02, an=1975,
         acc="Maison rénovée proche commerces et autoroute", atouts="jardin, garage, cuisine neuve"),
    dict(c="Sierentz", q="centre", t="a", p=3, s=66, et=2, ne=3, asc=True, ext="balcon", sfb=6, park="box", dpe="C", etat="bon", f=0.98, an=2006,
         acc="T3 en résidence avec ascenseur", atouts="balcon, box, cave"),
    dict(c="Sierentz", q="centre", t="t", ter=900, viab=False, f=0.92,
         acc="Grand terrain constructible non viabilisé en bordure de village", atouts="idéal maison familiale, raccordements à prévoir"),
    dict(c="Kembs", q="bords du canal", t="m", p=5, s=122, ter=550, ext="jardin", park="garage", dpe="D", etat="bon", f=1.00, an=1986,
         acc="Maison au calme proche du canal et des pistes cyclables", atouts="jardin, garage, sous-sol"),
    dict(c="Kembs", q="centre", t="a", p=2, s=44, et=0, ne=2, asc=False, ext="terrasse", sft=10, park="place", dpe="C", etat="recent", f=1.04, an=2017,
         acc="T2 en rez-de-jardin avec terrasse", atouts="terrasse, place de parking, faibles charges"),
    # ---------------- Haut-Rhin : agglomération mulhousienne et Sundgau
    dict(c="Mulhouse", q="centre historique", t="a", p=1, s=24, et=3, ne=5, asc=False, dpe="E", etat="bon", f=1.00, an=1910,
         acc="Studio en hypercentre près de la gare centrale, rentabilité locative", atouts="proche gare et tram, loué en bon état"),
    dict(c="Mulhouse", q="Rebberg", t="a", p=4, s=108, et=2, ne=3, asc=False, ext="balcon", sfb=6, park="garage", cave=True, dpe="D", etat="renove", f=1.10, an=1935,
         acc="Bel appartement bourgeois au Rebberg", atouts="parquet, cheminée, balcon, garage"),
    dict(c="Mulhouse", q="Rebberg", t="m", st="villa", p=8, s=260, ter=1200, ext="jardin", park="double", dpe="D", etat="renove", f=1.12, an=1925, piscine=True,
         acc="Villa de maître au Rebberg, parc arboré et piscine", atouts="jardin de 12 ares avec piscine, double garage, dépendance"),
    dict(c="Mulhouse", q="Fonderie", t="l", st="loft", p=3, s=135, et=1, ne=2, asc=True, park="place", dpe="D", etat="renove", f=1.06, an=1890,
         acc="Loft dans une ancienne filature reconvertie", atouts="volumes de 4 m sous plafond, verrière, parking"),
    dict(c="Mulhouse", q="Europe", t="a", p=3, s=70, et=6, ne=10, asc=True, ext="balcon", sfb=5, park="box", dpe="D", etat="bon", f=0.95, an=1970,
         acc="T3 avec vue dégagée, proche gare TGV", atouts="balcon, box, gardien"),
    dict(c="Mulhouse", q="Dornach", t="m", st="maison de ville", p=5, s=118, ter=250, ext="cour", park="garage", dpe="E", etat="bon", f=0.97, an=1955,
         acc="Maison de ville avec cour et garage", atouts="cour, garage, sous-sol"),
    dict(c="Mulhouse", q="centre historique", t="i", st="Immeuble mixte", p=10, s=320, ter=180, dpe="E", etat="bon", f=0.88, an=1900,
         acc="Immeuble de rapport entièrement loué, commerce et 4 logements", atouts="revenus locatifs réguliers, toiture refaite"),
    dict(c="Mulhouse", q="Dornach", t="a", p=2, s=42, et=1, ne=4, asc=False, ext="balcon", sfb=3, dpe="F", etat="travaux", f=0.90, an=1965,
         acc="T2 à rénover, prix attractif", atouts="balcon, cave, proche tram"),
    dict(c="Riedisheim", q="coteaux", t="m", p=6, s=165, ter=820, ext="jardin", park="double", dpe="C", etat="renove", f=1.06, an=1968,
         acc="Maison d'architecte sur les coteaux, vue sur Mulhouse", atouts="jardin, double garage, grand sous-sol"),
    dict(c="Riedisheim", q="centre", t="a", p=3, s=74, et=2, ne=3, asc=True, ext="terrasse", sft=14, park="box", dpe="B", etat="recent", f=1.02, an=2016,
         acc="T3 récent avec terrasse, proche commerces", atouts="terrasse, box, ascenseur"),
    dict(c="Rixheim", q="centre", t="m", p=5, s=125, ter=600, ext="jardin", park="garage", dpe="D", etat="bon", f=0.99, an=1982,
         acc="Maison familiale proche écoles", atouts="jardin, garage, véranda"),
    dict(c="Rixheim", q="centre", t="a", p=2, s=49, et=2, ne=3, asc=True, ext="balcon", sfb=5, park="place", dpe="C", etat="bon", f=1.00, an=2004,
         acc="T2 lumineux en résidence calme", atouts="balcon, parking, cave"),
    dict(c="Illzach", q="centre", t="m", p=4, s=98, ter=420, ext="jardin", park="garage", dpe="E", etat="bon", f=0.96, an=1974,
         acc="Maison individuelle proche tram", atouts="jardin, garage, sous-sol"),
    dict(c="Illzach", q="centre", t="a", p=3, s=65, et=3, ne=4, asc=True, ext="balcon", sfb=5, park="place", dpe="D", etat="renove", f=1.02, an=1980,
         acc="T3 rénové, idéal premier achat", atouts="balcon, parking, cuisine équipée"),
    dict(c="Kingersheim", q="centre", t="m", p=5, s=115, ter=500, ext="jardin", park="garage", dpe="C", etat="renove", f=1.00, an=1985,
         acc="Maison rénovée proche zone commerciale", atouts="jardin, garage, pompe à chaleur"),
    dict(c="Kingersheim", q="centre", t="t", ter=550, viab=True, f=1.0,
         acc="Terrain à bâtir viabilisé", atouts="lotissement calme, accès rapide autoroute"),
    dict(c="Wittenheim", q="centre", t="m", st="maison de ville", p=4, s=92, ter=300, ext="jardin", park="place", dpe="E", etat="bon", f=0.95, an=1925,
         acc="Maison de cité minière rénovée avec jardin", atouts="jardin, dépendance, place de stationnement"),
    dict(c="Wittenheim", q="centre", t="a", p=2, s=47, et=1, ne=3, asc=False, ext="balcon", sfb=4, park="place", dpe="D", etat="bon", f=1.00, an=1998,
         acc="T2 avec balcon dans petite copropriété", atouts="balcon, parking"),
    dict(c="Altkirch", q="ville haute", t="m", st="maison de ville", p=5, s=130, ter=150, ext="cour", park="garage", dpe="E", etat="renove", f=1.00, an=1880,
         acc="Maison de ville de caractère en ville haute", atouts="cour, garage, vue sur le Sundgau"),
    dict(c="Altkirch", q="bords de l'Ill", t="a", p=3, s=69, et=1, ne=2, asc=False, ext="balcon", sfb=6, park="place", dpe="D", etat="bon", f=0.98, an=1990,
         acc="T3 au calme près de l'Ill", atouts="balcon, parking, cave"),
    dict(c="Altkirch", q="ville haute", t="t", ter=1200, viab=False, f=1.0,
         acc="Terrain constructible non viabilisé avec vue", atouts="belle surface, raccordements à prévoir"),
    # ---------------- Secteur lyonnais : Caluire et alentours
    dict(c="Caluire-et-Cuire", q="Montessuy", t="a", p=1, s=29, et=3, ne=5, asc=True, dpe="D", etat="renove", f=1.03, an=1968,
         acc="Studio rénové proche du centre de Caluire", atouts="cuisine équipée, cave, bus à 2 minutes"),
    dict(c="Caluire-et-Cuire", q="Montessuy", t="a", p=2, s=48, et=2, ne=4, asc=True, ext="balcon", sfb=5, park="place", dpe="C", etat="bon", f=0.99, an=1985,
         acc="T2 avec balcon, résidence arborée", atouts="balcon, parking, cave"),
    dict(c="Caluire-et-Cuire", q="Vassieux", t="a", p=3, s=68, et=3, ne=5, asc=True, ext="balcon", sfb=7, park="box", cave=True, dpe="C", etat="renove", f=1.01, an=1974,
         acc="T3 rénové avec balcon, proche écoles", atouts="balcon, box, cave"),
    dict(c="Caluire-et-Cuire", q="Cuire le Haut", t="a", p=3, s=72, et=1, ne=3, asc=False, ext="terrasse", sft=20, park="place", dpe="B", etat="recent", f=1.07, an=2017,
         acc="T3 récent avec terrasse de 20 m²", atouts="terrasse, parking, logement basse consommation"),
    dict(c="Caluire-et-Cuire", q="Saint-Clair", t="a", p=4, s=95, et=4, ne=6, asc=True, ext="balcon", sfb=10, park="box", dpe="D", etat="bon", f=1.05, an=1965,
         acc="T4 avec vue sur le Rhône à Saint-Clair", atouts="balcon filant vue Rhône, box, cave"),
    dict(c="Caluire-et-Cuire", q="Vassieux", t="a", p=5, s=112, et=2, ne=4, asc=True, ext="balcon", sfb=8, park="double", cave=True, dpe="C", etat="renove", f=0.98, an=1978,
         acc="Grand T5 familial entièrement rénové", atouts="deux balcons, deux places de parking, cave"),
    dict(c="Caluire-et-Cuire", q="Cuire le Haut", t="m", p=5, s=140, ter=600, ext="jardin", park="garage", dpe="D", etat="bon", f=0.97, an=1960,
         acc="Maison familiale avec jardin à Cuire le Haut", atouts="jardin, garage, sous-sol complet"),
    dict(c="Caluire-et-Cuire", q="Saint-Clair", t="m", st="villa", p=8, s=280, ter=1500, ext="jardin", park="double", dpe="C", etat="renove", f=1.12, an=1930, piscine=True,
         acc="Villa d'exception sur les balmes, vue panoramique sur le Rhône", atouts="parc arboré avec piscine, double garage, vue dégagée"),
    dict(c="Caluire-et-Cuire", q="Montessuy", t="m", st="maison de ville", p=4, s=105, ter=180, ext="cour", park="place", dpe="E", etat="travaux", f=0.88, an=1910,
         acc="Maison de ville à rénover, beau potentiel", atouts="cour, cave voûtée, place de stationnement"),
    dict(c="Caluire-et-Cuire", q="Vassieux", t="a", p=2, s=44, et=0, ne=4, asc=True, ext="jardin", dpe="F", etat="travaux", f=0.89, an=1958,
         acc="T2 en rez-de-jardin à rafraîchir", atouts="jardinet privatif, cave"),
    dict(c="Caluire-et-Cuire", q="Cuire le Haut", t="a", p=3, s=65, et=5, ne=5, asc=True, ext="terrasse", sft=25, park="box", dpe="B", etat="neuf", f=1.12, an=2026,
         acc="T3 neuf en attique, terrasse de 25 m²", atouts="terrasse, box, prestations haut de gamme"),
    dict(c="Caluire-et-Cuire", q="Cuire le Haut", t="t", ter=520, viab=True, f=1.0,
         acc="Rare terrain à bâtir viabilisé à Caluire", atouts="calme, exposition sud-ouest"),
    dict(c="Caluire-et-Cuire", q="Saint-Clair", t="a", p=4, s=88, et=2, ne=3, asc=False, ext="balcon", sfb=6, park="garage", dpe="D", etat="bon", f=0.93, an=1970,
         acc="T4 traversant dans petite copropriété", atouts="balcon, garage, cave"),
    dict(c="Lyon 4e", q="plateau de la Croix-Rousse", t="a", p=1, s=25, et=4, ne=5, asc=False, dpe="D", etat="renove", f=1.02, an=1850,
         acc="Studio canut rénové sur le plateau", atouts="hauts plafonds, poutres, marché à deux pas"),
    dict(c="Lyon 4e", q="plateau de la Croix-Rousse", t="l", st="loft", p=3, s=98, et=2, ne=5, asc=False, dpe="E", etat="renove", f=1.04, an=1840,
         acc="Loft de canut avec mezzanine, 4 mètres sous plafond", atouts="mezzanine, poutres, parquet ancien"),
    dict(c="Lyon 4e", q="Gros Caillou", t="a", p=2, s=50, et=3, ne=6, asc=True, ext="balcon", sfb=4, dpe="C", etat="bon", f=0.99, an=1965,
         acc="T2 avec balcon, vue sur le Rhône", atouts="balcon, ascenseur, cave"),
    dict(c="Lyon 4e", q="plateau de la Croix-Rousse", t="a", p=3, s=74, et=3, ne=5, asc=True, park="box", dpe="D", etat="renove", f=1.03, an=1880,
         acc="T3 canut rénové, proche métro", atouts="parquet, box, cave"),
    dict(c="Lyon 4e", q="Serin", t="a", p=4, s=92, et=5, ne=7, asc=True, ext="terrasse", sft=16, park="box", dpe="C", etat="recent", f=1.06, an=2014,
         acc="T4 récent avec terrasse, vue sur la Saône", atouts="terrasse, box, résidence sécurisée"),
    dict(c="Lyon 4e", q="Gros Caillou", t="a", p=5, s=130, et=2, ne=4, asc=False, cave=True, dpe="E", etat="travaux", f=0.88, an=1890,
         acc="Grand appartement bourgeois à rénover", atouts="cheminées, moulures, cave"),
    dict(c="Lyon 4e", q="plateau de la Croix-Rousse", t="m", st="maison de ville", p=5, s=150, ter=120, ext="cour", dpe="D", etat="renove", f=0.92, an=1860,
         acc="Rare maison de ville avec cour sur le plateau", atouts="cour, cave voûtée, calme absolu"),
    dict(c="Lyon 4e", q="plateau de la Croix-Rousse", t="i", st="Immeuble mixte", p=9, s=290, dpe="E", etat="bon", f=0.88, an=1870,
         acc="Immeuble de rapport, commerce en rez-de-chaussée et 4 logements", atouts="entièrement loué, bons rendements"),
    dict(c="Lyon 6e", q="Brotteaux", t="a", p=1, s=28, et=5, ne=6, asc=True, dpe="D", etat="renove", f=1.02, an=1930,
         acc="Studio aux Brotteaux, idéal investissement", atouts="ascenseur, cave, métro à 3 minutes"),
    dict(c="Lyon 6e", q="Foch", t="a", p=2, s=55, et=3, ne=6, asc=True, ext="balcon", sfb=4, dpe="C", etat="bon", f=1.00, an=1960,
         acc="T2 avec balcon proche des quais", atouts="balcon, gardien, cave"),
    dict(c="Lyon 6e", q="parc de la Tête d'Or", t="a", p=3, s=80, et=4, ne=6, asc=True, ext="balcon", sfb=6, park="box", dpe="C", etat="renove", f=1.08, an=1965,
         acc="T3 rénové à deux pas du parc de la Tête d'Or", atouts="balcon, box, vue dégagée"),
    dict(c="Lyon 6e", q="Foch", t="a", p=4, s=115, et=2, ne=6, asc=True, cave=True, dpe="D", etat="renove", f=1.04, an=1900,
         acc="T4 haussmannien rénové avec cachet", atouts="parquet, moulures, cheminées, cave"),
    dict(c="Lyon 6e", q="parc de la Tête d'Or", t="a", p=5, s=150, et=6, ne=7, asc=True, ext="terrasse", sft=40, park="double", dpe="C", etat="renove", f=1.12, an=1970,
         acc="Appartement d'exception avec terrasse de 40 m² face au parc", atouts="terrasse, deux box, prestations haut de gamme"),
    dict(c="Lyon 6e", q="Brotteaux", t="a", p=3, s=70, et=1, ne=5, asc=True, dpe="E", etat="travaux", f=0.88, an=1910,
         acc="T3 à rénover aux Brotteaux", atouts="beaux volumes, cave, proche commerces"),
    dict(c="Lyon 6e", q="Brotteaux", t="a", p=2, s=46, et=7, ne=7, asc=True, ext="terrasse", sft=12, dpe="B", etat="recent", f=1.10, an=2019,
         acc="T2 en dernier étage avec terrasse", atouts="terrasse, vue dégagée, ascenseur"),
    dict(c="Rillieux-la-Pape", q="centre", t="a", p=2, s=47, et=2, ne=4, asc=True, ext="balcon", sfb=5, park="place", dpe="D", etat="bon", f=1.00, an=1972,
         acc="T2 avec balcon proche commerces", atouts="balcon, parking, cave"),
    dict(c="Rillieux-la-Pape", q="centre", t="a", p=3, s=67, et=3, ne=10, asc=True, ext="loggia", park="box", dpe="D", etat="renove", f=1.04, an=1970,
         acc="T3 rénové avec loggia", atouts="loggia, box, vue dégagée"),
    dict(c="Rillieux-la-Pape", q="centre", t="a", p=4, s=82, et=1, ne=4, asc=True, ext="balcon", sfb=6, park="place", dpe="E", etat="bon", f=0.93, an=1975,
         acc="T4 familial proche écoles", atouts="balcon, parking, cave"),
    dict(c="Rillieux-la-Pape", q="Crépieux", t="m", p=5, s=120, ter=650, ext="jardin", park="garage", dpe="D", etat="bon", f=1.00, an=1980,
         acc="Maison familiale au calme à Crépieux", atouts="jardin, garage, véranda"),
    dict(c="Rillieux-la-Pape", q="Crépieux", t="m", p=4, s=95, ter=400, ext="jardin", park="place", dpe="C", etat="renove", f=1.04, an=1990,
         acc="Maison rénovée proche du parc de Miribel", atouts="jardin, terrasse, parking"),
    dict(c="Rillieux-la-Pape", q="centre", t="t", ter=700, viab=False, f=1.0,
         acc="Terrain constructible non viabilisé", atouts="raccordements à prévoir, belle surface"),
    dict(c="Rillieux-la-Pape", q="Crépieux", t="t", ter=480, viab=True, f=1.05,
         acc="Terrain à bâtir viabilisé", atouts="lotissement calme, libre de constructeur"),
    dict(c="Sathonay-Camp", q="centre", t="a", p=3, s=66, et=2, ne=4, asc=True, ext="balcon", sfb=7, park="box", dpe="C", etat="recent", f=1.02, an=2012,
         acc="T3 dans quartier recherché, proche gare", atouts="balcon, box, cave"),
    dict(c="Sathonay-Camp", q="centre", t="a", p=4, s=86, et=3, ne=4, asc=True, ext="terrasse", sft=15, park="double", dpe="B", etat="recent", f=1.05, an=2018,
         acc="T4 avec terrasse, gare TER à 5 minutes", atouts="terrasse, deux places, logement basse consommation"),
    dict(c="Sathonay-Camp", q="centre", t="m", p=5, s=130, ter=450, ext="jardin", park="garage", dpe="D", etat="bon", f=1.00, an=1985,
         acc="Maison familiale proche écoles", atouts="jardin, garage, sous-sol"),
    dict(c="Sathonay-Camp", q="centre", t="a", p=2, s=45, et=1, ne=3, asc=False, ext="balcon", sfb=4, park="place", dpe="D", etat="bon", f=0.98, an=2000,
         acc="T2 au calme proche commerces", atouts="balcon, parking"),
    dict(c="Sathonay-Village", q="centre", t="m", st="villa", p=7, s=220, ter=1300, ext="jardin", park="double", dpe="B", etat="recent", f=1.10, an=2010, piscine=True,
         acc="Villa contemporaine avec piscine, vue sur la campagne", atouts="parc paysager avec piscine, double garage, domotique"),
    dict(c="Sathonay-Village", q="centre", t="m", p=4, s=100, ter=500, ext="jardin", park="garage", dpe="C", etat="renove", f=1.00, an=1975,
         acc="Maison de village rénovée", atouts="jardin, garage, calme"),
    dict(c="Sathonay-Village", q="centre", t="t", ter=850, viab=True, f=1.0,
         acc="Terrain à bâtir viabilisé avec vue", atouts="exposition sud, au calme"),
    dict(c="Sathonay-Village", q="centre", t="m", st="corps de ferme", p=7, s=240, ter=2000, ext="cour", park="double", dpe="E", etat="travaux", f=0.88, an=1850,
         acc="Corps de ferme en pierre à restaurer", atouts="cour, grange, terrain de 20 ares"),
    dict(c="Fontaines-sur-Saône", q="bords de Saône", t="a", p=3, s=70, et=2, ne=4, asc=True, ext="balcon", sfb=8, park="box", dpe="C", etat="bon", f=1.00, an=1990,
         acc="T3 avec balcon vue Saône", atouts="balcon, box, cave"),
    dict(c="Fontaines-sur-Saône", q="centre", t="a", p=2, s=46, et=1, ne=3, asc=False, ext="balcon", sfb=4, park="place", dpe="D", etat="bon", f=1.00, an=1985,
         acc="T2 proche centre et bus", atouts="balcon, parking"),
    dict(c="Fontaines-sur-Saône", q="centre", t="m", st="maison de ville", p=4, s=110, ter=200, ext="cour", park="garage", dpe="E", etat="renove", f=0.95, an=1920,
         acc="Maison de ville avec cour et garage", atouts="cour, garage, grenier"),
    dict(c="Fontaines-sur-Saône", q="bords de Saône", t="m", p=6, s=160, ter=900, ext="jardin", park="double", dpe="C", etat="renove", f=1.05, an=1972,
         acc="Grande maison familiale proche des bords de Saône", atouts="jardin, double garage, piscine hors sol"),
    dict(c="Fontaines-sur-Saône", q="centre", t="a", p=4, s=84, et=3, ne=4, asc=True, ext="balcon", sfb=6, park="box", dpe="D", etat="bon", f=0.97, an=1980,
         acc="T4 traversant lumineux", atouts="balcon, box, cave"),
    dict(c="Fontaines-sur-Saône", q="centre", t="t", ter=600, viab=True, f=1.0,
         acc="Terrain constructible viabilisé", atouts="quartier pavillonnaire, au calme"),
    dict(c="Lyon 4e", q="Serin", t="a", p=2, s=42, et=1, ne=4, asc=False, dpe="F", etat="travaux", f=0.90, an=1900,
         acc="T2 à rénover quai de Saône", atouts="vue sur la Saône, cave"),
    dict(c="Lyon 6e", q="Foch", t="a", p=3, s=76, et=4, ne=6, asc=True, ext="balcon", sfb=5, dpe="D", etat="bon", f=0.98, an=1965,
         acc="T3 traversant proche des quais", atouts="balcon, gardien, cave"),
    dict(c="Caluire-et-Cuire", q="Montessuy", t="a", p=4, s=86, et=3, ne=5, asc=True, ext="loggia", park="box", dpe="C", etat="bon", f=1.00, an=1982,
         acc="T4 avec loggia, résidence avec parc", atouts="loggia, box, cave"),
    dict(c="Rillieux-la-Pape", q="centre", t="a", p=1, s=30, et=2, ne=10, asc=True, ext="balcon", sfb=3, dpe="E", etat="bon", f=1.0, an=1970,
         acc="Studio avec balcon, faible prix d'entrée", atouts="balcon, ascenseur, bus à 2 minutes"),
]


# ------------------------------------------------------------------ prix
def mediane_dvf(cache: dict, code: str, type_bien: str, pieces: int) -> int | None:
    """La médiane du même groupe que celui de la carte : par pièces s'il y a 20 ventes, sinon le type."""
    agregats = cache.get("communes", {}).get(code, {}).get("agregats", {}).get(type_bien, {})
    t = str(min(pieces, 5)) if pieces else ""
    if agregats.get(t, {}).get("ventes", 0) >= 20:
        return agregats[t]["mediane"]
    return agregats.get("tous", {}).get("mediane")


def repere_notaires(reperes: dict, type_bien: str, ville: str) -> tuple[float, str]:
    """Même ordre que la carte : commune, secteur, commune du secteur, département."""
    table = reperes["reperes"][type_bien]
    secteur = next((s for s, communes in reperes["rattachements"]["secteurs"].items() if ville in communes), None)
    for choix in (table.get("communes", {}).get(ville), table.get("secteurs", {}).get(secteur),
                  table.get("communes", {}).get(secteur), table["departement"]):
        if choix:
            return choix["valeur"], choix["perimetre"]
    raise KeyError(ville)


def prix(b: dict, cache: dict, reperes: dict) -> tuple[int, str]:
    cp, code, _, _ = COMMUNES[b["c"]]
    if b["t"] == "t":
        if cp.startswith("68"):
            secteur = next(s for s, c in reperes["rattachements"]["secteurs"].items() if b["c"] in c)
            brut = (reperes["reperes"]["terrain"]["departement"]["valeur"] * (b["ter"] / 600) ** 0.8
                    * TERRAIN_SECTEUR_HAUT_RHIN[secteur])
        else:
            brut = b["ter"] * TERRAIN_LYON[b["c"]]
        return int(round(brut * (1.0 if b.get("viab") else 0.8) * b["f"], -3)), "repère terrain"
    if cp.startswith("68"):
        if b["t"] == "m":
            mediane, perimetre = repere_notaires(reperes, "maison", b["c"])
            atypique = b.get("st") in ("villa", "corps de ferme", "maison alsacienne") or b["s"] > 140
            taille = b["s"] / TAILLE_MAISON_MEDIANE
            # Maison courante : autour du prix médian. Grande ou atypique : au prorata de la surface.
            brut = mediane * (taille * (1.15 if b.get("piscine") else 1.0) if atypique else taille ** 0.5)
            return int(round(brut * b["f"], -3)), f"notaires, {perimetre}" + (" (hors profil médian)" if atypique else "")
        m2, perimetre = repere_notaires(reperes, "appartement", b["c"])
        source = f"notaires, {perimetre}"
    else:
        m2, source = mediane_dvf(cache, code, "maison" if b["t"] == "m" else "appartement", b["p"]), "DVF"
    if b["t"] == "i":
        m2 *= 0.85  # immeuble de rapport : décote d'usage sur le prix au m² des logements
    return int(round(b["s"] * m2 * b["f"], -3)), source


# ------------------------------------------------------------------ textes
def composition(b: dict) -> str:
    p, ch = b.get("p", 0), b.get("ch", max(b.get("p", 1) - 1, 0))
    if b["t"] == "t":
        return (f"Terrain plat de {b['ter']} m², constructible, "
                + ("viabilisé (eau, électricité, assainissement et fibre en bordure)" if b.get("viab")
                   else "non viabilisé, raccordements à prévoir"))
    if b["t"] == "i":
        return f"Ensemble de {b['s']} m² sur quatre niveaux, cave et combles"
    if b["t"] == "a" and p == 1:
        return f"Pièce de vie de {b['s'] - 7} m² avec coin cuisine équipé, salle d'eau avec WC"
    sejour = max(18, int(b["s"] * 0.32))
    lieu = "Il se compose" if b["t"] in ("a", "l") else "Elle offre"
    sdb = "une salle de bains et une salle d'eau" if p >= 5 else "une salle de bains"
    return f"{lieu} d'une entrée, d'un séjour de {sejour} m² avec cuisine équipée, de {ch} chambre{'s' if ch > 1 else ''} et d'{sdb}"


def exterieur_texte(b: dict) -> str:
    e = b.get("ext")
    if e == "balcon":
        return f"balcon de {b['sfb']} m²" if b.get("sfb") else "balcon"
    if e == "terrasse":
        return f"terrasse de {b['sft']} m²"
    if e == "jardin":
        return "jardin" + (" avec piscine" if b.get("piscine") else "") + (f" de {b['ter'] - b['s'] // 2} m²" if b.get("ter") else "")
    return {"cour": "cour", "loggia": "loggia"}.get(e, "")


def parking_texte(b: dict) -> str:
    return {"box": "box fermé", "garage": "garage", "place": "place de parking", "double": "double garage"}.get(b.get("park"), "")


def descriptif(b: dict, prix_eur: int, honoraires: float) -> str:
    morceaux = [b["acc"] + ".", composition(b) + "."]
    annexes = ", ".join(x for x in (exterieur_texte(b), parking_texte(b), "cave" if b.get("cave") else "") if x)
    if annexes:
        morceaux.append("Annexes : " + annexes + ".")
    morceaux.append("Les plus : " + b["atouts"] + ".")
    etat = {"renove": "Bien entièrement rénové.", "travaux": "Travaux à prévoir, chiffrage disponible à l'agence.",
            "recent": "Construction récente aux normes actuelles.", "neuf": "Logement neuf, livraison 2026.",
            "bon": "Bien entretenu, à vivre sans travaux."}.get(b.get("etat"), "")
    if etat:
        morceaux.append(etat)
    if b["t"] in ("a", "l"):
        morceaux.append(f"Copropriété de {b.get('lots', 24)} lots, charges courantes de {charges(b)} € par an, pas de procédure en cours.")
    hors = int(round(prix_eur / (1 + honoraires / 100), -1))
    morceaux.append(f"Prix honoraires inclus de {honoraires:g} % TTC à la charge de l'acquéreur, soit {hors:,} € hors honoraires.".replace(",", " "))
    if b["t"] != "t":
        morceaux.append("Les informations sur les risques auxquels ce bien est exposé sont disponibles sur georisques.gouv.fr.")
    return " ".join(morceaux)


def charges(b: dict) -> int:
    return int(round(b["s"] * (32 if b.get("asc") else 22), -1))


def libelle(b: dict) -> str:
    if b["t"] == "t":
        return f"Terrain {'viabilisé' if b.get('viab') else 'non viabilisé'} {b['ter']} m²"
    nom = {"a": "Appartement", "m": "Maison", "i": "Immeuble de rapport", "l": "Loft"}[b["t"]]
    if b["t"] == "a" and b["p"] == 1:
        return f"Studio {b['s']} m²"
    if b.get("st") in ("villa", "corps de ferme", "maison de ville", "maison alsacienne", "Duplex"):
        nom = b["st"].capitalize()
    return f"{nom} {b['p']} pièces {b['s']} m²"[:64]


def position(b: dict, ref: str) -> tuple[float, float]:
    """Centre approximatif du quartier, plus un petit écart pour ne pas empiler les biens."""
    _, _, lat, lon = COMMUNES[b["c"]]
    dx, dy = QUARTIERS[b["c"]][b["q"]]
    r = random.Random(ref)
    dx += r.uniform(-150, 150)
    dy += r.uniform(-150, 150)
    return (round(lat + dy / 111_320, 4), round(lon + dx / (111_320 * math.cos(math.radians(lat))), 4))


# ------------------------------------------------------------------ illustrations
PHOTOS_TYPES = ICI.parent / "photos-types"
SOUS_TYPES = {"villa": "maison-5", "corps de ferme": "maison-7", "maison de ville": "maison-6",
              "maison alsacienne": "maison-4"}


def illustration(chemin: pathlib.Path, b: dict, ref: str) -> None:
    """Photo d'illustration du type de bien (fictive, générée par IA), 720 x 480, avec sa légende.

    Les photos sont dans ../photos-types (<type>-<n>.jpg). Sans elles, on revient au dessin simple.
    """
    from PIL import Image, ImageDraw, ImageFont
    r = random.Random(ref)
    if b["t"] == "m" and b.get("st") in SOUS_TYPES:
        candidats = [PHOTOS_TYPES / f"{SOUS_TYPES[b['st']]}.jpg"]
    else:
        nom = {"t": "terrain", "m": "maison", "i": "immeuble", "l": "loft"}.get(b["t"], "appartement")
        if b["t"] == "a" and b.get("p") == 1:
            nom = "studio"
        candidats = sorted(p for p in PHOTOS_TYPES.glob(f"{nom}-*.jpg") if p.stem not in SOUS_TYPES.values())
    candidats = [p for p in candidats if p.is_file()]
    if candidats:
        img = Image.open(r.choice(candidats)).convert("RGB")
        w, h = img.size
        d = ImageDraw.Draw(img)
        d.rectangle([0, h - 30, w, h], fill=(20, 26, 40))
        police, legende = None, f"Photo d'illustration générée par IA, réf. {ref}"
        for nom_police in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
            try:
                police = ImageFont.truetype(nom_police, 15)
                break
            except OSError:
                continue
        if police is None:  # police de secours sans accents : légende sans accents
            police, legende = ImageFont.load_default(size=15), f"Photo d'illustration (IA), ref. {ref}"
        d.text((12, h - 23), legende, fill=(220, 230, 245), font=police)
        img.save(chemin, "JPEG", quality=72, optimize=True, progressive=True)
        return
    _dessin(chemin, b, ref)


def _dessin(chemin: pathlib.Path, b: dict, ref: str) -> None:
    """Dessin simple du type de bien (ce n'est pas une photo), 480 x 320, JPEG léger."""
    from PIL import Image, ImageDraw
    r = random.Random(ref)
    w, h = 480, 320
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    ciel = (r.randint(140, 175), r.randint(190, 215), r.randint(225, 245))
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(c * (1 - 0.25 * k)) for c in ciel))
    d.rectangle([0, 230, w, h], fill=(r.randint(95, 125), r.randint(150, 175), r.randint(90, 110)))
    mur = (r.randint(215, 240), r.randint(200, 225), r.randint(170, 200))
    if b["t"] == "t":
        for i in range(6):
            d.line([(40 + i * 70, 235), (20 + i * 80, 315)], fill=(80, 130, 70), width=2)
        d.rectangle([300, 190, 312, 240], fill=(110, 80, 50))
        d.ellipse([270, 140, 345, 205], fill=(70, 135, 70))
    elif b["t"] in ("m",):
        d.rectangle([140, 140, 340, 240], fill=mur)
        d.polygon([(120, 145), (240, 70), (360, 145)], fill=(165, 75, 55))
        for x in (165, 290):
            d.rectangle([x, 165, x + 30, 195], fill=(90, 120, 150))
        d.rectangle([228, 185, 258, 240], fill=(120, 80, 55))
        if b.get("piscine"):
            d.rectangle([360, 250, 460, 290], fill=(70, 170, 220))
    else:
        etages = 7 if b["t"] == "i" else r.randint(4, 6)
        top = 230 - etages * 26
        d.rectangle([150, top, 330, 240], fill=mur)
        for e in range(etages):
            for x in (165, 205, 245, 285):
                d.rectangle([x, top + 8 + e * 26, x + 22, top + 24 + e * 26], fill=(90, 120, 150))
        if b.get("ext") in ("balcon", "terrasse", "loggia"):
            d.line([(150, top + 40), (330, top + 40)], fill=(60, 60, 60), width=3)
    d.rectangle([0, h - 26, w, h], fill=(20, 26, 40))
    d.text((10, h - 20), f"Illustration de démonstration, réf. {ref}", fill=(220, 230, 245))
    img.save(chemin, "JPEG", quality=70, optimize=True)


# ------------------------------------------------------------------ Poliris
def ligne(valeurs: dict) -> str:
    champs = [""] * NB_RANGS
    for rang, v in valeurs.items():
        if v is None:
            continue
        texte = f"{v:g}" if isinstance(v, float) else ("OUI" if v is True else "NON" if v is False else str(v))
        champs[rang - 1] = " ".join(texte.replace('"', "'").split())
    return "!#".join(f'"{c}"' for c in champs)


def main() -> None:
    cache = json.loads(CACHE_DVF.read_text("utf-8"))
    reperes = json.loads(REPERES_NOTAIRES.read_text("utf-8"))
    for ancien in ICI.glob("*.jpg"):
        ancien.unlink()
    lignes, controle = [], []
    compteurs = {"68": 0, "69": 0}
    for b in B:
        cp, code, _, _ = COMMUNES[b["c"]]
        dep = cp[:2]
        compteurs[dep] += 1
        ref = f"{'HR' if dep == '68' else 'LY'}-{compteurs[dep]:03d}"
        r = random.Random(ref)
        prix_eur, source = prix(b, cache, reperes)
        honoraires = 0.0 if b["t"] == "t" and r.random() < 0.5 else round(r.choice([3.5, 4.0, 4.5, 5.0]), 1)
        ville = "Lyon" if b["c"].startswith("Lyon") else b["c"]
        lat, lon = position(b, ref)
        dpe = b.get("dpe")
        conso = DPE_CONSO[dpe] + r.randint(-12, 12) if dpe else None
        photo = f"{ref}-1.jpg"
        illustration(ICI / photo, b, ref)
        p = b.get("p", 0)
        type_poliris = {"a": "Appartement", "m": "Maison/villa", "t": "Terrain", "i": "Immeuble",
                        "l": "Loft/atelier/surface"}[b["t"]]
        habitable = b["t"] != "t"
        v = {
            1: AGENCES[dep], 2: ref, 3: "vente", 4: type_poliris, 5: cp, 6: ville, 7: "France",
            8: f"{r.randint(2, 48)} {r.choice(['rue des Vergers', 'rue des Tilleuls', 'allée des Mésanges', 'rue du Moulin', 'chemin des Prés', 'rue des Écoles', 'rue de la Paix', 'impasse des Lilas'])}",
            9: (b["q"][0].upper() + b["q"][1:])[:64], 11: prix_eur, 15: honoraires, 16: b.get("s"), 17: b.get("ter"), 18: p,
            19: b.get("ch", max(p - 1, 0)) if habitable else None, 20: libelle(b), 21: descriptif(b, prix_eur, honoraires),
            24: b.get("et"), 25: b.get("ne"), 27: b.get("an"), 28: b.get("etat") == "renove" if habitable else None,
            29: 1 if habitable and p >= 2 else None, 30: 1 if habitable and (p == 1 or p >= 5) else None,
            31: (2 if p >= 5 else 1) if habitable else None, 32: (p >= 3) if habitable else None,
            33: (8704 if b["t"] == "m" else 4096) if habitable else None, 34: 9 if habitable else None,
            35: r.random() < 0.5 if habitable else None, 39: (1 if b.get("ext") == "balcon" else 0) if habitable else None,
            40: b.get("sfb"), 41: b.get("asc"), 42: b.get("cave", False) if b["t"] in ("a", "l", "i") else None,
            43: (2 if b.get("park") == "double" else 1 if b.get("park") == "place" else 0) if habitable else None,
            44: (1 if b.get("park") in ("box", "garage") else 0) if habitable else None,
            48: (b.get("ext") == "terrasse") if habitable else None, 63: r.random() < 0.4 if habitable else None,
            65: b.get("piscine", False) if habitable else None, 81: b.get("dup", False) if b["t"] == "a" else None,
            83: r.random() < 0.3, 85: photo, 94: "Photo d'illustration générée par IA", 108: cp, 109: ville,
            112: f"M-{'HR' if dep == '68' else 'LY'}-{100 + compteurs[dep]}",  # registre : numéros uniques
            113: f"{r.randint(1, 28):02d}/{r.randint(1, 10):02d}/2026", 162: b.get("etat") in ("recent", "neuf") if habitable else None,
            163: b.get("etat") == "travaux" if habitable else None, 175: ref,
            176: conso, 177: dpe or "NS", 178: (max(2, conso // 9) if conso else None), 179: (DPE_GES.get(dpe) if dpe else "NS"),
            181: b.get("st"), 223: True if b["t"] == "t" else None, 250: b.get("viab") if b["t"] == "t" else None,
            258: b["t"] in ("a", "l") if habitable else None, 259: b.get("lots", 24) if b["t"] in ("a", "l") else None,
            260: charges(b) if b["t"] in ("a", "l") else None, 261: False if b["t"] in ("a", "l") else None,
            298: lat, 299: lon, 300: 1, 301: "4.11", 302: 1 if honoraires else 2,
            303: int(round(prix_eur / (1 + honoraires / 100), -1)),
            324: f"{r.randint(1, 28):02d}/{r.randint(1, 12):02d}/2024" if dpe else None,
            325: "DPE_v07-2021" if dpe else None,
            326: int(round(conso * b["s"] * 0.11, -1)) if dpe else None, 327: int(round(conso * b["s"] * 0.15, -1)) if dpe else None,
            328: 2023 if dpe else None, 329: b.get("sft"),
        }
        lignes.append(ligne(v))
        controle.append((ref, b["c"], libelle(b), prix_eur, source))
    (ICI / "Annonces.csv").write_bytes(("\r\n".join(lignes) + "\r\n").encode("utf-8"))
    (ICI / "Config.txt").write_text("Version=4.11\r\nApplication=Jarvis demonstration / 1.0\r\nDevise=Euro\r\n", "utf-8")
    (ICI / "Photos.cfg").write_text("Mode=FULL\r\n", "utf-8")
    print(f"{len(lignes)} annonces : {compteurs['68']} Haut-Rhin, {compteurs['69']} secteur lyonnais")
    for ref, commune, lib, montant, source in controle:
        print(f"  {ref}  {commune:22} {lib:38} {montant:>9} €  {source}")


if __name__ == "__main__":
    main()
