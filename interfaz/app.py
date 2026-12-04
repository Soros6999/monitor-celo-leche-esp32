# app.py
# Clase principal de la aplicación: configura la ventana, recibe la fuente de
# datos (simulador o ESP32), crea las pantallas, maneja la navegación y
# ejecuta la actualización periódica.
#
# Diseño adaptable:
#   - Pantalla ancha (computador): menú lateral (NavigationRail).
#   - Pantalla angosta (celular):  barra inferior (NavigationBar).

import asyncio
import traceback

import flet as ft
import config
from modelo.simulador import SimuladorSistema
from componentes.barra_estado import BarraEstado
from componentes.alarma import BannerAlarma
from componentes.escenario import FranjaEscenario
from vistas.rebano import VistaRebano
from vistas.vaca import VistaVaca
from vistas.leche import VistaLeche
from vistas.control import VistaControl
from vistas.historial import VistaHistorial
from vistas.eventos import VistaEventos


class AplicacionMonitor:

    # Secciones del menú: (texto, ícono normal, ícono seleccionado)
    SECCIONES = [
        ("Rebaño", ft.Icons.HOLIDAY_VILLAGE_OUTLINED, ft.Icons.HOLIDAY_VILLAGE),
        ("Vaca", ft.Icons.SENSORS_OUTLINED, ft.Icons.SENSORS),
        ("Leche", ft.Icons.WATER_DROP_OUTLINED, ft.Icons.WATER_DROP),
        ("Historial", ft.Icons.TABLE_CHART_OUTLINED, ft.Icons.TABLE_CHART),
        ("Eventos", ft.Icons.NOTIFICATIONS_OUTLINED, ft.Icons.NOTIFICATIONS),
        ("Control", ft.Icons.TUNE_OUTLINED, ft.Icons.TUNE),
    ]

    def __init__(self, page: ft.Page, fuente=None):
        self.page = page
        self.indice = 0          # Sección seleccionada
        self.modo_movil = None   # Se decide según el ancho de la ventana
        self.vaca_en_dialogo = None   # Vaca cuya alerta se está mostrando

        self.configurar_ventana(page)

        # Fuente de datos: SimuladorSistema o SistemaMQTT (la elige main.py).
        # Se sigue llamando "simulador" porque SistemaMQTT ES un simulador
        # (herencia) en el que la vaca 01 y la balanza son reales.
        self.simulador = fuente or SimuladorSistema()

        # Una instancia de cada pantalla (todas heredan de VistaBase)
        # (en el mismo orden que SECCIONES)
        self.vistas = [
            VistaRebano(self.simulador, al_cambiar=self._refrescar, notificar=self.notificar,
                        al_ver_vaca=self._ver_vaca),
            VistaVaca(al_elegir_vaca=self._elegir_vaca),
            VistaLeche(),
            VistaHistorial(notificar=self.notificar),
            VistaEventos(),
            VistaControl(self.simulador, al_cambiar=self._refrescar, notificar=self.notificar),
        ]

        # Partes comunes a todas las pantallas
        self.barra_estado = BarraEstado(
            al_ver_origen=self._mostrar_origen_datos,
            al_cambiar_conexion=self._alternar_conexion,
            al_elegir_vaca=self._elegir_vaca,
        )
        self.banner_alarma = BannerAlarma(al_silenciar=self._silenciar_buzzer)
        self.franja_escenario = FranjaEscenario()
        self.contenedor_vista = ft.Container(expand=True, content=self.vistas[self.indice].control)
        self.area_principal = ft.Container(
            expand=True,
            padding=24,
            content=ft.Column(
                expand=True, spacing=16,
                controls=[self.barra_estado.control, self.banner_alarma.control,
                          self.franja_escenario.control, self.contenedor_vista],
            ),
        )

        self.menu_lateral = self._crear_menu_lateral()
        self.barra_inferior = self._crear_barra_inferior()

        # Evento: cuando cambia el tamaño de la ventana, se reorganiza
        self.page.on_resize = self._al_cambiar_tamano
        self._organizar()

        # Primera actualización y arranque del ciclo periódico
        self._refrescar()
        self.page.run_task(self._ciclo_actualizacion)

    # ---------- Configuración ----------
    @staticmethod
    def configurar_ventana(page):
        """Estática: main.py la usa también para la pantalla de inicio."""
        page.title = f"{config.TITULO_APP} · {config.SUBTITULO_APP}"
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = config.FONDO
        page.padding = 0
        page.theme = ft.Theme(color_scheme_seed=config.ACENTO)
        page.dark_theme = ft.Theme(color_scheme_seed=config.ACENTO)
        # Tamaño de la ventana (solo aplica en escritorio)
        page.window.width = config.ANCHO_VENTANA
        page.window.height = config.ALTO_VENTANA
        page.window.min_width = config.ANCHO_MINIMO
        page.window.min_height = config.ALTO_MINIMO

    # ---------- Actualización periódica ----------
    async def _ciclo_actualizacion(self):
        """Cada PERIODO_ACTUALIZACION_S segundos: avanza la simulación y
        refresca la pantalla. Es el equivalente al after() de Tkinter."""
        while True:
            await asyncio.sleep(config.PERIODO_ACTUALIZACION_S)
            try:
                self.simulador.avanzar(config.PERIODO_ACTUALIZACION_S)
                self._refrescar()
            except Exception:
                # Un error en una actualización no debe detener la aplicación
                traceback.print_exc()

    def _refrescar(self):
        # Avisos que llegan sin que el usuario haga nada (p. ej. la respuesta
        # de la ESP32 a un comando): se muestran una sola vez
        for texto, ok in self.simulador.tomar_avisos():
            self.notificar(texto, ok)
        datos = self.simulador.estado()
        self.barra_estado.actualizar(datos)
        self.banner_alarma.actualizar(datos)
        self.franja_escenario.actualizar(datos["escenario"])
        # Polimorfismo: cada vista sabe cómo actualizarse con los mismos datos
        self.vistas[self.indice].actualizar(datos)
        self._revisar_alarma_nueva(datos)
        self.page.update()

    def _revisar_alarma_nueva(self, datos):
        """Muestra una ventana emergente cuando EMPIEZA un posible celo.

        El modelo marca la vaca con alerta_pendiente; si hay varias, se muestran
        una por una: la siguiente aparece cuando el ganadero responde la anterior.
        """
        pendiente = datos["alerta_pendiente"]
        if pendiente and self.vaca_en_dialogo is None:
            self.vaca_en_dialogo = pendiente["id"]
            self._mostrar_dialogo_celo(pendiente)

    def _mostrar_dialogo_celo(self, vaca):
        dialogo = ft.AlertDialog(
            modal=True,
            icon=ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=config.ROJO, size=40),
            title=ft.Text(f"Posible celo: {vaca['etiqueta']}"),
            content=ft.Container(width=460, content=ft.Column(tight=True, spacing=12, controls=[
                ft.Text(f"{vaca['nombre']} se mueve {vaca['razon']:.1f} veces más de lo normal "
                        f"(umbral {vaca['umbral_celo']:.2f})."),
                ft.Text("Es una alerta, no un diagnóstico. Después de observar al animal, "
                        "registre lo que encontró.", color=config.TEXTO_SEC),
            ])),
            actions=[
                ft.TextButton("Silenciar y revisar luego", on_click=self._silenciar_desde_dialogo),
                ft.OutlinedButton(content="Falsa alarma", on_click=lambda e: self._responder_alerta("falsa")),
                ft.FilledButton(content="Confirmar celo", icon=ft.Icons.CHECK,
                                on_click=lambda e: self._responder_alerta("confirmar")),
            ],
        )
        self.page.show_dialog(dialogo)

    def _responder_alerta(self, respuesta):
        """El ganadero confirma o descarta la alerta: queda en los eventos."""
        self.page.pop_dialog()
        self.simulador.responder_alerta(respuesta, self.vaca_en_dialogo)
        self.vaca_en_dialogo = None
        self.notificar("Celo confirmado y registrado" if respuesta == "confirmar"
                       else "Registrado como falsa alarma")
        self._refrescar()

    # ---------- Acciones de la barra superior (eventos on_click) ----------
    def _mostrar_origen_datos(self, e):
        if self.simulador.ORIGEN == config.ORIGEN_ESP32:
            titulo, icono, color, texto = "Datos de la ESP32 (Wokwi)", ft.Icons.SENSORS, config.ACENTO, \
                self._texto_conexion_esp32()
        else:
            titulo, icono, color = "Modo demostración", ft.Icons.SCIENCE, config.MORADO
            texto = ("Todo el rebaño es simulado: no se necesita internet ni Wokwi.\n\n"
                     "SimuladorSistema aplica la misma lógica del firmware (línea base, razón, "
                     "estabilidad de la balanza) y produce los mismos mensajes JSON en los "
                     "mismos tópicos MQTT.\n\n"
                     "Para usar la ESP32 de Wokwi, cierre la aplicación y elija "
                     "«Collar y balanza (ESP32)» al abrirla.")
        self.page.show_dialog(ft.AlertDialog(
            icon=ft.Icon(icono, color=color, size=36),
            title=ft.Text(titulo),
            content=ft.Container(width=480, content=ft.Text(texto, selectable=True)),
            actions=[ft.Button(content="Entendido", on_click=lambda ev: self.page.pop_dialog())],
        ))

    def _texto_conexion_esp32(self):
        d = self.simulador.estado()
        broker = d["broker"]
        return (
            f"Broker MQTT: {broker['servidor']}:{broker['puerto']} — "
            f"{'conectado' if broker['conectado'] else 'sin conexión (reintentando)'}\n"
            f"ESP32: {'conectada' if d['conectado'] else 'desconectada'}\n"
            f"ID de esta interfaz: {broker['cliente_id']}\n\n"
            "La vaca 01 y la balanza vienen de la ESP32 de Wokwi; las demás vacas tienen "
            "collar simulado.\n\n"
            "Si la ESP32 aparece desconectada: abra el proyecto en Wokwi, presione el botón verde «Start» "
            "y espere a que el monitor serial diga «MQTT: conectado» (unos 10 a 20 s)."
        )

    def _alternar_conexion(self, e):
        if self.simulador.ORIGEN == config.ORIGEN_ESP32:
            # Con la ESP32 real la conexión no se simula: se muestran sus detalles
            self._mostrar_origen_datos(e)
            return
        conectado = not self.simulador.conectado
        self.simulador.cambiar_conexion(conectado)
        self.notificar("Conexión restablecida" if conectado else
                       "Conexión perdida: los datos se siguen midiendo pero no se envían", conectado)
        self._refrescar()

    def _elegir_vaca(self, identificador):
        """Selector de la barra: cambia la vaca que muestran Vaca y Control."""
        self.simulador.seleccionar_vaca(identificador)
        self._refrescar()

    # ---------- Acciones comunes ----------
    def _silenciar_buzzer(self, e=None):
        ok, texto = self.simulador.ejecutar_comando(config.TOPICO_CMD_BUZZER, "silenciar")
        self.notificar(texto, ok)
        self._refrescar()

    def _silenciar_desde_dialogo(self, e):
        """«Silenciar y revisar luego»: calla el buzzer de esa vaca sin responder."""
        self.page.pop_dialog()
        self.simulador.posponer_alerta(self.vaca_en_dialogo)
        self.vaca_en_dialogo = None
        self.notificar("Buzzer silenciado: revise la vaca cuando pueda")
        self._refrescar()

    def notificar(self, texto, ok=True):
        """Mensaje breve en la parte inferior (SnackBar)."""
        self.page.show_dialog(ft.SnackBar(
            content=ft.Text(texto, color=config.BLANCO),
            bgcolor=config.VERDE if ok else config.ROJO,
            duration=3000,
        ))

    # ---------- Navegación ----------
    def _crear_menu_lateral(self):
        marca = ft.Container(
            padding=ft.Padding.only(top=8, bottom=16),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
                controls=[
                    ft.Icon(ft.Icons.AGRICULTURE, color=config.ACENTO, size=40),
                    ft.Text(config.TITULO_APP, size=22, weight=ft.FontWeight.BOLD,
                            color=config.TEXTO, text_align=ft.TextAlign.CENTER),
                    ft.Text(config.SUBTITULO_APP, size=11, color=config.TEXTO_SEC),
                ],
            ),
        )
        return ft.NavigationRail(
            selected_index=self.indice,
            extended=True,
            min_extended_width=220,
            bgcolor=config.PANEL,
            indicator_color=config.PANEL_2,
            leading=marca,
            on_change=self._al_cambiar_seccion,
            destinations=[
                ft.NavigationRailDestination(icon=icono, selected_icon=icono_sel, label=texto)
                for texto, icono, icono_sel in self.SECCIONES
            ],
        )

    def _crear_barra_inferior(self):
        return ft.NavigationBar(
            selected_index=self.indice,
            bgcolor=config.PANEL,
            indicator_color=config.PANEL_2,
            on_change=self._al_cambiar_seccion,
            destinations=[
                ft.NavigationBarDestination(icon=icono, selected_icon=icono_sel, label=texto)
                for texto, icono, icono_sel in self.SECCIONES
            ],
        )

    def _al_cambiar_seccion(self, e):
        """Evento on_change del menú: muestra la pantalla elegida."""
        self._ir_a_seccion(e.control.selected_index)

    def _ver_vaca(self, identificador):
        """Botón «Ver detalle» de una vaca en Rebaño: la selecciona y abre la pantalla Vaca."""
        self.simulador.seleccionar_vaca(identificador)
        nombres = [texto for texto, _, _ in self.SECCIONES]
        self._ir_a_seccion(nombres.index("Vaca"))

    def _ir_a_seccion(self, indice):
        self.indice = indice
        # Mantener sincronizados los dos menús
        self.menu_lateral.selected_index = self.indice
        self.barra_inferior.selected_index = self.indice
        self.contenedor_vista.content = self.vistas[self.indice].control
        self._refrescar()   # La pantalla nueva aparece ya con datos

    # ---------- Diseño adaptable ----------
    def _al_cambiar_tamano(self, e):
        self._organizar()

    def _organizar(self):
        """Elige menú lateral o barra inferior según el ancho disponible."""
        ancho = self.page.width or config.ANCHO_VENTANA
        movil = ancho < config.ANCHO_MODO_MOVIL
        if movil == self.modo_movil:
            return                       # No cambió nada
        self.modo_movil = movil

        self.page.controls.clear()
        if movil:
            self.area_principal.padding = 14
            self.page.navigation_bar = self.barra_inferior
            self.page.add(self.area_principal)
        else:
            self.area_principal.padding = 24
            self.page.navigation_bar = None
            self.page.add(
                ft.Row(
                    expand=True,
                    spacing=0,
                    controls=[self.menu_lateral, self.area_principal],
                )
            )
        self.page.update()
