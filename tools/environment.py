import time
from pathlib import Path

IIO_ROOT = Path("/sys/bus/iio/devices")


def _find_dht_device() -> Path:
    for dev in sorted(IIO_ROOT.glob("iio:device*")):
        if (dev / "in_temp_input").is_file() and (
            dev / "in_humidityrelative_input"
        ).is_file():
            return dev
    raise FileNotFoundError(
        "No se detectó ningún sensor IIO de temperatura/humedad en /sys/bus/iio/devices."
    )


def read_room_climate(retries: int = 5) -> str:
    """Lee la temperatura ambiental (°C) y la humedad relativa (%) reales de la habitación desde el sensor físico conectado a pi-hub."""
    dev = _find_dht_device()
    last_error: Exception | None = None

    for _ in range(retries):
        try:
            temp_c = int((dev / "in_temp_input").read_text().strip()) / 1000.0
            hum_pct = (
                int((dev / "in_humidityrelative_input").read_text().strip()) / 1000.0
            )
            return f"Temperatura ambiental: {temp_c:.1f} °C | Humedad relativa: {hum_pct:.1f} %"
        except (OSError, ValueError) as exc:
            last_error = exc
            time.sleep(2)

    raise RuntimeError(
        f"No se pudo obtener una lectura válida tras {retries} intentos: {last_error}"
    )
