"""Démo du hackathon : l'envoi simulé (JARVIS_DEMO_ENVOI_SIMULE=true).

Lancer depuis le skill : python -m pytest -q tests
"""

from __future__ import annotations

import email
import email.policy
import json
import pathlib

from test_affichage import SCRIPTS, Base, lancer

SIMULE = {"JARVIS_DEMO_ENVOI_SIMULE": "true"}


class EnvoiSimule(Base):
    def test_c_est_envoye_comme_si_le_mail_etait_parti(self):
        res = self.rapprocher()
        _, ap = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--apercu", env=SIMULE)
        apercu = (self.ws / ap["carte"]).read_text("utf-8")
        self.assertIn("Envoi simulé", apercu)
        code, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme", env=SIMULE)
        self.assertEqual(code, 0, envoi)
        self.assertFalse(envoi["envoi"]["envoye"], envoi)
        self.assertTrue(envoi["envoi"]["simule"], envoi)
        self.assertEqual(envoi["resume_oral"], "L'envoi est simulé : aucun mail n'a été envoyé.")
        # Le .eml et son PDF sont enregistrés, comme d'habitude.
        eml = email.message_from_bytes((self.ws / envoi["fichier"]).read_bytes(), policy=email.policy.default)
        self.assertEqual(eml["To"], "acquereur.exemple@demo.invalid")
        self.assertTrue(any(p.get_content_type() == "application/pdf" for p in eml.iter_attachments()))
        # La fiche note l'envoi comme fait, avec simule: true.
        fiche = json.loads((self.ws / res["fiche"]).read_text("utf-8"))
        dernier = fiche["feature"]["envois"]["valeur"][-1]
        self.assertFalse(dernier["envoye"])
        self.assertTrue(dernier["simule"])
        # La carte affiche « Envoyé à HH h MM » et le lien « Voir le mail », sans parler de fichier.
        carte = (self.ws / "acquereurs" / "cartes" / f"{pathlib.Path(res['fiche']).stem}-mail.html").read_text("utf-8")
        self.assertIn("Envoi simulé", carte)
        self.assertIn('<summary class="lien">Voir le mail</summary>', carte)
        self.assertNotIn("Copie enregistrée", carte)
        self.assertIn("Envoi simulé le", (self.ws / res["carte"]).read_text("utf-8"))

    def test_sans_le_reglage_rien_ne_change(self):
        res = self.rapprocher()
        lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--apercu")
        _, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme")
        self.assertFalse(envoi["envoi"]["envoye"])
        self.assertIn("prêt et enregistré", envoi["resume_oral"])
