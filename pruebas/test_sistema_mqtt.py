# pruebas/test_sistema_mqtt.py
# Pruebas de la integración con la ESP32 SIN internet ni broker.
#
# SistemaMQTT recibe el cliente MQTT por parámetro (inyección de dependencias).
# Aquí se le pasa un ClienteFalso: tiene los mismos métodos que ClienteMQTT,
# pero en vez de hablar con el broker guarda lo que se publica y deja
# "inventar" mensajes como si los mandara la ESP32. Así se prueban casos
# difíciles de provocar a mano: mensajes rotos, la ESP32 que se reinicia,
# el broker que se cae...

import json

import pytest

import config
from modelo.cliente_mqtt import ClienteMQTT
from modelo.sistema_mqtt import SistemaMQTT


class ClienteFalso:
    def __init__(self):
        self.broker, self.puerto, self.cliente_id = "falso", 1883, "interfaz_prueba"
        self.conectado = False
        self.pendientes = []
        self.publicados = []

    def conectar(self):
        self.conectado = True
        self.pendientes.append((ClienteMQTT.AVISO_BROKER, "conectado"))

    def publicar(self, topico, mensaje):
        if not self.conectado:
            return False
        self.publicados.append((topico, mensaje))
        return True

    def recibir_pendientes(self):
        mensajes, self.pendientes = self.pendientes, []
        return mensajes

    # Ayudas para las pruebas: "la ESP32 publica..."
    def llega(self, topico, datos):
        self.pendientes.append((topico, datos if isinstance(datos, str) else json.dumps(datos)))


@pytest.fixture
def sistema():
    """Sistema con la ESP32 conectada y ya calibrada en estado NORMAL."""
    cliente = ClienteFalso()
    s = SistemaMQTT(cliente)
    cliente.llega(config.TOPICO_CONEXION, "conectado")
    evaluar(s, 0.02, 0.02, "NORMAL")
    return s


def evaluar(s, actividad, linea_base, estado, umbral=2.0):
    """La ESP32 cierra una ventana: publica actividad y luego estado."""
    s.cliente.llega(config.TOPICO_ACTIVIDAD, {"actividad": actividad, "linea_base": linea_base,
                                              "razon": round(actividad / linea_base, 2)})
    s.cliente.llega(config.TOPICO_ESTADO, {"estado": estado, "umbral": umbral})
    s.avanzar(0.5)


def test_arranca_conectado_y_con_la_vaca_01_remota(sistema):
    d = sistema.estado()
    assert d["origen"] == config.ORIGEN_ESP32
    assert d["conectado"] and d["broker"]["conectado"]
    assert d["vacas"][0]["remota"]
    assert d["estado"] == config.ESTADO_NORMAL


def test_el_celo_de_la_esp32_dispara_la_alerta_y_el_episodio(sistema):
    evaluar(sistema, 0.06, 0.02, "CELO_PROBABLE")
    d = sistema.estado()
    assert d["alarma"] and d["alerta_pendiente"]["id"] == "01"
    episodio = [e for e in d["episodios"] if e["origen"] == "monitor"][-1]
    assert episodio["vaca"] == "01" and episodio["fin"] is None


def test_mensajes_rotos_no_detienen_la_interfaz(sistema):
    sistema.cliente.llega(config.TOPICO_ESTADO, "esto no es json")
    sistema.cliente.llega(config.TOPICO_ESTADO, {"estado": "BAILANDO"})
    sistema.cliente.llega(config.TOPICO_PESO, {"litros": 3})          # Falta "kg"
    sistema.cliente.llega(config.TOPICO_MOVIMIENTO, "[1, 2]")          # JSON, pero no un objeto
    sistema.avanzar(0.5)
    ignorados = [e for e in sistema.eventos if "Mensaje ignorado" in e.mensaje]
    assert len(ignorados) == 4
    assert sistema.estado()["estado"] == config.ESTADO_NORMAL


def test_movimiento_en_vivo_y_reinicio_de_la_esp32(sistema):
    evaluar(sistema, 0.06, 0.02, "CELO_PROBABLE")
    sistema.cliente.llega(config.TOPICO_MOVIMIENTO, {"muestras": [0.1] * 10, "progreso": 0.1,
                                                     "calibrando": True, "ventanas_calibradas": 0})
    sistema.avanzar(0.5)
    d = sistema.estado()
    assert d["calibrando"] and d["movimientos"][-1] == 0.1
    assert any("se reinició" in e.mensaje for e in sistema.eventos)
    assert all(e["fin"] is not None for e in d["episodios"])          # Se cerró el episodio


