# componentes/tarjeta_vaca.py
# Tarjeta de una vaca en la pantalla Rebaño: su estado de un vistazo.
#
#   - Punto y texto con el color del estado (verde, amarillo, rojo).
#   - Razón, línea base y leche de hoy.
#   - Barra de calibración mientras aprende lo normal.
#   - Botones: "Ver detalle" (abre la pantalla Vaca) y "Quitar".
#
# Igual que TarjetaDato: se crea una vez y en cada ciclo solo cambian sus valores.

import flet as ft
import config
from componentes.tarjetas import Chip


class TarjetaVaca:

    def __init__(self, identificador, al_ver, al_quitar):
        self.id = identificador
        self.punto = ft.Container(width=12, height=12, border_radius=6, bgcolor=config.TEXTO_SEC)
        self.texto_nombre = ft.Text("", size=17, weight=ft.FontWeight.BOLD, color=config.TEXTO,
                                    expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        self.chip_seleccionada = Chip("Seleccionada", config.ACENTO, ft.Icons.VISIBILITY)
        self.texto_estado = ft.Text("", size=13, weight=ft.FontWeight.W_600)

        self.valor_razon = ft.Text("--", size=24, weight=ft.FontWeight.BOLD, color=config.TEXTO)
        self.valor_base = ft.Text("--", size=15, weight=ft.FontWeight.W_600, color=config.TEXTO)
        self.valor_leche = ft.Text("--", size=15, weight=ft.FontWeight.W_600, color=config.TEXTO)

        self.barra_calibracion = ft.ProgressBar(value=0, color=config.ACENTO, bgcolor=config.PANEL_2)
        self.texto_calibracion = ft.Text("", size=11, color=config.TEXTO_SEC)
        self.bloque_calibracion = ft.Column(spacing=4, controls=[self.texto_calibracion,
                                                                 self.barra_calibracion])

        # Eventos: se llama a la función que recibió la tarjeta con el id de la vaca
        self.boton_ver = ft.OutlinedButton(content="Ver detalle", icon=ft.Icons.OPEN_IN_NEW,
                                           on_click=lambda e: al_ver(self.id))
        self.boton_quitar = ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=config.TEXTO_SEC,
                                          tooltip="Quitar del rebaño",
                                          on_click=lambda e: al_quitar(e, self.id))

        self.control = ft.Container(
            col={"xs": 12, "md": 6, "xl": 4},
            padding=18,
            border_radius=16,
            bgcolor=config.PANEL,
            border=ft.Border.all(1, config.BORDE),
            content=ft.Column(spacing=12, controls=[
                ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    self.punto, self.texto_nombre, self.chip_seleccionada.control,
                ]),
                self.texto_estado,
                ft.Row(spacing=22, vertical_alignment=ft.CrossAxisAlignment.END, controls=[
                    self._dato("Razón", self.valor_razon),
                    self._dato("Línea base (g)", self.valor_base),
                    self._dato("Leche hoy", self.valor_leche),
                ]),
                self.bloque_calibracion,
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                       controls=[self.boton_ver, self.boton_quitar]),
            ]),
        )

    @staticmethod
    def _dato(titulo, texto_valor):
        return ft.Column(spacing=2, controls=[
            ft.Text(titulo, size=11, color=config.TEXTO_SEC), texto_valor,
        ])

    def actualizar(self, v, seleccionada, puede_quitar, modo_esp32=False):
        """v: resumen de la vaca (Vaca.resumen()) que llega en datos["vacas"].

        modo_esp32: en ese modo se aclara qué vacas tienen collar simulado.
        """
        color = config.COLOR_ESTADO[v["estado"]]
        self.punto.bgcolor = color
        self.texto_nombre.value = v["nombre"]
        if v["remota"]:
            collar = " · ESP32 (Wokwi)"
        else:
            collar = " · collar simulado" if modo_esp32 else ""
        self.texto_estado.value = f"#{v['id']} · {config.NOMBRE_ESTADO[v['estado']]}{collar}"
        self.texto_estado.color = color

        if v["calibrando"]:
            self.valor_razon.value = "--"
            self.valor_base.value = "--"
        else:
            self.valor_razon.value = f"{v['razon']:.2f}"
            self.valor_base.value = f"{v['linea_base']:.4f}"
        self.valor_razon.color = color if not v["calibrando"] else config.TEXTO
        self.valor_leche.value = f"{v['litros_hoy']:.1f} L"

        ventanas = round(v["progreso_calibracion"] * config.VENTANAS_CALIBRACION)
        self.bloque_calibracion.visible = v["calibrando"]
        self.texto_calibracion.value = f"Calibrando: {ventanas} de {config.VENTANAS_CALIBRACION} ventanas"
        self.barra_calibracion.value = v["progreso_calibracion"]

        # Borde: rojo si está en posible celo; color de acento si es la seleccionada
        if v["alarma"]:
            self.control.border = ft.Border.all(2, config.ROJO)
        elif seleccionada:
            self.control.border = ft.Border.all(2, config.ACENTO)
        else:
            self.control.border = ft.Border.all(1, config.BORDE)
        self.chip_seleccionada.control.visible = seleccionada
        # La vaca de la ESP32 no se puede quitar: su collar es el dispositivo real
        self.boton_quitar.disabled = not puede_quitar or v["remota"]
