"""Command-line interface for mctl (M Info Bot)."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path
from typing import Any

from mctl import (
    AuthMissingError,
    CostPolicyBlockedError,
    MctlError,
    ModelUnavailableError,
    RateLimitedError,
    __version__,
)
from mctl.config import (
    get_catalog_cache_path,
    get_db_path,
    load_mistral_api_key,
    load_openrouter_api_key,
    resolve_mistral_key_status,
    resolve_openrouter_key_status,
    save_mistral_api_key,
    save_openrouter_api_key,
)
from mctl.guard import MISTRAL_FREE_MODELS
from mctl.mistral import MistralClient
from mctl.openrouter import OpenRouterClient
from mctl.store import SessionStore
from mctl.web_lookup import lookup_web

SYSTEM_PROMPT = (
    "You are M, a crisp and direct general-information assistant. "
    "Lead with a 1-2 sentence direct answer, followed by concise bullet points only when helpful."
)


def _emit(payload: dict[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        if "answer" in payload:
            print(payload["answer"])
        else:
            print(json.dumps(payload, indent=2))


def _handle_ask(args: argparse.Namespace, data_dir: Path | None) -> int:
    store = SessionStore(get_db_path(data_dir))
    session_id = args.session or "default"
    citations: list[dict[str, str]] = []

    if args.web and not args.mock:
        citations = lookup_web(args.prompt)

    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in store.get_recent_turns(session_id, limit=6):
        messages.append({"role": turn["role"], "content": turn["content"]})

    user_content = args.prompt
    if citations:
        context_lines = [f"- {c['title']}: {c['snippet']} ({c['url']})" for c in citations]
        user_content = f"{args.prompt}\n\nWeb context:\n" + "\n".join(context_lines)
    messages.append({"role": "user", "content": user_content})

    if args.mock:
        res = {
            "provider": "mock",
            "model": MISTRAL_FREE_MODELS[0],
            "content": f"[mock] Answer for: {args.prompt}",
        }
    elif args.provider == "mistral":
        key = load_mistral_api_key()
        res = MistralClient(key).chat(messages, model=args.model)
    elif args.provider == "openrouter":
        key = load_openrouter_api_key()
        res = OpenRouterClient(key, cache_path=get_catalog_cache_path(data_dir)).chat(
            messages, model=args.model
        )
    else:
        # auto: Mistral primary -> OpenRouter mistralai/*:free fallback
        try:
            key = load_mistral_api_key()
            res = MistralClient(key).chat(messages, model=args.model)
        except (AuthMissingError, RateLimitedError, ModelUnavailableError, CostPolicyBlockedError):
            or_key = load_openrouter_api_key()
            res = OpenRouterClient(or_key, cache_path=get_catalog_cache_path(data_dir)).chat(
                messages, model=args.model
            )

    store.append_turn(session_id, "user", args.prompt)
    store.append_turn(session_id, "assistant", res["content"])

    _emit(
        {
            "provider": res["provider"],
            "model": res["model"],
            "session": session_id,
            "answer": res["content"],
            "citations": citations,
        },
        as_json=args.json,
    )
    return 0


def _handle_search(args: argparse.Namespace) -> int:
    results = lookup_web(args.query)
    _emit({"query": args.query, "results": results}, as_json=True)
    return 0


def _handle_models(args: argparse.Namespace, data_dir: Path | None) -> int:
    out: dict[str, Any] = {}
    if args.provider in ("auto", "mistral"):
        out["mistral"] = list(MISTRAL_FREE_MODELS)
    if args.provider in ("auto", "openrouter"):
        try:
            or_key = load_openrouter_api_key()
            client = OpenRouterClient(or_key, cache_path=get_catalog_cache_path(data_dir))
            out["openrouter"] = [m["id"] for m in client.list_mistral_free_models(refresh=args.refresh)]
        except AuthMissingError:
            out["openrouter"] = []
    _emit(out, as_json=True)
    return 0


def _handle_doctor(args: argparse.Namespace, data_dir: Path | None) -> int:
    _emit(
        {
            "version": __version__,
            "mistral": resolve_mistral_key_status(),
            "openrouter": resolve_openrouter_key_status(),
            "db_path": str(get_db_path(data_dir)),
            "allowed_mistral_models": list(MISTRAL_FREE_MODELS),
        },
        as_json=True,
    )
    return 0


def _handle_auth(args: argparse.Namespace) -> int:
    if args.auth_cmd == "status":
        _emit(
            {
                "mistral": resolve_mistral_key_status(),
                "openrouter": resolve_openrouter_key_status(),
            },
            as_json=True,
        )
        return 0
    if args.auth_cmd == "set":
        key = args.key or getpass.getpass(f"Enter {args.provider} API key: ")
        if args.provider == "mistral":
            path = save_mistral_api_key(key)
        else:
            path = save_openrouter_api_key(key)
        _emit({"saved": True, "provider": args.provider, "key_path": str(path)}, as_json=True)
        return 0
    return 1


def _handle_history(args: argparse.Namespace, data_dir: Path | None) -> int:
    store = SessionStore(get_db_path(data_dir))
    session_id = args.session or "default"
    if args.clear:
        store.clear_session(session_id)
        _emit({"cleared": True, "session": session_id}, as_json=True)
        return 0
    turns = store.get_recent_turns(session_id, limit=args.limit)
    _emit({"session": session_id, "turns": turns}, as_json=True)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mctl", description="M Info Bot ($0 Mistral CLI)")
    parser.add_argument("--data-dir", type=Path, default=None, help="Override data directory")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ask = sub.add_parser("ask", help="Ask M a question")
    p_ask.add_argument("prompt", help="Question to ask")
    p_ask.add_argument("--provider", choices=("auto", "mistral", "openrouter"), default="auto")
    p_ask.add_argument("--model", default=None)
    p_ask.add_argument("--web", action="store_true")
    p_ask.add_argument("--session", default="default")
    p_ask.add_argument("--mock", action="store_true")
    p_ask.add_argument("--json", action="store_true")

    p_search = sub.add_parser("search", help="Free web lookup (Wikipedia + DuckDuckGo)")
    p_search.add_argument("query")
    p_search.add_argument("--json", action="store_true")

    p_models = sub.add_parser("models", help="List allowed $0 Mistral models")
    p_models.add_argument("--provider", choices=("auto", "mistral", "openrouter"), default="auto")
    p_models.add_argument("--refresh", action="store_true")
    p_models.add_argument("--json", action="store_true")

    p_doc = sub.add_parser("doctor", help="Check key status and configuration")
    p_doc.add_argument("--json", action="store_true")

    p_auth = sub.add_parser("auth", help="Manage API keys")
    auth_sub = p_auth.add_subparsers(dest="auth_cmd", required=True)
    p_auth_set = auth_sub.add_parser("set", help="Save API key with 0600 permissions")
    p_auth_set.add_argument("--provider", choices=("mistral", "openrouter"), default="mistral")
    p_auth_set.add_argument("--key", default=None)
    p_auth_status = auth_sub.add_parser("status", help="Show key status")
    p_auth_status.add_argument("--json", action="store_true")

    p_hist = sub.add_parser("history", help="Inspect or clear session memory")
    p_hist.add_argument("--session", default="default")
    p_hist.add_argument("--limit", type=int, default=10)
    p_hist.add_argument("--clear", action="store_true")
    p_hist.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "ask":
            return _handle_ask(args, args.data_dir)
        if args.command == "search":
            return _handle_search(args)
        if args.command == "models":
            return _handle_models(args, args.data_dir)
        if args.command == "doctor":
            return _handle_doctor(args, args.data_dir)
        if args.command == "auth":
            return _handle_auth(args)
        if args.command == "history":
            return _handle_history(args, args.data_dir)
        return 1
    except MctlError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return exc.exit_code


if __name__ == "__main__":
    sys.exit(main())