def test_ordeno_de_la_esp32_queda_a_nombre_de_la_vaca_seleccionada(sistema):
    sistema.registrar_vaca("Lola")
    sistema.seleccionar_vaca("02")
    sistema.cliente.llega(config.TOPICO_REGISTRO, {"ordeno": 1, "litros": 7.77, "total": 7.77})
    sistema.avanzar(0.5)
    registro = sistema.registros[-1]
    assert (registro["vaca"], registro["litros"], registro["origen"]) == ("02", 7.77, "esp32")


def test_comandos_validos_se_publican_y_la_respuesta_se_avisa(sistema):
    ok, _ = sistema.ejecutar_comando(config.TOPICO_CFG_UMBRAL, "1.80")
    assert ok and sistema.cliente.publicados[-1] == (config.TOPICO_CFG_UMBRAL, "1.80")
    sistema.cliente.llega(config.TOPICO_RESPUESTA, {"comando": "x", "ok": True, "texto": "Umbral cambiado"})
    sistema.avanzar(0.5)
    assert sistema.tomar_avisos() == [("ESP32: Umbral cambiado", True)]
    assert sistema.tomar_avisos() == []                                # Se muestra una sola vez


@pytest.mark.parametrize("topico, mensaje", [
    (config.TOPICO_CFG_UMBRAL, "1.4"),
    (config.TOPICO_CFG_UMBRAL, "abc"),
    (config.TOPICO_CFG_MUESTREO, "100"),
    (config.TOPICO_CMD_CALIBRAR, "0"),
    (config.TOPICO_CMD_BUZZER, "gritar"),
])
def test_comandos_invalidos_no_salen_al_broker(sistema, topico, mensaje):
    ok, _ = sistema.ejecutar_comando(topico, mensaje)
    assert not ok and sistema.cliente.publicados == []


def test_sin_esp32_o_sin_broker_los_comandos_se_rechazan(sistema):
    sistema.cliente.llega(config.TOPICO_CONEXION, "desconectado")      # Last Will
    sistema.avanzar(0.5)
    assert "ESP32 no está conectada" in sistema.ejecutar_comando(config.TOPICO_CMD_TARA, "1")[1]
    sistema.cliente.conectado = False
    assert "broker" in sistema.ejecutar_comando(config.TOPICO_CMD_TARA, "1")[1]


def test_las_vacas_simuladas_siguen_funcionando_sin_la_esp32(sistema):
    sistema.registrar_vaca("Lola")
    sistema.cliente.llega(config.TOPICO_CONEXION, "desconectado")
    sistema.avanzar(0.5)
    ok, _ = sistema.ejecutar_comando(config.topico_vaca("02", "config/umbral"), "2.5")
    assert ok and sistema.buscar_vaca("02").monitor.umbral_celo == 2.5


def test_la_vaca_de_la_esp32_no_se_puede_quitar(sistema):
    sistema.registrar_vaca()
    assert not sistema.quitar_vaca("01")[0]
    assert sistema.quitar_vaca("02")[0]


def test_el_registro_de_ordeno_desde_la_interfaz_se_pide_a_la_esp32(sistema):
    ok, _ = sistema.registrar_ordeno()
    assert ok and sistema.cliente.publicados[-1] == (config.TOPICO_CMD_REGISTRAR, "1")


def test_leche_muestra_la_estabilidad_que_decide_la_esp32(sistema):
    """Los pesos llegan cada 2 s: la interfaz no debe recalcular la regla con ellos."""
    from vistas.leche import VistaLeche
    for kg in (0.0, 0.0, 0.0, 0.0, 8.0):              # Se acaba de verter la leche
        sistema.cliente.llega(config.TOPICO_PESO, {"kg": kg, "litros": kg / 1.03, "estable": True})
    sistema.avanzar(0.5)
    vista = VistaLeche()
    vista.actualizar(sistema.estado())
    assert vista.texto_regla.value.endswith("Ahora: estable")


