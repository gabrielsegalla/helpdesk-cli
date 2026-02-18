from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from db import Database
from domain.enums import TicketStatus
from domain.models import Ticket


def _dt_to_str(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _str_to_dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


@dataclass(frozen=True)
class TicketRow:
    id: int
    title: str
    description: str
    status: TicketStatus
    requester_id: int
    assignee_id: Optional[int]
    created_at: datetime
    updated_at: datetime


class TicketRepository:
    def __init__(self, db: Database):
        self._db = db

    def create(
        self,
        title: str,
        description: str,
        requester_id: int,
        *,
        status: TicketStatus,
        created_at: datetime,
        updated_at: datetime,
    ) -> Ticket:
        self._db.exec(
            """
            INSERT INTO tickets(title, description, status, requester_id, assignee_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, NULL, ?, ?)
            """,
            (title, description, status.value, requester_id, _dt_to_str(created_at), _dt_to_str(updated_at)),
        )
        row = self._db.query_one("SELECT * FROM tickets WHERE id = last_insert_rowid()")
        assert row is not None
        return self._map_row_to_ticket(row)

    def get_by_id(self, ticket_id: int) -> Optional[Ticket]:
        row = self._db.query_one("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        if row is None:
            return None
        return self._map_row_to_ticket(row)

    def update_status(self, ticket_id: int, status: TicketStatus, updated_at: datetime) -> None:
        self._db.exec(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
            (status.value, _dt_to_str(updated_at), ticket_id),
        )

    def assign(self, ticket_id: int, assignee_id: Optional[int], updated_at: datetime) -> None:
        self._db.exec(
            "UPDATE tickets SET assignee_id = ?, updated_at = ? WHERE id = ?",
            (assignee_id, _dt_to_str(updated_at), ticket_id),
        )

    def search(
        self,
        *,
        status: Optional[TicketStatus] = None,
        requester_id: Optional[int] = None,
        assignee_id: Optional[int] = None,
        q: Optional[str] = None,
        limit: int = 50,
    ) -> list[Ticket]:
        clauses: list[str] = []
        params: list[object] = []

        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        if requester_id is not None:
            clauses.append("requester_id = ?")
            params.append(requester_id)
        if assignee_id is not None:
            clauses.append("assignee_id = ?")
            params.append(assignee_id)
        if q:
            clauses.append("(title LIKE ? OR description LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like])

        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT * FROM tickets {where} ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)

        rows = self._db.query_all(sql, params)
        return [self._map_row_to_ticket(r) for r in rows]

    def count_by_status(self) -> dict[TicketStatus, int]:
        rows = self._db.query_all("SELECT status, COUNT(*) as cnt FROM tickets GROUP BY status")
        out: dict[TicketStatus, int] = {}
        for r in rows:
            out[TicketStatus(str(r["status"]))] = int(r["cnt"])
        return out

    def list_open_created_before(self, iso_dt: str) -> list[Ticket]:
        rows = self._db.query_all(
            "SELECT * FROM tickets WHERE status = ? AND created_at < ?",
            (TicketStatus.OPEN.value, iso_dt),
        )
        return [self._map_row_to_ticket(r) for r in rows]

    def _map_row_to_ticket(self, row) -> Ticket:
        assignee = row["assignee_id"]
        return Ticket(
            id=int(row["id"]),
            title=str(row["title"]),
            description=str(row["description"]),
            status=TicketStatus(str(row["status"])),
            requester_id=int(row["requester_id"]),
            assignee_id=int(assignee) if assignee is not None else None,
            created_at=_str_to_dt(str(row["created_at"])),
            updated_at=_str_to_dt(str(row["updated_at"])),
        )