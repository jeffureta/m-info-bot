"""$0 Web Lookup using Wikipedia REST API and DuckDuckGo Instant Answer."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "mctl/0.1.0 (https://github.com/jeffureta/m-info-bot)"


def _fetch_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def lookup_web(query: str, *, timeout: float = 10.0) -> list[dict[str, str]]:
    """Return cited $0 web snippets from Wikipedia and DuckDuckGo."""
    results: list[dict[str, str]] = []
    encoded = urllib.parse.quote(query.strip())

    try:
        search_url = (
            "https://en.wikipedia.org/w/api.php"
            f"?action=query&list=search&srsearch={encoded}&srlimit=1&format=json"
        )
        search_data = _fetch_json(search_url, timeout=timeout)
        hits = search_data.get("query", {}).get("search", [])
        if hits:
            title = urllib.parse.quote(hits[0]["title"].replace(" ", "_"))
            summary = _fetch_json(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}",
                timeout=timeout,
            )
            extract = str(summary.get("extract", "")).strip()
            page_url = str(
                summary.get("content_urls", {}).get("desktop", {}).get("page", "")
            ).strip()
            if extract:
                results.append(
                    {
                        "source": "wikipedia",
                        "title": str(summary.get("title", hits[0]["title"])),
                        "snippet": extract,
                        "url": page_url,
                    }
                )
    except Exception:
        pass

    try:
        ddg_url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
        ddg = _fetch_json(ddg_url, timeout=timeout)
        abstract = str(ddg.get("AbstractText", "")).strip()
        abstract_url = str(ddg.get("AbstractURL", "")).strip()
        if abstract:
            results.append(
                {
                    "source": "duckduckgo",
                    "title": str(ddg.get("Heading", query)),
                    "snippet": abstract,
                    "url": abstract_url,
                }
            )
    except Exception:
        pass

    return results