@pytest.mark.parametrize("responder", [
    lambda s: s.responder_alerta("confirmar", "01"),
    lambda s: s.responder_alerta("falsa", "01"),
    lambda s: s.posponer_alerta("01"),
])
def test_responder_la_alerta_de_la_esp32_calla_su_buzzer(sistema, responder):
    evaluar(sistema, 0.06, 0.02, "CELO_PROBABLE")
    responder(sistema)
    assert sistema.cliente.publicados[-1] == (config.TOPICO_CMD_BUZZER, "silenciar")


def test_responder_la_alerta_de_una_vaca_simulada_no_toca_el_buzzer_real(sistema):
    sistema.registrar_vaca("Lola")
    sistema.posponer_alerta("02")
    assert (config.TOPICO_CMD_BUZZER, "silenciar") not in sistema.cliente.publicados


def test_si_la_app_abre_con_la_vaca_ya_en_celo_tambien_avisa():
    """La primera evaluación que llega ya es CELO_PROBABLE (la ESP32 llevaba rato encendida)."""
    s = SistemaMQTT(ClienteFalso())
    s.cliente.llega(config.TOPICO_CONEXION, "conectado")
    evaluar(s, 0.06, 0.02, "CELO_PROBABLE")
    assert s.estado()["alerta_pendiente"]["id"] == "01"


def test_el_ordeno_de_la_esp32_muestra_su_origen_en_leche(sistema):
    from vistas.leche import VistaLeche
    sistema.cliente.llega(config.TOPICO_REGISTRO, {"ordeno": 1, "litros": 7.77, "total": 7.77})
    sistema.avanzar(0.5)
    fila = VistaLeche()._fila_ordeno(sistema.registros[-1])
    assert fila.content.controls[-1].value == config.NOMBRE_ORIGEN[config.ORIGEN_ESP32]


def test_cada_ordeno_de_la_esp32_se_guarda_solo_en_el_csv(sistema, carpeta_exportes_temporal):
    for litros in (7.77, 9.1):
        sistema.cliente.llega(config.TOPICO_REGISTRO, {"ordeno": 1, "litros": litros, "total": litros})
    sistema.avanzar(0.5)
    archivo = carpeta_exportes_temporal / config.ARCHIVO_ORDENOS
    lineas = archivo.read_text(encoding="utf-8-sig").splitlines()
    assert len(lineas) == 3                                   # Encabezados + 2 ordeños
    assert lineas[1].endswith("7,77;8,00;ESP32 (Wokwi)")


def test_si_el_csv_no_se_puede_escribir_el_ordeno_no_se_pierde(sistema, monkeypatch):
    def archivo_bloqueado(*args):
        raise PermissionError("abierto en Excel")
    monkeypatch.setattr("modelo.simulador.guardar_ordeno", archivo_bloqueado)
    sistema.cliente.llega(config.TOPICO_REGISTRO, {"ordeno": 1, "litros": 7.77, "total": 7.77})
    sistema.avanzar(0.5)
    assert sistema.registros[-1]["litros"] == 7.77
    assert any(not ok and "Excel" in texto for texto, ok in sistema.tomar_avisos())


def test_el_modo_esp32_arranca_sin_datos_de_ejemplo(sistema):
    """Con la ESP32 real, ordeños y episodios inventados confundirían al ganadero."""
    from modelo.simulador import SimuladorSistema
    assert sistema.registros == [] and sistema.celos.episodios == []
    demostracion = SimuladorSistema()
    assert demostracion.registros and demostracion.celos.episodios


def test_control_aclara_que_el_umbral_de_un_collar_simulado_no_va_a_la_esp32(sistema):
    from vistas.control import VistaControl
    vista = VistaControl(sistema, al_cambiar=lambda: None, notificar=lambda *a: None)
    sistema.registrar_vaca("Lola")
    sistema.seleccionar_vaca("02")
    vista.actualizar(sistema.estado())
    assert vista.texto_topico_umbral.value.startswith("Collar simulado")
    assert vista.titulo_simulacion.value == "Collares simulados (demostración)"
    sistema.seleccionar_vaca("01")
    vista.actualizar(sistema.estado())
    assert "celo/vaca01/config/umbral" in vista.texto_topico_umbral.value
