import os
import subprocess
import sys
from pathlib import Path
import httpx
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_PATH)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_ALLOWED_USER_ID"]


def send_message(text: str) -> None:
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    resp = httpx.post(url, json={"chat_id": CHAT_ID, "text": text}, timeout=10.0)
    resp.raise_for_status()


def pi_status() -> str:
    temp = subprocess.check_output(["vcgencmd", "measure_temp"], text=True).strip()
    throt = subprocess.check_output(["vcgencmd", "get_throttled"], text=True).strip()
    disk = subprocess.check_output(
        ["df", "-h", "/", "--output=pcent"], text=True
    ).splitlines()[1].strip()
    up = subprocess.check_output(["uptime", "-p"], text=True).strip()
    return f"pi-hub activo\n- {temp} | {throt}\n- Disco /: {disk}\n- {up}"


if __name__ == "__main__":
    msg = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else pi_status()
    send_message(msg)
    print("Notificación enviada correctamente.")
