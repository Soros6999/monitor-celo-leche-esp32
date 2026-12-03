# modelo/cliente_mqtt.py
# Conexión real con el broker MQTT, usando la librería paho-mqtt.
#
# Esta clase SOLO transporta mensajes: no sabe nada de vacas ni de balanzas.
# Qué hacer con cada mensaje lo decide SistemaMQTT. Así este archivo se puede
# cambiar (otro broker, TLS, usuario y clave) sin tocar la lógica.
#
# El problema de los hilos:
#   paho recibe los mensajes en SU propio hilo (loop_start). Si desde ese hilo
#   se cambiara el modelo mientras la interfaz lo está leyendo, o se tocaran
#   controles de Flet, aparecerían errores difíciles de repetir.
#   Solución (patrón productor-consumidor): el hilo de paho solo mete cada
#   mensaje en una cola (queue.Queue es segura entre hilos) y el ciclo de la
#   interfaz los saca cada 0.5 s con recibir_pendientes(), en su propio hilo.

import queue
import uuid

import paho.mqtt.client as mqtt

import config


class ClienteMQTT:

    # "Tópico" interno para avisar cambios de la conexión con el broker.
    # Empieza con @ porque ningún tópico MQTT real del proyecto lo hace.
    AVISO_BROKER = "@broker"

    def __init__(self, broker, puerto, topicos):
        self.broker = broker
        self.puerto = puerto
        self.topicos = topicos               # Tópicos a los que se suscribe
        self.cola = queue.Queue()            # Mensajes de paho -> interfaz
        self.conectado = False               # Conexión de ESTA app con el broker

        # El ID debe ser distinto al de la ESP32 y único por cada ventana
        # abierta: si dos clientes usan el mismo ID, el broker echa al primero
        self.cliente_id = f"{config.MQTT_CLIENTE_ID}_{uuid.uuid4().hex[:8]}"
        self.cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.cliente_id)
        self.cliente.on_connect = self._al_conectar
        self.cliente.on_disconnect = self._al_desconectar
        self.cliente.on_message = self._al_recibir
        self.cliente.reconnect_delay_set(min_delay=1, max_delay=15)

    # ---------- Uso desde la interfaz ----------
    def conectar(self):
        """Conecta en segundo plano: la ventana no se congela mientras tanto,
        y si se cae la red paho reintenta solo."""
        self.cliente.connect_async(self.broker, self.puerto, config.MQTT_KEEPALIVE_S)
        self.cliente.loop_start()

    def desconectar(self):
        self.cliente.disconnect()
        self.cliente.loop_stop()

    def publicar(self, topico, mensaje):
        """Envía un texto. Devuelve False si no hay conexión con el broker."""
        if not self.conectado:
            return False
        return self.cliente.publish(topico, mensaje).rc == mqtt.MQTT_ERR_SUCCESS

    def recibir_pendientes(self):
        """Saca TODOS los mensajes que llegaron desde la última vez: [(tópico, texto)]."""
        mensajes = []
        while True:
            try:
                mensajes.append(self.cola.get_nowait())
            except queue.Empty:
                return mensajes

    # ---------- Callbacks de paho (corren en el hilo de paho) ----------
    def _al_conectar(self, cliente, datos, banderas, codigo, propiedades):
        if codigo.is_failure:
            self.cola.put((self.AVISO_BROKER, f"rechazado: {codigo}"))
            return
        self.conectado = True
        # Se suscribe aquí (y no en conectar) para que, si se reconecta,
        # vuelva a quedar suscrito
        for topico in self.topicos:
            cliente.subscribe(topico)
        self.cola.put((self.AVISO_BROKER, "conectado"))

    def _al_desconectar(self, cliente, datos, banderas, codigo, propiedades):
        self.conectado = False
        self.cola.put((self.AVISO_BROKER, "desconectado"))

    def _al_recibir(self, cliente, datos, mensaje):
        # errors="replace": un mensaje con bytes raros no debe tumbar el hilo
        self.cola.put((mensaje.topic, mensaje.payload.decode("utf-8", errors="replace").strip()))
