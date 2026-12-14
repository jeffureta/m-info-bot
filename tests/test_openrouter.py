import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

from mctl import CostPolicyBlockedError, RateLimitedError
from mctl.openrouter import OpenRouterClient


def _http_response(payload: dict) -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


def _http_error(code: int) -> HTTPError:
    return HTTPError(
        url="https://openrouter.ai/api/v1/chat/completions",
        code=code,
        msg="err",
        hdrs=None,
        fp=io.BytesIO(b'{"error":{"message":"err"}}'),
    )


class TestOpenRouterClient(unittest.TestCase):
    def test_list_free_models_caches_and_filters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_path = Path(tmp) / "catalog_cache.json"
            client = OpenRouterClient(api_key="or_test", cache_path=cache_path)
            catalog = {
                "data": [
                    {"id": "mistralai/mistral-small-3.1-24b-instruct:free", "pricing": {"prompt": "0"}},
                    {"id": "openai/gpt-4o:free", "pricing": {"prompt": "0"}},
                ]
            }
            with mock.patch("urllib.request.urlopen", return_value=_http_response(catalog)) as m_open:
                models1 = client.list_mistral_free_models()
                models2 = client.list_mistral_free_models()
            self.assertEqual(m_open.call_count, 1)
            self.assertEqual([m["id"] for m in models1], ["mistralai/mistral-small-3.1-24b-instruct:free"])
            self.assertEqual(models1, models2)

    def test_chat_402_raises_cost_policy_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            client = OpenRouterClient(api_key="or_test", cache_path=Path(tmp) / "c.json")
            with mock.patch("urllib.request.urlopen", side_effect=_http_error(402)):
                with self.assertRaises(CostPolicyBlockedError):
                    client.chat([{"role": "user", "content": "hi"}], model="mistralai/mistral-small-3.1-24b-instruct:free")

    def test_chat_429_raises_rate_limited(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            client = OpenRouterClient(api_key="or_test", cache_path=Path(tmp) / "c.json")
            with mock.patch("urllib.request.urlopen", side_effect=_http_error(429)):
                with self.assertRaises(RateLimitedError):
                    client.chat([{"role": "user", "content": "hi"}], model="mistralai/mistral-small-3.1-24b-instruct:free")


if __name__ == "__main__":
    unittest.main()
