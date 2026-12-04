# validacion.py
# Validación de los datos que el usuario escribe en los campos de texto.
#
# Cada función recibe el texto tal como lo escribió el usuario y devuelve
# una tupla (valor, error):
#   - si el dato es válido:   (número, None)
#   - si no lo es:            (None, "mensaje que explica qué corregir")
# Así la vista puede mostrar el error debajo del campo y no enviar el comando.

import re

# Letras (con tildes y ñ), números, espacios y guiones
PATRON_NOMBRE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 -]+$")


def validar_decimal(texto, minimo, maximo, nombre="El valor", incluir_minimo=True, decimales=None):
    """Valida un número decimal dentro de un rango.

    Acepta coma o punto como separador decimal ("1,8" o "1.8"),
    porque en Colombia se escribe con coma.

    decimales: si el valor se va a enviar redondeado, se redondea ANTES de
    revisar el rango. Si no, 1.504 pasaría como «mayor que 1.5» y se
    enviaría como 1.50, que sí se rechaza.
    """
    texto = (texto or "").strip().replace(",", ".")
    if texto == "":
        return None, f"{nombre} es obligatorio"
    try:
        valor = float(texto)
    except ValueError:
        return None, "Escriba solo números, por ejemplo 1.8"
    if valor != valor or valor in (float("inf"), float("-inf")):   # NaN o infinito
        return None, "Escriba un número válido"
    if decimales is not None:
        valor = round(valor, decimales)
    if incluir_minimo and valor < minimo:
        return None, f"Debe ser como mínimo {minimo:g}"
    if not incluir_minimo and valor <= minimo:
        return None, f"Debe ser mayor que {minimo:g}"
    if valor > maximo:
        return None, f"Debe ser como máximo {maximo:g}"
    return valor, None


def validar_nombre(texto, existentes, minimo, maximo, nombre="El nombre"):
    """Valida el nombre de una vaca nueva.

    Quita los espacios repetidos, revisa el largo y los caracteres, y que no
    exista ya otra vaca con el mismo nombre (sin importar mayúsculas).
    """
    limpio = " ".join((texto or "").split())
    if limpio == "":
        return None, f"{nombre} es obligatorio"
    if len(limpio) < minimo:
        return None, f"Debe tener al menos {minimo} caracteres"
    if len(limpio) > maximo:
        return None, f"Debe tener como máximo {maximo} caracteres"
    if not PATRON_NOMBRE.match(limpio):
        return None, "Use solo letras, números, espacios o guiones"
    if limpio.lower() in (e.lower() for e in existentes):
        return None, f"Ya hay una vaca llamada «{limpio}»"
    return limpio, None
