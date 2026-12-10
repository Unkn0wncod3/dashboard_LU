"""Write one validated source snapshot to any number of bound submodules."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping

from psycopg.types.json import Jsonb


MAX_VALUE_BYTES = 1_000_000


@dataclass(frozen=True)
class SourceValue:
    value: Any
    rule: str


@dataclass(frozen=True)
class SourceBatch:
    source_id: str
    source_at: datetime
    values: Mapping[str, SourceValue]
    status: str = "current"


def validate_value(value_type: str, value: Any) -> None:
    if value_type == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))
                                   or not math.isfinite(value)):
        raise ValueError("Zahlen-Teilmodul erwartet eine endliche Zahl")
    if value_type == "text" and not isinstance(value, str):
        raise ValueError("Text-Teilmodul erwartet Text")
    if value_type == "series" and not (isinstance(value, list) or
                                       (isinstance(value, dict) and isinstance(value.get("values"), list))):
        raise ValueError("Zeitreihe erwartet eine Liste oder ein Objekt mit values-Liste")
    if value_type in {"distribution", "schematic"} and not isinstance(value, list):
        raise ValueError("Listen-Teilmodul erwartet eine Liste")
    if value_type in {"table", "reports"} and not isinstance(value, dict):
        raise ValueError("Strukturiertes Teilmodul erwartet ein Objekt")
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ValueError("Teilmodulwert ist kein gültiges JSON") from error
    if len(encoded) > MAX_VALUE_BYTES:
        raise ValueError("Teilmodulwert ist zu groß")


def write_source_batch(connection, batch: SourceBatch) -> int:
    """All-or-nothing update; source IDs must match each submodule definition.

    A source adapter can update multiple IDs, including IDs in different modules.
    Different adapters can update separate IDs within the same module.
    """
    if not batch.source_id or not batch.values or batch.status not in {"current", "stale"}:
        raise ValueError("Ungültiger Quellenstand")
    if not isinstance(batch.source_at, datetime) or batch.source_at.tzinfo is None or batch.source_at.utcoffset() is None:
        raise ValueError("Quellzeitpunkt benötigt eine Zeitzone")
    if len(batch.values) > 500:
        raise ValueError("Zu viele Teilmodule in einem Quellenstand")
    for module_id, update in batch.values.items():
        if not module_id or not isinstance(update, SourceValue) or not update.rule or len(update.rule) > 1000:
            raise ValueError("Ungültige Teilmodulzuordnung oder Transformationsregel")

    with connection.transaction():
        definitions = connection.execute(
            "SELECT id,source_id,value_type FROM modules WHERE id = ANY(%s) FOR UPDATE",
            (list(batch.values),),
        ).fetchall()
        by_id = {row["id"]: row for row in definitions}
        if len(by_id) != len(batch.values):
            raise ValueError("Unbekannte Teilmodul-ID im Quellenstand")
        for module_id, update in batch.values.items():
            definition = by_id[module_id]
            if definition["source_id"] != batch.source_id:
                raise ValueError(f"Teilmodul {module_id} gehört nicht zu dieser Quelle")
            validate_value(definition["value_type"], update.value)
        for module_id, update in batch.values.items():
            result = connection.execute(
                """UPDATE module_values SET value=%s,source_at=%s,synced_at=now(),status=%s,rule=%s
                   WHERE module_id=%s""",
                (Jsonb(update.value), batch.source_at, batch.status, update.rule, module_id),
            )
            if result.rowcount != 1:
                raise ValueError(f"Fehlender Wertspeicher für Teilmodul {module_id}")
    return len(batch.values)
