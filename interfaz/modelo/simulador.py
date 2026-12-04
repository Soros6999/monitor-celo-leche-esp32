# modelo/simulador.py
# Simulador del sistema completo: es el MODO DEMOSTRACIÓN (no necesita la ESP32)
# y la clase base de SistemaMQTT (modo ESP32).
#
# Hace lo mismo que el firmware:
#   - genera lecturas del acelerómetro y de la balanza,
#   - las procesa con MonitorActividad y BalanzaSimulada (misma lógica),
#   - "publica" los mismos mensajes JSON en los mismos tópicos MQTT,
#   - y obedece los mismos comandos (el registro del ordeño es registrar_ordeno()).
#
# Maneja un REBAÑO: una lista de objetos Vaca (modelo/vaca.py), cada uno con
# su collar, su línea base y sus tópicos. La balanza es una sola porque es la
# estación de ordeño que comparten todas las vacas.
#
# Tiene dos modos:
#   - MANUAL: el usuario elige el comportamiento de la vaca y la carga del
#     balde; se mantienen hasta que él los cambie.
#   - ESCENARIO: una demostración de 4 fases que se ejecuta UNA sola vez
#     sobre la vaca que esté seleccionada al iniciarlo.
#
# Las vistas solo usan estado() y ejecutar_comando(). Por eso SistemaMQTT
# (modelo/sistema_mqtt.py) hereda de esta clase y se conectó a la ESP32 real
# sin tocar las pantallas.

import json
import random
from datetime import datetime, timedelta

import config
from exportacion import guardar_ordeno
from modelo.balanza import BalanzaSimulada
from modelo.episodios import RegistroCelos
from modelo.vaca import Vaca
from validacion import validar_nombre


class Evento:
    """Un suceso del sistema con su fecha, tipo y descripción."""

    def __init__(self, tipo, mensaje, fecha=None):
        self.fecha = fecha or datetime.now()
        self.tipo = tipo
        self.mensaje = mensaje


