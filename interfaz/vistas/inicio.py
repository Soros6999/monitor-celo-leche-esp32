# vistas/inicio.py
# Pantalla de inicio: el usuario elige de dónde vienen los datos.
#
#   - ESP32 (el producto, va primero): la vaca 01 y la balanza vienen de la
#     ESP32 simulada en Wokwi, por MQTT; las demás vacas tienen collar simulado.
#   - Modo demostración: todo el rebaño simulado. No necesita internet ni
#     Wokwi; sirve para aprender a usar el sistema y como respaldo.
#
# No hereda de VistaBase: no es una pantalla del menú, aparece una sola vez
# antes de crear la aplicación. Solo avisa la elección con un callback
# (al_elegir); quien la usa (main.py) decide qué hacer con ella.

import flet as ft
import config


class PantallaInicio:

    def __init__(self, al_elegir):
        self.al_elegir = al_elegir
        self.control = ft.Container(
            expand=True,
            padding=24,
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                tight=True, spacing=24, scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.AGRICULTURE, color=config.ACENTO, size=56),
                    ft.Column(spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        ft.Text(config.TITULO_APP, size=34, weight=ft.FontWeight.BOLD, color=config.TEXTO),
                        ft.Text(config.SUBTITULO_APP, size=16, color=config.ACENTO),
                    ]),
                    ft.Text("¿Cómo quiere empezar?", size=15, color=config.TEXTO_SEC),
                    ft.ResponsiveRow(
                        spacing=16, run_spacing=16, width=880,
                        controls=[self._opcion_esp32(), self._opcion_simulacion()],
                    ),
                    ft.Text("Para cambiar de modo, cierre la aplicación y ábrala de nuevo.",
                            size=12, color=config.TEXTO_SEC),
                ],
            ),
        )

    def _tarjeta(self, icono, color, titulo, descripcion, pasos, boton, extra=None):
        return ft.Container(
            col={"xs": 12, "md": 6},
            padding=20,
            border_radius=14,
            bgcolor=config.PANEL,
            border=ft.Border.all(1, config.BORDE),
            content=ft.Column(spacing=12, controls=[
                ft.Row(spacing=10, controls=[
                    ft.Icon(icono, color=color, size=28),
                    ft.Text(titulo, size=18, weight=ft.FontWeight.BOLD, color=config.TEXTO),
                ]),
                ft.Text(descripcion, size=13, color=config.TEXTO),
                ft.Column(spacing=4, controls=[
                    ft.Row(spacing=6, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                        ft.Icon(ft.Icons.CHECK, size=14, color=color),
                        ft.Text(paso, size=12, color=config.TEXTO_SEC, expand=True),
                    ]) for paso in pasos
                ]),
                *([extra] if extra else []),
                boton,
            ]),
        )

    def _opcion_simulacion(self):
        return self._tarjeta(
            ft.Icons.SCIENCE, config.MORADO, "Modo demostración",
            "Todo el rebaño es simulado. Usted controla cómo se mueve cada vaca.",
            ["No necesita internet ni Wokwi",
             "Incluye un escenario guiado y el reloj acelerado",
             "Ideal para aprender a usar el sistema"],
            ft.OutlinedButton(content="Entrar en modo demostración", icon=ft.Icons.SCIENCE,
                              on_click=lambda e: self.al_elegir(config.ORIGEN_SIMULACION)),
        )

    def _opcion_esp32(self):
        enlace = ft.TextButton(content="Abrir el proyecto en Wokwi", icon=ft.Icons.OPEN_IN_NEW,
                               url=config.URL_WOKWI)
        return self._tarjeta(
            ft.Icons.SENSORS, config.ACENTO, "Collar y balanza (ESP32)",
            "La vaca 01 y la balanza son la ESP32 simulada en Wokwi. "
            "Las demás vacas tienen collar simulado.",
            ["Necesita internet (broker " + config.MQTT_BROKER + ")",
             "Primero abra Wokwi y presione el botón verde «Start»",
             "Los comandos de Control llegan a la ESP32 y ella responde"],
            ft.FilledButton(content="Conectar con la ESP32", icon=ft.Icons.LINK,
                            on_click=lambda e: self.al_elegir(config.ORIGEN_ESP32)),
            extra=enlace,
        )
