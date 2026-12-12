class ValidationError(Exception):
    """Non-retryable schema or business-rule error (fail fast)."""


class TransientStoreError(Exception):
    """Retryable downstream infrastructure error (e.g., timeout, temporary disconnect)."""
