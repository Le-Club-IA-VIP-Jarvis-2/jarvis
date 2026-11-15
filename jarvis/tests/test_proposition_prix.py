import copy
import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / 'workspace/.claude/skills/estimation-carte/scripts/carte_estimation.py'
spec = importlib.util.spec_from_file_location('carte_estimation_proposition', SCRIPT)
carte = importlib.util.module_from_spec(spec)
spec.loader.exec_module(carte)


def fiche(cp='69001', ville='Lyon', type_bien='appartement'):
    return {'bien': {k: {'etat': 'renseigne', 'valeur': v} for k, v in {
        'type_bien': type_bien, 'surface_habitable_m2': 73,
        'code_postal': cp, 'ville': ville}.items()}, 'feature': {}}


def test_prix_repose_sur_ventes_et_ne_modifie_pas_fiche(monkeypatch, tmp_path):
    f = fiche()
    originale = copy.deepcopy(f)
    monkeypatch.setattr(carte.dvf, 'lire_cache', lambda _: {})
    monkeypatch.setattr(carte.dvf, 'comparer', lambda *_: {
        'mediane_m2': 3000, 'ventes': 25, 'zone': 'Lyon', 'periode': '2023 à 2026'})
    r = carte.proposition_prix(f, tmp_path)
    assert r['montant_euros'] == 219000
    assert r['source'] == 'ventes DVF'
    assert 'historique' in r['limites']
    assert f == originale


def test_refuse_donnees_insuffisantes_et_maison(monkeypatch, tmp_path):
    monkeypatch.setattr(carte.dvf, 'lire_cache', lambda _: {})
    monkeypatch.setattr(carte.dvf, 'comparer', lambda *_: {'mediane_m2': 3000, 'ventes': 19})
    assert not carte.proposition_prix(fiche(), tmp_path)['disponible']
    assert not carte.proposition_prix(fiche(type_bien='maison'), tmp_path)['disponible']


def test_repere_notaires_communal_uniquement(monkeypatch, tmp_path):
    monkeypatch.setattr(carte.dvf, 'lire_cache', lambda _: {})
    repere = {'mesure': 'prix_m2', 'perimetre': 'commune de Colmar', 'valeur': 2350,
              'source': 'notaires', 'periode': '2024'}
    monkeypatch.setattr(carte.dvf, 'comparer', lambda *_: {'sans_dvf': '68', 'repere': repere})
    assert carte.proposition_prix(fiche('68000', 'Colmar'), tmp_path)['montant_euros'] == 172000
    repere['perimetre'] = 'secteur de Colmar'
    assert not carte.proposition_prix(fiche('68000', 'Colmar'), tmp_path)['disponible']
