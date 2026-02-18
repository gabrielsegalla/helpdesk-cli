from __future__ import annotations

import getpass
from typing import Optional


def prompt_text(label: str) -> str:
    return input(f"{label}: ").strip()


def prompt_password(label: str = "Password") -> str:
    return getpass.getpass(f"{label}: ").strip()


def prompt_int(label: str) -> int:
    while True:
        raw = input(f"{label}: ").strip()
        try:
            return int(raw)
        except ValueError:
            print("Please enter a valid integer.")


def prompt_optional_text(label: str) -> Optional[str]:
    raw = input(f"{label} (optional): ").strip()
    return raw if raw else None