"""Jev (TypeSafe) : un choix rapide parmi des options fixes, derrière un drapeau.

Éteint par défaut (JEV_ACTIF=false). Allumé, il sert à deux choses, et seulement à elles :
- trancher une phrase que les règles locales jugent « incertaine » (adressée ou non) ;
- reconnaître un affichage connu (un mandat, une estimation, la liste des mandats) pour
  l'afficher sans tour d'agent : le chemin rapide.

Jev ne choisit jamais qu'une option d'une liste écrite ici, sans texte libre. Ce qui part
chez TypeSafe (serveurs aux États-Unis) : la phrase, masquée (noms, villes et numéros
remplacés par [NOM], [VILLE], [NUMERO]), la liste des options et le nom du modèle.
Jamais de son, de fiche ni de clé Gradium. Le moindre souci (délai de 400 ms dépassé,
erreur, réponse mal formée) rend None : on retombe sur les règles locales.
"""

import asyncio
import logging
import os
import time

import aiohttp

from adresse import normalize
from anticipation import NOMBRES

log = logging.getLogger("jarvis.jev")

URL = "https://api.typesafe.ai/v1/systemone"
DELAI_S = 0.4
SEUIL_TRI = 0.6          # en dessous, la décision des règles locales s'applique
SEUIL_INTENTION = 0.8    # en dessous, tour d'agent normal

TRI = {
    "adresse": "La personne parle à l'assistant vocal et lui demande quelque chose.",
    "pas_adresse": "La personne parle à quelqu'un d'autre, se parle à elle-même, ou hésite.",
    "incertain": "Impossible de savoir.",
}
INTENTIONS = {
    "afficher_mandat": "Afficher le mandat d'un client précis.",
    "liste_mandats": "Afficher la liste des mandats.",
    "afficher_estimation": "Afficher l'estimation d'un client précis.",
    "autre": "Toute autre demande : créer, modifier, envoyer, chercher, poser une question...",
}


def masquer(phrase: str, entites) -> str:
    """La phrase sans les noms, prénoms, villes et numéros connus de l'index des fiches."""
    noms = {n for e in entites for n in (*e.noms, *e.prenoms)}
    villes = {e.ville for e in entites if e.ville}
    mots = phrase.split()
    sortie, i = [], 0
    while i < len(mots):
        pris = 1
        for long in (3, 2, 1):                  # « saint louis » : une ville en plusieurs mots
            if long > len(mots) - i:
                continue
            groupe = normalize(" ".join(mots[i:i + long]))
            if groupe and groupe in villes:
                sortie.append("[VILLE]")
                pris = long
                break
            if long == 1 and groupe in noms:
                sortie.append("[NOM]")
                break
            if long == 1 and (any(c.isdigit() for c in groupe)
                              or (groupe in NOMBRES and groupe not in ("un", "une"))):
                sortie.append("[NUMERO]")
                break
        else:
            sortie.append(mots[i])
        i += pris
    return " ".join(sortie)


class Jev:
    def __init__(self, cle: str, *, url: str = URL, modele: str = "jev-latest", delai: float = DELAI_S):
        self._cle = cle
        self.url = url
        self.modele = modele
        self.delai = delai
        self._session: aiohttp.ClientSession | None = None
        self.jetons = 0              # jetons d'entrée consommés (usage.input_tokens)
        self.durees: list[float] = []

    def __repr__(self) -> str:       # jamais la clé
        return f"Jev(modele={self.modele!r}, url={self.url!r})"

    async def choisir(self, state: str, question: str, instructions: str,
                      options: dict[str, str]) -> tuple[str, float] | None:
        """(option, confiance), ou None au moindre souci. Une option hors liste vaut None."""
        corps = {"state": state, "model": self.modele,
                 "questions": {question: {"type": "choice", "instructions": instructions,
                                          "criteria": options}}}
        debut = time.monotonic()
        try:
            return await asyncio.wait_for(self._appel(corps, question, options), self.delai)
        except asyncio.TimeoutError:
            log.info("Jev : délai dépassé, règles locales")
        except (aiohttp.ClientError, ValueError, KeyError, TypeError) as exc:
            # Le type d'erreur seulement : un message pourrait reprendre l'en-tête.
            log.info("Jev : indisponible (%s), règles locales", type(exc).__name__)
        finally:
            self.durees.append(time.monotonic() - debut)
        return None

    async def _appel(self, corps: dict, question: str, options: dict) -> tuple[str, float] | None:
        if self._session is None or self._session.closed:
            # Une seule session gardée ouverte : pas de nouvelle négociation TLS à chaque phrase.
            self._session = aiohttp.ClientSession()
        async with self._session.post(self.url, json=corps,
                                      headers={"Authorization": f"Bearer {self._cle}"}) as rep:
            if rep.status != 200:
                log.info("Jev : réponse %d, règles locales", rep.status)
                return None
            data = await rep.json(content_type=None)
        self.jetons += int((data.get("usage") or {}).get("input_tokens") or 0)
        reponse = data["answers"][question]
        choix, confiance = reponse["choice"], float(reponse["confidence"])
        if choix not in options or not 0 <= confiance <= 1:
            log.info("Jev : réponse hors liste, règles locales")
            return None
        return choix, confiance

    async def trier(self, phrase_masquee: str) -> tuple[str, float] | None:
        return await self.choisir(
            f"Phrase entendue par l'assistant vocal d'une agence immobilière : « {phrase_masquee} »",
            "adresse", "Cette phrase est-elle adressée à l'assistant vocal ?", TRI)

    async def intention(self, phrase_masquee: str) -> tuple[str, float] | None:
        return await self.choisir(
            f"Demande faite à l'assistant vocal d'une agence immobilière : « {phrase_masquee} »",
            "intention", "Que demande la personne ?", INTENTIONS)

    async def close(self) -> None:
        if self._session:
            await self._session.close()


def depuis_env(env=os.environ) -> Jev | None:
    """Jev si JEV_ACTIF=true et qu'une clé est là ; sinon None (comportement d'aujourd'hui)."""
    if env.get("JEV_ACTIF", "false").lower() != "true":
        return None
    cle = env.get("TYPESAFE_API_KEY", "").strip()
    if not cle:
        log.info("Jev : JEV_ACTIF=true mais TYPESAFE_API_KEY est vide, Jev reste éteint")
        return None
    return Jev(cle, url=env.get("JEV_URL", URL), modele=env.get("JEV_MODELE", "jev-latest"))
