# vistas/historial.py
# Pantalla Historial: lo que pasó en días anteriores, en dos pestañas.
#
# La pantalla Leche muestra lo de HOY; esta muestra la evolución en el tiempo.
#
# Organización:
#   Fila 1: pestañas Ordeños | Celos
#   Fila 2: filtros (periodo, vaca y origen) y botón Exportar CSV
#   Pestaña Ordeños: 3 tarjetas, gráfica de litros por día y tabla de ordeños
#   Pestaña Celos:   componente PanelCelos (tarjetas, gráfica por vaca y tabla)
# Los filtros de periodo y vaca sirven para las dos pestañas.
#
# Datos que usa (de simulador.estado()):
#   datos["registros"] -> ordeños: ordeno, fecha, litros, kg, origen, vaca
#   datos["episodios"] -> episodios de celo: vaca, inicio, fin, duración,
#                         estado máximo, razón máxima y respuesta

import os
from datetime import datetime, timedelta

import flet as ft
import config
from vistas.base import VistaBase
from componentes.tarjetas import TarjetaDato
from componentes.graficas import GraficaBarras
from componentes.panel_celos import PanelCelos
from exportacion import exportar_csv, exportar_csv_celos

TODOS = "todos"
ORDENOS, CELOS = "ordenos", "celos"
DIAS_SEMANA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
# Color con que se muestra cada origen en la tabla
COLOR_ORIGEN = {
    "pulsador": config.ACENTO,
    "escenario": config.MORADO,
    "ejemplo": config.TEXTO_SEC,
    "esp32": config.AZUL,
}


