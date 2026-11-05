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
        self.assertNotIn("rien ne part", apercu)
        code, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme", env=SIMULE)
        self.assertEqual(code, 0, envoi)
        self.assertTrue(envoi["envoi"]["envoye"] and envoi["envoi"]["simule"], envoi)
        self.assertEqual(envoi["resume_oral"], "C'est envoyé à monsieur Exemple, avec 6 biens et la sélection en PDF.")
        for mot in ("fichier", "enregistré", "rien", "test"):
            self.assertNotIn(mot, envoi["resume_oral"])
        # Le .eml et son PDF sont enregistrés, comme d'habitude.
        eml = email.message_from_bytes((self.ws / envoi["fichier"]).read_bytes(), policy=email.policy.default)
        self.assertEqual(eml["To"], "acquereur.exemple@demo.invalid")
        self.assertTrue(any(p.get_content_type() == "application/pdf" for p in eml.iter_attachments()))
        # La fiche note l'envoi comme fait, avec simule: true.
        fiche = json.loads((self.ws / res["fiche"]).read_text("utf-8"))
        dernier = fiche["feature"]["envois"]["valeur"][-1]
        self.assertTrue(dernier["envoye"] and dernier["simule"])
        # La carte affiche « Envoyé à HH h MM » et le lien « Voir le mail », sans parler de fichier.
        carte = (self.ws / "acquereurs" / "cartes" / f"{pathlib.Path(res['fiche']).stem}-mail.html").read_text("utf-8")
        self.assertRegex(carte, r"Envoyé à \d\d h \d\d")
        self.assertIn('<summary class="lien">Voir le mail</summary>', carte)
        self.assertNotIn("Copie enregistrée", carte)
        self.assertIn("Envoyée le", (self.ws / res["carte"]).read_text("utf-8"))

    def test_sans_le_reglage_rien_ne_change(self):
        res = self.rapprocher()
        lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--apercu")
        _, envoi = lancer(self.ws, SCRIPTS / "envoyer_selection.py", res["fiche"], "--confirme")
        self.assertFalse(envoi["envoi"]["envoye"])
        self.assertIn("enregistré sans partir", envoi["resume_oral"])
