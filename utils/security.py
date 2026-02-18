from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class PasswordHash:
    salt_hex: str
    hash_hex: str

    def to_storage(self) -> str:
        # Format: salt:hash
        return f"{self.salt_hex}:{self.hash_hex}"

    @staticmethod
    def from_storage(value: str) -> "PasswordHash":
        salt_hex, hash_hex = value.split(":")
        return PasswordHash(salt_hex=salt_hex, hash_hex=hash_hex)


def hash_password(password: str, *, iterations: int) -> PasswordHash:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return PasswordHash(salt_hex=salt.hex(), hash_hex=dk.hex())


def verify_password(password: str, stored: str, *, iterations: int) -> bool:
    ph = PasswordHash.from_storage(stored)
    salt = bytes.fromhex(ph.salt_hex)
    expected = bytes.fromhex(ph.hash_hex)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(dk, expected)