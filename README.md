# pi-agent

Asistente personal modular, ligero y autoalojado en una **Raspberry Pi 4** con memoria persistente en archivos Markdown planos, interfaz de Telegram y notificaciones push integradas.

## Principios de diseño

- **Separación estricta entre motor y datos:** el código del agente vive en este repositorio; la memoria personal reside en una carpeta externa en Markdown plano (`BRAIN_DIR`, versionada de forma independiente con Git). Sin bases de datos propietarias ni *vendor lock-in*.
- **Arquitectura desacoplada por capas:** `providers/` (adaptadores de LLM), `core/` (lógica del agente y lectura de memoria), `tools/` (herramientas acotadas) e `interfaces/` (clientes intercambiables).
- **Seguridad por defecto:** acceso restringido por lista blanca estricta de `TELEGRAM_ALLOWED_USER_ID`, credenciales aisladas en `.env` fuera de Git y comunicación por *long-polling* sin abrir puertos en el router.
- **Push independiente:** el script `scripts/notify.py` permite enviar alertas desde cualquier tarea `cron` o servicio externo incluso si el bot interactivo está detenido.

## Estructura del proyecto

```text
pi-agent/
├── core/
│   ├── agent.py          # Bucle de conversación e inyección de contexto
│   └── memory.py         # Lectura y captura sobre archivos Markdown
├── providers/
│   ├── base.py           # Contrato LLMProvider (Protocol)
│   └── gemini.py         # Adaptador para Google GenAI SDK con timeout explícito
├── interfaces/
│   └── telegram_bot.py   # Bot en long-polling con filtro de propietario
├── scripts/
│   └── notify.py         # Canal push saliente y telemetría de la Raspberry Pi
├── tools/                # Reservado para herramientas con sandbox (v0.2+)
├── .env.example
└── requirements.txt
```

## Funcionalidades (v0.1.0)

- Chat interactivo por Telegram con memoria de sesión corta y contexto en vivo desde `USER.md`, `PROJECTS.md` e `INBOX.md`.
- Comandos base: `/start`, `/status` (temperatura, estado de voltaje/throttling, disco, uptime y modelo activo), `/note` (captura rápida con timestamp en `INBOX.md`) y `/clear`.
- Script autónomo `scripts/notify.py` para alertas push y comprobación de salud de la placa.
- Ejecución continua 24/7 mediante `systemd`.

## Instalación rápida

```bash
git clone [https://github.com/Jaime-espin/pi-agent.git](https://github.com/Jaime-espin/pi-agent.git)
cd pi-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
chmod 600 .env
# Edita .env con tus credenciales y crea ~/brain con USER.md, PROJECTS.md e INBOX.md
```

Ejecución en primer plano:

```bash
python -m interfaces.telegram_bot
```

Envío de notificación push puntual:

```bash
python scripts/notify.py "Mensaje de prueba desde pi-hub"
```

## Roadmap

- **v0.1.0:** Base modular, adaptador Gemini, memoria en Markdown, bot de Telegram en `systemd` y canal push.
- **v0.2.0:** Cambio dinámico de modelo (`/model`), interfaz CLI para terminal y tests unitarios con CI en GitHub Actions.
- **v0.3.0:** *Tool calling* con *sandbox* de archivos en workspace sincronizado y rutinas programadas de vigilancia web.
