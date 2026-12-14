import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from mctl import CostPolicyBlockedError, RateLimitedError
from mctl.cli import main


class TestCli(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, buf.getvalue()

    def test_ask_mock_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run_cli(
                ["--data-dir", tmp, "ask", "What is the capital of Japan?", "--mock", "--json"]
            )
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertEqual(data["provider"], "mock")
            self.assertIn("Japan", data["answer"])

    def test_ask_auto_fails_over_from_mistral_to_openrouter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch("mctl.cli.load_mistral_api_key", return_value="mstrl_k"),
                mock.patch("mctl.cli.load_openrouter_api_key", return_value="or_k"),
                mock.patch(
                    "mctl.cli.MistralClient.chat",
                    side_effect=RateLimitedError("rate limited"),
                ),
                mock.patch(
                    "mctl.cli.OpenRouterClient.chat",
                    return_value={
                        "provider": "openrouter",
                        "model": "mistralai/mistral-small-3.1-24b-instruct:free",
                        "content": "Tokyo.",
                    },
                ),
            ):
                code, out = self._run_cli(
                    ["--data-dir", tmp, "ask", "Capital of Japan?", "--json"]
                )
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertEqual(data["provider"], "openrouter")
            self.assertEqual(data["answer"], "Tokyo.")

    def test_ask_blocked_model_returns_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("mctl.cli.load_mistral_api_key", return_value="mstrl_k"):
                code, out = self._run_cli(
                    [
                        "--data-dir",
                        tmp,
                        "ask",
                        "hi",
                        "--provider",
                        "mistral",
                        "--model",
                        "mistral-large-latest",
                        "--json",
                    ]
                )
            self.assertEqual(code, 2)
            data = json.loads(out)
            self.assertEqual(data["error"]["code"], "COST_POLICY_BLOCKED")

    def test_doctor_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run_cli(["--data-dir", tmp, "doctor", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertIn("mistral", data)
            self.assertIn("openrouter", data)

    def test_history_and_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._run_cli(
                ["--data-dir", tmp, "ask", "Hello", "--session", "s1", "--mock", "--json"]
            )
            code, out = self._run_cli(
                ["--data-dir", tmp, "history", "--session", "s1", "--json"]
            )
            self.assertEqual(code, 0)
            turns = json.loads(out)["turns"]
            self.assertEqual(len(turns), 2)

            code, _ = self._run_cli(
                ["--data-dir", tmp, "history", "--session", "s1", "--clear", "--json"]
            )
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
