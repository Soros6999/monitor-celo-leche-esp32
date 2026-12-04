# modelo/remotos.py
# Vaca y balanza cuyos datos vienen de la ESP32 real (Wokwi) por MQTT.
#
# Idea central (polimorfismo): VacaRemota ES una Vaca y BalanzaRemota tiene
# los MISMOS métodos que BalanzaSimulada. El simulador las recorre igual que
# a las simuladas, sin preguntar de dónde salen los datos:
#   - una Vaca simulada CALCULA su estado con sus propias muestras;
#   - una VacaRemota RECIBE el estado que calculó el firmware.
# Por eso no hay que duplicar la lógica del historial, los episodios de celo,
# las alertas ni los eventos: todo eso ya lo hace SimuladorSistema.
#
# La interfaz NO recalcula nada de la vaca real: el firmware decide el estado
# y la interfaz lo muestra. Una sola fuente de verdad.

import config
from modelo.vaca import Vaca


class VacaRemota(Vaca):

    remota = True

    def __init__(self, identificador, nombre):
        super().__init__(identificador, nombre)
        self.comportamiento = config.ORIGEN_ESP32   # No tiene comportamiento simulado
        self.movimiento = 0.0
        self.monitor.motivo = "Esperando datos de la ESP32 (Wokwi)"
        self._estado_previo = None     # Se llena cuando llega una evaluación nueva

    # =============================================================
    # Lo que llama el simulador en cada paso de 100 ms
    # =============================================================
    def paso(self, dt, tiempo, espontaneos):
        """No simula nada. Mueve la barra de la ventana entre dos mensajes y
        avisa al simulador si llegó una evaluación (para que registre eventos,
        episodios y alertas igual que con una vaca simulada)."""
        m = self.monitor
        m.tiempo_ventana = min(m.tiempo_ventana + dt, m.ventana_s)
        if self._estado_previo is None:
            return False, m.estado
        anterior, self._estado_previo = self._estado_previo, None
        return True, anterior

    def provocar_pico(self, duracion=None, intensidad=None):
        """A la vaca real no se le pueden provocar sustos desde la interfaz."""

    def fijar_comportamiento(self, clave):
        """Su comportamiento lo decide el acelerómetro de Wokwi."""

    def fijar_movimiento(self, g):
        """Ídem: se mueve con el deslizador del MPU6050 en Wokwi."""

    # =============================================================
    # Mensajes que llegan por MQTT
    # =============================================================
    def recibir_movimiento(self, datos):
        """celo/vaca01/movimiento (cada 1 s): muestras y avance de la ventana.

        Devuelve True si la ESP32 se reinició (volvió a calibrar).
        """
        m = self.monitor
        muestras = [float(x) for x in datos.get("muestras", [])]
        self.movimientos.extend(muestras)
        del self.movimientos[:-config.MUESTRAS_EN_GRAFICA]
        if muestras:
            m.ultimo_movimiento = muestras[-1]
        m.tiempo_ventana = float(datos["progreso"]) * m.ventana_s
        m.muestras = round(m.tiempo_ventana / config.INTERVALO_MUESTRA_S)

        reinicio = bool(datos["calibrando"]) and not m.calibrando
        if datos["calibrando"]:
            m.calibrando = True
            m.estado = config.ESTADO_CALIBRANDO
            m.ventanas_calibradas = int(datos["ventanas_calibradas"])
            m.motivo = (f"La ESP32 está calibrando: ventana {m.ventanas_calibradas} "
                        f"de {m.ventanas_calibracion}")
        elif m.calibrando:
            # La ESP32 ya estaba calibrada cuando se abrió la interfaz
            m.ventanas_calibradas = m.ventanas_calibracion
            m.motivo = "ESP32 calibrada: esperando su próxima evaluación"
        return reinicio

    def recibir_actividad(self, datos):
        """celo/vaca01/actividad (al cerrar cada ventana). Llega justo antes de .../estado."""
        m = self.monitor
        m.actividad = float(datos["actividad"])
        m.linea_base = float(datos["linea_base"])
        m.razon = float(datos["razon"])

    def recibir_estado(self, datos):
        """celo/vaca01/estado (al cerrar cada ventana): cierra una ventana."""
        estado = datos["estado"]
        if estado not in config.NOMBRE_ESTADO:
            raise ValueError(f"estado desconocido: {estado}")
        m = self.monitor
        anterior = m.estado
        m.estado = estado
        m.umbral_celo = float(datos.get("umbral", m.umbral_celo))
        m.calibrando = False
        m.ventanas_calibradas = m.ventanas_calibracion
        m.tiempo_ventana = 0.0
        m.muestras = 0
        m.motivo = f"Razón {m.razon:.2f}: {config.NOMBRE_ESTADO[estado]} (calculado en la ESP32)"
        m.ventanas.append({"actividad": m.actividad, "linea_base": m.linea_base,
                           "razon": m.razon, "estado": m.estado})
        del m.ventanas[:-config.VENTANAS_EN_GRAFICA]
        self._estado_previo = anterior


class BalanzaRemota:
    """Misma interfaz que BalanzaSimulada; los valores los manda la ESP32.

    La tara y la calibración no se hacen aquí: son comandos que viajan a la
    ESP32, que es quien tiene la celda de carga.
    """

    def __init__(self, densidad, muestras_estabilidad, tolerancia_kg):
        self.densidad = densidad
        self.n_muestras = muestras_estabilidad
        self.tolerancia = tolerancia_kg
        self.factor = config.FACTOR_CALIBRACION
        self.carga_objetivo = 0.0        # No aplica: la carga se pone en Wokwi
        self.lecturas = []               # Últimos pesos recibidos (kg)
        self._kg = 0.0
        self._litros = 0.0
        self._estable = False

    def recibir_peso(self, datos):
        """leche/balanza/peso: {"kg": 8.0, "litros": 7.77, "estable": true}."""
        self._kg = float(datos["kg"]) + 0.0          # + 0.0 convierte -0.0 en 0.0
        self._litros = float(datos["litros"]) + 0.0
        self._estable = bool(datos["estable"])
        self.lecturas.append(self._kg)
        del self.lecturas[:-self.n_muestras]

    # ---------- Mismos métodos que BalanzaSimulada ----------
    def actualizar(self):
        """La ESP32 lee el HX711; aquí no hay nada que leer."""

    def fijar_carga(self, kg):
        """La leche se 'vierte' en Wokwi, con el deslizador de la celda de carga."""

    def peso_kg(self):
        return self._kg

    def litros(self):
        return self._litros

    def es_estable(self):
        return self._estable
