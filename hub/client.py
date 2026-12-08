"""Connects to every MCP server in servers.json over stdio and keeps the sessions open."""
from __future__ import annotations

import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import Client, StdioServerParameters

from hub.registry import Registry, ToolRef


def load_config(path: str | Path = "servers.json") -> dict[str, dict]:
    return json.loads(Path(path).read_text())["servers"]


class MCPHub:
    def __init__(self, config: dict[str, dict]):
        self.config = config
        self.sessions: dict[str, Client] = {}
        self.registry = Registry()
        self._stack = AsyncExitStack()

    async def __aenter__(self) -> "MCPHub":
        try:
            await self._connect_all()
        except BaseException:
            await self._stack.aclose()  # never leave child processes behind
            raise
        return self

    async def _connect_all(self) -> None:
        for name, spec in self.config.items():
            params = StdioServerParameters(
                # "python" means the interpreter running the hub, so servers share its venv
                command=sys.executable if spec["command"] in {"python", "python3"} else spec["command"],
                args=spec.get("args", []),
                env={**os.environ, **spec.get("env", {})},
            )
            session = await self._stack.enter_async_context(Client(params, read_timeout_seconds=60))
            self.sessions[name] = session
            for tool in (await session.list_tools()).tools:
                self.registry.add(ToolRef(name, tool.name, tool.description or "", tool.input_schema))

    async def __aexit__(self, *exc) -> None:
        await self._stack.aclose()

    async def call(self, qualified: str, arguments: dict) -> tuple[str, bool]:
        """Run a tool and return (text, is_error)."""
        ref = self.registry.resolve(qualified)
        result = await self.sessions[ref.server].call_tool(ref.name, arguments)
        text = "\n".join(getattr(c, "text", str(c)) for c in result.content)
        return text, bool(result.is_error)
