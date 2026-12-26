import asyncio
import logging
import os
from pathlib import Path
from tools.environment import read_room_climate

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from core.agent import Agent
from core.memory import MarkdownMemory
from providers.gemini import GeminiProvider
from scripts.notify import pi_status
from tools.filesystem import build_workspace_tools

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_PATH)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ALLOWED_USER_ID = int(os.environ["TELEGRAM_ALLOWED_USER_ID"])
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
GEMINI_MODEL = os.environ["GEMINI_MODEL"]
GEMINI_TIMEOUT_MS = int(os.environ.get("GEMINI_TIMEOUT_MS", "45000"))
BRAIN_DIR = os.environ.get("BRAIN_DIR", "~/brain")
WORKSPACE_DIR = os.environ.get("WORKSPACE_DIR", "~/workspace")

raw_models = os.environ.get("GEMINI_MODELS", GEMINI_MODEL)
AVAILABLE_MODELS = [m.strip() for m in raw_models.split(",") if m.strip()]
if GEMINI_MODEL not in AVAILABLE_MODELS:
    AVAILABLE_MODELS.insert(0, GEMINI_MODEL)

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("pi-agent")

memory = MarkdownMemory(BRAIN_DIR)
workspace_tools = build_workspace_tools(WORKSPACE_DIR)
provider = GeminiProvider(
    api_key=GEMINI_API_KEY,
    model=GEMINI_MODEL,
    timeout_ms=GEMINI_TIMEOUT_MS,
)

agent_tools = [*workspace_tools, read_room_climate]
agent = Agent(provider=provider, memory=memory, tools=agent_tools)

OWNER_ONLY = filters.User(user_id=ALLOWED_USER_ID)


async def send_chunked(update: Update, text: str, limit: int = 4000) -> None:
    if not update.message:
        return
    for i in range(0, len(text), limit):
        await update.message.reply_text(text[i : i + limit])


def build_model_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for model in AVAILABLE_MODELS:
        label = f"{model} [activo]" if model == agent.model_name else model
        rows.append([InlineKeyboardButton(label, callback_data=f"model:{model}")])
    return InlineKeyboardMarkup(rows)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_chunked(
        update,
        f"pi-agent activo (modelo: {agent.model_name}).\n"
        f"Workspace habilitado: {WORKSPACE_DIR}\n"
        "Comandos:\n"
        "/status - estado de la Raspberry Pi\n"
        "/model [nombre] - consultar o cambiar de modelo\n"
        "/note <texto> - guardar apunte en INBOX.md\n"
        "/clear - limpiar memoria de la conversación actual\n"
	"/clima - temperatura y humedad de la habitación",
    )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    status = await asyncio.to_thread(pi_status)
    await send_chunked(
        update,
        f"{status}\n- Modelo: {agent.model_name}\n- Tools: {len(agent_tools)} activas",
    )

async def cmd_clima(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        reading = await asyncio.to_thread(read_room_climate)
    except Exception as exc:
        logger.exception("Error leyendo el sensor ambiental")
        reading = f"No se pudo leer el sensor: {type(exc).__name__}: {exc}"
    await send_chunked(update, reading)

async def cmd_model(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    if context.args:
        requested = context.args[0].strip()
        try:
            active = agent.set_model(requested)
        except ValueError as exc:
            await send_chunked(update, str(exc))
            return
        logger.info("Modelo cambiado manualmente a %s", active)
        await send_chunked(update, f"Modelo activo cambiado a: {active}")
        return

    await update.message.reply_text(
        f"Modelo actual: {agent.model_name}\n"
        "Selecciona un modelo o escribe /model <identificador>:",
        reply_markup=build_model_keyboard(),
    )


async def handle_model_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not update.effective_user or update.effective_user.id != ALLOWED_USER_ID:
        return
    query = update.callback_query
    if not query or not query.data:
        return
    await query.answer()

    selected = query.data.removeprefix("model:")
    if selected not in AVAILABLE_MODELS:
        await query.edit_message_text("Modelo no reconocido en la configuración.")
        return
    if selected == agent.model_name:
        await query.edit_message_text(f"Modelo sin cambios: {selected}")
        return

    active = agent.set_model(selected)
    logger.info("Modelo cambiado por botón a %s", active)
    await query.edit_message_text(f"Modelo activo cambiado a: {active}")


async def cmd_note(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = " ".join(context.args).strip()
    if not text:
        await send_chunked(update, "Uso: /note texto del apunte")
        return
    await asyncio.to_thread(memory.append_inbox, text)
    await send_chunked(update, "Guardado en ~/brain/INBOX.md.")


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    agent.clear_history()
    await send_chunked(update, "Historial de sesión reiniciado.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    await update.message.chat.send_action("typing")
    try:
        answer = await asyncio.to_thread(agent.reply, update.message.text)
    except Exception as exc:
        logger.exception("Error generando respuesta con %s", agent.model_name)
        answer = (
            f"Error con {agent.model_name}: {type(exc).__name__}: {exc}\n"
            "Usa /model para cambiar a otro modelo."
        )
    await send_chunked(update, answer)


def main() -> None:
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("status", cmd_status, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("model", cmd_model, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("note", cmd_note, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("clear", cmd_clear, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("clima", cmd_clima, filters=OWNER_ONLY))
    app.add_handler(CallbackQueryHandler(handle_model_callback, pattern=r"^model:"))
    app.add_handler(
        MessageHandler(OWNER_ONLY & filters.TEXT & ~filters.COMMAND, handle_message)
    )

    logger.info(
        "Iniciando pi-agent con modelo %s y %d herramientas",
        agent.model_name,
        len(agent_tools),
    )
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
