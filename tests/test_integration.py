"""Spins up the real notes server over stdio and talks MCP to it."""
import sys

from hub.client import MCPHub


async def test_hub_talks_to_real_mcp_server(tmp_path):
    cfg = {"notes": {"command": sys.executable, "args": ["-m", "servers.notes"],
                     "env": {"NOTES_DB": str(tmp_path / "n.db")}}}
    async with MCPHub(cfg) as hub:
        assert {"notes__add_note", "notes__search_notes", "notes__recent_notes"} <= set(hub.registry.tools)
        await hub.call("notes__add_note", {"title": "MCP", "body": "model context protocol"})
        text, err = await hub.call("notes__search_notes", {"query": "protocol"})
        assert not err and "MCP" in text
