from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .arabic import truncate


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def init_db(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    sources TEXT NOT NULL DEFAULT '[]',
                    rewritten_question TEXT,
                    retrieval_mode TEXT,
                    latency_ms REAL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, created_at);
                CREATE TABLE IF NOT EXISTS feedback (
                    message_id TEXT PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
                    rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                    created_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _conversation_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create_conversation(self, title: str | None = None) -> dict[str, Any]:
        title = truncate((title or "محادثة جديدة").strip().replace("\n", " "), 56, suffix="")
        timestamp = _now()
        conversation = {
            "id": _new_id("conv"),
            "title": title or "محادثة جديدة",
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conversation["id"], conversation["title"], timestamp, timestamp),
            )
        return conversation

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                return None
            message_rows = connection.execute(
                """
                SELECT m.*, f.rating AS user_rating
                FROM messages m
                LEFT JOIN feedback f ON f.message_id = m.id
                WHERE m.conversation_id = ?
                ORDER BY m.created_at ASC, m.rowid ASC
                """,
                (conversation_id,),
            ).fetchall()
        conversation = self._conversation_dict(row)
        conversation["messages"] = [self._message_dict(r) for r in message_rows]
        return conversation

    @staticmethod
    def _message_dict(row: sqlite3.Row) -> dict[str, Any]:
        try:
            sources = json.loads(row["sources"] or "[]")
        except json.JSONDecodeError:
            sources = []
        keys = row.keys()
        return {
            "id": row["id"],
            "conversation_id": row["conversation_id"],
            "role": row["role"],
            "content": row["content"],
            "sources": sources,
            "rewritten_question": row["rewritten_question"],
            "retrieval_mode": row["retrieval_mode"],
            "latency_ms": row["latency_ms"],
            "created_at": row["created_at"],
            "user_rating": row["user_rating"] if "user_rating" in keys else None,
        }

    def list_conversations(self, limit: int = 60) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT c.*,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count,
                       (SELECT m.content FROM messages m
                         WHERE m.conversation_id = c.id AND m.role = 'assistant'
                         ORDER BY m.created_at DESC, m.rowid DESC LIMIT 1) AS preview
                FROM conversations c
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                **self._conversation_dict(row),
                "message_count": row["message_count"],
                "preview": truncate(row["preview"] or "", 90),
            }
            for row in rows
        ]

    def delete_conversation(self, conversation_id: str) -> bool:
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            return cursor.rowcount > 0

    def touch_conversation(self, conversation_id: str) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?", (_now(), conversation_id)
            )

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *,
        sources: list[dict[str, Any]] | None = None,
        rewritten_question: str | None = None,
        retrieval_mode: str | None = None,
        latency_ms: float | None = None,
        message_id: str | None = None,
    ) -> dict[str, Any]:
        timestamp = _now()
        message = {
            "id": message_id or _new_id("msg"),
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "sources": sources or [],
            "rewritten_question": rewritten_question,
            "retrieval_mode": retrieval_mode,
            "latency_ms": latency_ms,
            "created_at": timestamp,
            "user_rating": None,
        }
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO messages
                    (id, conversation_id, role, content, sources, rewritten_question,
                     retrieval_mode, latency_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message["id"],
                    conversation_id,
                    role,
                    content,
                    json.dumps(sources or [], ensure_ascii=False),
                    rewritten_question,
                    retrieval_mode,
                    latency_ms,
                    timestamp,
                ),
            )
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?", (timestamp, conversation_id)
            )
        return message

    def get_history(self, conversation_id: str, max_messages: int = 8) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT role, content FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (conversation_id, max_messages),
            ).fetchall()
        return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]

    def set_feedback(self, message_id: str, rating: int) -> dict[str, Any] | None:
        with self.connect() as connection:
            message = connection.execute(
                "SELECT id, role, conversation_id FROM messages WHERE id = ?", (message_id,)
            ).fetchone()
            if message is None or message["role"] != "assistant":
                return None
            timestamp = _now()
            connection.execute(
                """
                INSERT INTO feedback (message_id, rating, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(message_id) DO UPDATE SET rating = excluded.rating, created_at = excluded.created_at
                """,
                (message_id, rating, timestamp),
            )
            counts = connection.execute(
                """
                SELECT
                    SUM(CASE WHEN f.rating = 1 THEN 1 ELSE 0 END) AS likes,
                    SUM(CASE WHEN f.rating = -1 THEN 1 ELSE 0 END) AS dislikes
                FROM messages m JOIN feedback f ON f.message_id = m.id
                WHERE m.conversation_id = ?
                """,
                (message["conversation_id"],),
            ).fetchone()
        return {
            "message_id": message_id,
            "conversation_id": message["conversation_id"],
            "rating": rating,
            "likes": int(counts["likes"] or 0),
            "dislikes": int(counts["dislikes"] or 0),
        }
