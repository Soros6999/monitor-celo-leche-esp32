# config.py
# Configuración central de la interfaz gráfica.
# Igual que en el firmware: todo lo que se puede ajustar (colores, tamaños,
# tiempos, umbrales) vive aquí, para que un cambio sea editar una sola línea.

import os

# ---------------------------------------------------------------
# VENTANA
# ---------------------------------------------------------------
TITULO_APP = "Vaquita"                          # Nombre del producto
SUBTITULO_APP = "Detección de celo y control de ordeño"   # Lema: dice qué hace
# Ícono de la marca (logo de la vaca sobre fondo verde)
RUTA_ICONO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icono.png")
ANCHO_VENTANA = 1280
ALTO_VENTANA = 800
ANCHO_MINIMO = 380        # Permite verla en formato celular
ALTO_MINIMO = 600
ANCHO_MODO_MOVIL = 760    # Por debajo de este ancho se usa la barra inferior

# ---------------------------------------------------------------
# COLORES (tema oscuro)
# ---------------------------------------------------------------
FONDO = "#0E1620"
PANEL = "#16212D"
PANEL_2 = "#22303F"
BORDE = "#2C3B4C"
TEXTO = "#EAF1F7"
TEXTO_SEC = "#8EA2B5"
ACENTO = "#3FC1A5"        # Verde menta: color propio de la aplicación

# Colores con significado (los mismos del semáforo del firmware)
VERDE = "#35C77A"         # NORMAL
AMARILLO = "#F2B33D"      # ACTIVIDAD ALTA
ROJO = "#EF5350"          # CELO PROBABLE / alarma
AZUL = "#4FA3F7"          # Leche
MORADO = "#A98BF0"        # MQTT / comunicación
BLANCO = "#FFFFFF"        # Texto sobre fondos de color (alarma, avisos)

# ---------------------------------------------------------------
# ESTADOS DE LA VACA (mismos textos que publica el firmware)
# ---------------------------------------------------------------
ESTADO_NORMAL = "NORMAL"
ESTADO_ALTA = "ACTIVIDAD_ALTA"
ESTADO_CELO = "CELO_PROBABLE"
ESTADO_CALIBRANDO = "CALIBRANDO"

# Texto y color con que se muestra cada estado
NOMBRE_ESTADO = {
    ESTADO_NORMAL: "Normal",
    ESTADO_ALTA: "Actividad alta",
    ESTADO_CELO: "Posible celo",
    ESTADO_CALIBRANDO: "Calibrando",
}
COLOR_ESTADO = {
    ESTADO_NORMAL: VERDE,
    ESTADO_ALTA: AMARILLO,
    ESTADO_CELO: ROJO,
    ESTADO_CALIBRANDO: TEXTO_SEC,
}

# ---------------------------------------------------------------
# ACTUALIZACIÓN PERIÓDICA
# ---------------------------------------------------------------
PERIODO_ACTUALIZACION_S = 0.5     # La interfaz se refresca 2 veces por segundo
VELOCIDADES = [1, 2, 5, 10]       # Multiplicadores del RELOJ de la simulación

# ---------------------------------------------------------------
# SIMULACIÓN
# ---------------------------------------------------------------
MODO_MANUAL = "manual"
MODO_ESCENARIO = "escenario"

# Comportamientos de la vaca: (nombre visible, movimiento extra en g, descripción)
COMPORTAMIENTOS = {
    "reposo": ("Reposo", 0.06, "Pastando o echada: movimiento normal"),
    "inquieta": ("Inquieta", 0.10, "Se mueve más de lo normal"),
    "celo": ("En celo", 0.20, "Monta, camina y se agita mucho más"),
}
MOVIMIENTO_MAXIMO = 0.30          # Tope del deslizador de ajuste fino (g)

# ---------------------------------------------------------------
# REBAÑO
# ---------------------------------------------------------------
MAX_VACAS = 5                     # Vacas que se pueden registrar a la vez
LARGO_NOMBRE_VACA = (2, 20)       # Caracteres mínimos y máximos del nombre
# Cada vaca se mueve un poco distinto (multiplica su movimiento): así cada
# una tiene su propia línea base, como en la realidad
FACTOR_INDIVIDUAL = (0.85, 1.20)

