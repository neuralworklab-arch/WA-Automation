"""Opt-out management service enforcing suppression lists before any send."""

from __future__ import annotations

from src.contacts.validator import validate_phone_number
from src.core.exceptions import ValidationError
from src.db.repository import Repository


class OptOutService:
    """Manages recipient opt-outs with strict phone normalization."""

    def __init__(self, repo: Repository, default_region: str = "IN") -> None:
        self.repo = repo
        self.default_region = default_region

    def add(self, raw_number: str, reason: str = "", source: str = "manual") -> str:
        is_valid, e164, _, err = validate_phone_number(
            raw_number, default_region=self.default_region
        )
        if not is_valid or not e164:
            raise ValidationError(err or "Invalid phone number.")
        self.repo.add_opt_out(e164, reason=reason.strip(), source=source)
        return e164

    def remove(self, e164: str) -> bool:
        return self.repo.remove_opt_out(e164)

    def is_opted_out(self, e164: str) -> bool:
        return e164 in self.repo.get_opt_out_set()

    def get_all_numbers(self) -> set[str]:
        return self.repo.get_opt_out_set()
