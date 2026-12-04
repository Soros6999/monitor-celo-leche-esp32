# pruebas/conftest.py
# pytest lee este archivo antes que las pruebas. Agrega la carpeta interfaz/
# al camino de búsqueda para poder importar el modelo igual que lo hace main.py.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "interfaz"))
