# pruebas/conftest.py
# pytest lee este archivo antes que las pruebas. Agrega la carpeta interfaz/
# al camino de búsqueda para poder importar el modelo igual que lo hace main.py.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "interfaz"))

import pytest


@pytest.fixture(autouse=True)
def carpeta_exportes_temporal(tmp_path, monkeypatch):
    """Los ordeños se guardan solos en un CSV: durante las pruebas se escriben
    en una carpeta temporal y no en interfaz/exportes."""
    import config
    monkeypatch.setattr(config, "CARPETA_EXPORTES", str(tmp_path))   # Ruta absoluta
    return tmp_path
