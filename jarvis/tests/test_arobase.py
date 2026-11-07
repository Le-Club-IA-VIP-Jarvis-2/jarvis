"""L'arobase des adresses mail dictées (la transcription l'écrit comme un tiret)."""
import pytest

from main import arobases


@pytest.mark.parametrize("dicte, attendu", [
    ("son adresse mail c'est marie.j-gmail.com du coup", "son adresse mail c'est marie.j@gmail.com du coup"),
    ("c'est b.bernard-gmail.com", "c'est b.bernard@gmail.com"),
    ("paul - hotmail.fr", "paul@hotmail.fr"),
    ("paul.dupont arobase orange point fr", "paul.dupont@orange.fr"),
    ("jean-pierre habite à Saint-Louis", "jean-pierre habite à Saint-Louis"),
    ("c'est une maison de plain-pied", "c'est une maison de plain-pied"),
    ("déjà paul@gmail.com", "déjà paul@gmail.com"),
])
def test_arobases(dicte, attendu):
    assert arobases(dicte) == attendu
