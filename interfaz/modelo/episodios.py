# modelo/episodios.py
# Historial del monitoreo de celo: un registro por EPISODIO.
#
# Un episodio empieza cuando una vaca sale de Normal (pasa a Actividad alta o
# a Posible celo) y termina cuando vuelve a Normal. De cada episodio se guarda
# UN solo diccionario: inicio, duración, el estado más alto que alcanzó, la
# razón máxima y la respuesta del ganadero.
#
# ¿Por qué no guardar cada evaluación? Cada vaca se evalúa cada 10 s: con 5
# vacas serían 1,800 registros por hora y la lista crecería sin límite. Una vaca
# entra en celo más o menos cada 21 días, así que los episodios son pocos.
# Con MQTT real funciona igual: se arman con los mensajes del tópico .../estado.

from datetime import datetime, timedelta

import config

EN_ALERTA = (config.ESTADO_ALTA, config.ESTADO_CELO)


class RegistroCelos:

    def __init__(self):
        self.episodios = []               # Todos los episodios (diccionarios)
        self._abiertos = {}               # id de la vaca -> (episodio, tiempo de inicio)

    def evaluar(self, vaca, tiempo):
        """Se llama cada vez que se evalúa una ventana de la vaca.

        tiempo: segundos simulados (con el reloj ×10, la duración sale en tiempo simulado).
        """
        m = vaca.monitor
        en_alerta = m.estado in EN_ALERTA
        abierto = self._abiertos.get(vaca.id)

        if en_alerta and abierto is None:
            # Empieza un episodio
            episodio = {
                "vaca": vaca.id,
                "nombre_vaca": vaca.nombre,
                "inicio": datetime.now(),
                "fin": None,                  # None = en curso
                "duracion_s": 0.0,
                "estado_max": m.estado,
                "razon_max": m.razon,
                "respuesta": None,            # "confirmar", "falsa" o None
                "origen": "monitor",
            }
            self.episodios.append(episodio)
            self._abiertos[vaca.id] = (episodio, tiempo)
            return

        if abierto is None:
            return
        episodio, inicio = abierto
        episodio["duracion_s"] = tiempo - inicio
        if en_alerta:
            # Sigue en alerta: se guarda lo más alto que llegó
            episodio["razon_max"] = max(episodio["razon_max"], m.razon)
            if m.estado == config.ESTADO_CELO:
                episodio["estado_max"] = config.ESTADO_CELO
        else:
            # Volvió a Normal: termina el episodio
            episodio["fin"] = datetime.now()
            del self._abiertos[vaca.id]

    def responder(self, id_vaca, respuesta):
        """Pega la respuesta del ganadero al episodio en curso (o al último) de esa vaca."""
        episodio = self._abiertos.get(id_vaca, (None, 0))[0]
        if episodio is None:
            episodio = next((e for e in reversed(self.episodios) if e["vaca"] == id_vaca), None)
        if episodio is not None:
            episodio["respuesta"] = respuesta

    def cerrar(self, id_vaca, tiempo):
        """La vaca salió del rebaño: si tenía un episodio en curso, termina ahí."""
        abierto = self._abiertos.pop(id_vaca, None)
        if abierto:
            episodio, inicio = abierto
            episodio["duracion_s"] = tiempo - inicio
            episodio["fin"] = datetime.now()

    def cargar_ejemplos(self):
        """Episodios de días anteriores de la vaca 01, para que el historial no arranque vacío."""
        hoy = datetime.now().replace(second=0, microsecond=0)
        ejemplos = [
            # (días atrás, hora, minuto, duración en min, estado máximo, razón máx, respuesta)
            (5, 7, 40, 560, config.ESTADO_CELO, 3.42, "confirmar"),
            (3, 14, 10, 40, config.ESTADO_ALTA, 1.72, None),
            (1, 3, 25, 25, config.ESTADO_CELO, 2.16, "falsa"),
        ]
        for dias, hora, minuto, duracion, estado, razon, respuesta in ejemplos:
            inicio = (hoy - timedelta(days=dias)).replace(hour=hora, minute=minuto)
            self.episodios.append({
                "vaca": "01", "nombre_vaca": "Vaca 01",
                "inicio": inicio, "fin": inicio + timedelta(minutes=duracion),
                "duracion_s": duracion * 60.0,
                "estado_max": estado, "razon_max": razon,
                "respuesta": respuesta, "origen": "ejemplo",
            })
