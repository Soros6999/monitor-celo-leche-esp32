# pruebas/test_configuracion.py
# El firmware (MicroPython) y la interfaz (Python) tienen cada uno su
# config.py: la ESP32 no puede importar archivos del PC. Esta prueba revisa
# que los valores compartidos sean IGUALES en los dos, para que un cambio en
# uno (por ejemplo, la ventana de actividad) no se olvide en el otro.

import os
import runpy

import config as interfaz

RUTA_FIRMWARE = os.path.join(os.path.dirname(__file__), "..", "firmware", "config.py")
firmware = runpy.run_path(RUTA_FIRMWARE)      # Se lee como un diccionario de valores

# (nombre en el firmware, valor esperado según la interfaz)
EQUIVALENTES = [
    ("INTERVALO_LECTURA_MPU_MS", interfaz.INTERVALO_MUESTRA_S * 1000),
    ("VENTANA_ACTIVIDAD_MS", interfaz.VENTANA_ACTIVIDAD_S * 1000),
    ("VENTANAS_CALIBRACION", interfaz.VENTANAS_CALIBRACION),
    ("ALFA_LINEA_BASE", interfaz.ALFA_LINEA_BASE),
    ("LINEA_BASE_MINIMA", interfaz.LINEA_BASE_MINIMA),
    ("UMBRAL_ACTIVIDAD_ALTA", interfaz.UMBRAL_ACTIVIDAD_ALTA),
    ("UMBRAL_CELO", interfaz.UMBRAL_CELO),
    ("MARGEN_HISTERESIS", interfaz.MARGEN_HISTERESIS),
    ("DENSIDAD_LECHE", interfaz.DENSIDAD_LECHE),
    ("FACTOR_CALIBRACION", interfaz.FACTOR_CALIBRACION),
    ("MUESTRAS_ESTABILIDAD", interfaz.MUESTRAS_ESTABILIDAD),
    ("TOLERANCIA_ESTABLE_KG", interfaz.TOLERANCIA_ESTABLE_KG),
    ("INTERVALO_PUBLICACION_MS", interfaz.INTERVALO_PUBLICACION_MS),
    ("INTERVALO_MINIMO_MS", interfaz.INTERVALO_MINIMO_MS),
    ("LITROS_MINIMOS_ORDENO", interfaz.LITROS_MINIMOS_ORDENO),
    ("PREFIJO", interfaz.PREFIJO),
]


def test_la_logica_usa_los_mismos_valores_en_firmware_e_interfaz():
    distintos = [nombre for nombre, esperado in EQUIVALENTES if firmware[nombre] != esperado]
    assert not distintos, f"Valores distintos entre firmware e interfaz: {distintos}"


def test_estados_y_topicos_se_escriben_igual():
    comunes = [n for n in firmware if n.startswith(("ESTADO_", "TOPICO_")) and hasattr(interfaz, n)]
    assert len(comunes) >= 15                    # 3 estados y 13 tópicos
    distintos = [n for n in comunes if firmware[n] != getattr(interfaz, n)]
    assert not distintos, f"Textos distintos entre firmware e interfaz: {distintos}"
