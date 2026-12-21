"""Synthetic checks for personal dashboard placement and dated values."""
from __future__ import annotations

import sys
import unittest
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))
import app  # noqa: E402


class Result:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class LayoutConnection:
    def __init__(self):
        self.statements = []

    def execute(self, query, parameters=None):
        self.statements.append((query, parameters))
        return Result({"id": "board", "scope": "demo"}) if "SELECT * FROM dashboards" in query else Result()


class DashboardGridTests(unittest.TestCase):
    def setUp(self):
        self.connection = LayoutConnection()
        self.user = {"id": "reader", "role": "mitarbeiter", "scope": "demo"}
        self.blocks = [
            {"block_id": 1, "module_id": "one", "hidden": False},
            {"block_id": 2, "module_id": "two", "hidden": False},
        ]

    def fake_db(self):
        @contextmanager
        def db():
            yield self.connection
        return db

    def test_grid_accepts_gaps_and_rejects_overlap(self):
        first = app.LayoutItem(block_id=1, module_id="one", position=0, width=1, height=2, x=0, y=0)
        second = app.LayoutItem(block_id=2, module_id="two", position=1, width=1, height=2, x=3, y=5)
        with (patch.object(app, "db", self.fake_db()), patch.object(app, "require_csrf"),
              patch.object(app, "require_capability"), patch.object(app, "dashboard_permission", return_value=True),
              patch.object(app, "visible_blocks", return_value=self.blocks)):
            self.assertEqual(app.save_layout("board", [first, second], None, self.user), {"status": "ok"})
            with self.assertRaises(HTTPException) as raised:
                app.save_layout("board", [first, second.model_copy(update={"x": 0, "y": 1})], None, self.user)
        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(sum("INSERT INTO user_dashboard_layout" in query for query, _ in self.connection.statements), 2)

    def test_saved_grid_gap_is_preserved_on_read(self):
        class VisibleConnection:
            def execute(self, query, parameters=None):
                if "FROM dashboard_blocks" in query and "SELECT id,group_id" in query:
                    return ResultRows([
                        {"id": 1, "group_id": None, "module_id": "one", "position": 0, "width": 1, "height": 2},
                        {"id": 2, "group_id": None, "module_id": "two", "position": 1, "width": 1, "height": 2},
                    ])
                if "FROM user_dashboard_layout" in query:
                    return ResultRows([
                        {"block_id": 1, "module_id": "one", "position": 0, "width": 1, "height": 2, "grid_x": 0, "grid_y": 0},
                        {"block_id": 2, "module_id": "two", "position": 1, "width": 1, "height": 2, "grid_x": 3, "grid_y": 5},
                    ])
                return ResultRows([])

        modules = [{"id": key, "group_id": "sample", "title": key, "value_type": "number"} for key in ("one", "two")]
        with patch.object(app, "module_query", return_value=modules):
            blocks = app.visible_blocks(VisibleConnection(), {"id": "board"}, self.user)
        self.assertEqual([(block["x"], block["y"]) for block in blocks], [(0, 0), (3, 5)])

    def test_visibility_requires_dashboard_access(self):
        data = app.PersonalVisibilityInput(block_id=1, module_id="one", hidden=True)
        with (patch.object(app, "db", self.fake_db()), patch.object(app, "require_csrf"),
              patch.object(app, "dashboard_permission", return_value=False)):
            with self.assertRaises(HTTPException) as raised:
                app.set_personal_visibility("board", data, None, self.user)
        self.assertEqual(raised.exception.status_code, 404)
        self.assertFalse(any("INSERT INTO user_dashboard_hidden" in query for query, _ in self.connection.statements))

    def test_user_can_hide_and_restore_own_tile(self):
        with (patch.object(app, "db", self.fake_db()), patch.object(app, "require_csrf"),
              patch.object(app, "dashboard_permission", return_value=True),
              patch.object(app, "visible_blocks", return_value=self.blocks)):
            app.set_personal_visibility("board", app.PersonalVisibilityInput(block_id=1, module_id="one", hidden=True), None, self.user)
            app.set_personal_visibility("board", app.PersonalVisibilityInput(block_id=1, module_id="one", hidden=False), None, self.user)
        self.assertTrue(any("INSERT INTO user_dashboard_hidden" in query for query, _ in self.connection.statements))
        self.assertTrue(any("DELETE FROM user_dashboard_hidden" in query for query, _ in self.connection.statements))

    def test_filtered_summary_uses_inclusive_dates(self):
        class SummaryConnection:
            def execute(self, query, parameters):
                self_params = parameters
                assert self_params == [date(2026, 12, 1), date(2026, 12, 2)]
                if "GROUP BY reported_on" in query:
                    return ResultRows([{"day": date(2026, 12, 1), "count": 2}, {"day": date(2026, 12, 2), "count": 3}])
                if "GROUP BY status" in query:
                    return ResultRows([{"status": "Offen", "count": 4}, {"status": "Gelöst", "count": 1}])
                return ResultRows([{"category": "Test", "count": 5}])

        values = app.filtered_maengel_values(SummaryConnection(), date(2026, 12, 1), date(2026, 12, 2))
        self.assertEqual(values["total"], 5)
        self.assertEqual(values["timeline"], [{"label": "2026-12-01", "value": 2}, {"label": "2026-12-02", "value": 3}])
        self.assertEqual(values["resolved"], 1)
        self.assertEqual(values["reports"], {"count": 5})


class ResultRows:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


if __name__ == "__main__":
    unittest.main()
