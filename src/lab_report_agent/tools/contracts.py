from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

ToolFunction = Callable[..., dict[str, Any]]


@dataclass(slots=True)
class ToolSpec:
    name: str
    description: str
    json_schema: dict[str, Any]
    handler: ToolFunction

    def as_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.json_schema,
            },
        }