class SimuladorSistema:

    # De dónde vienen los datos. SistemaMQTT (la subclase que se conecta a la
    # ESP32) lo cambia; las pantallas lo usan para explicarle al usuario.
    ORIGEN = config.ORIGEN_SIMULACION
    # Archivo donde se guarda solo cada ordeño (SistemaMQTT usa el de datos reales)
    ARCHIVO_ORDENOS = config.ARCHIVO_ORDENOS_DEMO

    def __init__(self):
        # El rebaño empieza con la vaca 01, la del prototipo físico
        self.vacas = [Vaca("01", "Vaca 01")]
        self.id_seleccionada = "01"       # Vaca que muestran las pantallas
        self._siguiente_id = 2            # Los identificadores no se reutilizan
        self.balanza = BalanzaSimulada(
            config.FACTOR_CALIBRACION, config.DENSIDAD_LECHE,
            config.MUESTRAS_ESTABILIDAD, config.TOLERANCIA_ESTABLE_KG,
        )

        self.tiempo = 0.0                 # Segundos simulados desde el arranque
        self.velocidad = 1                # Multiplicador del RELOJ (no del movimiento)
        self.conectado = True
        self.intervalo_publicacion_ms = config.INTERVALO_PUBLICACION_MS
        self._acumulado_publicacion = 0.0
        self._acumulado_muestra = 0.0

        self.modo = config.MODO_MANUAL
        self.espontaneos = False          # Picos cortos y variación lenta (en todas las vacas)

        # Escenario (se aplica a una vaca)
        self.vaca_escenario = None
        self.tiempo_escenario = 0.0
        self.fase = 0
        self._ordeno_escenario = False

        self.lecturas_kg = []             # Últimas lecturas de la balanza (gráfica de estabilidad)
        self.registros = []               # Ordeños: lista de diccionarios
        self.eventos = []                 # Lista de Evento
        self.mensajes = []                # Últimos mensajes "publicados" por MQTT
        self.respuestas = []              # Respuestas del ganadero a las alertas de celo
        self.celos = RegistroCelos()      # Historial del celo: un registro por episodio
        self.avisos = []                  # (texto, ok) que la interfaz debe mostrar una vez

        self._arrancar()

    def _arrancar(self):
        """Datos y eventos con que empieza la aplicación.

        En modo demostración se cargan ordeños y episodios de ejemplo para que
        el historial no arranque vacío. SistemaMQTT lo sobrescribe: con la
        ESP32 real los datos de ejemplo se verían inventados.
        """
        self._cargar_ordenos_de_ejemplo()
        self.celos.cargar_ejemplos()
        self.registrar_evento(config.EVENTO_SISTEMA, "Modo demostración iniciado con datos simulados")
        self.registrar_evento(config.EVENTO_CONEXION, "Conectado al broker (simulado)")
        self._publicar(config.TOPICO_CONEXION, "conectado")

    # =============================================================
    # Vacas del rebaño
    # =============================================================
    @property
    def vaca(self):
        """La vaca seleccionada: la que muestran las pantallas Vaca y Control."""
        return self.buscar_vaca(self.id_seleccionada) or self.vacas[0]

    def buscar_vaca(self, identificador):
        return next((v for v in self.vacas if v.id == identificador), None)

    def registrar_vaca(self, nombre=""):
        """Agrega una vaca al rebaño (máximo MAX_VACAS). Devuelve (ok, texto).

        El nombre es opcional: si viene vacío, la vaca se llama «Vaca 02»,
        «Vaca 03»... Si se escribe uno, el modelo lo vuelve a validar (no
        confía en que la vista lo hizo).
        """
        if len(self.vacas) >= config.MAX_VACAS:
            return False, f"El rebaño ya tiene el máximo de {config.MAX_VACAS} vacas"
        # Un identificador nuevo (02, 03...) que nunca se reutiliza: así los
        # ordeños de una vaca que salió no se mezclan con los de una nueva
        identificador = f"{self._siguiente_id:02d}"
        if not (nombre or "").strip():
            nombre = f"Vaca {identificador}"
        nombre, error = validar_nombre(nombre, [v.nombre for v in self.vacas],
                                       *config.LARGO_NOMBRE_VACA)
        if error:
            return False, error
        self._siguiente_id += 1
        vaca = Vaca(identificador, nombre, random.uniform(*config.FACTOR_INDIVIDUAL))
        self.vacas.append(vaca)
        self.registrar_evento(config.EVENTO_SISTEMA,
                              f"{vaca.etiqueta} registrada en el rebaño: calibrando su línea base")
        return True, f"{vaca.etiqueta} registrada. Su collar aprende lo normal en {config.SEGUNDOS_CALIBRACION} s"

    def quitar_vaca(self, identificador):
        """Saca una vaca del rebaño. Sus ordeños se conservan en el historial."""
        vaca = self.buscar_vaca(identificador)
        if vaca is None:
            return False, "Esa vaca no está en el rebaño"
        if len(self.vacas) == 1:
            return False, "El rebaño debe tener al menos una vaca"
        if self.modo == config.MODO_ESCENARIO and self.vaca_escenario is vaca:
            return False, f"Detenga el escenario antes de quitar a {vaca.etiqueta}"
        self.vacas.remove(vaca)
        self.celos.cerrar(vaca.id, self.tiempo)
        if self.id_seleccionada == identificador:
            self.id_seleccionada = self.vacas[0].id
        self.registrar_evento(config.EVENTO_SISTEMA, f"{vaca.etiqueta} salió del rebaño")
        return True, f"{vaca.etiqueta} salió del rebaño. Sus ordeños siguen en el historial"

    def seleccionar_vaca(self, identificador):
        """Cambia la vaca que muestran las pantallas Vaca y Control."""
        if self.buscar_vaca(identificador) is None:
            return False
        self.id_seleccionada = identificador
        return True

    # =============================================================
    # Avance del tiempo
    # =============================================================
    def avanzar(self, dt_real):
        """Avanza la simulación dt_real segundos multiplicados por la velocidad
        del reloj. Se divide en pasos de 100 ms, igual que el firmware lee el
        MPU6050 cada 100 ms."""
        self._acumulado_muestra += dt_real * self.velocidad
        while self._acumulado_muestra >= config.INTERVALO_MUESTRA_S - 1e-9:
            self._acumulado_muestra -= config.INTERVALO_MUESTRA_S
            self._paso(config.INTERVALO_MUESTRA_S)

    def _paso(self, dt):
        self.tiempo += dt
        if self.modo == config.MODO_ESCENARIO:
            self._avanzar_escenario(dt)

        # Tareas 1 y 3 del firmware, en el collar de CADA vaca: leer el
        # acelerómetro y, al cerrar la ventana, evaluar el estado y publicar
        for vaca in self.vacas:
            cerro_ventana, estado_anterior = vaca.paso(dt, self.tiempo, self.espontaneos)
            if cerro_ventana:
                self._al_cerrar_ventana(vaca, estado_anterior)

        # Tarea 2: leer la balanza (una sola, compartida)
        self.balanza.actualizar()
        if self.balanza.lecturas:
            self.lecturas_kg.append(self.balanza.lecturas[-1])
        if len(self.lecturas_kg) > config.LECTURAS_EN_GRAFICA:
            self.lecturas_kg.pop(0)

        self._publicar_peso(dt)

    def _publicar_peso(self, dt):
        """Tarea 4 del firmware: publicar el peso cada intervalo.

        Es un método aparte porque con la ESP32 real el peso lo publica ella:
        SistemaMQTT lo sobrescribe para no hacerlo dos veces.
        """
        self._acumulado_publicacion += dt * 1000
        if self._acumulado_publicacion >= self.intervalo_publicacion_ms:
            self._acumulado_publicacion = 0.0
            self._publicar(config.TOPICO_PESO, {
                "kg": round(self.balanza.peso_kg(), 2) + 0.0,     # + 0.0 evita "-0.0"
                "litros": round(self.balanza.litros(), 2) + 0.0,
                "estable": self.balanza.es_estable(),
            })

    def _al_cerrar_ventana(self, vaca, estado_anterior):
        m = vaca.monitor
        if m.calibrando:
            return
        if not vaca.remota:
            # Una vaca remota ya publicó sus datos desde la ESP32
            self._publicar_ventana(vaca)

        if estado_anterior == config.ESTADO_CALIBRANDO:
            self.registrar_evento(config.EVENTO_SISTEMA,
                                  f"{vaca.etiqueta}: línea base calibrada en {m.linea_base:.4f} g")
            # Lo que sigue se compara con Normal. Una vaca simulada siempre
            # termina la calibración en Normal; la de la ESP32 puede llegar ya
            # en celo (la app se abrió en medio de un episodio) y debe avisar.
            estado_anterior = config.ESTADO_NORMAL
        if m.estado != estado_anterior:
            nombre = config.NOMBRE_ESTADO[m.estado]
            tipo = config.EVENTO_ALERTA if m.estado != config.ESTADO_NORMAL else config.EVENTO_SISTEMA
            self.registrar_evento(tipo, f"{vaca.etiqueta}: {nombre} (razón {m.razon:.2f})")
            if m.estado == config.ESTADO_CELO:
                vaca.alerta_pendiente = True      # La interfaz debe avisar de esta vaca
        # La alarma vuelve a sonar en un nuevo episodio de celo
        if m.estado != config.ESTADO_CELO:
            vaca.buzzer_silenciado = False
            vaca.alerta_pendiente = False
        self.celos.evaluar(vaca, self.tiempo)

    def _publicar_ventana(self, vaca):
        """Lo que publica el collar al cerrar cada ventana (tarea 3 del firmware)."""
        m = vaca.monitor
        self._publicar(vaca.topico("actividad"), {
            "actividad": round(m.actividad, 4),
            "linea_base": round(m.linea_base, 4),
            "razon": round(m.razon, 2),
        })
        self._publicar(vaca.topico("estado"), {"estado": m.estado, "umbral": m.umbral_celo})

    def provocar_pico(self, duracion=None, intensidad=None):
        """Un susto en la vaca seleccionada (botón de la pantalla Control)."""
        self.vaca.provocar_pico(duracion, intensidad)

    # =============================================================
    # Modo manual
    # =============================================================
    def fijar_comportamiento(self, clave, vaca=None):
        """Reposo / Inquieta / En celo. Se mantiene hasta que se cambie."""
        vaca = vaca or self.vaca
        vaca.fijar_comportamiento(clave)
        nombre = config.COMPORTAMIENTOS[clave][0]
        self.registrar_evento(config.EVENTO_SISTEMA, f"Simulación: {vaca.etiqueta} pasa a «{nombre}»")

    def fijar_movimiento(self, g):
        """Ajuste fino del movimiento de la vaca seleccionada (deslizador)."""
        self.vaca.fijar_movimiento(g)

    def fijar_carga(self, kg):
        self.balanza.fijar_carga(kg)

    def cambiar_espontaneos(self, activo):
        self.espontaneos = activo
        texto = "activados" if activo else "desactivados"
        self.registrar_evento(config.EVENTO_SISTEMA, f"Movimientos espontáneos {texto}")

    def cambiar_velocidad(self, velocidad):
        self.velocidad = velocidad
        self.registrar_evento(config.EVENTO_SISTEMA, f"Reloj de la simulación: ×{velocidad}")

    # =============================================================
    # Escenario de demostración
    # =============================================================
    def iniciar_escenario(self):
        self.vaca_escenario = self.vaca   # El escenario se aplica a la vaca seleccionada
        self.modo = config.MODO_ESCENARIO
        self.tiempo_escenario = 0.0
        self.fase = 0
        self._ordeno_escenario = False
        self._aplicar_fase()
        self.registrar_evento(config.EVENTO_SISTEMA,
                              f"Escenario de demostración iniciado con {self.vaca_escenario.etiqueta}")

    def detener_escenario(self, terminado=False):
        self.modo = config.MODO_MANUAL
        self.fijar_comportamiento("reposo", self.vaca_escenario)
        self.balanza.fijar_carga(0)
        texto = "Escenario de demostración terminado" if terminado else "Escenario detenido: modo manual"
        self.registrar_evento(config.EVENTO_SISTEMA, texto)

    def _aplicar_fase(self):
        self.vaca_escenario.fijar_comportamiento(config.ESCENARIO[self.fase][1])

    def _avanzar_escenario(self, dt):
        self.tiempo_escenario += dt
        # ¿Terminó la fase actual?
        fin_fase = sum(f[2] for f in config.ESCENARIO[:self.fase + 1])
        if self.tiempo_escenario >= fin_fase:
            if self.fase + 1 >= len(config.ESCENARIO):
                self.detener_escenario(terminado=True)
                return
            self.fase += 1
            self._aplicar_fase()
            self.registrar_evento(config.EVENTO_SISTEMA,
                                  f"Escenario: fase {self.fase + 1} — {config.ESCENARIO[self.fase][0]}")
        t = self.tiempo_escenario
        # A los 45 s la vaca se asusta: un pico corto que NO debe dar alarma
        if 45 <= t < 45 + dt * 1.5 and self.fase == 0:
            self.vaca_escenario.provocar_pico(config.DURACION_SUSTO_S, config.INTENSIDAD_SUSTO_G)
            self.registrar_evento(config.EVENTO_SISTEMA, "Escenario: la vaca se asusta y corre un momento")
        # Un ordeño durante la primera fase, para mostrar la balanza
        if 15 <= t < 45:
            self.balanza.fijar_carga(9.0 * config.DENSIDAD_LECHE)
        elif t >= 55:
            self.balanza.fijar_carga(0)
        if 40 <= t < 50 and not self._ordeno_escenario:
            if self.registrar_ordeno(origen="escenario", vaca=self.vaca_escenario)[0]:
                self._ordeno_escenario = True

    def info_escenario(self):
        """Fase actual, tiempo restante y progreso total, para mostrarlo en pantalla."""
        if self.modo != config.MODO_ESCENARIO:
            return None
        fin_fase = sum(f[2] for f in config.ESCENARIO[:self.fase + 1])
        total = sum(f[2] for f in config.ESCENARIO)
        nombre, _, _, descripcion = config.ESCENARIO[self.fase]
        return {
            "vaca": self.vaca_escenario.etiqueta,
            "fase": self.fase,
            "total_fases": len(config.ESCENARIO),
            "nombre": nombre,
            "descripcion": descripcion,
            "restante": max(fin_fase - self.tiempo_escenario, 0),
            "progreso": min(self.tiempo_escenario / total, 1.0),
        }

    # =============================================================
    # Comandos (los que recibe el firmware por MQTT, menos el de registrar)
    # =============================================================
    def ejecutar_comando(self, topico, mensaje):
        """Procesa un comando como lo haría procesar_comando() en la ESP32.

        Devuelve (ok, texto) para que la interfaz informe el resultado.
        """
        if not self._hay_conexion(topico):
            return False, "Sin conexión con la ESP32: el comando no se pudo enviar"

        vaca = self._vaca_del_topico(topico, "config/umbral")
        if vaca:
            valor = float(mensaje)
            if not vaca.monitor.cambiar_umbral_celo(valor):
                return False, f"Umbral rechazado: debe ser mayor que {vaca.monitor.umbral_alta}"
            texto = f"{vaca.etiqueta}: umbral de celo cambiado a {valor:.2f}"
        elif topico == config.TOPICO_CFG_MUESTREO:
            valor = int(mensaje)
            if valor < config.INTERVALO_MINIMO_MS:
                return False, f"El intervalo mínimo es {config.INTERVALO_MINIMO_MS} ms"
            self.intervalo_publicacion_ms = valor
            texto = f"Intervalo de publicación: {valor / 1000:g} s"
        elif topico == config.TOPICO_CMD_TARA:
            self.balanza.tara()
            texto = "Tara realizada: la balanza quedó en cero"
        elif topico == config.TOPICO_CMD_CALIBRAR:
            peso = float(mensaje)
            if not self.balanza.calibrar(peso):
                return False, "Calibración rechazada: ponga el peso conocido sobre la balanza"
            texto = f"Balanza calibrada con {peso:.2f} kg (factor {self.balanza.factor:.1f})"
        elif topico == config.TOPICO_CMD_BUZZER:
            silenciar = (mensaje == "silenciar")
            for v in self.vacas:
                v.buzzer_silenciado = silenciar
            texto = "Buzzer silenciado" if silenciar else "Buzzer activado"
        else:
            return False, "Comando desconocido"

        self.registrar_evento(config.EVENTO_COMANDO, texto)
        return True, texto

    def _hay_conexion(self, topico):
        """¿Se puede ejecutar este comando? Aquí todo depende de la ESP32
        simulada; en SistemaMQTT las vacas simuladas no dependen de ella."""
        return self.conectado

    def _vaca_del_topico(self, topico, sufijo):
        """¿El tópico es el de alguna vaca? Ej.: .../celo/vaca02/config/umbral -> vaca 02."""
        return next((v for v in self.vacas if v.topico(sufijo) == topico), None)

    # =============================================================
    # Acciones que no existen como comando MQTT
    # =============================================================
    def registrar_ordeno(self, origen="pulsador", vaca=None):
        """Equivale a presionar el pulsador de la balanza. El ordeño queda a
        nombre de la vaca seleccionada (o de la que se indique)."""
        vaca = vaca or self.vaca
        if not self.balanza.es_estable() or self.balanza.litros() <= config.LITROS_MINIMOS_ORDENO:
            return False, "No se registró: el peso no está estable o el balde está vacío"
        litros = self.balanza.litros()
        registro = {
            "ordeno": len(self.registros) + 1,
            "fecha": datetime.now(),
            "litros": round(litros, 2),
            "kg": round(self.balanza.peso_kg(), 2),
            "origen": origen,
            "vaca": vaca.id,
            "nombre_vaca": vaca.nombre,
        }
        self._agregar_registro(registro)
        self._publicar(config.TOPICO_REGISTRO, {
            "ordeno": registro["ordeno"],
            "vaca": vaca.id,
            "litros": registro["litros"],
            "total": round(sum(r["litros"] for r in self.registros), 2),
        })
        texto = f"Ordeño #{registro['ordeno']} de {vaca.etiqueta}: {registro['litros']:.2f} L"
        if origen == "escenario":
            texto += " (escenario)"
        self.registrar_evento(config.EVENTO_ORDENO, texto)
        return True, texto

    def _agregar_registro(self, registro):
        """Agrega un ordeño al historial y lo guarda en el CSV en ese momento.

        Si el archivo no se puede escribir (por ejemplo, está abierto en
        Excel), el ordeño sigue en el historial y se avisa al usuario.
        """
        self.registros.append(registro)
        try:
            guardar_ordeno(registro, self.ARCHIVO_ORDENOS)
        except OSError:
            texto = (f"El ordeño #{registro['ordeno']} no se pudo guardar en {self.ARCHIVO_ORDENOS}: "
                     "cierre el archivo si está abierto en Excel")
            self.registrar_evento(config.EVENTO_SISTEMA, texto)
            self.avisos.append((texto, False))

    def responder_alerta(self, respuesta, identificador=None):
        """Lo que el ganadero responde a la alerta de posible celo de una vaca."""
        vaca = self.buscar_vaca(identificador) or self.vaca
        textos = {
            "confirmar": "celo confirmado por el ganadero (observado)",
            "falsa": "alerta marcada como falsa alarma por el ganadero",
        }
        self.registrar_evento(config.EVENTO_ALERTA, f"{vaca.etiqueta}: {textos[respuesta]}")
        # Se guarda también como dato (no solo como texto) para el historial
        self.respuestas.append({
            "fecha": datetime.now(),
            "respuesta": respuesta,
            "razon": round(vaca.monitor.razon, 2),
            "vaca": vaca.id,
            "nombre_vaca": vaca.nombre,
        })
        self.celos.responder(vaca.id, respuesta)
        vaca.buzzer_silenciado = True
        vaca.alerta_pendiente = False

    def posponer_alerta(self, identificador=None):
        """«Silenciar y revisar luego»: calla el buzzer de esa vaca sin responder."""
        vaca = self.buscar_vaca(identificador) or self.vaca
        vaca.buzzer_silenciado = True
        vaca.alerta_pendiente = False
        self.registrar_evento(config.EVENTO_ALERTA, f"{vaca.etiqueta}: alerta silenciada para revisar luego")

    def cambiar_conexion(self, conectado):
        if conectado == self.conectado:
            return
        self.conectado = conectado
        if conectado:
            self.registrar_evento(config.EVENTO_CONEXION, "Conexión restablecida")
            self._publicar(config.TOPICO_CONEXION, "conectado")
        else:
            # Last Will: el broker avisa que la ESP32 se desconectó
            self.registrar_evento(config.EVENTO_CONEXION, "Conexión perdida (Last Will: desconectado)")

    # =============================================================
    # Registro de eventos y mensajes
    # =============================================================
    def tomar_avisos(self):
        """Mensajes que la interfaz muestra UNA vez (por ejemplo, la respuesta
        de la ESP32 a un comando, que llega después de enviarlo)."""
        avisos, self.avisos = self.avisos, []
        return avisos

    def registrar_evento(self, tipo, mensaje):
        self.eventos.append(Evento(tipo, mensaje))
        if len(self.eventos) > config.EVENTOS_GUARDADOS:
            self.eventos.pop(0)

    def _publicar(self, topico, datos):
        """Imita mqtt.publicar(): guarda el mensaje como lo enviaría la ESP32."""
        if not self.conectado:
            return
        carga = datos if isinstance(datos, str) else json.dumps(datos)
        self.mensajes.append({"fecha": datetime.now(), "topico": topico, "carga": carga})
        if len(self.mensajes) > config.MENSAJES_GUARDADOS:
            self.mensajes.pop(0)

    def _cargar_ordenos_de_ejemplo(self):
        """Ordeños de los 5 días anteriores (dos por día), marcados como ejemplo,
        para que el historial no arranque vacío."""
        hoy = datetime.now().replace(minute=0, second=0, microsecond=0)
        for dias in range(5, 0, -1):
            for hora in (5, 16):
                fecha = (hoy - timedelta(days=dias)).replace(hour=hora)
                litros = round(random.uniform(7.0, 11.5), 2)
                self.registros.append({
                    "ordeno": len(self.registros) + 1,
                    "fecha": fecha,
                    "litros": litros,
                    "kg": round(litros * config.DENSIDAD_LECHE, 2),
                    "origen": "ejemplo",
                    "vaca": "01",
                    "nombre_vaca": "Vaca 01",
                })

    # =============================================================
    # Estado completo para las vistas
    # =============================================================
    def estado(self):
        """Fotografía del sistema que reciben las pantallas en actualizar().

        Las claves de actividad (estado, razón, línea base...) son las de la
        vaca SELECCIONADA, igual que antes: así las pantallas que muestran una
        sola vaca no tuvieron que cambiar. "vacas" trae el resumen de todo el rebaño.
        """
        v, b = self.vaca, self.balanza
        m = v.monitor
        en_celo = [x for x in self.vacas if x.monitor.estado == config.ESTADO_CELO]
        pendiente = next((x for x in self.vacas if x.alerta_pendiente), None)
        hoy = datetime.now().date()
        return {
            "tiempo": self.tiempo,
            "velocidad": self.velocidad,
            "conectado": self.conectado,
            "origen": self.ORIGEN,
            # Rebaño
            "vaca": {"id": v.id, "nombre": v.nombre, "etiqueta": v.etiqueta, "remota": v.remota},
            "max_vacas": config.MAX_VACAS,
            "vacas": [x.resumen(sum(r["litros"] for r in self.registros
                                    if r["vaca"] == x.id and r["fecha"].date() == hoy))
                      for x in self.vacas],
            # Simulación
            "modo": self.modo,
            "comportamiento": v.comportamiento,
            "movimiento_simulado": v.movimiento,
            "espontaneos": self.espontaneos,
            "en_pico": v.en_pico,
            "picos": v.picos,
            "escenario": self.info_escenario(),
            # Actividad de la vaca seleccionada
            "estado": m.estado,
            "motivo": m.motivo,
            "actividad": m.actividad,
            "linea_base": m.linea_base,
            "razon": m.razon,
            "umbral_celo": m.umbral_celo,
            "umbral_alta": m.umbral_alta,
            "margen": m.margen,
            "calibrando": m.calibrando,
            "progreso_calibracion": m.progreso_calibracion(),
            "progreso_ventana": m.progreso_ventana(),
            "segundos_para_evaluar": m.segundos_para_evaluar(),
            "muestras_ventana": m.muestras,
            "ventanas": list(m.ventanas),
            "movimientos": list(v.movimientos),
            # Balanza
            "kg": b.peso_kg(),
            "litros": b.litros(),
            "estable": b.es_estable(),
            "carga_objetivo": b.carga_objetivo,
            "factor": b.factor,
            "lecturas_kg": list(self.lecturas_kg),
            "tolerancia_kg": b.tolerancia,
            "ultimas_lecturas": list(b.lecturas),
            # Alarma: hay alarma si CUALQUIER vaca está en posible celo
            "alarma": bool(en_celo),
            "vacas_en_celo": [x.resumen() for x in en_celo],
            "alerta_pendiente": pendiente.resumen() if pendiente else None,
            "buzzer_sonando": any(not x.buzzer_silenciado for x in en_celo),
            "buzzer_silenciado": all(x.buzzer_silenciado for x in en_celo) if en_celo
                                 else v.buzzer_silenciado,
            # Datos acumulados
            "registros": list(self.registros),
            "eventos": list(self.eventos),
            "mensajes": list(self.mensajes),
            "respuestas": list(self.respuestas),
            "episodios": list(self.celos.episodios),
            "intervalo_publicacion_ms": self.intervalo_publicacion_ms,
        }
