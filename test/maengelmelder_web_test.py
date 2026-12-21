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

    def test_refresh_reads_every_page_even_after_existing_id(self):
        pages = [
            _analysiere_html_inhalt(html_record("124") + html_record("123") + '<span id="wdw-pager-total-entries" data-entries-count="4"></span>', dateiname="synthetisch", seite=1),
            _analysiere_html_inhalt(html_record("122") + html_record("121") + '<span id="wdw-pager-total-entries" data-entries-count="4"></span>', dateiname="synthetisch", seite=2),
        ]
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "0"}),
              patch.object(web, "allowed_by_robots"), patch.object(web, "db", FakeDatabase()),
              patch.object(web, "fetch_page", side_effect=pages) as fetch,
              patch.object(web.time, "sleep"),
              patch.object(web, "import_document", return_value=(4, 101)) as imported):
            result = web.refresh(max_pages=3, delay_seconds=1)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(result["neue_meldungen"], 3)
        self.assertEqual(result["portal_gesamtzahl"], 4)
        self.assertEqual(result["datenbankbestand"], 101)
        self.assertEqual([row[0] for row in imported.call_args.args[1]], ["124", "123", "122", "121"])
        self.assertTrue(imported.call_args.args[0]["abdeckung"]["vollstaendig"])

    def test_incomplete_page_limit_does_not_import(self):
        page = _analysiere_html_inhalt(html_record("124") + '<span id="wdw-pager-total-entries" data-entries-count="2"></span>', dateiname="synthetisch", seite=1)
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "1"}),
              patch.object(web, "db", FakeDatabase()), patch.object(web, "fetch_page", return_value=page),
              patch.object(web, "import_document") as imported):
            with self.assertRaisesRegex(ValueError, "Abruf unvollständig"):
                web.refresh(max_pages=1, delay_seconds=1)
        imported.assert_not_called()

    def test_refresh_continues_beyond_three_pages(self):
        pages = [
            _analysiere_html_inhalt(
                html_record(str(200 + number)) + '<span id="wdw-pager-total-entries" data-entries-count="4"></span>',
                dateiname="synthetisch", seite=number,
            ) for number in range(1, 5)
        ]
        progress = []
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "1"}),
              patch.object(web, "db", FakeDatabase()), patch.object(web, "fetch_page", side_effect=pages) as fetch,
              patch.object(web.time, "sleep"), patch.object(web, "import_document", return_value=(4, 105))):
            result = web.refresh(delay_seconds=1, progress=lambda page, count, total: progress.append((page, count, total)))
        self.assertEqual(fetch.call_count, 4)
        self.assertEqual(result["gepruefte_meldungen"], 4)
        self.assertEqual(progress, [(1, 1, 4), (2, 2, 4), (3, 3, 4), (4, 4, 4)])

    def test_repeated_page_does_not_import(self):
        page = _analysiere_html_inhalt(
            html_record("124") + '<span id="wdw-pager-total-entries" data-entries-count="2"></span>',
            dateiname="synthetisch", seite=1,
        )
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "1"}),
              patch.object(web, "db", FakeDatabase()), patch.object(web, "fetch_page", return_value=page),
              patch.object(web.time, "sleep"), patch.object(web, "import_document") as imported):
            with self.assertRaisesRegex(ValueError, "wiederholt"):
                web.refresh(max_pages=2, delay_seconds=1)
        imported.assert_not_called()

    def test_deadline_stops_before_import(self):
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "1"}),
              patch.object(web, "db", FakeDatabase()), patch.object(web, "MAX_RUN_SECONDS", -1),
              patch.object(web, "fetch_page") as fetch, patch.object(web, "import_document") as imported):
            with self.assertRaisesRegex(TimeoutError, "30 Minuten"):
                web.refresh(delay_seconds=1)
        fetch.assert_not_called()
        imported.assert_not_called()

    def test_changed_portal_total_does_not_import(self):
        pages = [
            _analysiere_html_inhalt(html_record("124") + '<span id="wdw-pager-total-entries" data-entries-count="3"></span>', dateiname="synthetisch", seite=1),
            _analysiere_html_inhalt(html_record("125") + '<span id="wdw-pager-total-entries" data-entries-count="4"></span>', dateiname="synthetisch", seite=2),
        ]
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_IGNORE_ROBOTS_TXT": "1"}),
              patch.object(web, "db", FakeDatabase()), patch.object(web, "fetch_page", side_effect=pages),
              patch.object(web.time, "sleep"), patch.object(web, "import_document") as imported):
            with self.assertRaisesRegex(ValueError, "Gesamtzahl hat sich"):
                web.refresh(max_pages=2, delay_seconds=1)
        imported.assert_not_called()

    def test_disabled_crawler_makes_no_network_request(self):
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "0"}),
              patch.object(web, "allowed_by_robots") as robots):
            with self.assertRaises(PermissionError):
                web.refresh(max_pages=1, delay_seconds=1)
        robots.assert_not_called()

    def test_explicit_robots_override_skips_only_robots_request(self):
        page = _analysiere_html_inhalt(html_record("123") + '<span id="wdw-pager-total-entries" data-entries-count="1"></span>', dateiname="synthetisch", seite=1)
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
