# componentes/alarma.py
# Franja de alarma de posible celo. Aparece arriba en todas las pantallas
# y parpadea (como el buzzer intermitente) mientras la alarma está activa.
# Dice qué vaca (o cuántas vacas) están en posible celo.

import flet as ft
import config


class BannerAlarma:

    def __init__(self, al_silenciar):
        self.encendida = False
        self.texto = ft.Text("", size=14, color=config.BLANCO, weight=ft.FontWeight.BOLD, expand=True)
        self.boton = ft.Button(
            content="Silenciar buzzer",
            icon=ft.Icons.VOLUME_OFF,
            on_click=al_silenciar,     # Evento: equivale al command de Tkinter
            bgcolor=config.BLANCO,
            color=config.ROJO,
        )
        self.control = ft.Container(
            visible=False,
            padding=ft.Padding.symmetric(horizontal=18, vertical=12),
            border_radius=12,
            bgcolor=config.ROJO,
            animate_opacity=300,
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=config.BLANCO, size=28),
                          self.texto, self.boton],
            ),
        )

    def actualizar(self, datos):
        activa = datos["alarma"]
        self.control.visible = activa
        if not activa:
            self.control.opacity = 1
            return
        self.texto.value = self.texto_alarma(datos["vacas_en_celo"])
        self.boton.visible = not datos["buzzer_silenciado"]
        # Parpadeo: alterna la opacidad en cada actualización mientras el buzzer suena
        if datos["buzzer_sonando"]:
            self.encendida = not self.encendida
            self.control.opacity = 1 if self.encendida else 0.55
        else:
            self.control.opacity = 1

    @staticmethod
    def texto_alarma(vacas_en_celo):
        """Dice QUÉ vaca está en posible celo (o cuántas, si son varias)."""
        if len(vacas_en_celo) == 1:
            v = vacas_en_celo[0]
            return f"Posible celo en {v['etiqueta']} · razón {v['razon']:.2f} (umbral {v['umbral_celo']:.2f})"
        nombres = ", ".join(v["etiqueta"] for v in vacas_en_celo)
        return f"Posible celo en {len(vacas_en_celo)} vacas: {nombres}"
