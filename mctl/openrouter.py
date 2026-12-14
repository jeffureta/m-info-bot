"""OpenRouter client (stdlib-only) restricted to mistralai/*:free models."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from mctl import CostPolicyBlockedError, ModelUnavailableError, RateLimitedError
from mctl.config import get_catalog_cache_path
from mctl.guard import ZeroCostGuard

OPENROUTER_API_BASE = "https://openrouter.ai/api/v1"
CACHE_TTL_SECONDS = 900


class OpenRouterClient:
    """Stdlib-only OpenRouter client with 15m catalog cache and ZeroCostGuard."""

    def __init__(
        self,
        api_key: str,
        *,
        cache_path: Path | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key
        self.cache_path = cache_path or get_catalog_cache_path()
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "HTTP-Referer": "https://github.com/jeffureta/m-info-bot",
            "X-Title": "m-info-bot",
        }

    def list_mistral_free_models(self, *, refresh: bool = False) -> list[dict[str, Any]]:
        """Fetch and rank mistralai/*:free models with 15m local TTL cache."""
        if not refresh and self.cache_path.exists():
            try:
                cached = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if time.time() - float(cached.get("fetched_at", 0)) < CACHE_TTL_SECONDS:
                    return cached.get("models", [])
            except (OSError, ValueError, TypeError):
                pass

        req = urllib.request.Request(
            f"{OPENROUTER_API_BASE}/models",
            headers={"Accept": "application/json"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        ranked = ZeroCostGuard.rank_mistral_free_models(payload.get("data", []))
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(
            json.dumps({"fetched_at": time.time(), "models": ranked}, indent=2),
            encoding="utf-8",
        )
        return ranked

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Send chat completion to OpenRouter mistralai/*:free models."""
        if model:
            candidates = [ZeroCostGuard.validate_openrouter_model_id(model)]
        else:
            ranked = self.list_mistral_free_models()
            candidates = [str(m["id"]) for m in ranked]
            if not candidates:
                raise ModelUnavailableError("No mistralai/*:free models found in OpenRouter catalog.")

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
                f"{OPENROUTER_API_BASE}/chat/completions",
                data=body,
                headers=self._headers(),
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                content = payload["choices"][0]["message"]["content"]
                return {
                    "provider": "openrouter",
                    "model": candidate,
                    "content": content,
                    "raw": payload,
                }
            except urllib.error.HTTPError as exc:
                if exc.code in (402, 403):
                    raise CostPolicyBlockedError(
                        f"OpenRouter returned HTTP {exc.code}; strictly $0 only.",
                        details={"status": exc.code, "model": candidate},
                    ) from exc
                if exc.code == 429:
                    last_rate_limited = True
                    continue
                if exc.code in (404, 503):
                    continue
                raise ModelUnavailableError(
                    f"OpenRouter error HTTP {exc.code} on {candidate}.",
                    details={"status": exc.code, "model": candidate},
                ) from exc

        if last_rate_limited:
            raise RateLimitedError(
                "OpenRouter rate-limited across all mistralai/*:free models.",
                details={"models": candidates},
            )
        raise ModelUnavailableError(
            "No OpenRouter mistralai/*:free model responded successfully.",
            details={"models": candidates},
        )
