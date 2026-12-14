import json
import unittest
from unittest import mock

from mctl.web_lookup import lookup_web


def _http_response(payload: dict) -> mock.MagicMock:
    resp = mock.MagicMock()
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


class TestWebLookup(unittest.TestCase):
    def test_lookup_web_returns_wikipedia_and_ddg_citations(self) -> None:
        wiki_search = {"query": {"search": [{"title": "Tokyo"}]}}
        wiki_summary = {
            "title": "Tokyo",
            "extract": "Tokyo is the capital of Japan.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Tokyo"}},
        }
        ddg = {
            "AbstractText": "Tokyo is Japan's capital.",
            "AbstractURL": "https://duckduckgo.com/Tokyo",
            "Heading": "Tokyo",
        }
        with mock.patch(
            "urllib.request.urlopen",
            side_effect=[_http_response(wiki_search), _http_response(wiki_summary), _http_response(ddg)],
        ):
            results = lookup_web("capital of Japan")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["source"], "wikipedia")
        self.assertIn("https://en.wikipedia.org/wiki/Tokyo", results[0]["url"])
        self.assertEqual(results[1]["source"], "duckduckgo")


if __name__ == "__main__":
    unittest.main()
