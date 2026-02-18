from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import AppConfig
from domain.enums import Role, TicketStatus
from domain.models import User
from repository.ticket_repository import TicketRepository


class PermissionError(Exception):
    pass


@dataclass(frozen=True)
class Metrics:
    by_status: dict[TicketStatus, int]
    overdue_open: int


class ReportService:
    def __init__(self, cfg: AppConfig, tickets: TicketRepository):
        self._cfg = cfg
        self._tickets = tickets

    def compute_metrics(self, actor: User) -> Metrics:
        if actor.role != Role.ADMIN:
            raise PermissionError("Only ADMIN can view metrics.")
        by_status = self._tickets.count_by_status()
        overdue = self._count_overdue_open()
        return Metrics(by_status=by_status, overdue_open=overdue)

    def export_csv(self, actor: User, out_path: Path) -> Path:
        if actor.role != Role.ADMIN:
            raise PermissionError("Only ADMIN can export reports.")

        metrics = self.compute_metrics(actor)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with out_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["metric", "value"])
            for st in TicketStatus:
                writer.writerow([f"tickets_{st.value.lower()}", metrics.by_status.get(st, 0)])
            writer.writerow(["overdue_open", metrics.overdue_open])

        return out_path

    def _count_overdue_open(self) -> int:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        cutoff = now - timedelta(hours=self._cfg.sla_overdue_hours)
        cutoff_iso = cutoff.isoformat(timespec="seconds")
        return len(self._tickets.list_open_created_before(cutoff_iso))