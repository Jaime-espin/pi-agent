from collections.abc import Callable
from typing import Any, Protocol

ToolCallback = Callable[[str, dict[str, Any], bool], None]


class LLMProvider(Protocol):
    name: str

    def set_model(self, model: str) -> None: ...

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        tools: list[Callable[..., Any]] | None = None,
        on_tool_call: ToolCallback | None = None,
    ) -> str: ...
