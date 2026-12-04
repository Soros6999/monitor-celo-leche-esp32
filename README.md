<div align="center">

<img src="docs/marca/banner.jpg" alt="Vaquita, monitoreo bovino" width="640">

### Detección de celo y control de ordeño

Un collar avisa cuando una vaca se mueve mucho más de lo normal (posible celo) y una estación de
ordeño pesa la leche y la registra sola. Los dos equipos hablan por MQTT, en los dos sentidos, con
una aplicación de escritorio que maneja un rebaño de hasta 5 vacas.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Flet](https://img.shields.io/badge/Flet-1.1.2-3FA34D)](https://flet.dev)
[![MicroPython](https://img.shields.io/badge/MicroPython-ESP32-2B2728?logo=micropython&logoColor=white)](https://micropython.org)
[![MQTT](https://img.shields.io/badge/MQTT-bidireccional-660066?logo=mqtt&logoColor=white)](#5-comunicación-mqtt)
[![Pruebas](https://img.shields.io/badge/pruebas-42%20pasan-3FA34D?logo=pytest&logoColor=white)](#10-pruebas)
[![Wokwi](https://img.shields.io/badge/simulación-Wokwi-6E44FF)](https://wokwi.com/projects/479736763890592769)

[Manual de usuario (PDF)](docs/manual_usuario.pdf) ·
[Simulación en Wokwi](https://wokwi.com/projects/479736763890592769) ·
[Puesta en marcha](#3-puesta-en-marcha)

</div>

![La vaca 01 pasa de normal a posible celo y la aplicación avisa](docs/interfaz/demo.gif)

> [!IMPORTANT]
> Vaquita genera una **alerta**, no un diagnóstico. El celo siempre se confirma observando al animal.

| | |
|---|---|
| **Curso** | Programación II, Universidad Tecnológica de Pereira |
| **Profesor** | Juan Pablo Tabares Cardona |
| **Equipo** | [Jonathan Manuel Oñate Ruiz](https://github.com/Soros6999) y [Richar Andrés Taimal](https://github.com/Andrestaimal) |

## Contenido

1. [Qué es Vaquita](#1-qué-es-vaquita)
2. [Características](#2-características)
3. [Puesta en marcha](#3-puesta-en-marcha)
4. [Cómo funciona](#4-cómo-funciona)
5. [Comunicación MQTT](#5-comunicación-mqtt)
6. [Hardware y conexiones](#6-hardware-y-conexiones)
7. [La aplicación](#7-la-aplicación)
8. [Organización del código](#8-organización-del-código)
9. [Instalación detallada](#9-instalación-detallada)
10. [Pruebas](#10-pruebas)
11. [Solución de problemas](#11-solución-de-problemas)
12. [Limitaciones y trabajo futuro](#12-limitaciones-y-trabajo-futuro)
13. [Equipo y soporte](#13-equipo-y-soporte)

## 1. Qué es Vaquita

Detectar el celo a tiempo decide si una vaca queda preñada en ese ciclo o hay que esperar unos 21
días más. Durante el celo la vaca camina y se agita mucho más de lo normal, y eso se puede medir.
Además, anotar a mano los litros de cada ordeño es lento y se presta para errores.

Vaquita son **dos equipos y una aplicación**:

| Parte | Qué hace |
|---|---|
| **Collar** (ESP32 + acelerómetro MPU6050) | Aprende cuánto se mueve normalmente *su* vaca y avisa con un semáforo de LEDs y un buzzer cuando se mueve mucho más |
| **Estación de ordeño** (ESP32 + celda de carga + HX711) | Pesa la leche, la convierte a litros y registra el ordeño con un botón, solo si el peso está estable |
| **Aplicación de escritorio** (Python + Flet) | Muestra el rebaño, avisa de cada posible celo, guarda los ordeños, exporta a Excel y envía órdenes a los equipos |

> [!NOTE]
> **Alcance del prototipo.** En [Wokwi](https://wokwi.com/projects/479736763890592769) una sola
> ESP32 simula los dos equipos: el collar de la vaca 01 y la estación de ordeño. Las demás vacas del
> rebaño tienen un *collar simulado* dentro de la aplicación, con la misma lógica del firmware. La
> aplicación también tiene un **modo demostración**, sin hardware ni internet, para aprender a usarla
> y como respaldo.

## 2. Características

- **Detección por vaca.** Cada collar calibra su propia línea base y compara contra ella; una vaca
  inquieta por naturaleza no da falsas alarmas.
- **Semáforo con histéresis.** Verde, amarillo (actividad alta) y rojo (posible celo); para bajar de
  color hay un margen, así el estado no salta en el límite.
- **Comunicación en los dos sentidos.** La ESP32 publica actividad, estado y peso; la aplicación
  envía umbral, tara, calibración, registro y buzzer, y **cada orden recibe una respuesta**.
- **Alertas que se atienden.** Ventana de posible celo con *Confirmar*, *Falsa alarma* o *Revisar
  luego*; cualquier respuesta calla el buzzer del collar y queda en el historial de episodios.
- **Ordeños sin papel.** Registro solo con peso estable; cada ordeño se guarda solo en un CSV para
  Excel, además de la exportación con filtros.
- **Rebaño de hasta 5 vacas,** con vista de todas, detalle por vaca e historial de 7 días, 30 días o todo.
- **Robusta ante fallas.** Mensajes MQTT mal formados se ignoran sin detener la aplicación; si la
  ESP32 se apaga, el *Last Will* lo avisa.
- **Abre con doble clic** en Windows (`iniciar.bat`).

## 3. Puesta en marcha

**Requisitos:** Windows y Python 3.10 o más reciente (probada con 3.14). Al instalar Python, marque
**Add python.exe to PATH**.

1. Abra el [proyecto en Wokwi](https://wokwi.com/projects/479736763890592769) y presione **Start**.
   No mueva el sensor durante **15 s**: la ESP32 aprende lo normal.
2. Descargue este repositorio y haga **doble clic en `iniciar.bat`**. La primera vez crea el entorno
   virtual e instala las librerías (unos minutos).
3. En la pantalla de inicio elija **Collar y balanza (ESP32)** y presione **Conectar con la ESP32**.

**Qué debe ver:** en Wokwi, el monitor serial dice `MQTT: conectado`; en la aplicación, la barra
superior dice **ESP32 conectada** con un punto verde y la vaca 01 aparece con su estado.

> [!TIP]
> Sin internet ni Wokwi, elija **Modo demostración** en el paso 3: todo el rebaño queda simulado.

<details>
<summary><b>Sin <code>iniciar.bat</code>: los mismos pasos en PowerShell</b></summary>

```powershell
git clone https://github.com/Soros6999/monitor-celo-leche-esp32.git
cd monitor-celo-leche-esp32
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r interfaz\requirements.txt
.\.venv\Scripts\python.exe interfaz\main.py               # pregunta el modo
.\.venv\Scripts\python.exe interfaz\main.py --esp32       # directo a la ESP32
.\.venv\Scripts\python.exe interfaz\main.py --simulacion  # directo al modo demostración
```

Con la variable de entorno `MONITOR_BROKER` se usa otro broker sin tocar el código.
</details>

## 4. Cómo funciona

```mermaid
flowchart LR
    subgraph ESP["ESP32 (Wokwi)"]
        MPU["MPU6050<br/>collar"] --> FW["Firmware<br/>MicroPython"]
        HX["Celda + HX711<br/>balanza"] --> FW
        BTN["Pulsador"] --> FW
        FW --> SAL["LEDs y buzzer"]
    end
    FW <-->|"WiFi · MQTT"| BR[("broker.hivemq.com<br/>prefijo utp_prog2_rt/")]
    BR <-->|"MQTT"| APP["Aplicación Flet<br/>(PC)"]
    APP --> CSV[("ordenos.csv")]
```

La ESP32 decide el estado de la vaca y lo publica; la aplicación lo muestra, lo guarda y responde con
órdenes. Se usa un broker **público** porque Wokwi corre en la nube y no puede ver un broker instalado
en el PC.

### Detección de posible celo

1. Cada **100 ms** se lee la aceleración. En reposo la magnitud `√(ax² + ay² + az²)` vale ~1 g (la
   gravedad), sin importar cómo esté puesto el collar; el movimiento de cada muestra es `| |a| − 1 g |`.
2. La **actividad** es el promedio del movimiento en una **ventana de 5 s**.
3. Las 3 primeras ventanas (**15 s**) calibran la **línea base**: lo normal para esa vaca. Después se
   ajusta con un promedio móvil exponencial (α = 0.1), **solo en estado Normal**, para que un celo no
   se vuelva «normal».
4. **Razón = actividad ÷ línea base:**

| Razón | Estado | Collar | Aplicación |
|---|---|---|---|
| menos de 1.5 | 🟢 Normal | LED verde | — |
| de 1.5 a 2.0 | 🟡 Actividad alta | LED amarillo | Evento |
| 2.0 o más (ajustable) | 🔴 Posible celo | LED rojo y buzzer | Franja roja, ventana de alerta y episodio |

**Histéresis:** para *bajar* de estado la razón debe quedar 0.2 por debajo del umbral (de rojo a
amarillo con menos de 1.8; de amarillo a verde con menos de 1.3).

**Episodios:** la aplicación guarda **un registro por episodio** (de que la vaca sale de Normal a que
vuelve), con duración, estado más alto, razón máxima y la respuesta del ganadero.

### Balanza y ordeños

- Tara al encender (balanza vacía) y por comando.
- `kg = (lectura − tara) ÷ factor` y `litros = kg ÷ 1.03` (densidad de la leche).
- El peso es **estable** si las últimas 5 lecturas varían menos de 20 g.
- El pulsador (o el botón de la aplicación) registra el ordeño **solo si el peso es estable** y hay
  más de 0.05 L.
- Cada ordeño se **guarda solo** en `interfaz/exportes/ordenos.csv` (en modo demostración, en
  `ordenos_demostracion.csv`, para no mezclar datos inventados con los reales).

<details>
<summary><b>Las 8 tareas del bucle del firmware</b></summary>

El firmware no usa esperas largas: cada tarea compara `time.ticks_ms()` con la última vez que se
ejecutó, así el botón, los sensores y el MQTT responden a la vez.

| Tarea | Cada | Qué hace |
|---|---|---|
| 1 | 100 ms | Lee el MPU6050 y suma la muestra a la ventana |
| 2 | cuando hay dato | Lee el HX711 |
| 3 | 5 s | Cierra la ventana: estado, LEDs, buzzer; publica actividad y estado |
| 4 | 2 s (ajustable) | Publica el peso |
| 5 | al presionar | Registra el ordeño |
| 6 | siempre | Revisa comandos MQTT (y responde cada uno); reconecta cada 15 s si se cayó |
| 7 | siempre | Buzzer intermitente (300 ms) |
| 8 | 1 s | Publica el movimiento en vivo y el avance de la ventana |
</details>

## 5. Comunicación MQTT

Todos los tópicos llevan el prefijo `utp_prog2_rt/`, para no mezclarse con otros usuarios del broker
público. La aplicación se suscribe **solo** a lo que publica la ESP32, así no recibe de vuelta sus
propios comandos.

**ESP32 → aplicación**

| Tópico | Cada | Ejemplo |
|---|---|---|
| `celo/vaca01/movimiento` | 1 s | `{"muestras": [0.03, …], "progreso": 0.4, "calibrando": false, "ventanas_calibradas": 3}` |
| `celo/vaca01/actividad` | 5 s | `{"actividad": 0.0512, "linea_base": 0.02, "razon": 2.56}` |
| `celo/vaca01/estado` | 5 s | `{"estado": "CELO_PROBABLE", "umbral": 2.0}` |
| `leche/balanza/peso` | 2 s | `{"kg": 8.0, "litros": 7.77, "estable": true}` |
| `leche/balanza/registro` | al registrar | `{"ordeno": 1, "litros": 7.77, "total": 7.77}` |
| `sistema/esp32/respuesta` | por comando | `{"comando": "leche/balanza/cmd/tara", "ok": true, "texto": "Tara realizada…"}` |
| `sistema/esp32/conexion` | al conectar | `conectado` / `desconectado` (retenido; `desconectado` es el *Last Will*) |

**Aplicación → ESP32**

| Tópico | Mensaje | La ESP32 lo rechaza si… |
|---|---|---|
| `celo/vaca01/config/umbral` | `1.8` | no es mayor que 1.5 |
| `celo/vaca01/config/muestreo` | `5000` (intervalo del peso, en ms) | es menor que 500 |
| `leche/balanza/cmd/tara` | `1` | — |
| `leche/balanza/cmd/calibrar` | `10` (kg conocidos) | no hay peso real sobre la balanza |
| `leche/balanza/cmd/registrar` | `1` | el peso no está estable o el balde está vacío |
| `sistema/esp32/cmd/buzzer` | `silenciar` / `activar` | es otro texto |

Así viaja una orden de ida y vuelta:

```mermaid
sequenceDiagram
    actor U as Usuario
    participant C as Pantalla Control
    participant S as SistemaMQTT
    participant B as Broker
    participant E as ESP32
    U->>C: Escribe el umbral 1.8 y presiona Enviar
    C->>C: validar_decimal()
    C->>S: ejecutar_comando(".../config/umbral", "1.80")
    S->>S: Revisa la conexión y vuelve a validar
    S->>B: publica "1.80"
    S-->>C: "Comando enviado: esperando la respuesta"
    B->>E: .../celo/vaca01/config/umbral
    E->>E: ejecutar_comando(): aplica o rechaza
    E->>B: .../sistema/esp32/respuesta {"ok": true, "texto": "..."}
    B->>S: llega al hilo de paho y entra a la cola
    S-->>U: Aviso verde «ESP32: Umbral de celo cambiado a 1.80»
```

> [!NOTE]
> La aplicación valida cada orden **antes** de enviarla con las mismas reglas del firmware, y la ESP32
> las vuelve a revisar. Un mensaje mal formado que llegue del broker se registra como «Mensaje
> ignorado» y no detiene la aplicación.

## 6. Hardware y conexiones

![Esquemático de conexiones](docs/esquemas/esquematico.svg)

| Componente | Pin del componente | Pin de la ESP32 |
|---|---|---|
| MPU6050 (acelerómetro) | SDA / SCL | GPIO 21 / GPIO 22 (I2C, dirección 0x68) |
| HX711 (celda de carga de 50 kg) | DT / SCK | GPIO 4 / GPIO 5 |
| LED verde / amarillo / rojo (220 Ω) | Ánodo, por la resistencia (cátodo a GND) | GPIO 25 / 26 / 27 |
| Buzzer pasivo | + | GPIO 14 (PWM, 2 kHz) |
| Pulsador | Un extremo (el otro a GND) | GPIO 13 (pull-up interna) |

Se evitaron los pines de arranque (0, 2, 12 y 15) y los de solo entrada (34 a 39). La placa es una
**ESP32 DevKit C v4**.

<p align="center"><img src="docs/circuito.png" width="60%" alt="Circuito en Wokwi"></p>

## 7. La aplicación

| Pantalla | Qué muestra |
|---|---|
| **Rebaño** | Una tarjeta por vaca (estado, razón, línea base y leche de hoy); registrar o quitar vacas |
| **Vaca** | Semáforo, actividad, línea base, razón y umbral; gráfica de 5 minutos y medidor de la razón |
| **Leche** | Balde en vivo, estabilidad del peso y ordeños de hoy |
| **Historial** | Ordeños y episodios de celo, con filtros y exportación a CSV |
| **Eventos** | Alertas, comandos, ordeños y conexión; pestaña con los mensajes MQTT enviados y recibidos |
| **Control** | Órdenes a la ESP32 con validación; collares simulados y escenario guiado |

<table>
  <tr>
    <td width="50%"><b>Inicio</b><br><img src="docs/interfaz/inicio.png" alt="Pantalla de inicio"></td>
    <td width="50%"><b>Rebaño</b><br><img src="docs/interfaz/rebano.png" alt="Pantalla Rebaño"></td>
  </tr>
  <tr>
    <td><b>Control: orden con respuesta de la ESP32</b><br><img src="docs/interfaz/control.png" alt="Pantalla Control"></td>
    <td><b>Eventos: mensajes MQTT de ida y vuelta</b><br><img src="docs/interfaz/eventos_mqtt.png" alt="Mensajes MQTT"></td>
  </tr>
</table>

Cada pantalla, botón por botón, está explicada en el [manual de usuario](docs/manual_usuario.pdf).

## 8. Organización del código

```mermaid
flowchart TB
    V["Vistas<br/>Rebaño · Vaca · Leche · Historial · Eventos · Control"]
    APP["AplicacionMonitor"]
    subgraph F["Fuente de datos (la elige main.py)"]
        SIM["SimuladorSistema<br/>modo demostración"]
        MQ["SistemaMQTT<br/>modo ESP32"]
        MQ -.->|"hereda de"| SIM
    end
    CLI["ClienteMQTT<br/>(paho-mqtt)"]
    Q[["queue.Queue"]]
    APP -->|"cada 0.5 s: avanzar() y estado()"| F
    APP -->|"actualizar(datos)"| V
    V -->|"ejecutar_comando(tópico, mensaje)"| F
    MQ -->|"publicar()"| CLI
    CLI -->|"hilo de paho: put()"| Q
    Q -->|"recibir_pendientes()"| MQ
```

Las pantallas solo conocen dos métodos: `estado()` (un diccionario con todo lo que muestran) y
`ejecutar_comando(tópico, mensaje)`, que devuelve `(ok, texto)`. Por eso `SistemaMQTT` **hereda** de
`SimuladorSistema` y se conectó a la ESP32 real sin reescribir ninguna pantalla.

```
├── iniciar.bat              Abre la app con doble clic (crea .venv la primera vez)
├── firmware/                MicroPython para la ESP32
│   ├── main.py              Bucle no bloqueante con 8 tareas; ejecuta y responde comandos
│   ├── config.py            Pines, tiempos, umbrales, red y tópicos
│   ├── actividad.py         MonitorActividad: línea base, razón, histéresis
│   ├── balanza.py           Balanza: tara, calibración, litros, estabilidad
│   ├── comunicacion.py      ClienteMQTT: WiFi, MQTT, Last Will, reconexión
│   ├── indicadores.py       Semaforo (LEDs) y Buzzer (PWM no bloqueante)
│   ├── boton.py, mpu6050.py, hx711.py   Pulsador con antirrebote y drivers
│   └── diagram.json         Circuito de Wokwi
├── interfaz/                Aplicación de escritorio (Python + Flet 1.1.2)
│   ├── main.py              Pantalla de inicio o --esp32 / --simulacion
│   ├── app.py               AplicacionMonitor: menú adaptable, ciclo, alertas
│   ├── config.py            Colores, estados, tiempos, umbrales y tópicos
│   ├── validacion.py        validar_decimal(), validar_nombre()
│   ├── exportacion.py       CSV de ordeños y episodios; guardado automático
│   ├── modelo/              simulador, sistema_mqtt, cliente_mqtt, remotos, vaca, actividad, balanza, episodios
│   ├── vistas/              base, inicio y las 6 pantallas
│   └── componentes/         Tarjetas, gráficas, semáforo, balde, medidor, barra, alarma, marca…
├── pruebas/                 pytest y el firmware corriendo en el PC
└── docs/                    Manual, esquemático, capturas, marca y simulación del firmware
```

<details>
<summary><b>Decisiones de diseño</b></summary>

| Decisión | Por qué |
|---|---|
| La ESP32 calcula el estado y la app solo lo muestra | Una sola fuente de verdad: el collar funciona aunque no haya conexión |
| Cola entre el hilo de paho y la interfaz (productor-consumidor) | Flet no se debe tocar desde otro hilo; `queue.Queue` es segura entre hilos |
| `SistemaMQTT` hereda de `SimuladorSistema` | Reutiliza el rebaño, el historial, los episodios y las alertas; solo cambia lo que depende de la ESP32 |
| El cliente MQTT se inyecta (`SistemaMQTT(cliente)`) | Las pruebas usan un cliente falso, sin internet ni broker |
| Cada comando tiene respuesta (`sistema/esp32/respuesta`) | La app sabe si la ESP32 aplicó o rechazó la orden, no solo que la envió |
| *Last Will* retenido en `sistema/esp32/conexion` | Si la ESP32 se apaga sin avisar, el broker publica `desconectado` en su nombre |
| Un `config.py` por lado | Cambiar un pin, un umbral o un tópico es editar una línea; una prueba revisa que los dos coincidan |
</details>

<details>
<summary><b>Conceptos del curso</b></summary>

| Concepto | Dónde |
|---|---|
| Herencia | `VistaBase` → 6 pantallas; `Vaca` → `VacaRemota`; `SimuladorSistema` → `SistemaMQTT` |
| Polimorfismo | `vista.actualizar(datos)`; `vaca.paso()` simula o recibe; `_arrancar()` con o sin datos de ejemplo |
| Composición | El sistema tiene una lista de `Vaca`, y cada una su `MonitorActividad`; componentes reutilizables |
| Encapsulamiento | Cada clase del firmware maneja un solo dispositivo (`Balanza`, `Buzzer`, `Boton`…) |
| Eventos y callbacks | `on_click`, `on_change` (valida al escribir), `on_submit`, `on_select`; `notificar`, `al_cambiar` |
| Excepciones | Comandos inválidos, mensajes MQTT rotos, HX711 sin respuesta, CSV abierto en Excel |
| Concurrencia | Hilo de paho + `queue.Queue` + ciclo `async` de Flet (productor-consumidor) |
| Inyección de dependencias | `SistemaMQTT(cliente)` recibe el cliente MQTT; las pruebas le pasan uno falso |
</details>

## 9. Instalación detallada

### Demostración en Wokwi, paso a paso

1. Abra el proyecto y presione **Start**. Espere `MQTT: conectado` en el monitor serial (10 a 20 s).
2. **No toque el sensor durante 15 s**: es la calibración.
3. **Posible celo:** clic sobre el MPU6050 y ponga *Acceleration X* en **0.5 g**. Pasa a rojo en
   menos de 10 s.
4. Responda la alerta en la aplicación: el buzzer de Wokwi se calla.
5. **Normal:** vuelva *Acceleration X* a **0 g**. **Actividad alta:** 0.27 g (muévalo justo cuando
   la barra «Próxima evaluación» de la pantalla Vaca vuelve a cero).
6. **Ordeño:** clic sobre la celda de carga, ponga 8 kg, espere «estable» y presione el pulsador.
7. **Orden con respuesta:** en Control, envíe un umbral de 2.2; abajo sale en verde
   «ESP32: Umbral de celo cambiado a 2.20».

> [!TIP]
> Para ver todos los mensajes, abra el [cliente web de HiveMQ](https://www.hivemq.com/demos/websocket-client/),
> conéctese y suscríbase a `utp_prog2_rt/#`.

### Una ESP32 física

1. Instale MicroPython en la ESP32 (por ejemplo, con Thonny).
2. En `firmware/config.py`, cambie `WIFI_SSID` y `WIFI_CLAVE` por una red de 2.4 GHz.
3. Copie a la ESP32 todos los archivos de `firmware/` excepto `diagram.json` y reiníciela.
4. Calibre la balanza con un peso conocido desde la pantalla Control.

## 10. Pruebas

```powershell
.\.venv\Scripts\python.exe -m pip install -r pruebas\requirements.txt
.\.venv\Scripts\python.exe -m pytest pruebas
```

**Resultado esperado:** `42 passed`, sin internet ni ventanas.

- `test_modelo.py`: detección, histéresis, validación, rebaño, balanza y la simulación.
- `test_sistema_mqtt.py`: la integración con un **cliente MQTT falso** (mensajes rotos, reinicio de
  la ESP32, respuestas, alertas, buzzer, guardado en CSV…).
- `test_configuracion.py`: que el firmware y la interfaz usen los mismos valores y tópicos.

**El firmware en el PC.** `pruebas/esp32_en_pc.py` corre el `firmware/main.py` real con versiones de
prueba de `machine`, `network` y `umqtt`; los sensores se leen de `pruebas/sensores.json`. Sirve para
probar la integración sin Wokwi y como respaldo en una demostración:

```powershell
.\.venv\Scripts\python.exe pruebas\esp32_en_pc.py
```

## 11. Solución de problemas

| Síntoma | Qué hacer |
|---|---|
| «ESP32 desconectada» | En Wokwi, presione Start y espere `MQTT: conectado`. Si `Wokwi-GUEST` tarda, detenga e inicie de nuevo |
| «Sin conexión al broker» | Revise internet. Algunas redes (como la de la universidad) bloquean el puerto 1883: pruebe con los datos del celular |
| El estado no cambia al mover el sensor | Se decide al cerrar cada ventana de 5 s. Si se movió durante la calibración, la línea base quedó alta: reinicie Wokwi y espere 15 s quieto |
| «No se pudo guardar el ordeño» | `ordenos.csv` está abierto en Excel: ciérrelo. El ordeño sigue en el historial |
| `iniciar.bat` no encuentra Python | Instale Python marcando «Add python.exe to PATH» |

## 12. Limitaciones y trabajo futuro

- **Ventana de 5 s:** se eligió para que la demostración responda rápido. En un collar en el campo
  convendría una ventana más larga, menos sensible a sustos; es una constante en cada `config.py`.
- **Un solo collar real.** El siguiente paso es una ESP32 por vaca, cada una con su número en los tópicos.
- **Una balanza para el rebaño:** el ordeño queda a nombre de la vaca seleccionada. En una finca se
  identificaría la vaca con un lector RFID.
- **Historial:** los ordeños se guardan en CSV, pero al abrir la app no se vuelven a cargar; los
  episodios de celo viven en memoria. Una base de datos resolvería las dos cosas.
- **Broker público:** cualquiera puede leer o publicar en los tópicos (por eso el prefijo y la
  validación). En producción: broker privado con usuario y TLS.
- **Firmware:** si se cae el WiFi, cada reintento detiene el bucle hasta 10 s; y si un comando se
  pierde, la app espera su respuesta sin límite de tiempo.

## 13. Equipo y soporte

- **Equipo:** [Jonathan Manuel Oñate Ruiz](https://github.com/Soros6999) y [Richar Andrés Taimal](https://github.com/Andrestaimal)
- **Manual de usuario:** [docs/manual_usuario.pdf](docs/manual_usuario.pdf)
- **¿Encontró un error?** [Abra un issue](https://github.com/Soros6999/monitor-celo-leche-esp32/issues/new)
- **Contacto:** j.onate@utp.edu.co

Proyecto académico del curso Programación II de la Universidad Tecnológica de Pereira.
