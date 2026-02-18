from __future__ import annotations

from typing import Iterable


class ValidationError(ValueError):
    pass


def require_non_empty(value: str, field_name: str) -> str:
    v = value.strip()
    if not v:
        raise ValidationError(f"{field_name} cannot be empty.")
    return v


def require_choice(value: str, allowed: Iterable[str], field_name: str) -> str:
    if value not in allowed:
        raise ValidationError(f"Invalid {field_name}. Allowed: {', '.join(allowed)}")
    return value