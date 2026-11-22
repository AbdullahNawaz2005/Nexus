"""Custom exceptions with HTTP status mapping."""
from __future__ import annotations


class BackendError(Exception):
    """Base backend error."""
    def __init__(self, code: str, message: str, status_code: int = 500):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(BackendError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__("not_found", message, 404)


class ConflictError(BackendError):
    def __init__(self, code: str = "conflict", message: str = "Conflict"):
        super().__init__(code, message, 409)


class ValidationError(BackendError):
    def __init__(self, code: str = "validation_error", message: str = "Invalid input"):
        super().__init__(code, message, 422)
