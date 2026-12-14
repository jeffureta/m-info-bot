import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mctl import AuthMissingError
from mctl.config import (
    load_mistral_api_key,
    load_openrouter_api_key,
    resolve_mistral_key_status,
    resolve_openrouter_key_status,
    save_mistral_api_key,
    save_openrouter_api_key,
)


class TestConfig(unittest.TestCase):
    def test_save_and_load_mistral_key_0600(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            key_path = Path(tmp) / "mistral.key"
            saved = save_mistral_api_key("mstrl_test_123", key_path=key_path)
            self.assertEqual(saved, key_path)
            self.assertEqual(stat.S_IMODE(key_path.stat().st_mode), 0o600)
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(load_mistral_api_key(key_path=key_path), "mstrl_test_123")
                status = resolve_mistral_key_status(key_path=key_path)
                self.assertTrue(status["configured"])
                self.assertEqual(status["source"], "mctl")
                self.assertTrue(status["permissions_0600"])

    def test_env_overrides_file_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            key_path = Path(tmp) / "mistral.key"
            save_mistral_api_key("file_key", key_path=key_path)
            with mock.patch.dict(os.environ, {"MISTRAL_API_KEY": "env_key"}, clear=True):
                self.assertEqual(load_mistral_api_key(key_path=key_path), "env_key")
                status = resolve_mistral_key_status(key_path=key_path)
                self.assertEqual(status["source"], "env")

    def test_missing_keys_raise_auth_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(AuthMissingError):
                    load_mistral_api_key(key_path=Path(tmp) / "missing.key")
                with self.assertRaises(AuthMissingError):
                    load_openrouter_api_key(
                        key_path=Path(tmp) / "missing_or.key",
                        fallback_key_path=Path(tmp) / "missing_meta.key",
                    )

    def test_openrouter_fallback_to_metactl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            primary = Path(tmp) / "openrouter.key"
            fallback = Path(tmp) / "metactl_openrouter.key"
            save_openrouter_api_key("or_fallback_key", key_path=fallback)
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(
                    load_openrouter_api_key(key_path=primary, fallback_key_path=fallback),
                    "or_fallback_key",
                )
                status = resolve_openrouter_key_status(key_path=primary, fallback_key_path=fallback)
                self.assertEqual(status["source"], "metactl_fallback")


if __name__ == "__main__":
    unittest.main()
