"""Regression tests for the extensionless Quantelle article route."""
import unittest

from scripts.install_articles_route import ARTICLE_ROUTE, HUB_ROUTES, patched_config

BASE = """server {
    server_name quantelle.io www.quantelle.io;
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
    }
    location / {
        try_files $uri /index.html;
    }
}
"""


class ArticleRoutingTests(unittest.TestCase):
    def test_new_install_adds_html_routes_without_touching_other_locations(self):
        result = patched_config(BASE)
        self.assertIn("default_type text/html;", result)
        self.assertIn("try_files $uri =404;", result)
        self.assertEqual(result.replace(HUB_ROUTES + ARTICLE_ROUTE, ""), BASE)

    def test_existing_hub_routes_are_upgraded_in_place(self):
        existing = BASE.replace("    location / {", HUB_ROUTES + "    location / {")
        result = patched_config(existing)
        self.assertEqual(result.count(HUB_ROUTES), 1)
        self.assertEqual(result.replace(ARTICLE_ROUTE, ""), existing)
        self.assertEqual(patched_config(result), result)

    def test_unfamiliar_existing_route_is_not_overwritten(self):
        with self.assertRaises(RuntimeError):
            patched_config(BASE.replace("    location / {", "    location ^~ /articles/ {}\n    location / {"))

    def test_unrecognized_config_is_not_overwritten(self):
        with self.assertRaises(RuntimeError):
            patched_config(BASE.replace("quantelle.io www.quantelle.io", "example.com"))


if __name__ == "__main__":
    unittest.main()
