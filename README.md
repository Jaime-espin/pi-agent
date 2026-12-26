# pi-agent

Asistente personal modular, ligero y autoalojado en una **Raspberry Pi 4** con memoria persistente en archivos Markdown planos, *tool calling* con sandbox local, telemetría ambiental por GPIO e interfaz de Telegram ejecutándose 24/7.

## Principios de diseño

- **Separación estricta entre motor y datos:** el código del agente vive en este repositorio; la memoria personal reside fuera en archivos Markdown planos (`BRAIN_DIR`, versionables de forma independiente con Git) y los archivos generados por el agente se aíslan en `WORKSPACE_DIR`.
- **Arquitectura desacoplada por capas:** `providers/` (adaptadores de LLM), `core/` (gestión de conversación y memoria), `tools/` (herramientas en Python puro independientes del proveedor) e `interfaces/` (clientes intercambiables).
- **Seguridad y control explícito:** lista blanca estricta por `TELEGRAM_ALLOWED_USER_ID` (incluyendo verificación en *callbacks* de botones), *long-polling* sin abrir puertos en el router, credenciales aisladas en `.env` fuera de Git y bucle manual de herramientas con límite de pasos y trazabilidad visible en cada respuesta.
- **Integración hardware sin dependencias frágiles:** la lectura del sensor ambiental usa el driver nativo del kernel Linux (`IIO sysfs`) en lugar de librerías GPIO de terceros, evitando roturas entre versiones de Python o Debian.
- **Canal push independiente:** `scripts/notify.py` permite enviar alertas desde tareas `cron` o servicios externos aunque el bot interactivo esté detenido.

## Estructura del proyecto

```text
pi-agent/
├── core/
│   ├── agent.py            # Bucle de conversación, historial atómico e inyección de contexto
│   └── memory.py           # Lectura de contexto y captura rápida en ~/brain
├── providers/
│   ├── base.py             # Contrato LLMProvider (Protocol) con soporte de tools y set_model
│   └── gemini.py           # Adaptador Google GenAI SDK con timeout explícito y bucle manual de tools
├── tools/
│   ├── filesystem.py       # Sandbox seguro sobre ~/workspace/ (list, read, write, edit)
│   └── environment.py      # Lectura de temperatura y humedad vía Linux IIO sysfs (DHT11/DHT22)
├── interfaces/
│   └── telegram_bot.py     # Bot en long-polling, selector inline de modelos y comandos locales
├── scripts/
│   └── notify.py           # Canal push saliente y telemetría de la Raspberry Pi
├── .env.example
└── requirements.txt
```

## Funcionalidades actuales (v0.4.0)

### Comandos de Telegram

| Comando | Descripción | Consumo de API |
| :--- | :--- | :--- |
| `/start` | Muestra el modelo activo, ruta del workspace y ayuda rápida. | Local (0 tokens) |
| `/status` | Telemetría de la Raspberry Pi (temperatura CPU, voltaje/throttling, disco, uptime), modelo activo y herramientas cargadas. | Local (0 tokens) |
| `/model [nombre]` | Abre un teclado *inline* con los modelos definidos en `GEMINI_MODELS` o cambia directamente a cualquier identificador válido en vivo, conservando el historial de la sesión. | Local (0 tokens) |
| `/clima` | Lectura instantánea de temperatura ambiental (°C) y humedad relativa (%) desde el sensor físico conectado a `pi-hub`. | Local (0 tokens) |
| `/note <texto>` | Añade una nota con marca temporal directamente a `~/brain/INBOX.md`. | Local (0 tokens) |
| `/clear` | Reinicia el historial de la conversación actual en memoria. | Local (0 tokens) |

### Tool calling y sandbox de archivos (`~/workspace/`)

`providers/gemini.py` desactiva la ejecución automática opaca del SDK y gestiona un **bucle manual de *tool calling*** acotado a un máximo de 6 iteraciones por turno, mostrando al final de cada mensaje las herramientas invocadas (`[Herramientas: ...]`).

El módulo `tools/filesystem.py` expone 4 herramientas encerradas en `WorkspaceSandbox`:
- `list_files(path)`: lista archivos y subcarpetas dentro del workspace.
- `read_file(path)`: lee archivos UTF-8 (límite de 100 KB).
- `write_file(path, content)`: crea o sobrescribe archivos creando subdirectorios si faltan.
- `edit_file(path, old_text, new_text)`: reemplaza un fragmento exacto exigiendo coincidencia única para evitar ediciones ambiguas.

Todas las rutas se resuelven con `Path.resolve()` y se validan mediante `is_relative_to(root)`, bloqueando saltos relativos (`../`), rutas absolutas fuera del workspace y escapes por enlaces simbólicos.

### Sensor físico de temperatura y humedad (GPIO + IIO)

`tools/environment.py` expone `read_room_climate()` tanto como comando local (`/clima`) como herramienta de *tool calling* para consultas en lenguaje natural (por ejemplo, *"¿Qué temperatura hace en la habitación?"*).

- **Cableado probado (DHT11 / DHT22 en Raspberry Pi 4):** `VCC` al Pin 1 (`3.3V`), `GND` al Pin 6 (`GND`) y `DATA` al Pin 11 (`GPIO17`).
- **Configuración del kernel** en `/boot/firmware/config.txt`:

```ini
dtoverlay=dht11,gpiopin=17
```

Tras reiniciar, el kernel expone las lecturas en `/sys/bus/iio/devices/iio:device0/in_temp_input` e `in_humidityrelative_input`. El módulo implementa reintentos automáticos con pausa de 2 segundos para absorber errores puntuales de *checksum* propios del protocolo DHT.

## Instalación y configuración

```bash
git clone [https://github.com/Jaime-espin/pi-agent.git](https://github.com/Jaime-espin/pi-agent.git)
cd pi-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
chmod 600 .env
mkdir -p ~/brain ~/workspace
```

Edita `.env` con tus credenciales y rutas:

```ini
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_ALLOWED_USER_ID=123456789
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.5-flash,gemini-4-helium,gemini-4-neon,gemini-4-argon,gemma-4-31b-it
GEMINI_TIMEOUT_MS=45000
BRAIN_DIR=~/brain
WORKSPACE_DIR=~/workspace
```

Ejecución en primer plano:

```bash
python -m interfaces.telegram_bot
```

Envío de una notificación push puntual:

```bash
python scripts/notify.py "Mensaje de prueba desde pi-hub"
```

### Servicio 24/7 con `systemd`

Para ejecutar el bot de forma continua al arrancar la Raspberry Pi, crea `/etc/systemd/system/pi-agent.service` apuntando a `.venv/bin/python -m interfaces.telegram_bot` y habilítalo con:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pi-agent
journalctl -u pi-agent -f
```

## Historial de versiones y roadmap

- **v0.1.0:** Base modular, adaptador Gemini, memoria en Markdown, bot de Telegram en `systemd` y canal push.
- **v0.2.0:** Cambio dinámico de modelo en vivo (`/model` con botones inline) y actualización atómica del historial.
- **v0.3.0:** Bucle manual de *tool calling* y sandbox de sistema de archivos en `~/workspace/`.
- **v0.4.0:** Integración de sensor físico DHT vía Linux IIO (`read_room_climate` y comando local `/clima`).
- **Próximos pasos:** Interfaz CLI privada sobre SSH/Tailscale (sin pasar por Telegram), tests unitarios con `pytest` + CI en GitHub Actions, histórico ambiental en SQLite con alertas por umbral y proveedores de LLM locales.
