import re

from google import genai
from google.genai import types

MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class GeminiProvider:
    def __init__(self, api_key: str, model: str, timeout_ms: int = 45_000) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        self.name = ""
        self.set_model(model)

    def set_model(self, model: str) -> None:
        clean = model.removeprefix("models/").strip()
        if not clean or not MODEL_NAME_RE.fullmatch(clean):
            raise ValueError(f"Nombre de modelo no válido: {model!r}")
        self.name = clean

    def generate(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        response = self._client.models.generate_content(
            model=self.name,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
            ),
        )
        return (response.text or "").strip() or "(Respuesta vacía del modelo)"
