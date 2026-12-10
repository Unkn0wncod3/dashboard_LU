"""Synthetic checks for the admin-only background refresh handoff."""
from __future__ import annotations

import os
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi import BackgroundTasks

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))
import app  # noqa: E402


class Result:
    def fetchone(self):
        return {"source_id": "legacy-local-import"}


class Connection:
    def __init__(self):
        self.statements = []

    def execute(self, query, parameters=None):
        self.statements.append((query, parameters))
        return Result()


class RefreshApiTests(unittest.TestCase):
    def test_auto_refresh_environment_validation(self):
        with patch.dict(os.environ, {"MAENGELMELDER_AUTO_REFRESH_ENABLED": "1", "MAENGELMELDER_AUTO_REFRESH_MINUTES": "45"}):
            self.assertEqual(app.auto_refresh_config(), (True, 45))
        with patch.dict(os.environ, {"MAENGELMELDER_AUTO_REFRESH_ENABLED": "yes", "MAENGELMELDER_AUTO_REFRESH_MINUTES": "30"}):
            with self.assertRaises(ValueError):
                app.auto_refresh_config()
        with patch.dict(os.environ, {"MAENGELMELDER_AUTO_REFRESH_ENABLED": "0", "MAENGELMELDER_AUTO_REFRESH_MINUTES": "5"}):
            with self.assertRaises(ValueError):
                app.auto_refresh_config()

    def test_schedule_does_not_query_or_fetch_without_approval(self):
        with patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "0"}), patch.object(app, "db") as database:
            self.assertFalse(app.claim_scheduled_refresh())
            database.assert_not_called()

    def test_admin_request_schedules_one_background_job(self):
        connection = Connection()

        @contextmanager
        def fake_db():
            yield connection

        tasks = BackgroundTasks()
        user = {"id": "admin", "role": "admin"}
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1"}),
              patch.object(app, "db", fake_db), patch.object(app, "require_csrf")):
            result = app.start_maengel_refresh(None, tasks, user)
        self.assertEqual(result, {"status": "queued"})
        self.assertEqual(len(tasks.tasks), 1)
        self.assertTrue(any("source.refresh_requested" in query for query, _ in connection.statements))


if __name__ == "__main__":
    unittest.main()
