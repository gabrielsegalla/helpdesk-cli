from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from db import Database
from domain.enums import Role
from domain.models import User


@dataclass(frozen=True)
class UserRecord:
    id: int
    username: str
    password_hash: str
    role: Role


class UserRepository:
    def __init__(self, db: Database):
        self._db = db

    def create(self, username: str, password_hash: str, role: Role) -> User:
        self._db.exec(
            "INSERT INTO users(username, password_hash, role) VALUES (?, ?, ?)",
            (username, password_hash, role.value),
        )
        row = self._db.query_one("SELECT id, username, role FROM users WHERE username = ?", (username,))
        assert row is not None
        return User(id=int(row["id"]), username=str(row["username"]), role=Role(str(row["role"])))

    def find_by_username_with_hash(self, username: str) -> Optional[UserRecord]:
        row = self._db.query_one(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (username,),
        )
        if row is None:
            return None
        return UserRecord(
            id=int(row["id"]),
            username=str(row["username"]),
            password_hash=str(row["password_hash"]),
            role=Role(str(row["role"])),
        )

    def get_by_id(self, user_id: int) -> Optional[User]:
        row = self._db.query_one("SELECT id, username, role FROM users WHERE id = ?", (user_id,))
        if row is None:
            return None
        return User(id=int(row["id"]), username=str(row["username"]), role=Role(str(row["role"])))

    def list_by_role(self, role: Role) -> list[User]:
        rows = self._db.query_all("SELECT id, username, role FROM users WHERE role = ? ORDER BY username", (role.value,))
        return [User(id=int(r["id"]), username=str(r["username"]), role=Role(str(r["role"]))) for r in rows]