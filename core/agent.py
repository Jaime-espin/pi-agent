from collections.abc import Callable
from typing import Any

from core.memory import MarkdownMemory
from providers.base import LLMProvider

BASE_INSTRUCTIONS = (
    "Eres el asistente personal de pi-hub. Responde en español, con claridad, "
    "precisión técnica y sin relleno. Usa el contexto personal del usuario "
    "solo cuando aporte valor a la consulta. "
    "Dispones de herramientas para listar, leer, crear y editar archivos dentro "
    "del workspace privado del usuario (~/workspace/). Cuando te pidan crear, "
    "revisar o modificar archivos, usa esas herramientas directamente con rutas "
    "relativas (por ejemplo 'notas/borrador.md') y confirma el resultado real."
)


class Agent:
    def __init__(
        self,
        provider: LLMProvider,
        memory: MarkdownMemory,
        tools: list[Callable[..., Any]] | None = None,
        max_history: int = 12,
    ) -> None:
        self.provider = provider
        self.memory = memory
        self.tools = list(tools) if tools else []
        self.max_history = max_history
        self._history: list[dict[str, str]] = []

    @property
    def model_name(self) -> str:
        return self.provider.name

    def set_model(self, model: str) -> str:
        self.provider.set_model(model)
        return self.provider.name

    def clear_history(self) -> None:
        self._history.clear()

    def reply(self, user_text: str) -> str:
        context = self.memory.load_context()
        system_prompt = (
            f"{BASE_INSTRUCTIONS}\n\n# Contexto de ~/brain\n{context}"
            if context
            else BASE_INSTRUCTIONS
        )
        pending = [*self._history, {"role": "user", "content": user_text}]
        window = pending[-self.max_history :]

        executed: list[str] = []

        def record_tool(name: str, args: dict[str, Any], ok: bool) -> None:
            target = args.get("path", ".")
            mark = "" if ok else " [error]"
            executed.append(f"{name}({target}){mark}")

        answer = self.provider.generate(
            system_prompt,
            window,
            tools=self.tools,
            on_tool_call=record_tool,
        )
        self._history = [*window, {"role": "assistant", "content": answer}][
            -self.max_history :
        ]
        if executed:
            return f"{answer}\n\n[Herramientas: {', '.join(executed)}]"
        return answer
