import unittest

from mctl import CostPolicyBlockedError
from mctl.guard import MISTRAL_FREE_MODELS, ZeroCostGuard


class TestZeroCostGuard(unittest.TestCase):
    def test_validate_mistral_model_id_allows_allowlist(self) -> None:
        for mid in MISTRAL_FREE_MODELS:
            self.assertEqual(ZeroCostGuard.validate_mistral_model_id(mid), mid)

    def test_validate_mistral_model_id_blocks_flagship_and_unknown(self) -> None:
        for bad in ("mistral-large-latest", "codestral-latest", "", "gpt-4o"):
            with self.assertRaises(CostPolicyBlockedError):
                ZeroCostGuard.validate_mistral_model_id(bad)

    def test_validate_openrouter_model_id_allows_mistralai_free(self) -> None:
        self.assertEqual(
            ZeroCostGuard.validate_openrouter_model_id("mistralai/mistral-small-3.1-24b-instruct:free"),
            "mistralai/mistral-small-3.1-24b-instruct:free",
        )

    def test_validate_openrouter_model_id_blocks_paid_or_non_mistral(self) -> None:
        for bad in (
            "mistralai/mistral-large",
            "google/gemma-4-31b-it:free",
            "openai/gpt-4o:free",
            "",
        ):
            with self.assertRaises(CostPolicyBlockedError):
                ZeroCostGuard.validate_openrouter_model_id(bad)

    def test_validate_pricing_allows_zero_and_blocks_nonzero(self) -> None:
        ZeroCostGuard.validate_pricing({"prompt": "0", "completion": 0.0, "request": "0"})
        with self.assertRaises(CostPolicyBlockedError):
            ZeroCostGuard.validate_pricing({"prompt": "0.0001", "completion": "0"})
        with self.assertRaises(CostPolicyBlockedError):
            ZeroCostGuard.validate_pricing({"prompt": "invalid"})

    def test_rank_mistral_free_models_filters_and_ranks(self) -> None:
        models = [
            {"id": "openai/gpt-4o:free", "pricing": {"prompt": "0"}},
            {"id": "mistralai/mistral-large", "pricing": {"prompt": "0"}},
            {"id": "mistralai/ministral-8b-latest:free", "pricing": {"prompt": "0"}, "context_length": 32768},
            {"id": "mistralai/mistral-small-3.1-24b-instruct:free", "pricing": {"prompt": "0"}, "context_length": 128000},
            {"id": "mistralai/mistral-7b-instruct:free", "pricing": {"prompt": "0.001"}},
        ]
        ranked = ZeroCostGuard.rank_mistral_free_models(models)
        self.assertEqual(
            [m["id"] for m in ranked],
            [
                "mistralai/mistral-small-3.1-24b-instruct:free",
                "mistralai/ministral-8b-latest:free",
            ],
        )


if __name__ == "__main__":
    unittest.main()
