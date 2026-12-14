"""mctl — Strictly $0 Mistral OpenMausBot Info Bot CLI."""

from __future__ import annotations

from typing import Any

__version__ = "0.1.0"


class MctlError(Exception):
    """Base error with deterministic exit code and machine-readable code."""

    exit_code: int = 1
    error_code: str = "MCTL_ERROR"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
            }
        }


class CostPolicyBlockedError(MctlError):
    exit_code = 2
    error_code = "COST_POLICY_BLOCKED"


class AuthMissingError(MctlError):
    exit_code = 3
    error_code = "AUTH_MISSING"


class RateLimitedError(MctlError):
    exit_code = 4
    error_code = "RATE_LIMITED"


class ModelUnavailableError(MctlError):
    exit_code = 5
    error_code = "MODEL_UNAVAILABLE"
