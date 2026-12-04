# modelo/vaca.py
# Una vaca del rebaño con su collar.
#
# Antes el simulador tenía UNA sola vaca "metida" en sus atributos. Para poder
# manejar varias, todo lo que es de cada animal se movió a esta clase:
#   - su propio MonitorActividad (cada vaca aprende SU línea base),
#   - su comportamiento simulado y sus picos espontáneos,
#   - su alarma (buzzer silenciado, alerta pendiente),
#   - sus propios tópicos MQTT: utp_prog2_rt/celo/vaca02/...
#
# El simulador ahora guarda una LISTA de objetos Vaca (composición).

import math
import random

import config
from modelo.actividad import MonitorActividad


class Vaca:

    # ¿Sus datos vienen de un collar real (ESP32) por MQTT? Ver modelo/remotos.py
    remota = False

    def __init__(self, identificador, nombre, factor_individual=1.0):
        self.id = identificador            # "01", "02"... (va en los tópicos)
        self.nombre = nombre               # Nombre que le pone el ganadero
        # Cada vaca se mueve un poco distinto: su línea base también será distinta.
        # La detección no cambia porque se compara con SU propia línea base.
        self.factor = factor_individual
        self._fase_variacion = random.uniform(0, 2 * math.pi)

        self.monitor = MonitorActividad(
            config.VENTANA_ACTIVIDAD_S, config.VENTANAS_CALIBRACION,
            config.ALFA_LINEA_BASE, config.UMBRAL_ACTIVIDAD_ALTA,
            config.UMBRAL_CELO, config.LINEA_BASE_MINIMA, config.MARGEN_HISTERESIS,
        )

        # Comportamiento simulado
        self.comportamiento = "reposo"
        self.movimiento = config.COMPORTAMIENTOS["reposo"][1]   # g extra

        # Picos espontáneos (sustos)
        self._pico_restante = 0.0
        self._pico_intensidad = 0.0
        self.picos = 0

        # Alarma de esta vaca
        self.buzzer_silenciado = False
        self.alerta_pendiente = False      # Empezó un posible celo que nadie ha atendido

        self.movimientos = []              # Últimas muestras (gráfica de movimiento)

    @property
    def etiqueta(self):
        """Nombre e identificador, por ejemplo «Lola (02)»."""
        return f"{self.nombre} ({self.id})"

    def topico(self, sufijo):
        """Tópico MQTT propio de esta vaca, por ejemplo .../celo/vaca02/estado."""
        return config.topico_vaca(self.id, sufijo)

    # =============================================================
    # Simulación del collar
    # =============================================================
    def paso(self, dt, tiempo, espontaneos):
        """Un paso de 100 ms del collar: lee el acelerómetro y lo procesa.

        Devuelve (cerro_ventana, estado_anterior) para que el simulador
        publique y registre los eventos cuando se evalúa una ventana.
        """
        self._actualizar_picos(dt, espontaneos)
        ax, ay, az = self._leer_acelerometro(tiempo, espontaneos)
        self.monitor.agregar_muestra(ax, ay, az)
        self.movimientos.append(self.monitor.ultimo_movimiento)
        if len(self.movimientos) > config.MUESTRAS_EN_GRAFICA:
            self.movimientos.pop(0)

        estado_anterior = self.monitor.estado
        return self.monitor.avanzar(dt), estado_anterior

    def _leer_acelerometro(self, tiempo, espontaneos):
        """Gravedad (0, 0, 1 g) más un movimiento aleatorio de la intensidad actual.

        Al caminar, el collar se mueve sobre todo de arriba abajo; por eso el
        movimiento va casi vertical (inclinación entre 0.7 y 1) y su tamaño
        varía alrededor de la intensidad elegida (config.VARIACION_MUESTRA).
        """
        extra = self._movimiento_efectivo(tiempo, espontaneos) * random.uniform(*config.VARIACION_MUESTRA)
        angulo = random.uniform(0, 2 * math.pi)
        inclinacion = random.choice((-1, 1)) * random.uniform(0.7, 1.0)
        horizontal = math.sqrt(1 - inclinacion ** 2)
        ax = extra * math.cos(angulo) * horizontal
        ay = extra * math.sin(angulo) * horizontal
        az = 1.0 + extra * inclinacion
        return ax, ay, az

    def _movimiento_efectivo(self, tiempo, espontaneos):
        """Movimiento base de esta vaca, con variación lenta y picos si están activados."""
        if self._pico_restante > 0:
            return self._pico_intensidad
        base = self.movimiento * self.factor
        if espontaneos:
            return base * (1 + config.VARIACION_LENTA * math.sin(tiempo / 37 + self._fase_variacion))
        return base

    def _actualizar_picos(self, dt, espontaneos):
        if self._pico_restante > 0:
            self._pico_restante -= dt
            return
        if espontaneos and random.random() < config.PROBABILIDAD_PICO:
            self.provocar_pico()

    def provocar_pico(self, duracion=None, intensidad=None):
        """Un movimiento brusco y corto: un susto, un empujón, una carrera breve."""
        self._pico_restante = duracion or random.uniform(*config.DURACION_PICO_S)
        self._pico_intensidad = intensidad or random.uniform(*config.INTENSIDAD_PICO_G)
        self.picos += 1

    @property
    def en_pico(self):
        return self._pico_restante > 0

    # =============================================================
    # Comportamiento (modo manual o escenario)
    # =============================================================
    def fijar_comportamiento(self, clave):
        self.comportamiento = clave
        self.movimiento = config.COMPORTAMIENTOS[clave][1]

    def fijar_movimiento(self, g):
        """Ajuste fino del movimiento (deslizador)."""
        self.movimiento = max(0.0, min(g, config.MOVIMIENTO_MAXIMO))
        self.comportamiento = "personalizado"

    # =============================================================
    # Resumen para la pantalla Rebaño
    # =============================================================
    def resumen(self, litros_hoy=0.0):
        m = self.monitor
        return {
            "id": self.id,
            "nombre": self.nombre,
            "etiqueta": self.etiqueta,
            "estado": m.estado,
            "razon": m.razon,
            "actividad": m.actividad,
            "linea_base": m.linea_base,
            "umbral_celo": m.umbral_celo,
            "calibrando": m.calibrando,
            "progreso_calibracion": m.progreso_calibracion(),
            "comportamiento": self.comportamiento,
            "alarma": m.estado == config.ESTADO_CELO,
            "buzzer_silenciado": self.buzzer_silenciado,
            "litros_hoy": litros_hoy,
            "remota": self.remota,
        }
