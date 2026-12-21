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
        return self._submodule("locations", "Schematische Standortskizze", "schematic",
                               self.topic["locations"], source_id)

    def map_standorte(self) -> Submodule:
        data = json.loads((REFERENCE_DATA / "synthetic_topic_map_points.json").read_text(encoding="utf-8"))
        if data.get("synthetic") is not True:
            raise ValueError("Standortreferenz muss synthetisch sein")
        rows = [[point["title"], point["latitude"], point["longitude"], point["status"], point["detail"]]
                for point in data["points"] if point["topic"] == self.topic["id"]]
        return Submodule(f"{self.prefix}.map_standorte", "Beispielstandorte auf der Stadtkarte",
                         "Frei erfundene Standorte mit geografischen Beispielkoordinaten; keine bestätigten Anlagen.",
                         "table", SYNTHETIC_SOURCE,
                         {"columns": ["Standort", "Breitengrad", "Längengrad", "Status", "Beschreibung"], "rows": rows},
                         allowed_views=("map", "department"),
                         rule="Synthetische Standortreferenz; keine realen Anlagen")

    def series(self, source_id: str = SYNTHETIC_SOURCE) -> Submodule:
        value = self.topic["series"]
        return self._submodule("series", value["title"], "series", value, source_id)

    def table(self, index: int, source_id: str = SYNTHETIC_SOURCE) -> Submodule:
        value = self.topic["tables"][index - 1]
        return self._submodule(f"table.{index}", value["title"], "table", value, source_id)
