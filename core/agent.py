from core.memory import MarkdownMemory
from providers.base import LLMProvider

BASE_INSTRUCTIONS = (
    "Eres el asistente personal de pi-hub. Responde en español, con claridad, "
    "precisión técnica y sin relleno. Usa el contexto personal del usuario "
    "solo cuando aporte valor a la consulta."
)


class Agent:
    def __init__(
        self,
        provider: LLMProvider,
        memory: MarkdownMemory,
        max_history: int = 12,
    ) -> None:
        self.provider = provider
        self.memory = memory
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

        answer = self.provider.generate(system_prompt, window)
        self._history = [*window, {"role": "assistant", "content": answer}][
            -self.max_history :
        ]
        return answer
