# componentes/selector_vaca.py
# Selector de la vaca activa, en la barra superior de todas las pantallas.
#
# Es un menú desplegable (PopupMenuButton) con forma de chip: muestra la vaca
# que se está mirando y, al pulsarlo, la lista del rebaño con el color del
# estado de cada una. Al elegir una, llama a al_elegir(id) (callback).

import flet as ft
import config


class SelectorVaca:

    def __init__(self, al_elegir):
        self.al_elegir = al_elegir
        self._firma = None                # Solo se rehace el menú si cambia el rebaño
        self.punto = ft.Container(width=8, height=8, border_radius=4, bgcolor=config.VERDE)
        self.texto = ft.Text("", size=12, color=config.TEXTO, weight=ft.FontWeight.W_600)
        self.control = ft.PopupMenuButton(
            tooltip="Elegir qué vaca muestran las pantallas",
            items=[],
            content=ft.Container(
                padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                border_radius=20,
                bgcolor=config.PANEL_2,
                border=ft.Border.all(1, config.ACENTO),
                content=ft.Row(tight=True, spacing=6, controls=[
                    ft.Icon(ft.Icons.HOLIDAY_VILLAGE, size=14, color=config.ACENTO),
                    self.texto, self.punto,
                    ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=16, color=config.TEXTO_SEC),
                ]),
            ),
        )

    def actualizar(self, d):
        actual = d["vaca"]
        estados = {v["id"]: v["estado"] for v in d["vacas"]}
        self.texto.value = actual["etiqueta"]
        self.punto.bgcolor = config.COLOR_ESTADO[estados.get(actual["id"], config.ESTADO_NORMAL)]

        firma = (actual["id"], tuple((v["id"], v["nombre"], v["estado"]) for v in d["vacas"]))
        if firma == self._firma:
            return
        self._firma = firma
        self.control.items = [self._opcion(v, v["id"] == actual["id"]) for v in d["vacas"]]

    def _opcion(self, v, elegida):
        return ft.PopupMenuItem(
            checked=elegida,
            # v=v guarda el valor de ESTA vaca en el lambda (si no, todas usarían la última)
            on_click=lambda e, v=v: self.al_elegir(v["id"]),
            content=ft.Row(spacing=8, controls=[
                ft.Container(width=10, height=10, border_radius=5,
                             bgcolor=config.COLOR_ESTADO[v["estado"]]),
                ft.Text(v["etiqueta"], size=13),
                ft.Text(config.NOMBRE_ESTADO[v["estado"]], size=11, color=config.TEXTO_SEC),
            ]),
        )
