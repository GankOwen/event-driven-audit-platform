from dataclasses import dataclass
from typing import Dict
from src.audit_store import AuditStore
from src.exceptions import TransientStoreError, ValidationError

SUPPORTED_CURRENCIES = {"CAD", "USD", "EUR"}


@dataclass
class ProcessResult:
    status: str
    attempts: int
    error: str = ""


class EventProcessor:
    """Processes transaction events with validation, bounded retries, and SQL idempotency."""

    def __init__(self, store: AuditStore, max_retries: int = 3):
        self.store = store
        self.max_retries = max_retries

    def _validate(self, event: Dict) -> None:
        if not isinstance(event, dict):
            raise ValidationError("Event payload must be a JSON object")
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValidationError("Missing or blank event_id")
        account_id = event.get("account_id")
        if not isinstance(account_id, str) or not account_id.strip():
            raise ValidationError("Missing or blank account_id")
        amount = event.get("amount")
        if not isinstance(amount, (int, float)) or amount <= 0:
            raise ValidationError("Amount must be a positive number")
        currency = event.get("currency")
        if currency not in SUPPORTED_CURRENCIES:
            raise ValidationError(f"Unsupported currency: {currency}")

    def process(self, event: Dict) -> ProcessResult:
        # 1. Fail-fast validation (never retry malformed/invalid business payloads)
        try:
            self._validate(event)
        except ValidationError as exc:
            event_id = event.get("event_id") if isinstance(event, dict) else None
            self.store.record_failure(event_id, str(exc), attempts=0)
            return ProcessResult(status="FAILED_VALIDATION", attempts=0, error=str(exc))

        # 2. Bounded retry loop for transient storage errors only
        attempts = 0
        while attempts < self.max_retries:
            attempts += 1
            try:
                inserted = self.store.record_processed_event(event, attempts=attempts)
                if not inserted:
                    return ProcessResult(status="DUPLICATE_SKIPPED", attempts=attempts)
                return ProcessResult(status="PROCESSED", attempts=attempts)
            except TransientStoreError as exc:
                if attempts >= self.max_retries:
                    self.store.record_failure(event["event_id"], str(exc), attempts=attempts)
                    return ProcessResult(status="FAILED_MAX_RETRIES", attempts=attempts, error=str(exc))

        return ProcessResult(status="FAILED_MAX_RETRIES", attempts=attempts)
