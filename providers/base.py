from typing import Protocol


class LLMProvider(Protocol):
    name: str

    def set_model(self, model: str) -> None: ...

    def generate(self, system_prompt: str, messages: list[dict[str, str]]) -> str: ...
