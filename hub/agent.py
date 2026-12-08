"""Tool-use loop: Claude plans, the hub executes MCP tools, repeat until done."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

SYSTEM = (
    "You are an assistant for a Brazilian credit-analysis team. "
    "You can call tools from several MCP servers. Prefer tools over memory for facts, "
    "cite which tool produced each number, and answer in the user's language."
)


class ToolExecutor(Protocol):
    async def call(self, qualified: str, arguments: dict) -> tuple[str, bool]: ...


@dataclass
class Trace:
    steps: list[dict[str, Any]] = field(default_factory=list)

    def log(self, tool: str, args: dict, ok: bool) -> None:
        self.steps.append({"tool": tool, "args": args, "ok": ok})


class Agent:
    def __init__(self, tools: list[dict], executor: ToolExecutor, client=None,
                 model: str | None = None, max_turns: int = 8):
        self.tools = tools
        self.executor = executor
        self.client = client or anthropic.AsyncAnthropic()
        self.model = model or os.getenv("HUB_MODEL", "claude-sonnet-5-5")
        self.max_turns = max_turns

    async def run(self, prompt: str) -> tuple[str, Trace]:
        messages: list[dict] = [{"role": "user", "content": prompt}]
        trace = Trace()
        for _ in range(self.max_turns):
            resp = await self.client.messages.create(
                model=self.model, max_tokens=2048, system=SYSTEM,
                tools=self.tools, messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason != "tool_use":
                text = "".join(b.text for b in resp.content if b.type == "text")
                return text, trace

            results = []
            for block in resp.content:
                if block.type != "tool_use":
                    continue
                try:
                    out, is_error = await self.executor.call(block.name, block.input)
                except Exception as exc:  # surface failures to the model instead of crashing
                    out, is_error = f"tool failed: {exc}", True
                trace.log(block.name, block.input, not is_error)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": out, "is_error": is_error})
            messages.append({"role": "user", "content": results})
        return "Stopped: too many tool turns.", trace
