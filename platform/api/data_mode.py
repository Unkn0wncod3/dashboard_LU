"""Select which stored data classes are exposed without deleting either set."""
from __future__ import annotations

import os


DATA_MODE = os.environ.get("DASHBOARD_DATA_MODE", "mixed").lower()
if DATA_MODE not in {"mixed", "synthetic", "real"}:
    raise ValueError("DASHBOARD_DATA_MODE muss mixed, synthetic oder real sein")


def visible_classification(classification: str) -> bool:
    if DATA_MODE == "synthetic":
        return classification == "synthetic"
    if DATA_MODE == "real":
        return classification != "synthetic"
    return True
