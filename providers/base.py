from typing import Protocol


class LLMProvider(Protocol):
    name: str

    def generate(self, system_prompt: str, messages: list[dict[str, str]]) -> str: ...
