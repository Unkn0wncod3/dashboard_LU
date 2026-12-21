"""Synthetic map-layer submodules."""
from __future__ import annotations

import json

from .definitions import Module, Submodule
from .topic_reference import REFERENCE_DATA


def create_module() -> Module:
    data = json.loads((REFERENCE_DATA / "synthetic_map_markers.json").read_text(encoding="utf-8-sig"))
    if data.get("synthetic") is not True:
        raise ValueError("Kartenreferenz muss synthetisch sein")
    children = tuple(
        Submodule(f"legacy.map.{category['id']}", f"Standorte: {category['label']}",
                  "Synthetische Standortliste mit geografischen Beispielkoordinaten", "table",
                  "legacy-synthetic-reference",
                  {"columns": ["Standort", "Breitengrad", "Längengrad", "Status", "Beschreibung"],
                   "rows": [[marker["title"], marker["latitude"], marker["longitude"],
                             marker["status"], marker["description"]]
                            for marker in data["markers"] if marker["category"] == category["id"]]},
                  allowed_views=("map", "department"))
        for category in data["categories"]
    )
    return Module("stadtkarte", "Stadtkarte", children)


MODULE = create_module()
