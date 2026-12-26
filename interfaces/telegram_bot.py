import asyncio
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from core.agent import Agent
from core.memory import MarkdownMemory
from providers.gemini import GeminiProvider
from scripts.notify import pi_status

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_PATH)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ALLOWED_USER_ID = int(os.environ["TELEGRAM_ALLOWED_USER_ID"])
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
GEMINI_MODEL = os.environ["GEMINI_MODEL"]
BRAIN_DIR = os.environ.get("BRAIN_DIR", "~/brain")

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("pi-agent")

memory = MarkdownMemory(BRAIN_DIR)
provider = GeminiProvider(api_key=GEMINI_API_KEY, model=GEMINI_MODEL)
agent = Agent(provider=provider, memory=memory)

OWNER_ONLY = filters.User(user_id=ALLOWED_USER_ID)


async def send_chunked(update: Update, text: str, limit: int = 4000) -> None:
    if not update.message:
        return
    for i in range(0, len(text), limit):
        await update.message.reply_text(text[i : i + limit])


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_chunked(
        update,
        f"pi-agent activo (modelo: {provider.name}).\n"
        "Comandos:\n"
        "/status - estado de la Raspberry Pi\n"
        "/note <texto> - guardar apunte en INBOX.md\n"
        "/clear - limpiar memoria de la conversación actual",
    )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    status = await asyncio.to_thread(pi_status)
    await send_chunked(update, f"{status}\n- Modelo: {provider.name}")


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
        logger.exception("Error generando respuesta")
        answer = f"Error al consultar el modelo: {type(exc).__name__}: {exc}"
    await send_chunked(update, answer)


def main() -> None:
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("status", cmd_status, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("note", cmd_note, filters=OWNER_ONLY))
    app.add_handler(CommandHandler("clear", cmd_clear, filters=OWNER_ONLY))
    app.add_handler(MessageHandler(OWNER_ONLY & filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Iniciando pi-agent con modelo %s", provider.name)
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
