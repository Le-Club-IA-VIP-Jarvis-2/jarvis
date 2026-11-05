import pathlib
import sys

# Les tests du socle importent voice, main, fillers comme le fait main.py.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
