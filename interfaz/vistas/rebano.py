# vistas/rebano.py
# Pantalla Rebaño: todas las vacas de un vistazo y el registro de vacas nuevas.
#
# Organización:
#   Fila 1: formulario para registrar una vaca (máximo config.MAX_VACAS)
#   Fila 2: una TarjetaVaca por cada vaca, con su estado y sus botones
#
# Escalabilidad: cada vaca es un objeto Vaca en el modelo con su propio collar,
# su línea base y sus tópicos MQTT. Agregar una vaca no exige cambiar código.

import flet as ft
import config
from vistas.base import VistaBase
from componentes.tarjeta_vaca import TarjetaVaca
from validacion import validar_nombre


class VistaRebano(VistaBase):

    def __init__(self, simulador, al_cambiar, notificar, al_ver_vaca):
        # Se guardan ANTES de super().__init__, porque construir() los usa
        self.simulador = simulador
        self.al_cambiar = al_cambiar       # Refresca la aplicación
        self.notificar = notificar         # Muestra un mensaje (SnackBar)
        self.al_ver_vaca = al_ver_vaca     # Abre la pantalla Vaca con esa vaca
        self.tarjetas = {}                 # id de la vaca -> TarjetaVaca
        self._ids_mostrados = None         # Para reconstruir solo si cambian las vacas
        self._nombres = []                 # Nombres actuales (para validar duplicados)
        self._lleno = False
        super().__init__(
            titulo="Rebaño",
            subtitulo=f"Todas las vacas de un vistazo · hasta {config.MAX_VACAS} vacas con collar",
            icono=ft.Icons.HOLIDAY_VILLAGE,
        )

    # =============================================================
    # Construcción
    # =============================================================
    def construir(self):
        return [self._tarjeta_registro(), self._fila_vacas()]

    def _tarjeta_registro(self):
        minimo, maximo = config.LARGO_NOMBRE_VACA
        self.campo_nombre = ft.TextField(
            label="Nombre (opcional)",
            hint_text="Vacío: se llamará «Vaca 02», «Vaca 03»…",
            helper=f"Opcional · letras, números o espacios · de {minimo} a {maximo} caracteres",
            max_length=maximo,
            expand=True,
            dense=True,
            on_change=self._validar_nombre,     # Valida mientras se escribe
            on_submit=self._registrar,          # Enter registra
        )
        self.boton_registrar = ft.FilledButton(content="Registrar", icon=ft.Icons.ADD,
                                               on_click=self._registrar)
        self.texto_cupo = ft.Text("", size=13, weight=ft.FontWeight.W_600, color=config.TEXTO)
        self.barra_cupo = ft.ProgressBar(value=0, color=config.ACENTO, bgcolor=config.PANEL_2)
        return self.tarjeta(ft.Column(spacing=12, controls=[
            self.titulo_tarjeta("Registrar una vaca", ft.Icons.ADD_CIRCLE_OUTLINE),
            ft.Text("Cada vaca lleva su propio collar: al registrarla, el collar aprende su "
                    f"actividad normal en {config.SEGUNDOS_CALIBRACION} s y publica en su propio "
                    "tópico (…/celo/vaca02/…).",
                    size=12, color=config.TEXTO_SEC),
            ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.START,
                   controls=[self.campo_nombre, self.boton_registrar]),
            self.texto_cupo,
            self.barra_cupo,
        ]))

    def _fila_vacas(self):
        self.fila_vacas = ft.ResponsiveRow(spacing=16, run_spacing=16, controls=[])
        return self.fila_vacas

    # =============================================================
    # Eventos
    # =============================================================
    def _validar_nombre(self, e=None):
        """Revisa el campo en cada tecla: muestra el error y habilita el botón.

        El nombre es opcional: vacío es válido (el modelo le pone «Vaca NN»).
        Solo se valida cuando el usuario escribe algo.
        """
        texto = (self.campo_nombre.value or "").strip()
        if self._lleno:
            nombre, error = None, f"El rebaño está completo (máximo {config.MAX_VACAS})"
        elif texto == "":
            nombre, error = "", None
        else:
            nombre, error = validar_nombre(texto, self._nombres, *config.LARGO_NOMBRE_VACA)
        self.campo_nombre.error = error if texto else None
        self.boton_registrar.disabled = error is not None
        return nombre, error

    def _registrar(self, e):
        nombre, error = self._validar_nombre()
        if error:
            self.notificar(error, False)
            return
        ok, texto = self.simulador.registrar_vaca(nombre)
        self.notificar(texto, ok)
        if ok:
            self.campo_nombre.value = ""
            self.campo_nombre.error = None
        self.al_cambiar()

    def _ver(self, identificador):
        self.al_ver_vaca(identificador)

    def _pedir_confirmacion(self, e, identificador):
        """Antes de quitar una vaca se pide confirmación (no se puede deshacer)."""
        vaca = self.simulador.buscar_vaca(identificador)
        if vaca is None:
            return
        pagina = e.control.page

        def quitar(ev):
            pagina.pop_dialog()
            ok, texto = self.simulador.quitar_vaca(identificador)
            self.notificar(texto, ok)
            self.al_cambiar()

        pagina.show_dialog(ft.AlertDialog(
            modal=True,
            icon=ft.Icon(ft.Icons.DELETE_OUTLINE, color=config.ROJO, size=36),
            title=ft.Text(f"¿Quitar a {vaca.etiqueta}?"),
            content=ft.Text("Su collar deja de monitorearse. Sus ordeños se conservan en el historial."),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda ev: pagina.pop_dialog()),
                ft.FilledButton(content="Quitar", icon=ft.Icons.DELETE_OUTLINE,
                                bgcolor=config.ROJO, on_click=quitar),
            ],
        ))

    # =============================================================
    # Actualización periódica
    # =============================================================
    def actualizar(self, d):
        vacas = d["vacas"]
        self._nombres = [v["nombre"] for v in vacas]
        self._lleno = len(vacas) >= d["max_vacas"]

        # Las tarjetas se crean solo cuando entra o sale una vaca;
        # en cada ciclo solo se actualizan sus valores.
        ids = tuple(v["id"] for v in vacas)
        if ids != self._ids_mostrados:
            self._ids_mostrados = ids
            self.tarjetas = {v["id"]: self.tarjetas.get(v["id"]) or
                             TarjetaVaca(v["id"], self._ver, self._pedir_confirmacion)
                             for v in vacas}
            self.fila_vacas.controls = [t.control for t in self.tarjetas.values()]

        seleccionada = d["vaca"]["id"]
        modo_esp32 = d["origen"] == config.ORIGEN_ESP32
        for v in vacas:
            self.tarjetas[v["id"]].actualizar(v, v["id"] == seleccionada, puede_quitar=len(vacas) > 1,
                                              modo_esp32=modo_esp32)

        self.texto_cupo.value = f"{len(vacas)} de {d['max_vacas']} vacas registradas"
        self.barra_cupo.value = len(vacas) / d["max_vacas"]
        self.campo_nombre.disabled = self._lleno
        if self._lleno:
            self.campo_nombre.helper = "Rebaño completo: quite una vaca para registrar otra"
            self.boton_registrar.disabled = True
        else:
            minimo, maximo = config.LARGO_NOMBRE_VACA
            self.campo_nombre.helper = (f"Opcional · letras, números o espacios · "
                                        f"de {minimo} a {maximo} caracteres")
            if not (self.campo_nombre.value or "").strip():
                self.boton_registrar.disabled = False
