# main.py  —  Sistema completo: collar (MPU6050), balanza (HX711) y comunicación MQTT.
#
# Bucle principal NO bloqueante: cada tarea se ejecuta cuando le toca.
#   Tarea 1: leer el MPU6050 cada 100 ms.
#   Tarea 2: leer la balanza cuando el HX711 tenga un dato listo.
#   Tarea 3: al cerrar cada ventana (5 s), evaluar la actividad, actualizar LEDs/buzzer y publicar.
#   Tarea 4: cada 2 s (ajustable por MQTT), publicar el peso de la leche.
#   Tarea 5: si se presiona el botón (o llega cmd/registrar), registrar el ordeño y publicarlo.
#   Tarea 6: revisar comandos MQTT (y responder cada uno) y reconectar si hace falta.
#   Tarea 7: mantener el sonido intermitente del buzzer.
#   Tarea 8: cada 1 s, publicar el movimiento de las últimas muestras y el
#            avance de la ventana (también durante la calibración).

import time
from machine import Pin, I2C
import config
from indicadores import Semaforo, Buzzer
from boton import Boton
from mpu6050 import MPU6050
from actividad import MonitorActividad
from hx711 import HX711
from balanza import Balanza
from comunicacion import ClienteMQTT

# ---------- Inicialización de hardware ----------
semaforo = Semaforo(config.PIN_LED_VERDE, config.PIN_LED_AMARILLO, config.PIN_LED_ROJO)
buzzer = Buzzer(config.PIN_BUZZER, config.BUZZER_FRECUENCIA_HZ, config.BUZZER_INTERVALO_MS)
boton = Boton(config.PIN_BOTON, config.ANTIRREBOTE_MS)

i2c = I2C(0, sda=Pin(config.PIN_I2C_SDA), scl=Pin(config.PIN_I2C_SCL), freq=400000)
mpu = MPU6050(i2c)
monitor = MonitorActividad(
    config.VENTANA_ACTIVIDAD_MS,
    config.VENTANAS_CALIBRACION,
    config.ALFA_LINEA_BASE,
    config.UMBRAL_ACTIVIDAD_ALTA,
    config.UMBRAL_CELO,
    config.LINEA_BASE_MINIMA,
    config.MARGEN_HISTERESIS,
)

balanza = Balanza(
    HX711(config.PIN_HX711_DT, config.PIN_HX711_SCK),
    config.FACTOR_CALIBRACION,
    config.DENSIDAD_LECHE,
    config.MUESTRAS_ESTABILIDAD,
    config.TOLERANCIA_ESTABLE_KG,
)
try:
    balanza.tara()          # La balanza debe estar vacía al encender
    print("Balanza: tara lista")
except OSError as e:
    print("Balanza: error en la tara:", e)

registros = []              # Litros de cada ordeño registrado
intervalo_publicacion = config.INTERVALO_PUBLICACION_MS


# ---------- Registro del ordeño (pulsador o comando) ----------
def registrar_ordeno():
    """Guarda los litros del balde si el peso está estable y lo publica.

    La usan el pulsador y el comando cmd/registrar: una sola función para
    que las dos formas de registrar sigan exactamente la misma regla.
    """
    if not balanza.es_estable() or balanza.litros() <= config.LITROS_MINIMOS_ORDENO:
        return False, "No se registró: el peso no está estable o el balde está vacío"
    litros = balanza.litros()
    registros.append(litros)
    mqtt.publicar(config.TOPICO_REGISTRO, {
        "ordeno": len(registros),
        "litros": round(litros, 2),
        "total": round(sum(registros), 2),
    })
    return True, "Ordeño #{} registrado: {:.2f} L (total {:.2f} L)".format(
        len(registros), litros, sum(registros))


# ---------- Comandos recibidos desde la aplicación ----------
def ejecutar_comando(topico, mensaje):
    """Ejecuta la orden según el tópico por el que llegó.

    Devuelve (ok, texto): el resultado se publica en TOPICO_RESPUESTA para
    que la interfaz muestre si el comando se aplicó o se rechazó aquí.
    """
    global intervalo_publicacion

    if topico == config.TOPICO_CFG_UMBRAL:
        valor = float(mensaje)
        if monitor.cambiar_umbral_celo(valor):
            return True, "Umbral de celo cambiado a {:.2f}".format(valor)
        return False, "Umbral rechazado: debe ser mayor que {}".format(monitor.umbral_alta)

    if topico == config.TOPICO_CFG_MUESTREO:
        valor = int(mensaje)
        if valor < config.INTERVALO_MINIMO_MS:
            return False, "Intervalo rechazado: el mínimo es {} ms".format(config.INTERVALO_MINIMO_MS)
        intervalo_publicacion = valor
        return True, "Intervalo de publicación: {} ms".format(valor)

    if topico == config.TOPICO_CMD_TARA:
        balanza.tara()
        return True, "Tara realizada: la balanza quedó en cero"

    if topico == config.TOPICO_CMD_CALIBRAR:
        peso = float(mensaje)               # Peso conocido en kg sobre la balanza
        if balanza.calibrar(peso):
            return True, "Balanza calibrada con {:.2f} kg (factor {:.1f})".format(peso, balanza.factor)
        return False, "Calibración rechazada: ponga el peso conocido sobre la balanza"

    if topico == config.TOPICO_CMD_REGISTRAR:
        return registrar_ordeno()

    if topico == config.TOPICO_CMD_BUZZER:
        if mensaje.lower() == "silenciar":
            buzzer.silenciar(True)
            return True, "Buzzer silenciado"
        if mensaje.lower() == "activar":
            buzzer.silenciar(False)
            return True, "Buzzer activado"
        return False, "Buzzer: se esperaba silenciar o activar"

    return False, "Comando desconocido"


