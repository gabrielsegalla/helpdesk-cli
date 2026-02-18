from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from config import AppConfig
from domain.enums import Role
from domain.models import User
from repository.user_repository import UserRepository
from utils.security import hash_password, verify_password
from utils.validators import ValidationError, require_non_empty


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class AuthResult:
    user: User


class AuthService:
    def __init__(self, cfg: AppConfig, users: UserRepository):
        self._cfg = cfg
        self._users = users

    def register_user(self, username: str, password: str, role: Role) -> User:
        username = require_non_empty(username, "username")
        password = require_non_empty(password, "password")
        ph = hash_password(password, iterations=self._cfg.pbkdf2_iterations)
        return self._users.create(username=username, password_hash=ph.to_storage(), role=role)

    def login(self, username: str, password: str) -> AuthResult:
        username = require_non_empty(username, "username")
        password = require_non_empty(password, "password")
        rec = self._users.find_by_username_with_hash(username)
        if rec is None:
            raise AuthError("Invalid credentials.")
        if not verify_password(password, rec.password_hash, iterations=self._cfg.pbkdf2_iterations):
            raise AuthError("Invalid credentials.")
        return AuthResult(user=User(id=rec.id, username=rec.username, role=rec.role))