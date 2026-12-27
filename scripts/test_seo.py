#!/usr/bin/env python3
"""SEO checks for the homepage title, h1, and /index.html 301."""
from __future__ import annotations

import html
import http.client
import re
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import serve  # noqa: E402

DIST_HOME = ROOT / "dist" / "index.html"
EXPECTED_TITLE = "Hire a Bookkeeper | Bookkeeper Staffing | GetBookkeepers"
EXPECTED_H1 = "Hire Your Next Bookkeeper"


def homepage_html() -> str:
    if not DIST_HOME.is_file():
        raise AssertionError("dist/index.html is missing. Run python build.py first.")
    return DIST_HOME.read_text(encoding="utf-8")


def visible_h1(page_html: str) -> str:
    match = re.search(r"<h1[^>]*>(.*?)</h1>", page_html, flags=re.S)
    if not match:
        raise AssertionError("homepage is missing an h1")
    return html.unescape(re.sub(r"<[^>]+>", "", match.group(1))).strip()


class HomepageSeoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = serve.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, method: str, path: str) -> http.client.HTTPResponse:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path)
        response = conn.getresponse()
        response.read()
        conn.close()
        return response

    def test_built_homepage_title_and_h1(self) -> None:
        page = homepage_html()
        title = re.search(r"<title>([^<]*)</title>", page)
        self.assertIsNotNone(title)
        self.assertEqual(html.unescape(title.group(1)), EXPECTED_TITLE)
        self.assertIn("bookkeeper", EXPECTED_TITLE.lower())
        self.assertEqual(visible_h1(page), EXPECTED_H1)
        self.assertIn("bookkeeper", EXPECTED_H1.lower())
        self.assertNotIn("Find Your Next Hire", page)

    def test_root_returns_200_with_new_title_and_h1(self) -> None:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", "/")
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        conn.close()
        self.assertEqual(response.status, 200)
        title = re.search(r"<title>([^<]*)</title>", body)
        self.assertIsNotNone(title)
        self.assertEqual(html.unescape(title.group(1)), EXPECTED_TITLE)
        self.assertEqual(visible_h1(body), EXPECTED_H1)

    def test_index_html_redirects_permanently_to_root(self) -> None:
        response = self.request("GET", "/index.html")
        self.assertEqual(response.status, 301)
        self.assertEqual(response.getheader("Location"), "/")

    def test_index_html_redirect_keeps_query_string(self) -> None:
        response = self.request("GET", "/index.html?utm_source=audit&x=1")
        self.assertEqual(response.status, 301)
        self.assertEqual(response.getheader("Location"), "/?utm_source=audit&x=1")

    def test_index_html_head_redirects_permanently_to_root(self) -> None:
        response = self.request("HEAD", "/index.html")
        self.assertEqual(response.status, 301)
        self.assertEqual(response.getheader("Location"), "/")

    def test_root_with_query_string_still_returns_200(self) -> None:
        response = self.request("GET", "/?utm_source=audit")
        self.assertEqual(response.status, 200)


if __name__ == "__main__":
    unittest.main()