# Movimientos espontáneos (realismo): picos cortos como un susto o un empujón.
# Se dimensionaron para que suban como máximo a ACTIVIDAD ALTA y no disparen
# una falsa alarma de celo: la ventana los promedia. Su duración va en
# proporción a la ventana (hasta 15 % de ella): con la ventana de 5 s, un pico
# de 1.5 s pesaría el doble que con la de 10 s y daría falsas alarmas.
PROBABILIDAD_PICO = 0.004         # Por cada muestra de 100 ms (≈ un pico cada 25 s)
DURACION_PICO_S = (0.25, 0.75)
INTENSIDAD_PICO_G = (0.22, 0.30)
DURACION_SUSTO_S = 0.75           # Botón «Provocar un susto» y escenario
INTENSIDAD_SUSTO_G = 0.28
VARIACION_LENTA = 0.08            # ±8 % de variación lenta del movimiento
# Cada muestra varía alrededor del movimiento elegido. Con la ventana de 5 s
# se promedian la mitad de muestras que con 10 s: el rango se angosta en la
# proporción 1/√2 (antes 0.4 a 1.6) para que el promedio varíe lo mismo. Si
# no, una vaca «Inquieta» a veces llegaba a «Posible celo» (falsa alarma).
# Por lo mismo, «Inquieta» bajó de 0.105 a 0.10 g: queda en la mitad de la
# zona amarilla, lejos de los dos umbrales.
VARIACION_MUESTRA = (0.58, 1.42)

# Escenario de demostración: se ejecuta UNA vez, fase por fase.
# (nombre, comportamiento, duración en segundos simulados, descripción)
ESCENARIO = [
    ("Calibración y reposo", "reposo", 60,
     "El sistema aprende lo normal. A los 45 s la vaca se asusta: sube a amarillo, sin falsa alarma"),
    ("Inquieta", "inquieta", 40, "La vaca se mueve más: debería pasar a Actividad alta"),
    ("Posible celo", "celo", 60, "Movimiento muy alto: alarma de posible celo"),
    ("Recuperación", "reposo", 50, "Vuelve la calma: el estado regresa a Normal"),
]

# ---------------------------------------------------------------
# LÓGICA DE ACTIVIDAD (mismos valores que firmware/config.py)
# ---------------------------------------------------------------
INTERVALO_MUESTRA_S = 0.1         # El MPU6050 se lee cada 100 ms
# Ventana de 5 s: el estado responde rápido en la demostración con Wokwi.
# En un collar en el campo convendría una ventana más larga (menos sensible
# a sustos); es solo este número aquí y en firmware/config.py.
VENTANA_ACTIVIDAD_S = 5
VENTANAS_CALIBRACION = 3
SEGUNDOS_CALIBRACION = VENTANA_ACTIVIDAD_S * VENTANAS_CALIBRACION   # 15 s
ALFA_LINEA_BASE = 0.1
LINEA_BASE_MINIMA = 0.02          # g
UMBRAL_ACTIVIDAD_ALTA = 1.5
UMBRAL_CELO = 2.0
UMBRAL_CELO_MAXIMO = 5.0          # Límite superior aceptado al validar
# Histéresis: para BAJAR de estado la razón debe quedar este margen por
# debajo del umbral. Evita que el estado salte de un lado a otro cuando la
# razón está justo en el límite (p. ej. entra a ALTA con 1.5, sale con 1.3).
MARGEN_HISTERESIS = 0.2
VENTANAS_EN_GRAFICA = 60          # Ventanas que se dibujan (60 × 5 s = 5 minutos)
MUESTRAS_EN_GRAFICA = 100         # Muestras instantáneas que se dibujan (10 s)
LECTURAS_EN_GRAFICA = 60          # Lecturas de la balanza que se dibujan (6 s)

# ---------------------------------------------------------------
# BALANZA (mismos valores que firmware/config.py)
# ---------------------------------------------------------------
DENSIDAD_LECHE = 1.03             # kg por litro
FACTOR_CALIBRACION = 420.0        # Lecturas crudas por kg (celda de 50 kg de Wokwi)
MUESTRAS_ESTABILIDAD = 5
TOLERANCIA_ESTABLE_KG = 0.02
CAPACIDAD_BALDE_KG = 20.0         # Para dibujar el nivel del balde
PESO_CALIBRACION_MINIMO = 0.1     # kg: con menos, la lectura es casi solo ruido
PESO_CALIBRACION_MAXIMO = 50.0    # kg: capacidad de la celda
LITROS_MINIMOS_ORDENO = 0.05      # Con menos, el balde se considera vacío

# ---------------------------------------------------------------
# PUBLICACIÓN
# ---------------------------------------------------------------
INTERVALO_PUBLICACION_MS = 2000
INTERVALO_MINIMO_MS = 500         # Más seguido saturaría el broker
INTERVALOS_PUBLICACION_MS = [1000, 2000, 5000, 10000]

# ---------------------------------------------------------------
# TÓPICOS MQTT (los mismos del firmware; pruebas/test_configuracion.py lo
# revisa). Los usan el modo demostración y el cliente MQTT real.
# ---------------------------------------------------------------
PREFIJO = "utp_prog2_rt"


def topico_vaca(identificador, sufijo):
    """Cada collar publica en su propia rama: .../celo/vaca01/..., .../celo/vaca02/..."""
    return f"{PREFIJO}/celo/vaca{identificador}/{sufijo}"


