import logging
import re
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import types

from providers.base import ToolCallback

MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
logger = logging.getLogger("pi-agent.gemini")


class GeminiProvider:
    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_ms: int = 45_000,
        max_tool_rounds: int = 6,
    ) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        self.max_tool_rounds = max_tool_rounds
        self.name = ""
        self.set_model(model)

    def set_model(self, model: str) -> None:
        clean = model.removeprefix("models/").strip()
        if not clean or not MODEL_NAME_RE.fullmatch(clean):
            raise ValueError(f"Nombre de modelo no válido: {model!r}")
        self.name = clean

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        tools: list[Callable[..., Any]] | None = None,
        on_tool_call: ToolCallback | None = None,
    ) -> str:
        contents: list[types.Content] = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]

        tool_list = list(tools) if tools else []
        tool_map = {fn.__name__: fn for fn in tool_list}

        config_kwargs: dict[str, Any] = {"system_instruction": system_prompt}
        if tool_list:
            config_kwargs["tools"] = tool_list
            config_kwargs["automatic_function_calling"] = (
                types.AutomaticFunctionCallingConfig(disable=True)
            )
        config = types.GenerateContentConfig(**config_kwargs)

        for _ in range(self.max_tool_rounds):
            response = self._client.models.generate_content(
                model=self.name,
                contents=contents,
                config=config,
            )
            calls = response.function_calls or []
            if not calls:
                return (response.text or "").strip() or "(Respuesta vacía del modelo)"

            if response.candidates and response.candidates[0].content:
                contents.append(response.candidates[0].content)

            response_parts: list[types.Part] = []
            for call in calls:
                fn = tool_map.get(call.name)
                args = dict(call.args or {})
                ok = True
                if fn is None:
                    ok = False
                    payload: dict[str, Any] = {
                        "error": f"Herramienta desconocida: {call.name}"
                    }
                else:
                    try:
                        result = fn(**args)
                        payload = {"result": result}
                    except Exception as exc:
                        ok = False
                        payload = {"error": f"{type(exc).__name__}: {exc}"}

                logger.info("Tool %s(%s) -> ok=%s", call.name, list(args.keys()), ok)
                if on_tool_call:
                    on_tool_call(call.name, args, ok)

                response_parts.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response=payload,
                    )
                )

            contents.append(types.Content(role="user", parts=response_parts))

        return "(Límite de pasos de herramientas alcanzado sin respuesta final)"
