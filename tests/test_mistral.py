import io
import json
import unittest
from unittest import mock
from urllib.error import HTTPError

from mctl import CostPolicyBlockedError, RateLimitedError
from mctl.mistral import MistralClient


def _http_response(payload: dict) -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


def _http_error(code: int, body: dict | None = None) -> HTTPError:
    raw = json.dumps(body or {"message": "err"}).encode("utf-8")
    return HTTPError(url="https://api.mistral.ai/v1/chat/completions", code=code, msg="err", hdrs=None, fp=io.BytesIO(raw))


class TestMistralClient(unittest.TestCase):
    def test_chat_success(self) -> None:
        client = MistralClient(api_key="mstrl_test")
        payload = {"choices": [{"message": {"content": "Tokyo is the capital of Japan."}}]}
        with mock.patch("urllib.request.urlopen", return_value=_http_response(payload)):
            res = client.chat([{"role": "user", "content": "Capital of Japan?"}])
        self.assertEqual(res["model"], "mistral-small-latest")
        self.assertEqual(res["provider"], "mistral")
        self.assertIn("Tokyo", res["content"])

    def test_chat_rotates_on_429_then_succeeds(self) -> None:
        client = MistralClient(api_key="mstrl_test")
        payload = {"choices": [{"message": {"content": "Tokyo."}}]}
        with mock.patch(
            "urllib.request.urlopen",
            side_effect=[_http_error(429), _http_response(payload)],
        ):
            res = client.chat([{"role": "user", "content": "Capital of Japan?"}])
        self.assertEqual(res["model"], "ministral-8b-latest")

    def test_chat_402_blocks_immediately(self) -> None:
        client = MistralClient(api_key="mstrl_test")
        with mock.patch("urllib.request.urlopen", side_effect=_http_error(402)):
            with self.assertRaises(CostPolicyBlockedError):
                client.chat([{"role": "user", "content": "hi"}])

    def test_chat_exhausted_429_raises_rate_limited(self) -> None:
        client = MistralClient(api_key="mstrl_test")
        with mock.patch("urllib.request.urlopen", side_effect=_http_error(429)):
            with self.assertRaises(RateLimitedError):
                client.chat([{"role": "user", "content": "hi"}])


if __name__ == "__main__":
    unittest.main()
