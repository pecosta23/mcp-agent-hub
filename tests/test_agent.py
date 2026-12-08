from types import SimpleNamespace as NS

import pytest

from hub.agent import Agent
from hub.registry import Registry, ToolRef


def test_registry_namespaces_and_filters():
    r = Registry()
    r.add(ToolRef("finance", "latest_indicator", "x", {}))
    r.add(ToolRef("notes", "search_notes", "y", {"type": "object"}))
    assert r.resolve("finance__latest_indicator").server == "finance"
    assert [t["name"] for t in r.schemas({"notes": ["*"]})] == ["notes__search_notes"]
    with pytest.raises(ValueError):
        r.add(ToolRef("finance", "latest_indicator", "dup", {}))


class FakeClaude:
    """Scripted model: first asks for a tool, then answers with the tool output."""

    def __init__(self):
        self.calls = []
        self.messages = self

    async def create(self, **kw):
        self.calls.append(kw)
        if len(self.calls) == 1:
            return NS(stop_reason="tool_use", content=[
                NS(type="tool_use", id="t1", name="finance__latest_indicator", input={"name": "selic"})])
        tool_result = kw["messages"][-1]["content"][0]["content"]
        return NS(stop_reason="end_turn", content=[NS(type="text", text=f"Selic: {tool_result}")])


class FakeHub:
    async def call(self, name, args):
        assert name == "finance__latest_indicator" and args == {"name": "selic"}
        return "15.0", False


async def test_agent_loop_executes_tools_and_feeds_results_back():
    agent = Agent(tools=[], executor=FakeHub(), client=FakeClaude(), model="test")
    answer, trace = await agent.run("qual a selic?")
    assert answer == "Selic: 15.0"
    assert trace.steps == [{"tool": "finance__latest_indicator", "args": {"name": "selic"}, "ok": True}]


async def test_agent_reports_tool_crash_to_model():
    class Boom:
        async def call(self, *a):
            raise RuntimeError("network down")

    claude = FakeClaude()
    answer, trace = await Agent([], Boom(), client=claude, model="t").run("x")
    assert "network down" in answer and trace.steps[0]["ok"] is False
