"""Tool registry: merges tools from many MCP servers under one namespace.

Each tool is exposed to the model as ``<server>__<tool>`` so two servers can
ship tools with the same name without colliding.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SEP = "__"


@dataclass
class ToolRef:
    server: str
    name: str
    description: str
    input_schema: dict[str, Any]

    @property
    def qualified(self) -> str:
        return f"{self.server}{SEP}{self.name}"

    def to_anthropic(self) -> dict[str, Any]:
        return {
            "name": self.qualified,
            "description": f"[{self.server}] {self.description}".strip(),
            "input_schema": self.input_schema or {"type": "object", "properties": {}},
        }


@dataclass
class Registry:
    tools: dict[str, ToolRef] = field(default_factory=dict)

    def add(self, ref: ToolRef) -> None:
        if ref.qualified in self.tools:
            raise ValueError(f"duplicate tool {ref.qualified}")
        self.tools[ref.qualified] = ref

    def resolve(self, qualified: str) -> ToolRef:
        try:
            return self.tools[qualified]
        except KeyError:
            raise KeyError(f"unknown tool {qualified}") from None

    def allowed(self, allow: dict[str, list[str]] | None) -> list[ToolRef]:
        """Filter by an allow-list {server: [tool, ...]} ('*' = every tool)."""
        if not allow:
            return list(self.tools.values())
        out = []
        for ref in self.tools.values():
            names = allow.get(ref.server, [])
            if "*" in names or ref.name in names:
                out.append(ref)
        return out

    def schemas(self, allow: dict[str, list[str]] | None = None) -> list[dict[str, Any]]:
        return [t.to_anthropic() for t in self.allowed(allow)]