TOPICO_ACTIVIDAD = topico_vaca("01", "actividad")
TOPICO_ESTADO = topico_vaca("01", "estado")
TOPICO_PESO = PREFIJO + "/leche/balanza/peso"
TOPICO_REGISTRO = PREFIJO + "/leche/balanza/registro"
TOPICO_CONEXION = PREFIJO + "/sistema/esp32/conexion"
TOPICO_CFG_UMBRAL = topico_vaca("01", "config/umbral")
TOPICO_CFG_MUESTREO = PREFIJO + "/celo/vaca01/config/muestreo"
TOPICO_CMD_TARA = PREFIJO + "/leche/balanza/cmd/tara"
TOPICO_CMD_CALIBRAR = PREFIJO + "/leche/balanza/cmd/calibrar"
TOPICO_CMD_BUZZER = PREFIJO + "/sistema/esp32/cmd/buzzer"
TOPICO_CMD_REGISTRAR = PREFIJO + "/leche/balanza/cmd/registrar"   # Igual que el pulsador
TOPICO_MOVIMIENTO = topico_vaca("01", "movimiento")            # Muestras cada 1 s
TOPICO_RESPUESTA = PREFIJO + "/sistema/esp32/respuesta"        # Resultado de cada comando
MENSAJES_GUARDADOS = 60           # Últimos mensajes MQTT que se conservan

# ---------------------------------------------------------------
# CONEXIÓN REAL CON LA ESP32 (modo ESP32)
# ---------------------------------------------------------------
# Broker público: Wokwi no puede ver un broker instalado en el PC.
# La variable de entorno MONITOR_BROKER permite usar otro (por ejemplo, uno
# local para pruebas) sin editar el código.
MQTT_BROKER = os.environ.get("MONITOR_BROKER", "broker.hivemq.com")
MQTT_PUERTO = 1883
MQTT_KEEPALIVE_S = 60
MQTT_CLIENTE_ID = "interfaz_utp"  # Se le agrega un sufijo aleatorio (debe ser único)
URL_WOKWI = "https://wokwi.com/projects/479736763890592769"
VACA_ESP32 = "01"                 # La vaca cuyo collar es la ESP32 de Wokwi
# Lo que la interfaz escucha: solo lo que PUBLICA la ESP32. Así no recibe de
# vuelta sus propios comandos ni lo que publican las vacas simuladas.
TOPICOS_DESDE_ESP32 = [
    TOPICO_ACTIVIDAD, TOPICO_ESTADO, TOPICO_MOVIMIENTO, TOPICO_PESO,
    TOPICO_REGISTRO, TOPICO_CONEXION, TOPICO_RESPUESTA,
]
# Comandos que van a la ESP32 de verdad (el umbral de las demás vacas es local)
COMANDOS_ESP32 = [
    TOPICO_CFG_UMBRAL, TOPICO_CFG_MUESTREO, TOPICO_CMD_TARA,
    TOPICO_CMD_CALIBRAR, TOPICO_CMD_REGISTRAR, TOPICO_CMD_BUZZER,
]

# Origen de los datos
ORIGEN_SIMULACION = "simulacion"
ORIGEN_ESP32 = "esp32"

# ---------------------------------------------------------------
# EVENTOS
# ---------------------------------------------------------------
EVENTO_ALERTA = "Alerta"
EVENTO_COMANDO = "Comando"
EVENTO_ORDENO = "Ordeño"
EVENTO_CONEXION = "Conexión"
EVENTO_SISTEMA = "Sistema"
TIPOS_EVENTO = [EVENTO_ALERTA, EVENTO_COMANDO, EVENTO_ORDENO, EVENTO_CONEXION, EVENTO_SISTEMA]
EVENTOS_GUARDADOS = 200

# ---------------------------------------------------------------
# HISTORIAL
# ---------------------------------------------------------------
# Periodos del filtro: (clave, texto, días hacia atrás; None = todo)
PERIODOS_HISTORIAL = [
    ("7", "7 días", 7),
    ("30", "30 días", 30),
    ("todo", "Todo", None),
]
# Origen de cada ordeño: cómo se muestra
NOMBRE_ORIGEN = {
    "pulsador": "Pulsador",
    "escenario": "Escenario",
    "ejemplo": "Ejemplo",
    "esp32": "ESP32 (Wokwi)",
}
DIAS_EN_GRAFICA = 7               # Barras de la gráfica de litros por día
FILAS_HISTORIAL = 100             # Filas que se dibujan como máximo en la tabla

# Exportación a CSV. Se usa ";" y coma decimal porque así lo abre Excel en
# español (Colombia); con "," y punto, Excel pondría todo en una columna.
CARPETA_EXPORTES = "exportes"     # Dentro de la carpeta interfaz/
# Guardado automático: cada ordeño se agrega a uno de estos archivos. La
# demostración usa otro para no mezclar datos inventados con los reales.
ARCHIVO_ORDENOS = "ordenos.csv"
ARCHIVO_ORDENOS_DEMO = "ordenos_demostracion.csv"
SEPARADOR_CSV = ";"
DECIMAL_CSV = ","