def procesar_comando(topico, mensaje):
    """Callback del cliente MQTT: ejecuta el comando y publica la respuesta."""
    print("Comando recibido:", topico, "=", mensaje)
    try:
        ok, texto = ejecutar_comando(topico, mensaje)
    except (ValueError, OSError) as e:      # Número mal escrito o HX711 sin respuesta
        ok, texto = False, "Comando inválido: {}".format(e)
    print("  ->", texto)
    # Sin el prefijo: la interfaz solo necesita saber qué comando fue
    mqtt.publicar(config.TOPICO_RESPUESTA, {
        "comando": topico.replace(config.PREFIJO + "/", ""),
        "ok": ok,
        "texto": texto,
    })


mqtt = ClienteMQTT(
    config.WIFI_SSID, config.WIFI_CLAVE,
    config.MQTT_BROKER, config.MQTT_PUERTO, config.MQTT_CLIENTE_ID,
    config.TOPICO_CONEXION,
    [config.TOPICO_CFG_UMBRAL, config.TOPICO_CFG_MUESTREO, config.TOPICO_CMD_TARA,
     config.TOPICO_CMD_CALIBRAR, config.TOPICO_CMD_REGISTRAR, config.TOPICO_CMD_BUZZER],
    procesar_comando,
    config.MQTT_KEEPALIVE_S, config.MQTT_PING_MS,
    config.MQTT_REINTENTO_MS, config.WIFI_TIMEOUT_MS,
)
mqtt.conectar()             # Si falla, el sistema sigue funcionando local

semaforo.mostrar(config.ESTADO_NORMAL)
segundos = config.VENTANA_ACTIVIDAD_MS * config.VENTANAS_CALIBRACION // 1000
print("Calibrando actividad durante", segundos, "s. Mantén el sensor quieto...")

ultima_lectura_mpu = time.ticks_ms()
ultima_publicacion_peso = time.ticks_ms()
ultima_publicacion_movimiento = time.ticks_ms()
monitor.inicio_ventana = time.ticks_ms()    # La ventana empieza tras conectar

# ---------- Bucle principal ----------
while True:
    ahora = time.ticks_ms()

    # Tarea 1: acelerómetro
    if time.ticks_diff(ahora, ultima_lectura_mpu) >= config.INTERVALO_LECTURA_MPU_MS:
        ultima_lectura_mpu = ahora
        try:
            ax, ay, az = mpu.leer_aceleracion()
            monitor.agregar_muestra(ax, ay, az)
        except OSError as e:
            print("Error leyendo el MPU6050:", e)

    # Tarea 2: balanza (no espera: si no hay dato listo, sigue de largo)
    balanza.actualizar()

    # Tarea 3: estado de la vaca al cerrar cada ventana de actividad
    if monitor.actualizar():
        if monitor.calibrando:
            print("Calibrando... ventana", monitor.ventanas_calibradas,
                  "de", config.VENTANAS_CALIBRACION)
        else:
            print("[Vaca] Actividad: {:.4f} g | Base: {:.4f} g | Razón: {:.2f} | {}".format(
                monitor.actividad, monitor.linea_base, monitor.razon, monitor.estado))
            semaforo.mostrar(monitor.estado)
            if monitor.estado == config.ESTADO_CELO:
                buzzer.activar()
            else:
                buzzer.desactivar()
            mqtt.publicar(config.TOPICO_ACTIVIDAD, {
                "actividad": round(monitor.actividad, 4),
                "linea_base": round(monitor.linea_base, 4),
                "razon": round(monitor.razon, 2),
            })
            mqtt.publicar(config.TOPICO_ESTADO, {
                "estado": monitor.estado,
                "umbral": monitor.umbral_celo,
            })

    # Tarea 4: publicación periódica del peso
    if time.ticks_diff(ahora, ultima_publicacion_peso) >= intervalo_publicacion:
        ultima_publicacion_peso = ahora
        estable = balanza.es_estable()
        print("[Leche] {:.2f} kg | {:.2f} L | {}".format(
            balanza.peso_kg(), balanza.litros(), "estable" if estable else "moviéndose"))
        mqtt.publicar(config.TOPICO_PESO, {
            "kg": round(balanza.peso_kg(), 2),
            "litros": round(balanza.litros(), 2),
            "estable": estable,
        })

    # Tarea 5: registrar el ordeño con el pulsador
    if boton.fue_presionado():
        ok, texto = registrar_ordeno()
        print(">>>", texto)

    # Tarea 6: comandos entrantes y reconexión
    mqtt.revisar()

    # Tarea 7: buzzer intermitente
    buzzer.actualizar()

    # Tarea 8: movimiento en vivo. Sin esto la interfaz no ve nada durante
    # los 15 s de calibración y solo se entera de un cambio cada 5 s.
    if time.ticks_diff(ahora, ultima_publicacion_movimiento) >= config.INTERVALO_MOVIMIENTO_MS:
        ultima_publicacion_movimiento = ahora
        mqtt.publicar(config.TOPICO_MOVIMIENTO, {
            "muestras": [round(m, 4) for m in monitor.tomar_recientes()],
            "progreso": round(monitor.progreso_ventana(), 2),
            "calibrando": monitor.calibrando,
            "ventanas_calibradas": monitor.ventanas_calibradas,
        })

    time.sleep_ms(5)
