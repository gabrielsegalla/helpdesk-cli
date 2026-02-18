from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    db_path: Path = Path("helpdesk.db")
    pbkdf2_iterations: int = 180_000  # strong enough for demo, adjustable
    sla_overdue_hours: int = 48