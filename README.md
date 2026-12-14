# M (`m-info-bot`)

Strictly **$0 cost-free** general-information OpenMausBot backed by **Mistral AI's** efficient models (`mistral-small-latest`, `ministral-8b-latest`, `ministral-3b-latest`) with automatic fallback to **OpenRouter `mistralai/*:free`** models, engineered as a stdlib-only Python CLI (`mctl`) for Apple Silicon Macs (M1 8GB RAM).

## Strictly $0 Mistral Architecture
- **`ZeroCostGuard`:** Enforces the strict `$0` allowlist (`mistral-small-latest`, `ministral-8b-latest`, `ministral-3b-latest`) on Mistral API, blocks flagship/paid-only models and `HTTP 402` responses, and restricts OpenRouter fallback to `mistralai/*:free` with verified `$0` pricing (exit code `2`, `COST_POLICY_BLOCKED`).
- **Dual-Provider Routing (`--provider auto`):** Uses direct Mistral API (`api.mistral.ai`) as primary, and automatically fails over to OpenRouter `mistralai/*:free` if Mistral hits rate/quota limits (`429`/`402`/`503`) or has no key configured.
- **Optional $0 Web Lookup:** Wikipedia REST API + DuckDuckGo Instant Answer (`--web`) with cited URLs.
- **Local Session Memory:** Lightweight SQLite WAL (`data/m.db`) for bounded recent turn context.
- **API Key Resolution:**
  - Mistral: `MISTRAL_API_KEY` env var -> `$HOME/.config/mctl/mistral.key` (`mctl auth set --provider mistral`).
  - OpenRouter (fallback): `OPENROUTER_API_KEY` env var -> `$HOME/.config/mctl/openrouter.key` -> read-only fallback `$HOME/.config/metactl/openrouter.key`.

## Quickstart
```bash
python3 -m venv .venv
.venv/bin/pip install --no-build-isolation --no-deps -e .
.venv/bin/mctl auth set --provider mistral   # stores key at $HOME/.config/mctl/mistral.key (chmod 600)
.venv/bin/mctl doctor --json
.venv/bin/mctl models --json
.venv/bin/mctl ask "What is the capital of Japan?" --json
```

## Automated Tests (Offline & Mocked)
```bash
python3 -m unittest discover -s tests -v
.venv/bin/mctl ask "What is the capital of Japan?" --mock --json
```
