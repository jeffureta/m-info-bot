"""Strict $0 Mistral policy enforcement and deterministic model ranking."""

from __future__ import annotations

import re
from typing import Any

from mctl import CostPolicyBlockedError

_PARAM_RE = re.compile(r"(\d+(?:\.\d+)?)b\b", re.IGNORECASE)
_PRICING_FIELDS = ("prompt", "completion", "request", "image")
_ALLOWED_OPENROUTER_PREFIXES = ("mistralai/",)
MISTRAL_FREE_MODELS = (
    "mistral-small-latest",
    "ministral-8b-latest",
    "ministral-3b-latest",
)


class ZeroCostGuard:
    """Enforces that only $0-tier Mistral models and mistralai/*:free OpenRouter models are used."""

    @staticmethod
    def validate_mistral_model_id(model_id: str) -> str:
        """Validate that model_id is in the strict $0/efficient Mistral allowlist."""
        cleaned = (model_id or "").strip()
        if cleaned not in MISTRAL_FREE_MODELS:
            raise CostPolicyBlockedError(
                f"Blocked Mistral model '{cleaned}': only {MISTRAL_FREE_MODELS} are permitted.",
                details={"model": cleaned, "provider": "mistral"},
            )
        return cleaned

    @staticmethod
    def validate_openrouter_model_id(model_id: str) -> str:
        """Validate that model_id is a Mistral :free model on OpenRouter."""
        cleaned = (model_id or "").strip()
        if not cleaned.startswith(_ALLOWED_OPENROUTER_PREFIXES) or not cleaned.endswith(":free"):
            raise CostPolicyBlockedError(
                f"Blocked model '{cleaned}': only 'mistralai/*:free' models are permitted.",
                details={"model": cleaned, "provider": "openrouter"},
            )
        return cleaned

    @staticmethod
    def validate_pricing(pricing: dict[str, Any] | None) -> None:
        """Verify all pricing fields in an OpenRouter model entry are zero."""
        if not pricing:
            return
        for field in _PRICING_FIELDS:
            if field not in pricing or pricing[field] is None:
                continue
            try:
                cost = float(pricing[field])
            except (TypeError, ValueError) as exc:
                raise CostPolicyBlockedError(
                    f"Blocked model with unparseable '{field}' pricing: {pricing[field]!r}",
                    details={"field": field, "value": pricing[field]},
                ) from exc
            if cost != 0.0:
                raise CostPolicyBlockedError(
                    f"Blocked non-zero '{field}' pricing ({cost}); strictly $0 only.",
                    details={"field": field, "cost": cost},
                )

    @classmethod
    def rank_mistral_free_models(cls, models: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Filter to valid mistralai/*:free models and rank by capability tier."""
        valid: list[dict[str, Any]] = []
        for entry in models:
            model_id = str(entry.get("id", ""))
            try:
                cls.validate_openrouter_model_id(model_id)
                cls.validate_pricing(entry.get("pricing"))
            except CostPolicyBlockedError:
                continue
            valid.append(entry)

        def _sort_key(entry: dict[str, Any]) -> tuple[int, float, int, int, str]:
            mid = str(entry.get("id", "")).lower()
            match = _PARAM_RE.search(mid)
            params_b = float(match.group(1)) if match else 0.0
            is_instruct = 1 if ("-it" in mid or "instruct" in mid) else 0
            ctx = int(entry.get("context_length") or 0)
            if "mistral-small" in mid:
                tier = 0
            elif "ministral" in mid:
                tier = 1
            else:
                tier = 2
            return (tier, -params_b, -ctx, -is_instruct, mid)

        return sorted(valid, key=_sort_key)
