"""Synthetic web-adapter checks; no request to the public site is made."""
from __future__ import annotations

import sys
import os
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))

import data_mode  # noqa: E402
import fetch_maengelmelder as web  # noqa: E402
from sources.maengelmelder_html import _analysiere_html_inhalt  # noqa: E402


def html_record(message_id: str) -> str:
    return f'''
    <div class="message-short-tile" id="message{message_id}">
      <div class="message-detail-position" aria-label="Ort Teststraße 1, Ludwigshafen"></div>
      <a href="https://ludwigshafen.maengelmelder.de/bms/{message_id}">
        <div class="media-heading">Testmangel (Nr. {message_id})</div>
      </a>
      <span class="wdw-details"><strong>Gemeldet am</strong> 09.11.2026</span>
      <span class="wdw-details"><strong>Kategorie</strong> Testkategorie</span>
      <span class="wdw-details"><strong>Status</strong> Offen</span>
    </div>'''


class FakeDatabase:
    @contextmanager
    def __call__(self):
        yield self

    def execute(self, query):
        self.query = query
        return self

    def fetchall(self):
        return [{"id": "123"}]


class WebAdapterTests(unittest.TestCase):
    def test_parser_extracts_records_without_image_urls(self):
        html = html_record("124") + '<span id="wdw-pager-total-entries" data-entries-count="2"></span>'
        result = _analysiere_html_inhalt(html, dateiname="synthetisch", seite=1)
        self.assertEqual(result["maengel"][0]["id"], "124")
        self.assertEqual(result["gemeldete_gesamtzahl"], 2)
        self.assertEqual(result["fehler"], [])
        self.assertNotIn("bild_url", result["maengel"][0])

    def test_refresh_stops_at_existing_id_and_imports_only_fetched_rows(self):
        page = _analysiere_html_inhalt(html_record("124") + html_record("123"), dateiname="synthetisch", seite=1)
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "0"}),
              patch.object(web, "allowed_by_robots"), patch.object(web, "db", FakeDatabase()),
              patch.object(web, "fetch_page", return_value=page) as fetch,
              patch.object(web, "import_document", return_value=(2, 101)) as imported):
            result = web.refresh(max_pages=3, delay_seconds=1)
        fetch.assert_called_once()
        self.assertEqual(result["neue_meldungen"], 1)
        self.assertEqual(result["datenbankbestand"], 101)
        self.assertEqual([row[0] for row in imported.call_args.args[1]], ["124", "123"])

    def test_disabled_crawler_makes_no_network_request(self):
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "0"}),
              patch.object(web, "allowed_by_robots") as robots):
            with self.assertRaises(PermissionError):
                web.refresh(max_pages=1, delay_seconds=1)
        robots.assert_not_called()

    def test_explicit_robots_override_skips_only_robots_request(self):
        page = _analysiere_html_inhalt(html_record("123"), dateiname="synthetisch", seite=1)
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "1"}),
              patch.object(web, "allowed_by_robots") as robots, patch.object(web, "db", FakeDatabase()),
              patch.object(web, "fetch_page", return_value=page) as fetch,
              patch.object(web, "import_document", return_value=(1, 100))):
            web.refresh(max_pages=1, delay_seconds=1)
        robots.assert_not_called()
        fetch.assert_called_once()

    def test_data_mode_filters_without_deleting_values(self):
        with patch.object(data_mode, "DATA_MODE", "real"):
            self.assertFalse(data_mode.visible_classification("synthetic"))
            self.assertTrue(data_mode.visible_classification("pending-review"))
        with patch.object(data_mode, "DATA_MODE", "synthetic"):
            self.assertTrue(data_mode.visible_classification("synthetic"))
            self.assertFalse(data_mode.visible_classification("pending-review"))


if __name__ == "__main__":
    unittest.main()
