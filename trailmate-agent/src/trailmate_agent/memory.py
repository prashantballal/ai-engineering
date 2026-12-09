"""Conversation memory: what lets a clarifying question get its answer in the next message,
and what the chat page's history sidebar lists.

Each conversation (a `thread_id` the page keeps) stores its turns: the user message as the
model saw it (normalized and redacted, never the raw text), TrailMate's final reply, and the
turn's details for the trace panel (decisions, steps, timings, the search queries and the
trails found). The next message sends the last `max_messages` of them to the model. Tool
calls and results are not replayed to the model: they are re-done when needed, and they
would fill the small model's context.

The turns live in SQLite (Python's built-in `sqlite3`), so they survive a restart; pass
":memory:" to keep them in this process only. LangGraph's checkpointers (SqliteSaver,
PostgresSaver) would also save each run's intermediate state; this keeps only what the page
and the model need.
"""

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage

TITLE_CHARS = 50

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    created_at  REAL NOT NULL,
    updated_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id  TEXT NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    user_text        TEXT NOT NULL,
    reply            TEXT NOT NULL,
    details          TEXT NOT NULL DEFAULT '{}',
    created_at       REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS turns_by_conversation ON turns (conversation_id, id);
"""


def title_for(text: str) -> str:
    """The sidebar title: the first message, on one line, cut at TITLE_CHARS."""
    line = " ".join(text.split())
    return line if len(line) <= TITLE_CHARS else line[: TITLE_CHARS - 1].rstrip() + "…"


class ConversationStore:
    def __init__(
        self, path: str | Path = ":memory:", max_messages: int = 12, max_threads: int = 1000
    ) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # One connection, shared: FastAPI may call from its worker threads, so a lock
        # serializes access (the writes are tiny; there is no contention worth more).
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._max_messages = max_messages
        self._max_threads = max_threads
        with self._lock, self._db:
            self._db.execute("PRAGMA foreign_keys = ON")
            self._db.executescript(SCHEMA)

    def history(self, thread_id: str) -> list[AnyMessage]:
        """The latest messages of a conversation, oldest first, for the model."""
        turns = (self._max_messages + 1) // 2
        with self._lock:
            rows = self._db.execute(
                "SELECT user_text, reply FROM turns WHERE conversation_id = ? "
                "ORDER BY id DESC LIMIT ?",
                (thread_id, turns),
            ).fetchall()
        messages: list[AnyMessage] = []
        for row in reversed(rows):
            messages += [HumanMessage(row["user_text"]), AIMessage(row["reply"])]
        return messages[-self._max_messages :] if self._max_messages else []

    def add_turn(
        self, thread_id: str, user_text: str, reply: str, details: dict[str, Any] | None = None
    ) -> None:
        now = time.time()
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET updated_at = excluded.updated_at",
                (thread_id, title_for(user_text), now, now),
            )
            self._db.execute(
                "INSERT INTO turns (conversation_id, user_text, reply, details, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (thread_id, user_text, reply, json.dumps(details or {}), now),
            )
            # Forget the least recently used conversations beyond max_threads.
            self._db.execute(
                "DELETE FROM conversations WHERE id IN (SELECT id FROM conversations "
                "ORDER BY updated_at DESC LIMIT -1 OFFSET ?)",
                (self._max_threads,),
            )

    def list_conversations(self, limit: int = 200) -> list[dict[str, Any]]:
        """Newest first: id, title, number of turns, last update (Unix seconds)."""
        with self._lock:
            rows = self._db.execute(
                "SELECT c.id, c.title, c.updated_at, COUNT(t.id) AS turns FROM conversations c "
                "LEFT JOIN turns t ON t.conversation_id = c.id "
                "GROUP BY c.id ORDER BY c.updated_at DESC, c.rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {"id": r["id"], "title": r["title"], "turns": r["turns"], "updated_at": r["updated_at"]}
            for r in rows
        ]

    def conversation(self, thread_id: str) -> dict[str, Any] | None:
        """Every turn of one conversation, oldest first, or None if there is no such one."""
        with self._lock:
            head = self._db.execute(
                "SELECT id, title, updated_at FROM conversations WHERE id = ?", (thread_id,)
            ).fetchone()
            if head is None:
                return None
            rows = self._db.execute(
                "SELECT user_text, reply, details, created_at FROM turns "
                "WHERE conversation_id = ? ORDER BY id",
                (thread_id,),
            ).fetchall()
        return {
            "id": head["id"],
            "title": head["title"],
            "updated_at": head["updated_at"],
            "turns": [
                {
                    "user": r["user_text"],
                    "reply": r["reply"],
                    "details": json.loads(r["details"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ],
        }

    def delete(self, thread_id: str) -> bool:
        with self._lock, self._db:
            deleted = self._db.execute("DELETE FROM conversations WHERE id = ?", (thread_id,))
        return deleted.rowcount > 0
