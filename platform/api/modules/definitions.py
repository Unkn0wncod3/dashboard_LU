"""Shared, typed definitions for modules and source-bound submodules."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


VALUE_TYPES = frozenset({"number", "text", "table", "series", "distribution", "schematic", "reports"})


@dataclass(frozen=True)
class Submodule:
    id: str
    title: str
    description: str
    value_type: str
    source_id: str
    value: Any = None
    unit: str = ""
    classification: str = "synthetic"
    allowed_views: tuple[str, ...] = ("department",)
    rule: str = "Übernahme aus der früheren synthetischen Fachreferenz"


@dataclass(frozen=True)
class Module:
    id: str
    title: str
    submodules: tuple[Submodule, ...]
    description: str = ""


def validate_catalog(groups: tuple[Module, ...]) -> None:
    group_ids: set[str] = set()
    submodule_ids: set[str] = set()
    for group in groups:
        if not group.id or group.id in group_ids or not group.submodules:
            raise ValueError(f"Ungültiges oder doppeltes Modul: {group.id}")
        group_ids.add(group.id)
        for child in group.submodules:
            if (not child.id or child.id in submodule_ids or child.value_type not in VALUE_TYPES
                    or not child.source_id):
                raise ValueError(f"Ungültiges oder doppeltes Teilmodul: {child.id}")
            submodule_ids.add(child.id)
