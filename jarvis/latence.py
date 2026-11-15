"""Temps de réaction de Jarvis : une ligne « latence : » par étape d'un tour.

Un tour commence quand tu as fini de parler (ou quand un message tapé arrive).
Chaque étape n'est notée qu'une fois par tour, en millisecondes depuis ce début.
Les lignes ne contiennent jamais ce qui a été dit : elles restent au niveau INFO,
hors DEBUG. latence_rapport.py en tire un tableau.
"""

import logging
import time

log = logging.getLogger("jarvis.latence")

# Ordre des colonnes du rapport.
ETAPES = ("fin_parole", "fin_phrase_stt", "saisie", "envoi_agent", "premier_jeton",
          "debut_outil", "outil_signale", "chemin_rapide", "premiere_attente", "premier_son", "lecture",
          "fin_tour")


class Chrono:
    def __init__(self, horloge=time.monotonic):
        self.horloge = horloge
        self.tour = 0
        self.debut_tour: float | None = None
        self.vues: set[str] = set()

    def debut(self, etape: str) -> None:
        """Nouveau tour, compté à partir de cette étape."""
        self.tour += 1
        self.debut_tour = self.horloge()
        self.vues = set()
        self.marque(etape)

    def marque(self, etape: str) -> None:
        if self.debut_tour is None or etape in self.vues:
            return
        self.vues.add(etape)
        ms = round((self.horloge() - self.debut_tour) * 1000)
        log.info("latence : tour %d %s +%d ms", self.tour, etape, ms)


CHRONO = Chrono()
