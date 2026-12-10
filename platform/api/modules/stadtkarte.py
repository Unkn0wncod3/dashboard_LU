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
        Submodule(f"legacy.map.{category['id']}", category["label"],
                  "Synthetische Kartenebene aus der früheren Beispielkarte", "number",
                  "legacy-synthetic-reference",
                  sum(marker["category"] == category["id"] for marker in data["markers"]),
                  unit="Standorte", allowed_views=("map", "department"))
        for category in data["categories"]
    )
    return Module("stadtkarte", "Stadtkarte", children)


MODULE = create_module()
