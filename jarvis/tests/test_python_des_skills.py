"""Les skills lancent `python` : c'est celui de Jarvis, même sans start.sh."""

import importlib
import os
import shutil
import sys


def test_python_de_jarvis_en_tete_du_path(monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    import main
    importlib.reload(main)
    assert os.environ["PATH"].split(os.pathsep)[0] == os.path.dirname(sys.executable)
    trouve = shutil.which("python") or shutil.which("python3")
    assert trouve and os.path.dirname(trouve) == os.path.dirname(sys.executable)
