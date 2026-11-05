#!/usr/bin/env python3
"""Faux Claude Code (stream-json) pour les tests : plante au 1er lancement, puis répond."""
import json, os, pathlib, sys

compteur = pathlib.Path(os.environ["FAUX_CLAUDE_COMPTEUR"])
n = int(compteur.read_text()) + 1 if compteur.exists() else 1
compteur.write_text(str(n))
print(json.dumps({"type": "system", "subtype": "init", "session_id": "s1"}), flush=True)
for ligne in sys.stdin:
    msg = json.loads(ligne)
    if msg.get("type") != "user":
        continue
    if n == 1:
        print("plantage simulé", file=sys.stderr, flush=True)
        sys.exit(1)
    print(json.dumps({"type": "result", "result": "Réponse", "is_error": False}), flush=True)
