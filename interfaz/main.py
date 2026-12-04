# main.py
# Punto de entrada de la interfaz gráfica.
#
# Ejecutar desde la raíz del repositorio:
#     .\.venv\Scripts\python.exe interfaz\main.py               (pregunta el modo)
#     .\.venv\Scripts\python.exe interfaz\main.py --esp32       (directo a la ESP32)
#     .\.venv\Scripts\python.exe interfaz\main.py --simulacion  (directo al modo demostración)
#
# Aquí solo se decide DE DÓNDE vienen los datos (simulador o ESP32) y se crea
# la aplicación con esa fuente. Las pantallas no saben cuál de las dos es.

import sys

import flet as ft
import config
from app import AplicacionMonitor
from vistas.inicio import PantallaInicio

ARGUMENTOS = {"--esp32": config.ORIGEN_ESP32, "--simulacion": config.ORIGEN_SIMULACION}


def crear_fuente(origen):
    """Devuelve el objeto que entrega los datos a las pantallas.

    Los import van aquí adentro para que el modo demostración funcione aunque
    paho-mqtt no esté instalado.
    """
    if origen == config.ORIGEN_ESP32:
        from modelo.sistema_mqtt import SistemaMQTT
        return SistemaMQTT()
    from modelo.simulador import SimuladorSistema
    return SimuladorSistema()


def main(page: ft.Page):
    AplicacionMonitor.configurar_ventana(page)
    origen = next((ARGUMENTOS[a] for a in sys.argv[1:] if a in ARGUMENTOS), None)
    if origen:
        AplicacionMonitor(page, crear_fuente(origen))
        return

    def al_elegir(origen_elegido):
        page.controls.clear()
        AplicacionMonitor(page, crear_fuente(origen_elegido))

    page.add(PantallaInicio(al_elegir).control)


if __name__ == "__main__":
    ft.run(main)
