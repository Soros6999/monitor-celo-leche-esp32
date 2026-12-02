# componentes/panel_celos.py
# Pestaña «Celos» del Historial: el monitoreo del celo, episodio por episodio.
#
#   - 3 tarjetas: episodios, celos confirmados y alertas sin responder.
#   - Gráfica de barras: cuántos episodios tuvo cada vaca en el periodo.
#   - Tabla: vaca, inicio, duración, hasta dónde llegó, razón máxima y respuesta.
#
# Recibe los episodios YA filtrados por la vista (periodo y vaca): este
# componente solo sabe mostrarlos.

import flet as ft
import config
from componentes.tarjetas import TarjetaDato
from componentes.graficas import GraficaBarras

# Cómo se muestra la respuesta del ganadero: (texto, color)
RESPUESTAS = {
    "confirmar": ("Confirmado", config.ROJO),
    "falsa": ("Falsa alarma", config.TEXTO_SEC),
    None: ("Sin responder", config.AMARILLO),
}


def texto_duracion(segundos, en_curso=False):
    """35 min · 9 h 20 min · menos de 1 min. Si sigue abierto: «en curso»."""
    minutos = int(segundos // 60)
    if minutos < 1:
        texto = "menos de 1 min"
    elif minutos < 60:
        texto = f"{minutos} min"
    else:
        texto = f"{minutos // 60} h {minutos % 60:02d} min"
    return f"{texto} (en curso)" if en_curso else texto


def texto_respuesta(episodio):
    """Una Actividad alta no lanza alerta, así que no hay nada que responder."""
    if episodio["estado_max"] != config.ESTADO_CELO:
        return "No requiere", config.TEXTO_SEC
    return RESPUESTAS.get(episodio["respuesta"], RESPUESTAS[None])


class PanelCelos:

    def __init__(self, crear_tarjeta, crear_titulo):
        # crear_tarjeta y crear_titulo son los métodos de VistaBase: así este
        # panel tiene el mismo estilo que el resto de la pantalla
        col = {"xs": 12, "md": 4}
        self.tarjeta_episodios = TarjetaDato("Episodios", ft.Icons.TIMELINE, "", config.AMARILLO, col)
        self.tarjeta_confirmados = TarjetaDato("Celos confirmados", ft.Icons.FAVORITE, "", config.ROJO, col)
        self.tarjeta_pendientes = TarjetaDato("Sin responder", ft.Icons.NOTIFICATIONS_ACTIVE, "",
                                              config.AMARILLO, col)

        self.grafica = GraficaBarras(color=config.MORADO, color_destacado=config.ROJO,
                                     unidad="episodios", decimales=0)
        self.texto_grafica = ft.Text("", size=12, color=config.TEXTO_SEC)

        self.tabla = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(t)) for t in
                     ("Vaca", "Inicio", "Duración", "Llegó a", "Razón máx.", "Respuesta")],
            rows=[],
            heading_text_style=ft.TextStyle(size=12, weight=ft.FontWeight.W_600, color=config.TEXTO_SEC),
            data_text_style=ft.TextStyle(size=13, color=config.TEXTO),
            heading_row_color=config.PANEL_2,
            heading_row_height=40, data_row_min_height=40, data_row_max_height=44,
            column_spacing=28,
            horizontal_lines=ft.BorderSide(1, config.BORDE),
            border_radius=10,
        )
        self.texto_conteo = ft.Text("", size=12, color=config.TEXTO_SEC)
        self.texto_vacio = ft.Text("No hay episodios de celo con ese filtro.",
                                   color=config.TEXTO_SEC, visible=False)

        tarjeta_grafica = crear_tarjeta(ft.Column(spacing=12, controls=[
            crear_titulo("Episodios por vaca", ft.Icons.BAR_CHART, config.MORADO),
            self.grafica.control,
            self.texto_grafica,
        ]))
        tarjeta_tabla = crear_tarjeta(ft.Column(spacing=12, controls=[
            crear_titulo("Episodios de actividad alta y posible celo", ft.Icons.TABLE_ROWS, config.ROJO),
            ft.Text("Un episodio va desde que la vaca sale de Normal hasta que vuelve. "
                    "Se guarda un registro por episodio, no por cada evaluación.",
                    size=12, color=config.TEXTO_SEC),
            self.texto_conteo,
            ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.tabla]),
            self.texto_vacio,
        ]))
        self.control = ft.Column(spacing=16, controls=[
            ft.ResponsiveRow(spacing=16, run_spacing=16, controls=[
                self.tarjeta_episodios.control, self.tarjeta_confirmados.control,
                self.tarjeta_pendientes.control,
            ]),
            tarjeta_grafica,
            tarjeta_tabla,
        ])

    def actualizar(self, episodios, nombres_vacas, total):
        """episodios: ya filtrados. nombres_vacas: {id: nombre} de las vacas a graficar."""
        celos = [e for e in episodios if e["estado_max"] == config.ESTADO_CELO]
        confirmados = sum(1 for e in celos if e["respuesta"] == "confirmar")
        falsas = sum(1 for e in celos if e["respuesta"] == "falsa")
        pendientes = len(celos) - confirmados - falsas
        self.tarjeta_episodios.actualizar(str(len(episodios)), f"{len(celos)} llegaron a posible celo")
        self.tarjeta_confirmados.actualizar(str(confirmados),
                                            "1 falsa alarma" if falsas == 1 else f"{falsas} falsas alarmas")
        self.tarjeta_pendientes.actualizar(str(pendientes), "Posibles celos sin confirmar ni descartar")

        # Una barra por vaca; se resalta la que más episodios tuvo
        ids = sorted(nombres_vacas)
        valores = [sum(1 for e in episodios if e["vaca"] == i) for i in ids]
        destacado = valores.index(max(valores)) if valores and max(valores) > 0 else None
        self.grafica.actualizar([nombres_vacas[i] for i in ids], valores, destacado)
        self.texto_grafica.value = ("Ninguna vaca tuvo episodios en este periodo." if not episodios else
                                    f"Más episodios: {nombres_vacas[ids[destacado]]} ({max(valores)})")

        visibles = list(reversed(episodios))[:config.FILAS_HISTORIAL]   # Más recientes primero
        self.tabla.rows = [self._fila(e) for e in visibles]
        self.tabla.visible = bool(visibles)
        self.texto_vacio.visible = not visibles
        self.texto_conteo.value = f"{len(episodios)} de {total} episodios"

    @staticmethod
    def _fila(e):
        llego, color = config.NOMBRE_ESTADO[e["estado_max"]], config.COLOR_ESTADO[e["estado_max"]]
        respuesta, color_respuesta = texto_respuesta(e)
        return ft.DataRow(cells=[
            ft.DataCell(ft.Text(e["nombre_vaca"], weight=ft.FontWeight.W_600)),
            ft.DataCell(ft.Text(f"{e['inicio']:%d/%m %H:%M}")),
            ft.DataCell(ft.Text(texto_duracion(e["duracion_s"], e["fin"] is None))),
            ft.DataCell(ft.Row(tight=True, spacing=6, controls=[
                ft.Container(width=8, height=8, border_radius=4, bgcolor=color),
                ft.Text(llego, size=13),
            ])),
            ft.DataCell(ft.Text(f"{e['razon_max']:.2f}", color=color)),
            ft.DataCell(ft.Text(respuesta, color=color_respuesta)),
        ])
