"""Synthetic checks for the admin-only background refresh handoff."""
from __future__ import annotations

import os
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))
import app  # noqa: E402
import maengel_worker as worker  # noqa: E402


class Result:
    def fetchone(self):
        return {"source_id": "legacy-local-import"}


class Connection:
    def __init__(self, claimed=True):
        self.statements = []
        self.claimed = claimed

    def execute(self, query, parameters=None):
        self.statements.append((query, parameters))
        if "state='running'" in query and not self.claimed:
            return EmptyResult()
        return Result()

    @contextmanager
    def transaction(self):
        yield


class EmptyResult:
    def fetchone(self):
        return None


class RefreshApiTests(unittest.TestCase):
    def test_auto_refresh_environment_validation(self):
        with patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1", "MAENGELMELDER_AUTO_REFRESH_ENABLED": "1", "MAENGELMELDER_AUTO_REFRESH_MINUTES": "10"}):
            self.assertEqual(worker.auto_refresh_config(), (True, 10))
        with patch.dict(os.environ, {"MAENGELMELDER_AUTO_REFRESH_ENABLED": "yes", "MAENGELMELDER_AUTO_REFRESH_MINUTES": "30"}):
            with self.assertRaises(ValueError):
                worker.auto_refresh_config()
        with patch.dict(os.environ, {"MAENGELMELDER_AUTO_REFRESH_ENABLED": "0", "MAENGELMELDER_AUTO_REFRESH_MINUTES": "5"}):
            with self.assertRaises(ValueError):
                worker.auto_refresh_config()

    def test_schedule_does_not_query_or_fetch_without_approval(self):
        with patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "0"}), patch.object(worker, "db") as database:
            self.assertFalse(worker.claim_scheduled_refresh())
            database.assert_not_called()

    def test_admin_request_only_queues_work(self):
        connection = Connection()

        @contextmanager
        def fake_db():
            yield connection

        user = {"id": "admin", "role": "admin"}
        with (patch.dict(os.environ, {"MAENGELMELDER_WEB_CRAWL_ENABLED": "1"}),
              patch.object(app, "db", fake_db), patch.object(app, "require_csrf")):
            result = app.start_maengel_refresh(None, user)
        self.assertEqual(result, {"status": "queued"})
        self.assertTrue(any("source.refresh_requested" in query for query, _ in connection.statements))

    def test_worker_handles_queued_job(self):
        connection = Connection()

        @contextmanager
        def fake_db():
            yield connection

        with patch.object(worker, "db", fake_db), patch.object(worker, "refresh", return_value={"neue_meldungen": 2}) as refresh:
            self.assertTrue(worker.run_queued_refresh())
            refresh.assert_called_once()
            progress = refresh.call_args.kwargs["progress"]
            progress(2, 150, 10039)
        self.assertTrue(any("SET summary=%s" in query for query, _ in connection.statements))
        self.assertTrue(any("state='running'" in query for query, _ in connection.statements))
        self.assertTrue(any("finished_at=now()" in query for query, _ in connection.statements))
        self.assertTrue(any("SET next_run_at=now()+make_interval" in query for query, _ in connection.statements))

    def test_worker_does_not_fetch_without_queued_job(self):
        connection = Connection(claimed=False)

        @contextmanager
        def fake_db():
            yield connection

        with patch.object(worker, "db", fake_db), patch.object(worker, "refresh") as refresh:
            self.assertFalse(worker.run_queued_refresh())
        refresh.assert_not_called()

    def test_non_admin_cannot_request_refresh(self):
        with patch.object(app, "require_csrf"), patch.object(app, "db") as database:
            with self.assertRaises(HTTPException) as raised:
                app.start_maengel_refresh(None, {"id": "reader", "role": "mitarbeiter"})
        self.assertEqual(raised.exception.status_code, 403)
        database.assert_not_called()


if __name__ == "__main__":
    unittest.main()
