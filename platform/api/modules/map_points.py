"""Validate and seed explicitly synthetic geographic topic examples."""
from __future__ import annotations

import json
from datetime import datetime

from .topic_reference import REFERENCE_DATA


TOPIC_MODULES = {"lsa": "legacy.topic.lsa.map_standorte",
                 "markierung": "legacy.topic.markierung.map_standorte"}
ICON_KEYS = {"traffic_signal", "road_marking"}


def load_points() -> tuple[datetime, list[dict]]:
    data = json.loads((REFERENCE_DATA / "synthetic_topic_map_points.json").read_text(encoding="utf-8"))
    if data.get("synthetic") is not True or data.get("coordinate_reference_system") != "EPSG:4326":
        raise ValueError("Standorte benötigen eine synthetische WGS84-Referenz")
    source_at = datetime.fromisoformat(data["source_at"])
    if source_at.tzinfo is None:
        raise ValueError("Quellzeitpunkt benötigt eine Zeitzone")
    points = data["points"]
    if not isinstance(points, list) or not 1 <= len(points) <= 100:
        raise ValueError("Ungültige Zahl synthetischer Standorte")
    seen = set()
    for point in points:
        if (not isinstance(point, dict) or point.get("id") in seen or point.get("topic") not in TOPIC_MODULES
                or point.get("icon_key") not in ICON_KEYS
                or not isinstance(point.get("latitude"), (int, float))
                or not isinstance(point.get("longitude"), (int, float))
                or not 49.40 <= point["latitude"] <= 49.55
                or not 8.35 <= point["longitude"] <= 8.55
                or any(not isinstance(point.get(key), str) or not 1 <= len(point[key]) <= 200
                       for key in ("id", "title", "status", "detail"))):
            raise ValueError("Ungültiger synthetischer Standort")
        seen.add(point["id"])
    return source_at, points


def synchronize_map_points(connection) -> None:
    source_at, points = load_points()
    for point in points:
        connection.execute(
            """INSERT INTO map_objects(id,label,longitude,latitude,module_id,detail,synthetic,
                                       category,status,source_id,source_at,icon_key)
               VALUES (%s,%s,%s,%s,%s,%s,true,%s,%s,'legacy-synthetic-reference',%s,%s)
               ON CONFLICT(id) DO NOTHING""",
            (point["id"], point["title"], point["longitude"], point["latitude"],
             TOPIC_MODULES[point["topic"]], point["detail"], point["topic"],
             point["status"], source_at, point["icon_key"]),
        )
