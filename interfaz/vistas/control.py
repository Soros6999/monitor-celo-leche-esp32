# vistas/control.py
# Pantalla de Control. Tiene dos partes bien separadas:
#
#   1. SIMULACIÓN: reemplaza a los sensores de las vacas simuladas.
#      Comportamiento de la vaca, escenario de demostración, reloj y balde.
#      Si la vaca seleccionada es la ESP32 (modo ESP32), en vez de esos
#      controles se explica cómo moverla en Wokwi: sus sensores están allá.
#   2. COMANDOS A LA ESP32: los comandos MQTT del firmware (el de registrar
#      el ordeño es el botón de la balanza).
#      Cada campo de texto se VALIDA antes de enviar.
#
# Eventos usados:
#   on_click   -> botones (equivale al command de Tkinter)
#   on_change  -> se ejecuta en cada tecla o movimiento (equivale a bind)
#   on_submit  -> al presionar Enter en un campo (equivale a bind('<Return>'))
#   on_select  -> al elegir una opción de la lista desplegable

import flet as ft
import config
from vistas.base import VistaBase
from componentes.escenario import LineaTiempoEscenario
from validacion import validar_decimal


class VistaControl(VistaBase):

    def __init__(self, simulador, al_cambiar, notificar):
        # Se guardan ANTES de super().__init__, porque construir() los usa
        self.simulador = simulador
        self.id_vaca = None                # Vaca seleccionada (los comandos de umbral van a su tópico)
        self.al_cambiar = al_cambiar       # Refresca la aplicación
        self.notificar = notificar         # Muestra un mensaje (SnackBar)
        super().__init__(
            titulo="Control",
            subtitulo="Simulación de los sensores y comandos para la ESP32",
            icono=ft.Icons.TUNE,
        )

    # =============================================================
    # Construcción
    # =============================================================
    def construir(self):
        # El título y el subtítulo de la simulación cambian según el modo
        encabezado_simulacion, self.titulo_simulacion, self.subtitulo_simulacion = self._encabezado_seccion(
            "Modo demostración", "", ft.Icons.SCIENCE, config.MORADO)
        encabezado_comandos, _, _ = self._encabezado_seccion(
            "Comandos a la ESP32", "Se envían por MQTT; los mismos que recibe el firmware",
            ft.Icons.SETTINGS_REMOTE, config.ACENTO)
        return [
            encabezado_simulacion,
            ft.ResponsiveRow(spacing=16, run_spacing=16, controls=[
                self._tarjeta_vaca(), self._tarjeta_balanza(),
            ]),
            encabezado_comandos,
            ft.ResponsiveRow(spacing=16, run_spacing=16, controls=[
                self._comando_umbral(), self._comando_calibrar(), self._comando_intervalo(),
                self._comando_tara(), self._comando_buzzer(),
            ]),
        ]

    @staticmethod
    def _encabezado_seccion(titulo, subtitulo, icono, color):
        """Devuelve (fila, texto del título, texto del subtítulo): los textos se
        entregan aparte para poder cambiarlos sin buscarlos dentro de la fila."""
        texto_titulo = ft.Text(titulo, size=18, weight=ft.FontWeight.BOLD, color=config.TEXTO)
        texto_subtitulo = ft.Text(subtitulo, size=12, color=config.TEXTO_SEC)
        fila = ft.Row(spacing=10, controls=[
            ft.Icon(icono, color=color, size=22),
            ft.Column(spacing=0, expand=True, controls=[texto_titulo, texto_subtitulo]),
        ])
        return fila, texto_titulo, texto_subtitulo

    def _aviso_wokwi(self, pasos):
        """Recuadro con los pasos para manejar en Wokwi un sensor de la ESP32."""
        return ft.Container(
            visible=False, padding=14, border_radius=10, bgcolor=config.PANEL_2,
            border=ft.Border.all(1, config.ACENTO),
            content=ft.Column(spacing=6, controls=[
                ft.Row(spacing=8, controls=[
                    ft.Icon(ft.Icons.SENSORS, size=18, color=config.ACENTO),
                    ft.Text("Este sensor está en la ESP32 (Wokwi)", size=13,
                            weight=ft.FontWeight.W_600, color=config.TEXTO, expand=True),
                ]),
                *[ft.Text(f"{i}. {paso}", size=12, color=config.TEXTO_SEC)
                  for i, paso in enumerate(pasos, start=1)],
            ]),
        )

    def _subtitulo(self, texto):
        return ft.Text(texto, size=13, weight=ft.FontWeight.W_600, color=config.TEXTO_SEC)

    # ---------- Simulación: la vaca ----------
    def _tarjeta_vaca(self):
        self.selector_modo = ft.SegmentedButton(
            selected=[config.MODO_MANUAL],
            on_change=self._al_cambiar_modo,
            segments=[
                ft.Segment(value=config.MODO_MANUAL, label="Manual", icon=ft.Icons.PAN_TOOL_ALT),
                ft.Segment(value=config.MODO_ESCENARIO, label="Escenario de demostración",
                           icon=ft.Icons.SMART_DISPLAY),
            ],
        )

        # Panel manual
        self.selector_comportamiento = ft.SegmentedButton(
            selected=["reposo"],
            allow_empty_selection=True,     # Vacío = movimiento personalizado
            on_change=self._al_elegir_comportamiento,
            segments=[
                ft.Segment(value="reposo", label=config.COMPORTAMIENTOS["reposo"][0], icon=ft.Icons.GRASS),
                ft.Segment(value="inquieta", label=config.COMPORTAMIENTOS["inquieta"][0], icon=ft.Icons.DIRECTIONS_WALK),
                ft.Segment(value="celo", label=config.COMPORTAMIENTOS["celo"][0], icon=ft.Icons.DIRECTIONS_RUN),
            ],
        )
        self.texto_comportamiento = ft.Text("", size=12, color=config.TEXTO_SEC)
        self.deslizador_movimiento = ft.Slider(
            min=0, max=config.MOVIMIENTO_MAXIMO, divisions=60,
            value=config.COMPORTAMIENTOS["reposo"][1], label="{value} g",
            active_color=config.ACENTO,
            on_change_end=self._al_mover_deslizador,
        )
        self.panel_manual = ft.Column(spacing=8, controls=[
            self._subtitulo("Comportamiento de la vaca"),
            self.selector_comportamiento,
            self.texto_comportamiento,
            self._subtitulo("Ajuste fino del movimiento"),
            self.deslizador_movimiento,
            ft.Row(spacing=6, controls=[
                ft.Icon(ft.Icons.INFO_OUTLINE, size=14, color=config.TEXTO_SEC),
                ft.Text(f"El estado se evalúa al cerrar cada ventana de {config.VENTANA_ACTIVIDAD_S} s: "
                        "un cambio se ve en la siguiente evaluación.",
                        size=12, color=config.TEXTO_SEC, expand=True),
            ]),
        ])

        # Realismo: picos espontáneos (sirven en los dos modos)
        self.interruptor_espontaneos = ft.Switch(
            label="Movimientos espontáneos (sustos, empujones)", value=False,
            on_change=self._al_cambiar_espontaneos,
        )
        self.boton_susto = ft.OutlinedButton(content="Provocar un susto ahora", icon=ft.Icons.BOLT,
                                             on_click=self._provocar_susto)
        self.panel_realismo = ft.Column(spacing=8, controls=[
            self._subtitulo("Realismo"),
            self.interruptor_espontaneos,
            self.boton_susto,
            ft.Text(f"Un pico corto sube como mucho a amarillo: la ventana de {config.VENTANA_ACTIVIDAD_S} s lo promedia "
                    "y no da una falsa alarma de celo.", size=12, color=config.TEXTO_SEC),
        ])

        # Panel del escenario
        self.linea_tiempo = LineaTiempoEscenario()
        self.texto_vaca_escenario = ft.Text("", size=12, color=config.ACENTO)
        self.panel_escenario = ft.Column(visible=False, spacing=10, controls=[
            self._subtitulo("Avance del escenario"),
            self.texto_vaca_escenario,
            self.linea_tiempo.control,
            ft.Row(spacing=10, controls=[
                ft.OutlinedButton(content="Reiniciar escenario", icon=ft.Icons.REPLAY,
                                  on_click=self._reiniciar_escenario),
                ft.OutlinedButton(content="Detener", icon=ft.Icons.STOP, on_click=self._detener_escenario),
            ]),
        ])

        # Reloj de la simulación
        self.selector_reloj = ft.Dropdown(
            label="Reloj de la simulación",
            value="1",
            width=260,
            options=[ft.DropdownOption(key=str(v), text=f"×{v}" + (" (tiempo real)" if v == 1 else ""))
                     for v in config.VELOCIDADES],
            on_select=self._al_cambiar_reloj,
        )

        self.fila_reloj = ft.Row(wrap=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            self.selector_reloj,
            ft.Text("Acelera el tiempo, no el movimiento de la vaca.", size=12, color=config.TEXTO_SEC),
        ])
        self.aviso_vaca_wokwi = self._aviso_wokwi([
            "En Wokwi, haga clic sobre el sensor MPU6050 (el acelerómetro).",
            "Suba «Acceleration X»: con 0.26 g pasa a Actividad alta y con 0.5 g a Posible celo.",
            f"El estado cambia cuando la ESP32 cierra la ventana de {config.VENTANA_ACTIVIDAD_S} s; "
            "la gráfica de movimiento cambia cada segundo.",
            f"Al iniciar, deje el sensor quieto {config.SEGUNDOS_CALIBRACION} s: la ESP32 aprende lo normal.",
        ])
        self.separador_1 = ft.Divider(height=1, color=config.BORDE)
        self.separador_2 = ft.Divider(height=1, color=config.BORDE)
        self.texto_titulo_vaca = ft.Text("Vaca (collar con MPU6050)", size=15,
                                         weight=ft.FontWeight.W_600, color=config.TEXTO, expand=True)
        tarjeta = self.tarjeta(ft.Column(spacing=16, controls=[
            ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.SENSORS, size=18, color=config.ACENTO),
                                        self.texto_titulo_vaca]),
            self.aviso_vaca_wokwi,
            self.selector_modo,
            self.panel_manual,
            self.panel_escenario,
            self.separador_1,
            self.panel_realismo,
            self.separador_2,
            self.fila_reloj,
        ]))
        tarjeta.col = {"xs": 12, "lg": 7}
        return tarjeta

    # ---------- Simulación: la balanza ----------
    def _tarjeta_balanza(self):
        self.deslizador_carga = ft.Slider(
            min=0, max=config.CAPACIDAD_BALDE_KG, divisions=80, value=0,
            label="{value} kg", active_color=config.AZUL,
            on_change_end=self._al_mover_carga,
        )
        self.texto_lectura = ft.Text("", size=14, color=config.TEXTO)
        self.boton_ordeno = ft.FilledButton(
            content="Presionar el pulsador: registrar ordeño",
            icon=ft.Icons.TOUCH_APP,
            on_click=self._registrar_ordeno,
        )
        self.texto_estabilidad = ft.Text("", size=12, color=config.TEXTO_SEC)
        self.panel_carga = ft.Column(spacing=8, controls=[
            self._subtitulo("Leche que se vierte en el balde"),
            self.deslizador_carga,
        ])
        self.aviso_balanza_wokwi = self._aviso_wokwi([
            "En Wokwi, haga clic sobre la celda de carga (junto al HX711).",
            "Mueva el peso: es la leche del balde (por ejemplo, 8 kg ≈ 7.8 L).",
            "Espere a que diga «estable» y presione el pulsador de Wokwi o el botón de abajo.",
        ])
        tarjeta = self.tarjeta(ft.Column(spacing=14, controls=[
            self.titulo_tarjeta("Balanza (celda de carga + HX711)", ft.Icons.SCALE),
            self.aviso_balanza_wokwi,
            self.panel_carga,
            self.texto_lectura,
            self.texto_estabilidad,
            self.boton_ordeno,
            ft.Text("Solo se registra si el peso está estable, igual que en el firmware.",
                    size=12, color=config.TEXTO_SEC),
        ]))
        tarjeta.col = {"xs": 12, "lg": 5}
        return tarjeta

    # ---------- Comandos ----------
    def _tarjeta_comando(self, titulo, icono, topico, contenido, texto_topico=None):
        texto_topico = texto_topico or ft.Text(size=11, color=config.MORADO, selectable=True)
        texto_topico.value = self._texto_topico(topico)
        tarjeta = self.tarjeta(ft.Column(spacing=12, controls=[
            self.titulo_tarjeta(titulo, icono),
            *contenido,
            texto_topico,
        ]), padding=16)
        tarjeta.col = {"xs": 12, "md": 6, "xl": 4}
        return tarjeta

    @staticmethod
    def _texto_topico(topico):
        return f"Tópico: {topico.replace(config.PREFIJO + '/', '')}"

    def _comando_umbral(self):
        self.campo_umbral = ft.TextField(
            label="Umbral de celo",
            value=f"{config.UMBRAL_CELO:.2f}",
            suffix="× lo normal",
            helper=f"Mayor que {config.UMBRAL_ACTIVIDAD_ALTA} y hasta {config.UMBRAL_CELO_MAXIMO}",
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._validar_umbral,      # Valida mientras se escribe
            on_submit=self._enviar_umbral,       # Enter envía
            dense=True,
        )
        self.boton_umbral = ft.FilledButton(content="Enviar", icon=ft.Icons.SEND, on_click=self._enviar_umbral)
        # El umbral es de cada vaca: su tópico cambia con la vaca seleccionada
        self.texto_topico_umbral = ft.Text(size=11, color=config.MORADO, selectable=True)
        return self._tarjeta_comando("Umbral de celo", ft.Icons.FLAG, config.TOPICO_CFG_UMBRAL, [
            self.campo_umbral, self.boton_umbral,
        ], self.texto_topico_umbral)

    def _comando_calibrar(self):
        self.campo_peso = ft.TextField(
            label="Peso conocido sobre la balanza",
            value="",
            hint_text="Ej.: 10",
            suffix="kg",
            helper=f"Entre {config.PESO_CALIBRACION_MINIMO:g} y {config.PESO_CALIBRACION_MAXIMO:g} kg",
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._validar_peso,
            on_submit=self._enviar_calibracion,
            dense=True,
        )
        self.boton_calibrar = ft.FilledButton(content="Calibrar", icon=ft.Icons.TUNE,
                                              on_click=self._enviar_calibracion, disabled=True)
        return self._tarjeta_comando("Calibrar balanza", ft.Icons.SCALE, config.TOPICO_CMD_CALIBRAR, [
            self.campo_peso, self.boton_calibrar,
        ])

    def _comando_intervalo(self):
        self.selector_intervalo = ft.Dropdown(
            label="Enviar el peso cada",
            value=str(config.INTERVALO_PUBLICACION_MS),
            options=[ft.DropdownOption(key=str(ms), text=f"{ms / 1000:g} s")
                     for ms in config.INTERVALOS_PUBLICACION_MS],
            on_select=self._enviar_intervalo,
        )
        return self._tarjeta_comando("Intervalo de publicación", ft.Icons.TIMER,
                                     config.TOPICO_CFG_MUESTREO, [self.selector_intervalo])

    def _comando_tara(self):
        return self._tarjeta_comando("Tara", ft.Icons.EXPOSURE_ZERO, config.TOPICO_CMD_TARA, [
            ft.Text("Pone la balanza en cero. Hágalo con el balde vacío.", size=12, color=config.TEXTO_SEC),
            ft.OutlinedButton(content="Hacer tara", icon=ft.Icons.EXPOSURE_ZERO, on_click=self._enviar_tara),
        ])

    def _comando_buzzer(self):
        self.interruptor_buzzer = ft.Switch(label="Silenciar buzzer", value=False,
                                            on_change=self._enviar_buzzer)
        return self._tarjeta_comando("Alarma sonora", ft.Icons.VOLUME_UP, config.TOPICO_CMD_BUZZER, [
            ft.Text("Silencia la alarma del episodio actual. Vuelve a sonar en el siguiente.",
                    size=12, color=config.TEXTO_SEC),
            self.interruptor_buzzer,
        ])

    # =============================================================
    # Eventos de la simulación
    # =============================================================
    def _al_cambiar_modo(self, e):
        if e.control.selected[0] == config.MODO_ESCENARIO:
            self.simulador.iniciar_escenario()
            self.notificar("Escenario iniciado: siga la línea de tiempo")
        else:
            self.simulador.detener_escenario()
            self.notificar("Modo manual: la vaca queda en reposo")
        self.al_cambiar()

    def _al_elegir_comportamiento(self, e):
        clave = e.control.selected[0]
        self.simulador.fijar_comportamiento(clave)
        self.deslizador_movimiento.value = config.COMPORTAMIENTOS[clave][1]
        self.notificar(f"La vaca pasa a «{config.COMPORTAMIENTOS[clave][0]}». "
                       "El estado cambia en la próxima evaluación.")
        self.al_cambiar()

    def _al_mover_deslizador(self, e):
        self.simulador.fijar_movimiento(float(e.control.value))
        self.al_cambiar()

    def _al_cambiar_espontaneos(self, e):
        self.simulador.cambiar_espontaneos(e.control.value)
        self.notificar("Movimientos espontáneos activados" if e.control.value
                       else "Movimientos espontáneos desactivados")
        self.al_cambiar()

    def _provocar_susto(self, e):
        self.simulador.provocar_pico(config.DURACION_SUSTO_S, config.INTENSIDAD_SUSTO_G)
        self.simulador.registrar_evento(config.EVENTO_SISTEMA, "Simulación: la vaca se asusta y corre un momento")
        self.notificar("Susto provocado: observe la gráfica de movimiento instantáneo en la pantalla Vaca")
        self.al_cambiar()

    def _al_cambiar_reloj(self, e):
        self.simulador.cambiar_velocidad(int(e.control.value))
        self.notificar(f"Reloj de la simulación ×{e.control.value}")
        self.al_cambiar()

    def _reiniciar_escenario(self, e):
        self.simulador.iniciar_escenario()
        self.notificar("Escenario reiniciado desde la fase 1")
        self.al_cambiar()

    def _detener_escenario(self, e):
        self.simulador.detener_escenario()
        self.al_cambiar()

    def _al_mover_carga(self, e):
        self.simulador.fijar_carga(float(e.control.value))
        self.al_cambiar()

    def _registrar_ordeno(self, e):
        ok, texto = self.simulador.registrar_ordeno()
        self.notificar(texto, ok)
        self.al_cambiar()

    # =============================================================
    # Validación y envío de comandos
    # =============================================================
    def _validar_umbral(self, e=None):
        """Revisa el campo en cada tecla: muestra el error y habilita el botón."""
        valor, error = validar_decimal(self.campo_umbral.value, config.UMBRAL_ACTIVIDAD_ALTA,
                                       config.UMBRAL_CELO_MAXIMO, "El umbral", incluir_minimo=False,
                                       decimales=2)      # Se envía con 2 decimales
        self.campo_umbral.error = error
        self.boton_umbral.disabled = error is not None
        return valor

    def _enviar_umbral(self, e):
        valor = self._validar_umbral()
        if valor is None:
            self.notificar("Corrija el umbral antes de enviarlo", False)
            return
        self._enviar(config.topico_vaca(self.id_vaca, "config/umbral"), f"{valor:.2f}")

    def _validar_peso(self, e=None):
        valor, error = validar_decimal(self.campo_peso.value, config.PESO_CALIBRACION_MINIMO,
                                       config.PESO_CALIBRACION_MAXIMO, "El peso")
        self.campo_peso.error = error
        self.boton_calibrar.disabled = error is not None
        return valor

    def _enviar_calibracion(self, e):
        valor = self._validar_peso()
        if valor is None:
            self.notificar("Escriba un peso válido antes de calibrar", False)
            return
        self._enviar(config.TOPICO_CMD_CALIBRAR, f"{valor:g}")

    def _enviar_intervalo(self, e):
        self._enviar(config.TOPICO_CFG_MUESTREO, e.control.value)

    def _enviar_tara(self, e):
        self._enviar(config.TOPICO_CMD_TARA, "1")

    def _enviar_buzzer(self, e):
        self._enviar(config.TOPICO_CMD_BUZZER, "silenciar" if e.control.value else "activar")

    def _enviar(self, topico, mensaje):
        """Envía el comando a la fuente de datos: el simulador o la ESP32 por MQTT."""
        ok, texto = self.simulador.ejecutar_comando(topico, mensaje)
        self.notificar(texto, ok)
        self.al_cambiar()

    # =============================================================
    # Actualización periódica
    # =============================================================
    def _mostrar_segun_origen(self, esp32, remota):
        """Qué controles tienen sentido según de dónde vienen los datos.

        esp32:  la aplicación está en modo ESP32 (híbrido).
        remota: la vaca seleccionada ES la ESP32 (sus sensores están en Wokwi).
        """
        if esp32:
            self.titulo_simulacion.value = "Collares simulados (demostración)"
            self.subtitulo_simulacion.value = ("Para las vacas sin ESP32. La vaca 01 y la balanza "
                                               "se manejan en Wokwi")
        else:
            self.titulo_simulacion.value = "Modo demostración"
            self.subtitulo_simulacion.value = ("Reemplaza a los sensores: usted decide cómo se mueve "
                                               "la vaca y cuánta leche cae al balde")
        self.aviso_vaca_wokwi.visible = remota
        self.selector_modo.visible = not esp32          # El escenario es solo de Simulación
        self.panel_realismo.visible = not remota
        self.separador_1.visible = not remota
        self.separador_2.visible = not esp32
        self.fila_reloj.visible = not esp32             # La ESP32 corre en tiempo real
        self.aviso_balanza_wokwi.visible = esp32
        self.panel_carga.visible = not esp32

    def actualizar(self, d):
        vaca = d["vaca"]
        esp32 = d["origen"] == config.ORIGEN_ESP32
        self._mostrar_segun_origen(esp32, vaca["remota"])
        collar = "ESP32 en Wokwi" if vaca["remota"] else "collar con MPU6050"
        self.texto_titulo_vaca.value = f"{vaca['etiqueta']} · {collar}"
        pulsador = "pulsador de la ESP32" if esp32 else "pulsador"
        self.boton_ordeno.content = f"Presionar el {pulsador}: ordeño de {vaca['nombre']}"
        if esp32 and not vaca["remota"]:
            # El umbral de un collar simulado no viaja a la ESP32: se aplica en la app
            self.texto_topico_umbral.value = "Collar simulado: el umbral se aplica dentro de la aplicación"
        else:
            self.texto_topico_umbral.value = self._texto_topico(config.topico_vaca(vaca["id"], "config/umbral"))
        if vaca["id"] != self.id_vaca:
            # Cambió la vaca: el campo muestra el umbral de ESA vaca
            self.id_vaca = vaca["id"]
            self.campo_umbral.value = f"{d['umbral_celo']:.2f}"
            self.campo_umbral.error = None
            self.boton_umbral.disabled = False
        if d["escenario"]:
            self.texto_vaca_escenario.value = f"Se aplica a {d['escenario']['vaca']}"

        escenario = d["modo"] == config.MODO_ESCENARIO
        # El escenario puede terminar solo: se sincroniza el selector
        self.selector_modo.selected = [d["modo"]]
        self.panel_manual.visible = not escenario and not vaca["remota"]
        self.panel_escenario.visible = escenario
        self.linea_tiempo.actualizar(d["escenario"])

        comportamiento = d["comportamiento"]
        if comportamiento in config.COMPORTAMIENTOS:
            self.selector_comportamiento.selected = [comportamiento]
            self.texto_comportamiento.value = config.COMPORTAMIENTOS[comportamiento][2]
        else:
            self.selector_comportamiento.selected = []
            self.texto_comportamiento.value = f"Movimiento personalizado: {d['movimiento_simulado']:.3f} g"
        self.selector_reloj.value = str(d["velocidad"])
        # Los deslizadores reflejan el valor actual (también cuando lo cambia el escenario)
        self.deslizador_movimiento.value = round(d["movimiento_simulado"], 3)
        self.deslizador_carga.value = round(d["carga_objetivo"], 2)
        self.deslizador_movimiento.disabled = escenario
        self.deslizador_carga.disabled = escenario

        estado = "estable" if d["estable"] else "en movimiento"
        kg = d["kg"] if abs(d["kg"]) >= 0.005 else 0.0     # Evita mostrar "-0.00"
        self.texto_lectura.value = f"Lectura: {kg:.2f} kg = {d['litros']:.2f} L"
        objetivo = "" if esp32 else f" · objetivo {d['carga_objetivo']:.1f} kg"
        self.texto_estabilidad.value = f"Peso {estado}{objetivo}"

        self.interruptor_buzzer.value = d["buzzer_silenciado"]
        self.interruptor_espontaneos.value = d["espontaneos"]
