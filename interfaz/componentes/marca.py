# componentes/marca.py
# Ícono de Vaquita (la vaca sobre fondo verde) para el menú y la pantalla de inicio.
#
# La imagen se entrega como bytes y no como ruta: así se ve igual en la
# aplicación de escritorio y en el modo web, sin configurar una carpeta de assets.

import flet as ft
import config

_icono = None    # Se lee del disco una sola vez


def icono_marca(tamano):
    """ft.Image cuadrada con el ícono de la marca, de 'tamano' píxeles."""
    global _icono
    if _icono is None:
        with open(config.RUTA_ICONO, "rb") as archivo:
            _icono = archivo.read()
    return ft.Image(src=_icono, width=tamano, height=tamano)
