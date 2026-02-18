from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .enums import Role, TicketStatus


@dataclass(frozen=True)
class User:
    id: int
    username: str
    role: Role


@dataclass(frozen=True)
class Ticket:
    id: int
    title: str
    description: str
    status: TicketStatus
    requester_id: int
    assignee_id: Optional[int]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Comment:
    id: int
    ticket_id: int
    author_id: int
    content: str
    created_at: datetime