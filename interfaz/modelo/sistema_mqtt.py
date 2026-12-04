# modelo/sistema_mqtt.py
# Sistema HÍBRIDO: la vaca 01 y la balanza son la ESP32 real (Wokwi), por
# MQTT; las demás vacas del rebaño siguen simuladas con el control manual.
#
# ¿Por qué hereda de SimuladorSistema?
#   Las pantallas solo conocen estado() y ejecutar_comando(). SistemaMQTT ES
#   un SimuladorSistema (herencia), así que app.py y las seis vistas lo usan
#   sin cambios. Hereda TODO lo que no depende de dónde salen los datos
#   (rebaño, historial, episodios de celo, alertas, eventos) y solo
#   sobrescribe lo que cambia con una ESP32 real:
#     - avanzar():          primero procesa los mensajes que llegaron por MQTT;
#     - ejecutar_comando(): los comandos de la ESP32 se PUBLICAN de verdad;
#     - registrar_ordeno(): el botón de la interfaz le pide el registro a la ESP32;
#     - responder_alerta() y posponer_alerta(): además callan el buzzer de la ESP32;
#     - _publicar_peso():   no hace nada, el peso lo publica la ESP32.
#   La vaca 01 se cambia por una VacaRemota y la balanza por una
#   BalanzaRemota (modelo/remotos.py), que reciben los datos en vez de simularlos.
#
# ¿Por qué híbrido? Muestra la escalabilidad: el día que haya 5 collares
# reales, cada VacaRemota escucha su propia rama .../celo/vacaNN/... y el resto
# del programa no cambia.
#
# Comunicación bidireccional:
#   ESP32 -> interfaz: actividad, estado, movimiento, peso, ordeños, conexión
#                      y la RESPUESTA a cada comando (si lo aplicó o lo rechazó).
#   interfaz -> ESP32: umbral, intervalo, tara, calibración, registrar ordeño y buzzer.

import json
from datetime import datetime

import config
from modelo.cliente_mqtt import ClienteMQTT
from modelo.remotos import BalanzaRemota, VacaRemota
from modelo.simulador import SimuladorSistema
from validacion import validar_decimal

# Cómo se describe cada comando en los eventos
DESCRIPCION_COMANDO = {
    config.TOPICO_CFG_UMBRAL: "umbral de celo",
    config.TOPICO_CFG_MUESTREO: "intervalo de publicación",
    config.TOPICO_CMD_TARA: "tara",
    config.TOPICO_CMD_CALIBRAR: "calibración",
    config.TOPICO_CMD_REGISTRAR: "registrar ordeño",
    config.TOPICO_CMD_BUZZER: "buzzer",
}


