"""Synthetic checks for one source feeding many submodules and source isolation."""
from __future__ import annotations

import sys
import unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))

from modules.catalog import catalog  # noqa: E402
from sources.batch import SourceBatch, SourceValue, validate_value, write_source_batch  # noqa: E402
from sources.registry import SOURCES, public_source  # noqa: E402


class FakeResult:
    def __init__(self, rows=(), rowcount=0):
        self.rows = rows
        self.rowcount = rowcount

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, definitions):
        self.definitions = definitions
        self.writes = []

    @contextmanager
    def transaction(self):
        yield

    def execute(self, query, parameters):
        if query.startswith("SELECT"):
            return FakeResult([{"id": module_id, **self.definitions[module_id]}
                               for module_id in parameters[0] if module_id in self.definitions])
        self.writes.append(parameters)
        return FakeResult(rowcount=1)


class SourceBatchTests(unittest.TestCase):
    def test_existing_catalog_is_complete(self):
        groups = catalog()
        self.assertEqual(len(groups), 7)
        self.assertEqual(sum(len(group.submodules) for group in groups), 57)
        self.assertTrue(all(child.source_id for group in groups for child in group.submodules))
        self.assertTrue(all(child.source_id in SOURCES for group in groups for child in group.submodules))
        self.assertIn("Mängelmelder", public_source("legacy-local-import")["title"])

    def test_one_source_updates_ten_submodules(self):
        definitions = {f"sample.{index}": {"source_id": "sample-excel", "value_type": "number"}
                       for index in range(10)}
        connection = FakeConnection(definitions)
        updates = {module_id: SourceValue(index, "Geprüfte Beispieldatei")
                   for index, module_id in enumerate(definitions)}
        count = write_source_batch(connection, SourceBatch("sample-excel", datetime.now(timezone.utc), updates))
        self.assertEqual(count, 10)
        self.assertEqual(len(connection.writes), 10)

    def test_other_source_or_invalid_value_stops_entire_batch(self):
        definitions = {"sample.a": {"source_id": "sample-excel", "value_type": "number"},
                       "sample.b": {"source_id": "sample-api", "value_type": "text"}}
        connection = FakeConnection(definitions)
        with self.assertRaisesRegex(ValueError, "gehört nicht zu dieser Quelle"):
            write_source_batch(connection, SourceBatch("sample-excel", datetime.now(timezone.utc), {
                "sample.a": SourceValue(1, "Zählung"), "sample.b": SourceValue("OK", "Status")}))
        self.assertEqual(connection.writes, [])
        with self.assertRaisesRegex(ValueError, "endliche Zahl"):
            write_source_batch(connection, SourceBatch("sample-excel", datetime.now(timezone.utc), {
                "sample.a": SourceValue(float("nan"), "Zählung")}))
        self.assertEqual(connection.writes, [])

    def test_source_time_needs_timezone(self):
        connection = FakeConnection({"sample.a": {"source_id": "sample-excel", "value_type": "number"}})
        with self.assertRaisesRegex(ValueError, "Zeitzone"):
            write_source_batch(connection, SourceBatch("sample-excel", datetime(2026, 1, 1), {
                "sample.a": SourceValue(1, "Zählung")}))
        self.assertEqual(connection.writes, [])

    def test_existing_series_shape_is_accepted(self):
        validate_value("series", {"values": [["2025", 25]], "unit": "%"})


if __name__ == "__main__":
    unittest.main()
