from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ChatCompletionRequest(BaseModel):
    # Accepts ordinary OpenAI messages and preserves unknown OpenAI fields.
    model: str = "deepseek-chat"
    messages: list[dict[str, Any]]
    stream: bool = False
    temperature: float | None = None
    max_tokens: int | None = Field(default=None, ge=1)
    top_p: float | None = None
    stop: str | list[str] | None = None
    mode: Literal["fast", "think", "web_search"] = "fast"
    web_search: bool | None = None
    extra_body: dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "allow"}

    def selected_mode(self) -> str:
        return "web_search" if self.web_search else self.mode
