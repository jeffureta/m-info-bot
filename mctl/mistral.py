"""Direct Mistral AI API client (stdlib-only) with strict $0 allowlist."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from mctl import CostPolicyBlockedError, ModelUnavailableError, RateLimitedError
from mctl.guard import MISTRAL_FREE_MODELS, ZeroCostGuard

MISTRAL_API_BASE = "https://api.mistral.ai/v1"


class MistralClient:
    """Stdlib-only client for Mistral AI chat completions and model listing."""

    def __init__(self, api_key: str, timeout: float = 30.0) -> None:
        self.api_key = api_key
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def list_models(self) -> list[dict[str, Any]]:
        """Return allowed Mistral models (filtered by ZeroCostGuard)."""
        req = urllib.request.Request(
            f"{MISTRAL_API_BASE}/models",
            headers=self._headers(),
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        raw = payload.get("data", [])
        allowed_set = set(MISTRAL_FREE_MODELS)
        filtered = [m for m in raw if str(m.get("id", "")) in allowed_set]
        if not filtered:
            return [{"id": mid, "provider": "mistral"} for mid in MISTRAL_FREE_MODELS]
        order = {mid: idx for idx, mid in enumerate(MISTRAL_FREE_MODELS)}
        return sorted(filtered, key=lambda m: order.get(str(m.get("id", "")), 99))

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Send chat completion request, rotating across MISTRAL_FREE_MODELS on 429/404/503."""
        candidates = (
            [ZeroCostGuard.validate_mistral_model_id(model)]
            if model
            else list(MISTRAL_FREE_MODELS)
        )
        last_rate_limited = False

        for candidate in candidates:
            body = json.dumps(
                {
                    "model": candidate,
                    "messages": messages,
                    "temperature": temperature,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{MISTRAL_API_BASE}/chat/completions",
                data=body,
                headers=self._headers(),
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                content = payload["choices"][0]["message"]["content"]
                return {
                    "provider": "mistral",
                    "model": candidate,
                    "content": content,
                    "raw": payload,
                }
            except urllib.error.HTTPError as exc:
                if exc.code == 402:
                    raise CostPolicyBlockedError(
                        "Mistral API returned 402 Payment Required; strictly $0 only.",
                        details={"status": 402, "model": candidate},
                    ) from exc
                if exc.code == 429:
                    last_rate_limited = True
                    continue
                if exc.code in (404, 503):
                    continue
                raise ModelUnavailableError(
                    f"Mistral API error HTTP {exc.code} on {candidate}.",
                    details={"status": exc.code, "model": candidate},
                ) from exc

        if last_rate_limited:
            raise RateLimitedError(
                "Mistral API rate-limited across all allowed models.",
                details={"models": candidates},
            )
        raise ModelUnavailableError(
            "No allowed Mistral model responded successfully.",
            details={"models": candidates},
        )
