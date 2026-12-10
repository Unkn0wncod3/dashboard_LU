"""Read the existing synthetic examples for explicitly listed topic submodules."""
from __future__ import annotations

import json
from pathlib import Path

from .definitions import Submodule


REFERENCE_DATA = Path(__file__).resolve().parents[1] / "reference_data" / "synthetic"
SYNTHETIC_SOURCE = "legacy-synthetic-reference"


class TopicReference:
    def __init__(self, topic_id: str):
        data = json.loads((REFERENCE_DATA / "synthetic_departments_and_topics.json").read_text(encoding="utf-8"))
        self.topic = next(item for item in data["topics"] if item["id"] == topic_id)
        self.prefix = f"legacy.topic.{topic_id}"

    @property
    def title(self) -> str:
        return self.topic["name"]

    @property
    def description(self) -> str:
        return self.topic["description"]

    def _submodule(self, suffix: str, title: str, value_type: str, value: object,
                   source_id: str) -> Submodule:
        synthetic = source_id == SYNTHETIC_SOURCE
        return Submodule(f"{self.prefix}.{suffix}", title, self.description, value_type,
                         source_id, value if synthetic else None,
                         classification="synthetic" if synthetic else "pending-review",
                         rule="Übernahme aus der früheren synthetischen Fachreferenz" if synthetic
                         else "Wartet auf den ersten geprüften Quellenstand")

    def metric(self, index: int, source_id: str = SYNTHETIC_SOURCE) -> Submodule:
        title, value = self.topic["metrics"][index - 1]
        return self._submodule(f"metric.{index}", title, "text", value, source_id)

    def locations(self, source_id: str = SYNTHETIC_SOURCE) -> Submodule:
        return self._submodule("locations", "Schematische Karte", "schematic",
                               self.topic["locations"], source_id)

    def series(self, source_id: str = SYNTHETIC_SOURCE) -> Submodule:
        value = self.topic["series"]
        return self._submodule("series", value["title"], "series", value, source_id)

    def table(self, index: int, source_id: str = SYNTHETIC_SOURCE) -> Submodule:
        value = self.topic["tables"][index - 1]
        return self._submodule(f"table.{index}", value["title"], "table", value, source_id)
