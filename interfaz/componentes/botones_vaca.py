# componentes/botones_vaca.py
# Fila de botones para cambiar de vaca dentro de la pantalla Vaca:
#   [● Vaca 01]  [● Lola]  [● Manchas] ...
#
# Cada botón muestra el color del estado de su vaca (verde, amarillo, rojo),
# así se ve de un vistazo cuál está en alerta. La vaca elegida va resaltada.
# Al pulsar uno se llama a al_elegir(id): el mismo callback del selector de
# la barra superior, por eso los dos siempre muestran la misma vaca.

import flet as ft
import config


class BotonesVaca:

    def __init__(self, al_elegir):
        self.al_elegir = al_elegir
        self._firma = None                # Solo se rehacen si cambia el rebaño o la elegida
        self.control = ft.Row(wrap=True, spacing=8, run_spacing=8, controls=[])

    def actualizar(self, d):
        elegida = d["vaca"]["id"]
        firma = (elegida, tuple((v["id"], v["nombre"], v["estado"]) for v in d["vacas"]))
        if firma == self._firma:
            return
        self._firma = firma
        self.control.controls = [self._boton(v, v["id"] == elegida) for v in d["vacas"]]

    def _boton(self, v, elegida):
        color = config.COLOR_ESTADO[v["estado"]]
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=14, vertical=8),
            border_radius=20,
            bgcolor=config.PANEL_2 if elegida else config.PANEL,
            border=ft.Border.all(2 if elegida else 1, config.ACENTO if elegida else config.BORDE),
            tooltip=f"{v['etiqueta']} · {config.NOMBRE_ESTADO[v['estado']]}",
            ink=True,
            # v=v guarda el id de ESTA vaca en el lambda
            on_click=lambda e, v=v: self.al_elegir(v["id"]),
            content=ft.Row(tight=True, spacing=8, controls=[
                ft.Container(width=10, height=10, border_radius=5, bgcolor=color),
                ft.Text(v["nombre"], size=13, color=config.TEXTO,
                        weight=ft.FontWeight.BOLD if elegida else ft.FontWeight.NORMAL),
            ]),
        )
