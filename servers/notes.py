"""MCP server with a tiny persistent knowledge base (SQLite + FTS5 search)."""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import closing

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("notes")


class NoteStore:
    def __init__(self, path: str = ":memory:"):
        # the MCP SDK runs sync tools in worker threads: share one connection behind a lock
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5(title, body, tags, created UNINDEXED)"
        )

    def add(self, title: str, body: str, tags: list[str] | None = None) -> int:
        with self.lock, self.conn:
            cur = self.conn.execute(
                "INSERT INTO notes(title, body, tags, created) VALUES (?, ?, ?, datetime('now'))",
                (title, body, " ".join(tags or [])),
            )
        return cur.lastrowid

    def search(self, query: str, limit: int = 5) -> list[dict]:
        with self.lock, closing(self.conn.execute(
            "SELECT rowid, title, snippet(notes, 1, '[', ']', '…', 12), tags FROM notes "
            "WHERE notes MATCH ? ORDER BY rank LIMIT ?",
            (query, limit),
        )) as cur:
            return [{"id": r[0], "title": r[1], "snippet": r[2], "tags": r[3].split()} for r in cur]

    def recent(self, limit: int = 10) -> list[dict]:
        with self.lock, closing(self.conn.execute(
            "SELECT rowid, title, created FROM notes ORDER BY rowid DESC LIMIT ?", (limit,)
        )) as cur:
            return [{"id": r[0], "title": r[1], "created": r[2]} for r in cur]


store = NoteStore(os.getenv("NOTES_DB", "notes.db"))


@mcp.tool()
def add_note(title: str, body: str, tags: list[str] | None = None) -> dict:
    """Save a note to the knowledge base."""
    return {"id": store.add(title, body, tags)}


@mcp.tool()
def search_notes(query: str, limit: int = 5) -> list[dict]:
    """Full-text search over saved notes."""
    return store.search(query, limit)


@mcp.tool()
def recent_notes(limit: int = 10) -> list[dict]:
    """List the most recent notes."""
    return store.recent(limit)


if __name__ == "__main__":
    mcp.run()