class SistemaMQTT(SimuladorSistema):

    ORIGEN = config.ORIGEN_ESP32
    ARCHIVO_ORDENOS = config.ARCHIVO_ORDENOS

    def __init__(self, cliente=None):
        # El cliente se crea ANTES de super().__init__(), porque el simulador
        # ya publica al arrancar. Como aún no está conectado, eso no sale al broker.
        # (Se puede inyectar otro cliente, por ejemplo en las pruebas.)
        self.cliente = cliente or ClienteMQTT(config.MQTT_BROKER, config.MQTT_PUERTO,
                                              config.TOPICOS_DESDE_ESP32)
        super().__init__()
        # El simulador arrancó con datos simulados: se cambian las piezas reales
        self.vacas[0] = VacaRemota(config.VACA_ESP32, "Vaca 01")
        self.balanza = BalanzaRemota(config.DENSIDAD_LECHE, config.MUESTRAS_ESTABILIDAD,
                                     config.TOLERANCIA_ESTABLE_KG)
        self.conectado = False            # Estado de la ESP32 (lo dice su tópico de conexión)
        self.cliente.conectar()

        # Qué hacer con cada tópico que llega (un diccionario en vez de una
        # cadena de if: agregar un tópico es agregar una línea)
        self._manejadores = {
            config.TOPICO_MOVIMIENTO: self._al_recibir_movimiento,
            config.TOPICO_ACTIVIDAD: lambda d: self._vaca_esp32().recibir_actividad(d),
            config.TOPICO_ESTADO: lambda d: self._vaca_esp32().recibir_estado(d),
            config.TOPICO_PESO: self.balanza.recibir_peso,
            config.TOPICO_REGISTRO: self._al_recibir_ordeno,
            config.TOPICO_RESPUESTA: self._al_recibir_respuesta,
        }

    def _arrancar(self):
        """Sin datos de ejemplo: el historial empieza vacío y se llena con
        los ordeños y episodios reales de la ESP32."""
        self.registrar_evento(config.EVENTO_SISTEMA,
                              "Modo ESP32: la vaca 01 y la balanza vienen de Wokwi; "
                              "las demás vacas tienen collar simulado")
        self.registrar_evento(config.EVENTO_CONEXION, f"Conectando al broker {self.cliente.broker}...")

    def _vaca_esp32(self):
        return self.buscar_vaca(config.VACA_ESP32)

    # =============================================================
    # Avance: primero los mensajes, después la simulación del resto
    # =============================================================
    def avanzar(self, dt_real):
        for topico, texto in self.cliente.recibir_pendientes():
            self._procesar_mensaje(topico, texto)
        super().avanzar(dt_real)

    def _procesar_mensaje(self, topico, texto):
        if topico == ClienteMQTT.AVISO_BROKER:
            self._al_cambiar_broker(texto)
            return
        if topico != config.TOPICO_MOVIMIENTO:
            # El movimiento llega cada segundo: si se guardara, taparía en la
            # pestaña de mensajes a los comandos y las respuestas
            self._guardar_mensaje(topico, texto, "recibido")
        if topico == config.TOPICO_CONEXION:
            self._al_cambiar_esp32(texto == "conectado")
            return
        manejador = self._manejadores.get(topico)
        if manejador is None:
            return
        try:
            manejador(json.loads(texto))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            # Un mensaje mal formado (o de otra persona en el broker público)
            # no debe detener la interfaz: se informa y se sigue.
            # AttributeError: un JSON válido pero que no es un objeto, como [1, 2]
            corto = topico.replace(config.PREFIJO + "/", "")
            self.registrar_evento(config.EVENTO_SISTEMA, f"Mensaje ignorado en {corto}: {error}")
            return
        # Llegó un dato: la ESP32 está viva aunque se haya perdido el aviso retenido
        self._al_cambiar_esp32(True)

    # ---------- Conexión ----------
    def _al_cambiar_broker(self, texto):
        if texto == "conectado":
            self.registrar_evento(config.EVENTO_CONEXION,
                                  f"Interfaz conectada al broker {self.cliente.broker}")
        else:
            self.registrar_evento(config.EVENTO_CONEXION,
                                  f"Interfaz sin conexión con el broker ({texto}): reintentando")
            self._al_cambiar_esp32(False)

    def _al_cambiar_esp32(self, conectada):
        if conectada == self.conectado:
            return
        self.conectado = conectada
        if conectada:
            self.registrar_evento(config.EVENTO_CONEXION, "ESP32 conectada: recibiendo datos de Wokwi")
        else:
            self.registrar_evento(config.EVENTO_CONEXION,
                                  "ESP32 desconectada (Last Will) o sin conexión con el broker")

    def cambiar_conexion(self, conectado):
        """En modo ESP32 la conexión no se simula: la informa el broker."""

    # ---------- Mensajes de la ESP32 ----------
    def _al_recibir_movimiento(self, datos):
        vaca = self._vaca_esp32()
        if vaca.recibir_movimiento(datos):
            # Volvió a calibrar: se reinició (por ejemplo, se detuvo Wokwi)
            self.celos.cerrar(vaca.id, self.tiempo)
            self.registrar_evento(config.EVENTO_SISTEMA,
                                  f"{vaca.etiqueta}: la ESP32 se reinició y vuelve a calibrar "
                                  f"({config.SEGUNDOS_CALIBRACION} s)")

    def _al_recibir_ordeno(self, datos):
        """Ordeño registrado en la ESP32 (pulsador o comando). Una sola
        balanza: queda a nombre de la vaca seleccionada en la interfaz."""
        vaca = self.vaca
        litros = round(float(datos["litros"]), 2)
        self._agregar_registro({
            "ordeno": len(self.registros) + 1,
            "fecha": datetime.now(),
            "litros": litros,
            "kg": round(litros * config.DENSIDAD_LECHE, 2),
            "origen": config.ORIGEN_ESP32,
            "vaca": vaca.id,
            "nombre_vaca": vaca.nombre,
        })
        texto = f"Ordeño de {vaca.etiqueta}: {litros:.2f} L (registrado en la ESP32)"
        self.registrar_evento(config.EVENTO_ORDENO, texto)
        self.avisos.append((texto, True))

    def _al_recibir_respuesta(self, datos):
        """La ESP32 dice si aplicó o rechazó un comando."""
        ok = bool(datos["ok"])
        texto = f"ESP32: {datos['texto']}"
        self.registrar_evento(config.EVENTO_COMANDO, texto)
        self.avisos.append((texto, ok))

    # =============================================================
    # Comandos
    # =============================================================
    def ejecutar_comando(self, topico, mensaje):
        if topico in config.COMANDOS_ESP32:
            return self._enviar_a_esp32(topico, mensaje)
        # El umbral de una vaca simulada se aplica aquí, como siempre
        return super().ejecutar_comando(topico, mensaje)

    def _hay_conexion(self, topico):
        return True     # Las vacas simuladas no dependen de la ESP32

    def _enviar_a_esp32(self, topico, mensaje):
        if not self.cliente.conectado:
            return False, "La interfaz no está conectada al broker: revise la conexión a internet"
        if not self.conectado:
            return False, "La ESP32 no está conectada: inicie la simulación en Wokwi"
        error = self._validar_comando(topico, mensaje)
        if error:
            return False, error
        if not self.cliente.publicar(topico, mensaje):
            return False, "No se pudo enviar el comando: intente de nuevo"
        self._guardar_mensaje(topico, mensaje, "enviado")
        if topico == config.TOPICO_CMD_BUZZER:
            # El buzzer de la ESP32 suena por todas: se refleja también en las simuladas
            for vaca in self.vacas:
                vaca.buzzer_silenciado = (mensaje == "silenciar")
        texto = f"Comando de {DESCRIPCION_COMANDO[topico]} enviado: esperando la respuesta de la ESP32"
        self.registrar_evento(config.EVENTO_COMANDO, texto)
        return True, texto

    @staticmethod
    def _validar_comando(topico, mensaje):
        """Las mismas reglas del firmware: lo que se sabe que la ESP32 va a
        rechazar no se envía. Devuelve el texto del error o None."""
        if topico == config.TOPICO_CFG_UMBRAL:
            return validar_decimal(mensaje, config.UMBRAL_ACTIVIDAD_ALTA, config.UMBRAL_CELO_MAXIMO,
                                   "El umbral", incluir_minimo=False)[1]
        if topico == config.TOPICO_CFG_MUESTREO:
            if mensaje.isdigit() and int(mensaje) >= config.INTERVALO_MINIMO_MS:
                return None
            return f"El intervalo mínimo es {config.INTERVALO_MINIMO_MS} ms"
        if topico == config.TOPICO_CMD_CALIBRAR:
            return validar_decimal(mensaje, config.PESO_CALIBRACION_MINIMO, config.PESO_CALIBRACION_MAXIMO,
                                   "El peso")[1]
        if topico == config.TOPICO_CMD_BUZZER and mensaje not in ("silenciar", "activar"):
            return "El buzzer solo acepta silenciar o activar"
        return None

    def registrar_ordeno(self, origen="pulsador", vaca=None):
        """El botón de la interfaz «presiona» el pulsador de la ESP32."""
        return self._enviar_a_esp32(config.TOPICO_CMD_REGISTRAR, "1")

    # ---------- Alertas: responderlas también calla el buzzer real ----------
    def responder_alerta(self, respuesta, identificador=None):
        super().responder_alerta(respuesta, identificador)
        self._silenciar_buzzer_esp32(identificador)

    def posponer_alerta(self, identificador=None):
        super().posponer_alerta(identificador)
        self._silenciar_buzzer_esp32(identificador)

    def _silenciar_buzzer_esp32(self, identificador):
        """El buzzer físico solo suena por la vaca de la ESP32. Si la alerta que
        se respondió es de ella, se le pide a la ESP32 que lo calle; si no, el
        ganadero creería que la atendió y el buzzer seguiría sonando."""
        vaca = self.buscar_vaca(identificador) or self.vaca
        if not vaca.remota:
            return
        ok, texto = self._enviar_a_esp32(config.TOPICO_CMD_BUZZER, "silenciar")
        if not ok:
            self.avisos.append((texto, False))

    # =============================================================
    # Lo que no aplica con una ESP32 real
    # =============================================================
    def _publicar_peso(self, dt):
        """El peso lo publica la ESP32."""

    def cambiar_velocidad(self, velocidad):
        """La ESP32 corre en tiempo real: el reloj no se acelera."""

    def iniciar_escenario(self):
        """El escenario de demostración es solo del modo Simulación."""

    def quitar_vaca(self, identificador):
        vaca = self.buscar_vaca(identificador)
        if vaca is not None and vaca.remota:
            return False, f"{vaca.etiqueta} es el collar de la ESP32: no se puede quitar en este modo"
        return super().quitar_vaca(identificador)

    # =============================================================
    # Registro de mensajes y estado
    # =============================================================
    def _publicar(self, topico, datos):
        """Las vacas simuladas también publican en el broker real, cada una en
        su rama (.../vaca02/...): se ven en el cliente web de HiveMQ."""
        carga = datos if isinstance(datos, str) else json.dumps(datos)
        if self.cliente.publicar(topico, carga):
            self._guardar_mensaje(topico, carga, "enviado")

    def _guardar_mensaje(self, topico, carga, direccion):
        self.mensajes.append({"fecha": datetime.now(), "topico": topico,
                              "carga": carga, "direccion": direccion})
        if len(self.mensajes) > config.MENSAJES_GUARDADOS:
            self.mensajes.pop(0)

    def estado(self):
        datos = super().estado()
        datos["broker"] = {
            "servidor": self.cliente.broker,
            "puerto": self.cliente.puerto,
            "conectado": self.cliente.conectado,
            "cliente_id": self.cliente.cliente_id,
        }
        return datos
