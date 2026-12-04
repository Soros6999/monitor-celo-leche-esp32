# pruebas/test_modelo.py
# Pruebas del modelo de la interfaz: detección de actividad, validación y
# rebaño. No abren ninguna ventana: prueban la lógica, que es lo que se repite
# en el firmware. Ejecutar desde la raíz del repositorio:  python -m pytest

import random

import config
from modelo.actividad import MonitorActividad
from modelo.simulador import SimuladorSistema
from validacion import validar_decimal, validar_nombre


def crear_monitor():
    return MonitorActividad(config.VENTANA_ACTIVIDAD_S, config.VENTANAS_CALIBRACION,
                            config.ALFA_LINEA_BASE, config.UMBRAL_ACTIVIDAD_ALTA,
                            config.UMBRAL_CELO, config.LINEA_BASE_MINIMA, config.MARGEN_HISTERESIS)


def pasar_ventanas(monitor, movimiento_g, cantidad):
    """Simula 'cantidad' ventanas completas con un movimiento constante."""
    muestras_por_ventana = round(config.VENTANA_ACTIVIDAD_S / config.INTERVALO_MUESTRA_S)
    for _ in range(cantidad * muestras_por_ventana):
        monitor.agregar_muestra(0.0, 0.0, 1.0 + movimiento_g)
        monitor.avanzar(config.INTERVALO_MUESTRA_S)


# ---------- Detección de actividad ----------
def test_calibra_y_queda_normal():
    m = crear_monitor()
    pasar_ventanas(m, 0.05, 3)
    assert not m.calibrando
    assert m.estado == config.ESTADO_NORMAL
    assert abs(m.linea_base - 0.05) < 1e-6


def test_movimiento_alto_da_actividad_alta_y_luego_celo():
    m = crear_monitor()
    pasar_ventanas(m, 0.05, 3)
    pasar_ventanas(m, 0.08, 1)           # razón 1.6
    assert m.estado == config.ESTADO_ALTA
    pasar_ventanas(m, 0.12, 1)           # razón 2.4
    assert m.estado == config.ESTADO_CELO


def test_histeresis_evita_que_el_estado_salte():
    m = crear_monitor()
    pasar_ventanas(m, 0.05, 3)
    pasar_ventanas(m, 0.12, 1)           # Entra a celo
    pasar_ventanas(m, 0.095, 1)          # Razón 1.9: bajo 2.0 pero sobre 1.8
    assert m.estado == config.ESTADO_CELO


def test_la_linea_base_no_aprende_durante_un_celo():
    m = crear_monitor()
    pasar_ventanas(m, 0.05, 3)
    base = m.linea_base
    pasar_ventanas(m, 0.15, 5)
    assert m.linea_base == base


def test_umbral_debe_ser_mayor_que_actividad_alta():
    m = crear_monitor()
    assert not m.cambiar_umbral_celo(1.5)
    assert m.cambiar_umbral_celo(1.8)
    assert m.umbral_celo == 1.8


# ---------- Validación ----------
def test_validar_decimal_acepta_coma_y_rechaza_texto_raro():
    assert validar_decimal("1,8", 1.5, 5, incluir_minimo=False) == (1.8, None)
    for texto in ("", "abc", "nan", "inf", "1.5", "9"):
        valor, error = validar_decimal(texto, 1.5, 5, incluir_minimo=False)
        assert valor is None and error


def test_validar_nombre_limpia_espacios_y_evita_repetidos():
    assert validar_nombre("  Lola   Bonita ", [], 2, 20) == ("Lola Bonita", None)
    assert validar_nombre("lola", ["Lola"], 2, 20)[1]
    assert validar_nombre("Lola$", [], 2, 20)[1]


# ---------- Rebaño y simulador ----------
def test_rebano_maximo_y_ids_que_no_se_reutilizan():
    s = SimuladorSistema()
    for _ in range(config.MAX_VACAS - 1):
        assert s.registrar_vaca()[0]
    assert not s.registrar_vaca()[0]                  # Ya hay 5
    assert s.quitar_vaca("05")[0]
    assert s.registrar_vaca()[0]
    assert s.vacas[-1].id == "06"                     # No reutiliza el 05


def test_no_se_puede_quitar_la_ultima_vaca():
    s = SimuladorSistema()
    assert not s.quitar_vaca("01")[0]


def test_ordeno_solo_con_peso_estable():
    random.seed(1)
    s = SimuladorSistema()
    s.fijar_carga(8)
    assert not s.registrar_ordeno()[0]                # Aún se está llenando
    s.avanzar(5)
    ok, texto = s.registrar_ordeno()
    assert ok, texto


def test_comando_sin_conexion_se_rechaza():
    s = SimuladorSistema()
    s.cambiar_conexion(False)
    assert not s.ejecutar_comando(config.TOPICO_CMD_TARA, "1")[0]


# ---------- Componentes ----------
def test_medidor_con_umbral_alto_no_queda_con_zonas_negativas():
    from componentes.medidor import MedidorRazon
    medidor = MedidorRazon()
    medidor.actualizar(2.0, config.UMBRAL_ACTIVIDAD_ALTA, config.UMBRAL_CELO_MAXIMO)
    assert medidor.zona_roja.expand > 0 and medidor.relleno_der.expand > 0


def test_validar_decimal_revisa_el_valor_ya_redondeado():
    """1.504 se enviaría como 1.50, que no es mayor que 1.5."""
    assert validar_decimal("1.504", 1.5, 5, incluir_minimo=False)[1] is None
    assert validar_decimal("1.504", 1.5, 5, incluir_minimo=False, decimales=2)[1]
    assert validar_decimal("1.506", 1.5, 5, incluir_minimo=False, decimales=2) == (1.51, None)


def test_una_vaca_inquieta_no_da_falsas_alarmas_de_celo():
    """Inquieta debe quedarse en Actividad alta, aun con la ventana corta de 5 s."""
    for semilla in range(5):
        random.seed(semilla)
        s = SimuladorSistema()
        s.avanzar(config.SEGUNDOS_CALIBRACION + 5)
        s.fijar_comportamiento("inquieta")
        estados = set()
        for _ in range(600):                          # 5 minutos
            s.avanzar(0.5)
            estados.add(s.vaca.monitor.estado)
        assert config.ESTADO_CELO not in estados
        assert config.ESTADO_ALTA in estados
