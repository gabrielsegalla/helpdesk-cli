from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from config import AppConfig
from domain.enums import Role, TicketStatus
from domain.models import Comment, Ticket, User
from repository.comment_repository import CommentRepository
from repository.ticket_repository import TicketRepository
from repository.user_repository import UserRepository
from utils.validators import ValidationError, require_non_empty


class PermissionError(Exception):
    pass


class NotFoundError(Exception):
    pass


class BusinessRuleError(Exception):
    pass


ALLOWED_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.OPEN: {TicketStatus.IN_PROGRESS},
    TicketStatus.IN_PROGRESS: {TicketStatus.WAITING_CUSTOMER, TicketStatus.RESOLVED},
    TicketStatus.WAITING_CUSTOMER: {TicketStatus.IN_PROGRESS},
    TicketStatus.RESOLVED: {TicketStatus.CLOSED},
    TicketStatus.CLOSED: set(),
}


@dataclass(frozen=True)
class TicketView:
    ticket: Ticket
    overdue: bool


class TicketService:
    def __init__(
        self,
        cfg: AppConfig,
        tickets: TicketRepository,
        comments: CommentRepository,
        users: UserRepository,
    ):
        self._cfg = cfg
        self._tickets = tickets
        self._comments = comments
        self._users = users

    def create_ticket(self, actor: User, title: str, description: str) -> Ticket:
        if actor.role != Role.REQUESTER:
            raise PermissionError("Only REQUESTER can create tickets.")
        title = require_non_empty(title, "title")
        description = require_non_empty(description, "description")

        now = datetime.now(timezone.utc).replace(tzinfo=None)  # store naive ISO
        return self._tickets.create(
            title=title,
            description=description,
            requester_id=actor.id,
            status=TicketStatus.OPEN,
            created_at=now,
            updated_at=now,
        )

    def list_tickets(
        self,
        actor: User,
        *,
        status: Optional[TicketStatus] = None,
        q: Optional[str] = None,
        limit: int = 50,
    ) -> list[TicketView]:
        if actor.role == Role.ADMIN:
            items = self._tickets.search(status=status, q=q, limit=limit)
        elif actor.role == Role.AGENT:
            items = self._tickets.search(status=status, assignee_id=actor.id, q=q, limit=limit)
        else:  # REQUESTER
            items = self._tickets.search(status=status, requester_id=actor.id, q=q, limit=limit)

        return [TicketView(ticket=t, overdue=self.is_overdue(t)) for t in items]

    def get_ticket(self, actor: User, ticket_id: int) -> TicketView:
        t = self._tickets.get_by_id(ticket_id)
        if t is None:
            raise NotFoundError("Ticket not found.")
        self._ensure_can_view(actor, t)
        return TicketView(ticket=t, overdue=self.is_overdue(t))

    def list_comments(self, actor: User, ticket_id: int) -> list[Comment]:
        tv = self.get_ticket(actor, ticket_id)
        return self._comments.list_by_ticket(tv.ticket.id)

    def add_comment(self, actor: User, ticket_id: int, content: str) -> Comment:
        content = require_non_empty(content, "content")
        t = self._tickets.get_by_id(ticket_id)
        if t is None:
            raise NotFoundError("Ticket not found.")
        self._ensure_can_view(actor, t)

        # Extra rule: requester can comment only on own ticket (already enforced by view)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return self._comments.create(ticket_id=t.id, author_id=actor.id, content=content, created_at=now)

    def assign_ticket(self, actor: User, ticket_id: int, assignee_username: str) -> None:
        if actor.role != Role.ADMIN:
            raise PermissionError("Only ADMIN can assign tickets.")
        t = self._tickets.get_by_id(ticket_id)
        if t is None:
            raise NotFoundError("Ticket not found.")

        rec = self._users.find_by_username_with_hash(assignee_username)
        if rec is None:
            raise NotFoundError("Assignee user not found.")
        if rec.role != Role.AGENT:
            raise BusinessRuleError("Assignee must have role AGENT.")

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self._tickets.assign(ticket_id=t.id, assignee_id=rec.id, updated_at=now)

    def change_status(self, actor: User, ticket_id: int, new_status: TicketStatus) -> None:
        t = self._tickets.get_by_id(ticket_id)
        if t is None:
            raise NotFoundError("Ticket not found.")

        # Permissions:
        # - AGENT: can change status only if assigned to them
        # - ADMIN: can change any status
        # - REQUESTER: cannot change
        if actor.role == Role.REQUESTER:
            raise PermissionError("REQUESTER cannot change ticket status.")
        if actor.role == Role.AGENT and t.assignee_id != actor.id:
            raise PermissionError("AGENT can only change status of tickets assigned to them.")

        allowed = ALLOWED_TRANSITIONS.get(t.status, set())
        if new_status not in allowed:
            raise BusinessRuleError(f"Invalid status transition: {t.status.value} -> {new_status.value}")

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self._tickets.update_status(ticket_id=t.id, status=new_status, updated_at=now)

    def is_overdue(self, ticket: Ticket) -> bool:
        if ticket.status != TicketStatus.OPEN:
            return False
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        threshold = now - timedelta(hours=self._cfg.sla_overdue_hours)
        return ticket.created_at < threshold

    def _ensure_can_view(self, actor: User, ticket: Ticket) -> None:
        if actor.role == Role.ADMIN:
            return
        if actor.role == Role.AGENT:
            if ticket.assignee_id != actor.id:
                raise PermissionError("AGENT can only view assigned tickets.")
            return
        # REQUESTER
        if ticket.requester_id != actor.id:
            raise PermissionError("REQUESTER can only view own tickets.")