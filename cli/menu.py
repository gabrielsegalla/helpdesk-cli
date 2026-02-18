from __future__ import annotations

from pathlib import Path

from domain.enums import Role, TicketStatus
from domain.models import User
from services.auth_service import AuthError, AuthService
from services.report_service import ReportService
from services.ticket_service import (
    BusinessRuleError,
    NotFoundError,
    PermissionError,
    TicketService,
)
from .prompts import prompt_int, prompt_optional_text, prompt_password, prompt_text


class CliApp:
    def __init__(self, auth: AuthService, tickets: TicketService, reports: ReportService):
        self._auth = auth
        self._tickets = tickets
        self._reports = reports
        self._current_user: User | None = None

    def run(self) -> None:
        while True:
            print("\n=== HELP DESK (CLI) ===")
            print("1) Login")
            print("2) Exit")
            choice = prompt_text("Choose")
            if choice == "1":
                self._handle_login()
            elif choice == "2":
                print("Bye.")
                return
            else:
                print("Invalid choice.")

    def _handle_login(self) -> None:
        username = prompt_text("Username")
        password = prompt_password("Password")
        try:
            result = self._auth.login(username, password)
            self._current_user = result.user
            print(f"\nLogged in as {self._current_user.username} ({self._current_user.role.value})")
            self._role_loop()
        except AuthError as e:
            print(f"Login failed: {e}")

    def _role_loop(self) -> None:
        assert self._current_user is not None
        user = self._current_user

        while True:
            print("\n--- Menu ---")
            if user.role == Role.REQUESTER:
                print("1) Create ticket")
                print("2) List my tickets")
                print("3) View ticket details")
                print("4) Add comment")
                print("5) Logout")
                choice = prompt_text("Choose")
                if choice == "1":
                    self._create_ticket(user)
                elif choice == "2":
                    self._list_tickets(user)
                elif choice == "3":
                    self._view_ticket(user)
                elif choice == "4":
                    self._add_comment(user)
                elif choice == "5":
                    self._logout()
                    return
                else:
                    print("Invalid choice.")

            elif user.role == Role.AGENT:
                print("1) List my assigned tickets")
                print("2) View ticket details")
                print("3) Add comment")
                print("4) Change status")
                print("5) Logout")
                choice = prompt_text("Choose")
                if choice == "1":
                    self._list_tickets(user)
                elif choice == "2":
                    self._view_ticket(user)
                elif choice == "3":
                    self._add_comment(user)
                elif choice == "4":
                    self._change_status(user)
                elif choice == "5":
                    self._logout()
                    return
                else:
                    print("Invalid choice.")

            else:  # ADMIN
                print("1) List all tickets")
                print("2) View ticket details")
                print("3) Assign ticket to agent")
                print("4) Change status")
                print("5) Export CSV report")
                print("6) Logout")
                choice = prompt_text("Choose")
                if choice == "1":
                    self._list_tickets(user)
                elif choice == "2":
                    self._view_ticket(user)
                elif choice == "3":
                    self._assign_ticket(user)
                elif choice == "4":
                    self._change_status(user)
                elif choice == "5":
                    self._export_report(user)
                elif choice == "6":
                    self._logout()
                    return
                else:
                    print("Invalid choice.")

    def _logout(self) -> None:
        assert self._current_user is not None
        print(f"Logged out: {self._current_user.username}")
        self._current_user = None

    def _create_ticket(self, user: User) -> None:
        title = prompt_text("Title")
        description = prompt_text("Description")
        try:
            t = self._tickets.create_ticket(user, title, description)
            print(f"Ticket created: #{t.id} ({t.status.value})")
        except (PermissionError, BusinessRuleError, ValueError) as e:
            print(f"Error: {e}")

    def _list_tickets(self, user: User) -> None:
        status_raw = prompt_optional_text("Filter by status (OPEN/IN_PROGRESS/WAITING_CUSTOMER/RESOLVED/CLOSED)")
        q = prompt_optional_text("Search text (title/description)")
        status = TicketStatus(status_raw) if status_raw else None
        try:
            items = self._tickets.list_tickets(user, status=status, q=q, limit=50)
            if not items:
                print("No tickets found.")
                return
            print("\nID | STATUS | OVERDUE | TITLE")
            print("-" * 60)
            for tv in items:
                od = "YES" if tv.overdue else "NO"
                print(f"{tv.ticket.id:>2} | {tv.ticket.status.value:<14} | {od:<7} | {tv.ticket.title}")
        except Exception as e:
            print(f"Error: {e}")

    def _view_ticket(self, user: User) -> None:
        ticket_id = prompt_int("Ticket ID")
        try:
            tv = self._tickets.get_ticket(user, ticket_id)
            t = tv.ticket
            print("\n--- Ticket Details ---")
            print(f"ID: {t.id}")
            print(f"Title: {t.title}")
            print(f"Status: {t.status.value}   Overdue: {'YES' if tv.overdue else 'NO'}")
            print(f"Requester ID: {t.requester_id}")
            print(f"Assignee ID: {t.assignee_id if t.assignee_id is not None else '(unassigned)'}")
            print(f"Created: {t.created_at.isoformat(sep=' ')}")
            print(f"Updated: {t.updated_at.isoformat(sep=' ')}")
            print(f"\nDescription:\n{t.description}")

            comments = self._tickets.list_comments(user, ticket_id)
            print("\n--- Comments ---")
            if not comments:
                print("(no comments)")
            else:
                for c in comments:
                    print(f"- [{c.created_at.isoformat(sep=' ')}] user#{c.author_id}: {c.content}")
        except (PermissionError, NotFoundError) as e:
            print(f"Error: {e}")

    def _add_comment(self, user: User) -> None:
        ticket_id = prompt_int("Ticket ID")
        content = prompt_text("Comment")
        try:
            c = self._tickets.add_comment(user, ticket_id, content)
            print(f"Comment added (id={c.id}).")
        except (PermissionError, NotFoundError, ValueError) as e:
            print(f"Error: {e}")

    def _assign_ticket(self, user: User) -> None:
        ticket_id = prompt_int("Ticket ID")
        assignee = prompt_text("Assignee username (AGENT)")
        try:
            self._tickets.assign_ticket(user, ticket_id, assignee)
            print("Assigned.")
        except (PermissionError, NotFoundError, BusinessRuleError) as e:
            print(f"Error: {e}")

    def _change_status(self, user: User) -> None:
        ticket_id = prompt_int("Ticket ID")
        print("New status options depend on current status (validated by rules).")
        raw = prompt_text("New status (OPEN/IN_PROGRESS/WAITING_CUSTOMER/RESOLVED/CLOSED)")
        try:
            new_status = TicketStatus(raw)
            self._tickets.change_status(user, ticket_id, new_status)
            print("Status updated.")
        except ValueError:
            print("Invalid status value.")
        except (PermissionError, NotFoundError, BusinessRuleError) as e:
            print(f"Error: {e}")

    def _export_report(self, user: User) -> None:
        out = prompt_text("Output path (e.g. reports/report.csv)")
        try:
            path = self._reports.export_csv(user, Path(out))
            print(f"Report exported to: {path}")
        except Exception as e:
            print(f"Error: {e}")