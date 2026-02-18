from __future__ import annotations

from datetime import datetime
from typing import Optional

from db import Database
from domain.models import Comment


def _dt_to_str(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _str_to_dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


class CommentRepository:
    def __init__(self, db: Database):
        self._db = db

    def create(self, ticket_id: int, author_id: int, content: str, *, created_at: datetime) -> Comment:
        self._db.exec(
            "INSERT INTO comments(ticket_id, author_id, content, created_at) VALUES (?, ?, ?, ?)",
            (ticket_id, author_id, content, _dt_to_str(created_at)),
        )
        row = self._db.query_one("SELECT * FROM comments WHERE id = last_insert_rowid()")
        assert row is not None
        return self._map(row)

    def list_by_ticket(self, ticket_id: int) -> list[Comment]:
        rows = self._db.query_all(
            "SELECT * FROM comments WHERE ticket_id = ? ORDER BY created_at ASC",
            (ticket_id,),
        )
        return [self._map(r) for r in rows]

    def _map(self, row) -> Comment:
        return Comment(
            id=int(row["id"]),
            ticket_id=int(row["ticket_id"]),
            author_id=int(row["author_id"]),
            content=str(row["content"]),
            created_at=_str_to_dt(str(row["created_at"])),
        )