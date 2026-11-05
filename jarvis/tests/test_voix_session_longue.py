"""La voix ne se coupe plus quand Gradium ferme la session d'écoute (300 s, code 1008).

Simulation complète avec un faux serveur Gradium dont la limite est ramenée à
quelques secondes : aucun crédit consommé.
"""

import asyncio

import gradium

from fake_gradium import FauxGradium, trame
from voice import Listener


async def parler(listener, scenario, pas=0.02):
    """scenario : liste de mots ou de None (silence), une trame chacun."""
    for mot in scenario:
        listener.feed(trame(mot))
        await asyncio.sleep(pas)


async def lancer(limit, rotate_after, rotate_grace, scenario, attente=1.5):
    serveur = FauxGradium(limit=limit)
    url = await serveur.start()
    client = gradium.client.GradiumClient(base_url=url, api_key="faux")
    phrases, erreurs = [], []

    async def on_text(_t): pass
    async def on_turn(p): phrases.append(p)
    async def on_error(e): erreurs.append(e)

    ecoute = Listener(client, "fr", on_text, on_turn, on_error,
                      rotate_after=rotate_after, rotate_grace=rotate_grace)
    ecoute.start()
    try:
        await asyncio.sleep(0.3)
        await parler(ecoute, scenario)
        await asyncio.sleep(attente)
    finally:
        await ecoute.stop()
        await serveur.stop()
    return serveur, ecoute, phrases, erreurs


def phrase(*mots, silence=10):
    return list(mots) + [None] * silence


def test_relais_avant_la_limite_sans_perte():
    # Limite du faux serveur : 3 s. Relais prévu à 1,5 s. Environ 8 s de parole et de silence.
    scenario = []
    for i in range(8):
        scenario += phrase(f"mot{i}a", f"mot{i}b", silence=40)
    serveur, ecoute, phrases, erreurs = asyncio.run(lancer(3.0, 1.5, 1.0, scenario))
    assert erreurs == []
    assert ecoute.rotations >= 2
    assert serveur.coupures_1008 == 0          # jamais atteint la limite
    assert serveur.max_simultanees == 2        # la nouvelle session s'ouvre avant que l'ancienne ferme
    assert serveur.trames == len(scenario)     # aucune trame d'audio perdue
    assert phrases == [f"mot{i}a mot{i}b" for i in range(8)]


def test_phrase_pas_coupee_par_le_relais():
    # Une phrase longue commence juste avant l'heure du relais : il attend la fin de la phrase.
    scenario = [None] * 40 + [f"m{i}" for i in range(40)] + [None] * 30
    serveur, ecoute, phrases, erreurs = asyncio.run(lancer(10.0, 1.0, 5.0, scenario))
    assert erreurs == []
    assert phrases == [" ".join(f"m{i}" for i in range(40))]
    assert ecoute.rotations >= 1


def test_fermeture_inattendue_rouverte_tout_de_suite():
    # Pas de relais avant 100 s : le faux serveur coupe à 1,5 s, comme Gradium à 300 s.
    scenario = []
    for i in range(6):
        scenario += phrase(f"x{i}", silence=40)
    serveur, ecoute, phrases, erreurs = asyncio.run(lancer(1.5, 100.0, 1.0, scenario))
    assert serveur.coupures_1008 >= 2
    assert erreurs == []                       # rien d'alarmant à l'écran
    assert serveur.sessions >= 3
    # Une coupure franche peut perdre la trame en vol, jamais une phrase entière.
    assert len(phrases) >= 5