class VistaHistorial(VistaBase):

    def __init__(self, notificar):
        # Se guardan ANTES de super().__init__, porque construir() los usa
        self.notificar = notificar        # Muestra un mensaje (SnackBar)
        self._firma = None                # Para reconstruir solo si algo cambió
        self._datos = None
        self._filtrados = []              # Ordeños que se ven en la tabla (y se exportan)
        self._episodios = []              # Episodios que se ven en la pestaña Celos
        super().__init__(
            titulo="Historial",
            subtitulo="Ordeños y episodios de celo de cada vaca",
            icono=ft.Icons.TABLE_CHART,
        )

    # =============================================================
    # Construcción
    # =============================================================
    def construir(self):
        self.selector_pestana = ft.SegmentedButton(
            selected=[ORDENOS],
            on_change=self._al_cambiar_pestana,
            segments=[
                ft.Segment(value=ORDENOS, label="Ordeños", icon=ft.Icons.WATER_DROP),
                ft.Segment(value=CELOS, label="Celos", icon=ft.Icons.FAVORITE),
            ],
        )
        self.panel_ordenos = ft.Column(spacing=16, controls=[
            self._tarjetas_resumen(),
            self._tarjeta_grafica(),
            self._tarjeta_tabla(),
        ])
        # Composición: la pestaña Celos es un componente con el mismo estilo de tarjetas
        self.panel_celos = PanelCelos(self.tarjeta, self.titulo_tarjeta)
        self.panel_celos.control.visible = False
        return [
            self.selector_pestana,
            self._barra_filtros(),
            self.panel_ordenos,
            self.panel_celos.control,
        ]

    def _barra_filtros(self):
        self.selector_periodo = ft.SegmentedButton(
            selected=[config.PERIODOS_HISTORIAL[0][0]],
            on_change=self._al_cambiar_filtro,
            segments=[ft.Segment(value=clave, label=texto) for clave, texto, _ in config.PERIODOS_HISTORIAL],
        )
        # Filtro por vaca: sus opciones salen del rebaño y de los ordeños guardados
        # (una vaca que salió del rebaño sigue apareciendo por sus ordeños)
        self.selector_vaca = ft.Dropdown(
            label="Vaca", value=TODOS, width=200, dense=True,
            options=[ft.DropdownOption(key=TODOS, text="Todas")],
            on_select=self._al_cambiar_filtro,
        )
        self._opciones_vaca = None
        self.selector_origen = ft.Dropdown(
            label="Origen", value=TODOS, width=180, dense=True,
            options=[ft.DropdownOption(key=TODOS, text="Todos")] +
                    [ft.DropdownOption(key=k, text=t) for k, t in config.NOMBRE_ORIGEN.items()],
            on_select=self._al_cambiar_filtro,
        )
        self.boton_exportar = ft.Button(
            content="Exportar CSV", icon=ft.Icons.DOWNLOAD,
            tooltip="Guarda lo que se ve en la tabla en un archivo para Excel",
            on_click=self._al_exportar,
        )
        # Sin hijos con expand=True: dentro de un Row(wrap=True) darían error
        return ft.Row(wrap=True, spacing=12, run_spacing=12,
                      vertical_alignment=ft.CrossAxisAlignment.CENTER,
                      controls=[self.selector_periodo, self.selector_vaca, self.selector_origen,
                                self.boton_exportar])

    def _tarjetas_resumen(self):
        col = {"xs": 12, "md": 4}
        self.tarjeta_ordenos = TarjetaDato("Ordeños", ft.Icons.FORMAT_LIST_NUMBERED, "", config.AZUL, col)
        self.tarjeta_litros = TarjetaDato("Litros en total", ft.Icons.LOCAL_DRINK, "L", config.AZUL, col)
        self.tarjeta_promedio = TarjetaDato("Promedio por día", ft.Icons.EQUALIZER, "L", config.TEXTO_SEC, col)
        return ft.ResponsiveRow(spacing=16, run_spacing=16, controls=[
            self.tarjeta_ordenos.control, self.tarjeta_litros.control, self.tarjeta_promedio.control,
        ])

    def _tarjeta_grafica(self):
        self.grafica_dias = GraficaBarras(color=config.AZUL, unidad="L")
        self.texto_grafica = ft.Text("", size=12, color=config.TEXTO_SEC)
        return self.tarjeta(ft.Column(spacing=12, controls=[
            self.titulo_tarjeta(f"Litros por día (últimos {config.DIAS_EN_GRAFICA} días)",
                                ft.Icons.BAR_CHART, config.AZUL),
            self.grafica_dias.control,
            self.texto_grafica,
        ]))

    def _tarjeta_tabla(self):
        estilo_encabezado = ft.TextStyle(size=12, weight=ft.FontWeight.W_600, color=config.TEXTO_SEC)
        self.tabla = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("#")),
                ft.DataColumn(ft.Text("Fecha")),
                ft.DataColumn(ft.Text("Hora")),
                ft.DataColumn(ft.Text("Vaca")),
                ft.DataColumn(ft.Text("Litros"), numeric=True),
                ft.DataColumn(ft.Text("Kg"), numeric=True),
                ft.DataColumn(ft.Text("Origen")),
            ],
            rows=[],
            heading_text_style=estilo_encabezado,
            data_text_style=ft.TextStyle(size=13, color=config.TEXTO),
            heading_row_color=config.PANEL_2,
            heading_row_height=40,
            data_row_min_height=40,
            data_row_max_height=44,
            column_spacing=32,
            horizontal_lines=ft.BorderSide(1, config.BORDE),
            border_radius=10,
        )
        self.texto_conteo = ft.Text("", size=12, color=config.TEXTO_SEC)
        self.texto_vacio = ft.Text("No hay ordeños con ese filtro.", color=config.TEXTO_SEC, visible=False)
        return self.tarjeta(ft.Column(spacing=12, controls=[
            self.titulo_tarjeta("Ordeños registrados", ft.Icons.TABLE_ROWS, config.AZUL),
            self.texto_conteo,
            # Scroll horizontal: en celular la tabla es más ancha que la pantalla
            ft.Row(scroll=ft.ScrollMode.AUTO, controls=[self.tabla]),
            self.texto_vacio,
        ]))

    # =============================================================
    # Eventos de los controles
    # =============================================================
    def _al_cambiar_filtro(self, e):
        self._firma = None                 # Obliga a reconstruir
        if self._datos:
            self.actualizar(self._datos)

    def _al_cambiar_pestana(self, e):
        """Muestra una pestaña y oculta la otra. El filtro de origen es solo de ordeños."""
        en_celos = self._pestana() == CELOS
        self.panel_ordenos.visible = not en_celos
        self.panel_celos.control.visible = en_celos
        self.selector_origen.visible = not en_celos
        self._al_cambiar_filtro(e)

    def _pestana(self):
        seleccion = self.selector_pestana.selected
        return seleccion[0] if seleccion else ORDENOS

    def _al_exportar(self, e):
        """Evento on_click: exporta exactamente lo que se ve en la pestaña actual."""
        if self._pestana() == CELOS:
            filas, que, funcion = self._episodios, "episodios", exportar_csv_celos
        else:
            filas, que, funcion = self._filtrados, "ordeños", exportar_csv
        if not filas:
            self.notificar(f"No hay {que} para exportar con ese filtro", False)
            return
        try:
            ruta = funcion(filas)
        except OSError as error:
            self.notificar(f"No se pudo guardar el archivo: {error}", False)
            return
        nombre = os.path.join(config.CARPETA_EXPORTES, os.path.basename(ruta))
        self.notificar(f"{len(filas)} {que} exportados a {nombre}")

    # =============================================================
    # Actualización periódica
    # =============================================================
    def actualizar(self, d):
        self._datos = d
        registros, episodios = d["registros"], d["episodios"]
        pestana, periodo = self._pestana(), self._valor_periodo()
        self._actualizar_opciones_vaca(d)
        vaca = self.selector_vaca.value or TODOS
        origen = self.selector_origen.value or TODOS
        ultimo = registros[-1]["ordeno"] if registros else None
        # Los episodios en curso cambian (duración, razón máxima, respuesta): se
        # resumen en la firma. Son pocos, así que la tupla es pequeña.
        firma_celos = tuple((e["vaca"], e["fin"] is None, e["estado_max"], e["respuesta"],
                             round(e["razon_max"], 1), int(e["duracion_s"] // 60)) for e in episodios)
        # La fecha de hoy entra en la firma: a medianoche cambian los días de la gráfica
        firma = (pestana, periodo, vaca, origen, len(registros), ultimo, firma_celos,
                 datetime.now().date())
        if firma == self._firma:
            return                         # Nada nuevo: no se reconstruye
        self._firma = firma

        desde = self._inicio_periodo(periodo)
        if vaca != TODOS:
            registros = [r for r in registros if r["vaca"] == vaca]
        self._episodios = [e for e in episodios
                           if (vaca == TODOS or e["vaca"] == vaca)
                           and (desde is None or e["inicio"] >= desde)]
        if pestana == CELOS:
            # En la gráfica: la vaca filtrada, o todas las del rebaño y las del historial
            nombres = dict(self._opciones_vaca)
            if vaca != TODOS:
                nombres = {vaca: nombres.get(vaca, vaca)}
            self.panel_celos.actualizar(self._episodios, nombres, len(episodios))
            return

        por_origen = [r for r in registros if origen == TODOS or r["origen"] == origen]
        self._filtrados = [r for r in por_origen if desde is None or r["fecha"] >= desde]
        self._actualizar_resumen(self._filtrados)
        self._actualizar_grafica(por_origen)
        self._actualizar_tabla(self._filtrados, len(d["registros"]))

    def _actualizar_opciones_vaca(self, d):
        """Las opciones del filtro solo se rehacen si cambia la lista de vacas."""
        vacas = {r["vaca"]: r["nombre_vaca"] for r in d["registros"] + d["episodios"]}
        vacas.update({v["id"]: v["nombre"] for v in d["vacas"]})
        opciones = tuple(sorted(vacas.items()))
        if opciones == self._opciones_vaca:
            return
        self._opciones_vaca = opciones
        self.selector_vaca.options = [ft.DropdownOption(key=TODOS, text="Todas")] + [
            ft.DropdownOption(key=i, text=f"{nombre} ({i})") for i, nombre in opciones]
        if self.selector_vaca.value not in dict(opciones) and self.selector_vaca.value != TODOS:
            self.selector_vaca.value = TODOS

    def _valor_periodo(self):
        seleccion = self.selector_periodo.selected
        return seleccion[0] if seleccion else config.PERIODOS_HISTORIAL[0][0]

    @staticmethod
    def _inicio_periodo(periodo):
        """Fecha desde la que se cuenta el periodo (None = todo el historial).
        "7 días" incluye hoy y los 6 días anteriores completos."""
        dias = next(d for clave, _, d in config.PERIODOS_HISTORIAL if clave == periodo)
        if dias is None:
            return None
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        return hoy - timedelta(days=dias - 1)

    def _actualizar_resumen(self, filtrados):
        litros = sum(r["litros"] for r in filtrados)
        dias_con_ordeno = len({r["fecha"].date() for r in filtrados})
        self.tarjeta_ordenos.actualizar(str(len(filtrados)), "En el periodo elegido")
        self.tarjeta_litros.actualizar(f"{litros:.2f}", f"{litros * config.DENSIDAD_LECHE:.1f} kg")
        if dias_con_ordeno:
            self.tarjeta_promedio.actualizar(f"{litros / dias_con_ordeno:.2f}",
                                             f"En {dias_con_ordeno} días con ordeños")
        else:
            self.tarjeta_promedio.actualizar("--", "Sin ordeños en el periodo")

    def _actualizar_grafica(self, registros):
        """Suma los litros de cada uno de los últimos días (hoy es la última barra)."""
        hoy = datetime.now().date()
        dias = [hoy - timedelta(days=n) for n in range(config.DIAS_EN_GRAFICA - 1, -1, -1)]
        litros = {dia: 0.0 for dia in dias}
        for r in registros:
            if r["fecha"].date() in litros:
                litros[r["fecha"].date()] += r["litros"]
        etiquetas = ["Hoy" if dia == hoy else f"{DIAS_SEMANA[dia.weekday()]}\n{dia:%d/%m}" for dia in dias]
        valores = [round(litros[dia], 2) for dia in dias]
        self.grafica_dias.actualizar(etiquetas, valores, destacado=len(dias) - 1)
        con_datos = [v for v in valores if v > 0]
        if con_datos:
            self.texto_grafica.value = (f"Total {sum(valores):.1f} L · máximo {max(valores):.1f} L "
                                        f"· mínimo {min(con_datos):.1f} L (días con ordeños)")
        else:
            self.texto_grafica.value = "No hay ordeños en estos días."

    def _actualizar_tabla(self, filtrados, total):
        visibles = list(reversed(filtrados))[:config.FILAS_HISTORIAL]   # Más recientes primero
        self.tabla.rows = [self._fila_tabla(r) for r in visibles]
        self.tabla.visible = bool(visibles)
        self.texto_vacio.visible = not visibles
        texto = f"{len(filtrados)} de {total} ordeños"
        if len(filtrados) > len(visibles):
            texto += f" (se muestran los {len(visibles)} más recientes)"
        self.texto_conteo.value = texto

    # =============================================================
    # Filas
    # =============================================================
    def _fila_tabla(self, r):
        color = COLOR_ORIGEN.get(r["origen"], config.TEXTO_SEC)
        origen = ft.Row(tight=True, spacing=6, controls=[
            ft.Container(width=8, height=8, border_radius=4, bgcolor=color),
            ft.Text(config.NOMBRE_ORIGEN.get(r["origen"], r["origen"]), size=13),
        ])
        return ft.DataRow(cells=[
            ft.DataCell(ft.Text(str(r["ordeno"]), color=config.AZUL, weight=ft.FontWeight.BOLD)),
            ft.DataCell(ft.Text(f"{DIAS_SEMANA[r['fecha'].weekday()]} {r['fecha']:%d/%m/%Y}")),
            ft.DataCell(ft.Text(f"{r['fecha']:%H:%M}")),
            ft.DataCell(ft.Text(r["nombre_vaca"])),
            ft.DataCell(ft.Text(f"{r['litros']:.2f}", weight=ft.FontWeight.W_600)),
            ft.DataCell(ft.Text(f"{r['kg']:.2f}", color=config.TEXTO_SEC)),
            ft.DataCell(origen),
        ])
