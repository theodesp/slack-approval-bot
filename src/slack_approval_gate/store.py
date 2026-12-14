import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"
EXPIRED = "expired"
FAILED = "failed"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    details TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    decided_by TEXT,
    decided_at REAL,
    error TEXT,
    message_id TEXT
)
"""


@dataclass(frozen=True)
class Request:
    id: str
    title: str
    details: str
    status: str
    created_at: float
    expires_at: float
    decided_by: str | None
    decided_at: float | None
    error: str | None
    message_id: str | None


class Store:
    def __init__(self, path: str) -> None:
        self._path = path
        with self._connect() as conn:
            conn.execute(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def create(self, title: str, details: str, created_at: float, expires_at: float) -> str:
        request_id = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO requests (id, title, details, status, created_at, expires_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (request_id, title, details, PENDING, created_at, expires_at),
            )
        return request_id

    def get(self, request_id: str) -> Request | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()
        return _to_request(row) if row else None

    def list_by_status(self, status: str) -> list[Request]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM requests WHERE status = ? ORDER BY created_at", (status,)
            ).fetchall()
        return [_to_request(row) for row in rows]

    def set_message_id(self, request_id: str, message_id: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE requests SET message_id = ? WHERE id = ?", (message_id, request_id))

    def decide(self, request_id: str, status: str, decided_by: str | None, decided_at: float) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE requests SET status = ?, decided_by = ?, decided_at = ?"
                " WHERE id = ? AND status = ? AND expires_at > ?",
                (status, decided_by, decided_at, request_id, PENDING, decided_at),
            )
        return cursor.rowcount == 1

    def set_failed(self, request_id: str, error: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE requests SET status = ?, error = ? WHERE id = ? AND status = ?",
                (FAILED, error, request_id, APPROVED),
            )
        return cursor.rowcount == 1

    def expire_overdue(self, now: float) -> list[tuple[str, str | None]]:
        return self._expire("AND expires_at <= ?", (now,), now)

    def expire_all_pending(self, now: float) -> list[tuple[str, str | None]]:
        return self._expire("", (), now)

    def delete(self, request_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM requests WHERE id = ?", (request_id,))

    def _expire(self, extra_where: str, extra_params: tuple, now: float) -> list[tuple[str, str | None]]:
        with self._connect() as conn:
            rows = conn.execute(
                "UPDATE requests SET status = ?, decided_at = ?"
                f" WHERE status = ? {extra_where} RETURNING id, message_id",
                (EXPIRED, now, PENDING, *extra_params),
            ).fetchall()
        return [(row["id"], row["message_id"]) for row in rows]


def _to_request(row: sqlite3.Row) -> Request:
    return Request(
        id=row["id"],
        title=row["title"],
        details=row["details"],
        status=row["status"],
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        decided_by=row["decided_by"],
        decided_at=row["decided_at"],
        error=row["error"],
        message_id=row["message_id"],
    )
