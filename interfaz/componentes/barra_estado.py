# componentes/barra_estado.py
# Barra superior con la información general del sistema.
#
#   - Selector de la vaca activa (componente SelectorVaca).
#   - Chips que se pueden pulsar (tienen borde e ícono de mano):
#       "Modo demostración" / "ESP32 · Wokwi" -> explica de dónde vienen los datos.
#       "ESP32 conectada" -> en Simulación, simula una caída de la conexión;
#                            con la ESP32 real, muestra los detalles del broker.
#   - Chips solo informativos (sin borde): modo de la simulación y reloj.
#   - Tiempo transcurrido y hora actual.

from datetime import datetime

import flet as ft
import config
from componentes.tarjetas import Chip
from componentes.selector_vaca import SelectorVaca


class BarraEstado:

    def __init__(self, al_ver_origen, al_cambiar_conexion, al_elegir_vaca):
        self.selector_vaca = SelectorVaca(al_elegir_vaca)
        self.chip_origen = Chip("Modo demostración", config.MORADO, ft.Icons.SCIENCE,
                                al_ver_origen, "¿De dónde vienen los datos?")
        self.chip_conexion = Chip("ESP32 conectada", config.VERDE, None,
                                  al_cambiar_conexion, "Clic: simular que se cae o vuelve la conexión")
        self.chip_modo = Chip("Demostración: manual", config.TEXTO_SEC, ft.Icons.TUNE)
        self.chip_reloj = Chip("Reloj ×1", config.AMARILLO, ft.Icons.FAST_FORWARD)
        self.texto_marcha = ft.Text("", size=12, color=config.TEXTO_SEC)
        self.texto_hora = ft.Text("", size=13, color=config.TEXTO, weight=ft.FontWeight.W_600)
        # Dos grupos: chips a la izquierda y reloj a la derecha.
        # wrap=True hace que en el celular pasen a una segunda línea.
        self.control = ft.Row(
            wrap=True, spacing=8, run_spacing=8,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row(wrap=True, tight=True, spacing=8, run_spacing=8, controls=[
                    self.selector_vaca.control, self.chip_origen.control, self.chip_conexion.control,
                    self.chip_modo.control, self.chip_reloj.control,
                ]),
                ft.Row(tight=True, spacing=12, controls=[self.texto_marcha, self.texto_hora]),
            ],
        )

    def actualizar(self, d):
        self.selector_vaca.actualizar(d)
        esp32 = d["origen"] == config.ORIGEN_ESP32
        if esp32 and not d["broker"]["conectado"]:
            self.chip_conexion.actualizar("Sin conexión al broker", config.ROJO)
        elif d["conectado"]:
            self.chip_conexion.actualizar("ESP32 conectada", config.VERDE)
        else:
            self.chip_conexion.actualizar("ESP32 desconectada", config.ROJO)

        if esp32:
            self.chip_origen.icono.icon = ft.Icons.SENSORS
            self.chip_origen.actualizar("ESP32 · Wokwi", config.ACENTO)
            self.chip_conexion.control.tooltip = "Clic: ver los detalles de la conexión"
            self.chip_modo.icono.icon = ft.Icons.MERGE_TYPE
            self.chip_modo.actualizar("Collar real: vaca 01", config.ACENTO)
        elif d["modo"] == config.MODO_ESCENARIO:
            self.chip_modo.icono.icon = ft.Icons.SMART_DISPLAY
            self.chip_modo.actualizar("Demostración: escenario", config.ACENTO)
        else:
            self.chip_modo.icono.icon = ft.Icons.TUNE
            self.chip_modo.actualizar("Demostración: manual", config.TEXTO_SEC)

        # El reloj solo se muestra cuando está acelerado, para que no pase inadvertido
        self.chip_reloj.control.visible = d["velocidad"] != 1
        self.chip_reloj.actualizar(f"Reloj acelerado ×{d['velocidad']}", config.AMARILLO)

        segundos = int(d["tiempo"])
        rotulo = "En marcha" if esp32 else "Tiempo simulado"
        self.texto_marcha.value = f"{rotulo} {segundos // 60:02d}:{segundos % 60:02d}"
        self.texto_hora.value = datetime.now().strftime("%H:%M:%S")
