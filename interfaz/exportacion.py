# exportacion.py
# Guarda el historial en archivos CSV que se abren con Excel:
#   - exportar_csv / exportar_csv_celos: el botón «Exportar CSV» del Historial
#     escribe un archivo nuevo con lo que se ve en la tabla.
#   - guardar_ordeno: cada ordeño se AGREGA solo a un archivo fijo
#     (ordenos.csv), así no se pierde aunque se cierre la aplicación.
#
# Está separado de la vista (igual que validacion.py) para que:
#   - se pueda probar sin abrir la interfaz,
#   - la vista solo decida CUÁNDO exportar, no CÓMO se escribe el archivo.

import csv
import os
from datetime import datetime

import config

ENCABEZADOS = ["Ordeño", "Fecha", "Hora", "Vaca", "Id vaca", "Litros", "Kg", "Origen"]
ENCABEZADOS_CELOS = ["Vaca", "Id vaca", "Inicio", "Fin", "Duración (min)", "Llegó a",
                     "Razón máxima", "Respuesta", "Origen"]
TEXTO_RESPUESTA = {"confirmar": "Confirmado", "falsa": "Falsa alarma", None: "Sin responder"}


def _numero(valor):
    """2 decimales con el separador decimal de config (coma para Excel en español)."""
    return f"{valor:.2f}".replace(".", config.DECIMAL_CSV)


def _carpeta(carpeta=None):
    """Carpeta de los CSV (la crea si no existe)."""
    if carpeta is None:
        # Ruta relativa a ESTE archivo, no a la carpeta desde donde se ejecutó
        carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), config.CARPETA_EXPORTES)
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def _escribir(prefijo, encabezados, filas, carpeta=None):
    """Escribe un CSV nuevo y devuelve su ruta.

    El nombre lleva fecha y hora (historial_20261118_153000.csv) para no
    sobrescribir exportaciones anteriores. Si no se puede escribir (permisos,
    disco lleno), lanza OSError: la vista lo atrapa y avisa al usuario.
    """
    ruta = os.path.join(_carpeta(carpeta), f"{prefijo}_{datetime.now():%Y%m%d_%H%M%S}.csv")

    # utf-8-sig agrega una marca al inicio para que Excel muestre bien la ñ y las tildes
    with open(ruta, "w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo, delimiter=config.SEPARADOR_CSV)
        escritor.writerow(encabezados)
        escritor.writerows(filas)
    return ruta


def _fila_ordeno(r):
    """Una fila del CSV de ordeños (la usan la exportación y el guardado automático)."""
    return [
        r["ordeno"],
        f"{r['fecha']:%Y-%m-%d}",
        f"{r['fecha']:%H:%M:%S}",
        r["nombre_vaca"],
        r["vaca"],
        _numero(r["litros"]),
        _numero(r["kg"]),
        config.NOMBRE_ORIGEN.get(r["origen"], r["origen"]),
    ]


def exportar_csv(registros, carpeta=None):
    """Ordeños: una fila por ordeño."""
    return _escribir("historial", ENCABEZADOS, (_fila_ordeno(r) for r in registros), carpeta)


def guardar_ordeno(registro, archivo, carpeta=None):
    """Agrega UN ordeño al final del archivo fijo y devuelve su ruta.

    Si el archivo no existe, primero escribe los encabezados. Se abre en modo
    "a" (agregar): lo anterior no se toca. Si Excel tiene el archivo abierto,
    Windows no deja escribir y se lanza OSError: el modelo lo atrapa y avisa.
    """
    ruta = os.path.join(_carpeta(carpeta), archivo)
    nuevo = not os.path.exists(ruta)
    with open(ruta, "a", newline="", encoding="utf-8-sig") as salida:
        escritor = csv.writer(salida, delimiter=config.SEPARADOR_CSV)
        if nuevo:
            escritor.writerow(ENCABEZADOS)
        escritor.writerow(_fila_ordeno(registro))
    return ruta


def exportar_csv_celos(episodios, carpeta=None):
    """Episodios de celo: una fila por episodio."""
    filas = ([
        e["nombre_vaca"],
        e["vaca"],
        f"{e['inicio']:%Y-%m-%d %H:%M}",
        f"{e['fin']:%Y-%m-%d %H:%M}" if e["fin"] else "En curso",
        _numero(e["duracion_s"] / 60),
        config.NOMBRE_ESTADO[e["estado_max"]],
        _numero(e["razon_max"]),
        TEXTO_RESPUESTA.get(e["respuesta"], "Sin responder")
        if e["estado_max"] == config.ESTADO_CELO else "No requiere",
        "Collar" if e["origen"] == "monitor" else "Ejemplo",
    ] for e in episodios)
    return _escribir("celos", ENCABEZADOS_CELOS, filas, carpeta)
