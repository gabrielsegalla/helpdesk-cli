from __future__ import annotations

from pathlib import Path

from config import AppConfig
from db import Database, SCHEMA_SQL
from repository.comment_repository import CommentRepository
from repository.ticket_repository import TicketRepository
from repository.user_repository import UserRepository
from services.auth_service import AuthService
from services.report_service import ReportService
from services.ticket_service import TicketService
from cli.menu import CliApp
from domain.enums import Role


def seed_users(auth: AuthService, users: UserRepository) -> None:
    # Seed only if empty
    row = users._db.query_one("SELECT COUNT(*) as cnt FROM users")  # internal shortcut for demo
    assert row is not None
    if int(row["cnt"]) > 0:
        return

    print("Seeding initial users...")
    auth.register_user("admin", "admin123", Role.ADMIN)
    auth.register_user("agent1", "agent123", Role.AGENT)
    auth.register_user("requester1", "req123", Role.REQUESTER)
    print("Seeded: admin/admin123, agent1/agent123, requester1/req123")


def main() -> None:
    cfg = AppConfig(db_path=Path("helpdesk.db"))

    db = Database(cfg.db_path)
    db.exec_script(SCHEMA_SQL)

    users_repo = UserRepository(db)
    tickets_repo = TicketRepository(db)
    comments_repo = CommentRepository(db)

    auth = AuthService(cfg, users_repo)
    ticket_service = TicketService(cfg, tickets_repo, comments_repo, users_repo)
    report_service = ReportService(cfg, tickets_repo)

    seed_users(auth, users_repo)

    app = CliApp(auth, ticket_service, report_service)
    try:
        app.run()
    finally:
        db.close()


if __name__ == "__main__":
    main()