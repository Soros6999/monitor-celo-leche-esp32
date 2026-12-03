# pruebas/esp32_en_pc.py
# Corre el firmware REAL (firmware/main.py) en el PC, sin ESP32 ni Wokwi.
#
# ¿Para qué?
#   - Probar la integración completa (firmware + broker + interfaz) sin
#     depender de Wokwi, que es lento al conectar el WiFi.
#   - Tener un respaldo para la demostración si Wokwi falla.
#
# ¿Cómo? El firmware usa módulos que solo existen en MicroPython (machine,
# network, umqtt) y funciones de tiempo propias (time.ticks_ms). Este archivo
# crea versiones "de mentira" (stubs) de esos módulos ANTES de cargar el
# firmware: umqtt.simple se implementa con paho-mqtt, y el MPU6050, el HX711
# y el pulsador leen sus valores del archivo pruebas/sensores.json.
# El código del firmware NO se modifica: corre tal cual está en la carpeta.
#
# Uso (desde la raíz del repositorio):
#     .\.venv\Scripts\python.exe pruebas\esp32_en_pc.py          (tiempo real)
#     .\.venv\Scripts\python.exe pruebas\esp32_en_pc.py 5        (5 veces más rápido)
# Mientras corre, edite pruebas/sensores.json y guarde:
#     {"mov": 0.12, "kg": 8, "boton": 0}
#     mov   = movimiento extra de la vaca en g (0.03 normal, 0.12 posible celo)
#     kg    = leche en el balde
#     boton = 1 mientras el pulsador está presionado
# Con la variable de entorno MONITOR_BROKER se usa otro broker (por defecto, HiveMQ).

import json, math, os, queue, random, sys, time, types, binascii, runpy

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTA = os.path.join(AQUI, "..", "firmware")
SENSORES = os.path.join(AQUI, "sensores.json")
ESCALA = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0    # 1 = tiempo real
T0 = time.monotonic()

time.ticks_ms = lambda: int((time.monotonic() - T0) * 1000 * ESCALA)
time.ticks_diff = lambda a, b: a - b
time.sleep_ms = lambda ms: time.sleep(ms / 1000 / ESCALA)

estado = {"mov": 0.03, "kg": 0.0, "boton": 0}
if not os.path.exists(SENSORES):
    json.dump(estado, open(SENSORES, "w"))
_ultima = [0.0]


def sensores():
    if time.monotonic() - _ultima[0] > 0.1:
        _ultima[0] = time.monotonic()
        try:
            estado.update(json.load(open(SENSORES)))
        except Exception:
            pass
    return estado


# ---------- machine ----------
machine = types.ModuleType("machine")


class Pin:
    IN, OUT, PULL_UP = 0, 1, 2

    def __init__(self, n, modo=0, pull=None, value=None):
        self.n = n
        self.v = value or 0

    def value(self, v=None):
        if v is None:
            if self.n == 13:
                return 0 if sensores()["boton"] else 1
            return self.v
        self.v = v

    def on(self): self.v = 1
    def off(self): self.v = 0


class PWM:
    def __init__(self, pin, freq=0): self.d = 0
    def duty_u16(self, d): self.d = d


class I2C:
    def __init__(self, *a, **k): pass
    def scan(self): return [0x68]


machine.Pin, machine.PWM, machine.I2C = Pin, PWM, I2C
machine.unique_id = lambda: b"\x01\x02\x03\x04"
machine.disable_irq = lambda: 0
machine.enable_irq = lambda s: None
sys.modules["machine"] = machine

network = types.ModuleType("network")
network.STA_IF = 0


class WLAN:
    def __init__(self, i): pass
    def active(self, a=None): return True
    def isconnected(self): return True
    def connect(self, s, c): pass
    def ifconfig(self): return ("10.0.0.2",)


network.WLAN = WLAN
sys.modules["network"] = network
sys.modules["ubinascii"] = binascii

# ---------- umqtt.simple sobre paho ----------
import paho.mqtt.client as paho

umqtt = types.ModuleType("umqtt")
simple = types.ModuleType("umqtt.simple")


class MQTTClient:
    def __init__(self, cid, broker, port=1883, keepalive=60):
        self.c = paho.Client(paho.CallbackAPIVersion.VERSION2, cid)
        self.broker, self.port, self.keepalive = broker, port, keepalive
        self.cola = queue.Queue()
        self.c.on_message = lambda c, u, m: self.cola.put((m.topic.encode(), m.payload))

    def set_callback(self, cb): self.cb = cb
    def set_last_will(self, t, m, retain=False): self.c.will_set(t, m, retain=retain)

    def connect(self):
        self.c.connect(self.broker, self.port, self.keepalive)
        self.c.loop_start()
        time.sleep(0.3)

    def subscribe(self, t): self.c.subscribe(t)

    def publish(self, t, m, retain=False):
        self.c.publish(t, m, retain=retain)

    def check_msg(self):
        while not self.cola.empty():
            self.cb(*self.cola.get())

    def ping(self): pass


simple.MQTTClient = MQTTClient
umqtt.simple = simple
sys.modules["umqtt"], sys.modules["umqtt.simple"] = umqtt, simple

# ---------- sensores falsos ----------
mpu = types.ModuleType("mpu6050")


class MPU6050:
    def __init__(self, i2c): pass

    def leer_aceleracion(self):
        extra = sensores()["mov"] * random.uniform(0.4, 1.6)
        return 0.0, 0.0, 1.0 + random.choice((-1, 1)) * extra


mpu.MPU6050 = MPU6050
sys.modules["mpu6050"] = mpu

hx = types.ModuleType("hx711")


class HX711:
    def __init__(self, dt, sck): pass
    def listo(self): return True

    def leer_crudo(self):
        return int((1.2 + sensores()["kg"] + random.gauss(0, 0.002)) * 420)


hx.HX711 = HX711
sys.modules["hx711"] = hx

sys.path.insert(0, RUTA)
import config  # noqa: E402  (el del firmware)
config.MQTT_BROKER = os.environ.get("MONITOR_BROKER", config.MQTT_BROKER)
print("Firmware en el PC. Broker:", config.MQTT_BROKER, "| Edite", SENSORES, "para mover los sensores")
runpy.run_path(os.path.join(RUTA, "main.py"), run_name="__main__")
