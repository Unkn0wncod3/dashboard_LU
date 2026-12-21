"""Document every source ID used by code-defined submodules.

This registry describes provenance and integration. Values and timestamps live
in PostgreSQL; credentials and private source locations do not belong here.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceDefinition:
    id: str
    title: str
    origin: str
    method: str
    update_mode: str
    adapter: str
    reference: str


SOURCES = {
    "legacy-local-import": SourceDefinition(
        id="legacy-local-import",
        title="Mängelmelder: lokaler Datenbankbestand",
        origin="Historische JSON-Kopie und geprüfter Abruf aller Listenseiten des öffentlichen Mängelmelders Ludwigshafen; historische Vollständigkeit ungeprüft.",
        method="Validierter Erstimport oder vollständiger, abgeglichener Webabruf; Meldungen bleiben in PostgreSQL.",
        update_mode="Webabgleich im separaten Worker auf Admin-Anfrage oder optional alle zehn Minuten; nur bei erlaubtem Zugriff. Keine Live-Daten.",
        adapter="platform/api/import_maengelmelder.py; platform/api/maengel_worker.py; platform/api/fetch_maengelmelder.py",
        reference="Früherer Git-Stand e683184:maengelmelder_daten/maengel.json; https://ludwigshafen.maengelmelder.de/bms/list.ajax",
    ),
    "legacy-synthetic-reference": SourceDefinition(
        id="legacy-synthetic-reference",
        title="Synthetische Fach- und Kartenbeispiele",
        origin="Im Projekt hinterlegte Beispieldaten; kein bestätigter städtischer Datenbestand.",
        method="Lokale Referenzdateien für Verkehrstechnik und Stadtkarte.",
        update_mode="Keine automatische Aktualisierung.",
        adapter="platform/api/modules/topic_reference.py; platform/api/modules/stadtkarte.py; platform/api/modules/map_points.py",
        reference="platform/api/reference_data/synthetic/synthetic_departments_and_topics.json; synthetic_map_markers.json; synthetic_topic_map_points.json",
    ),
}


def public_source(source_id: str) -> dict[str, str]:
    """Return safe, human-readable provenance for the API detail views."""
    source = SOURCES.get(source_id)
    if source is None:
        return {"id": source_id, "title": "Quelle nicht dokumentiert",
                "origin": "Für diese Quellenkennung fehlt ein Quellensteckbrief.",
                "method": "Unbekannt", "update_mode": "Unbekannt"}
    return {key: getattr(source, key) for key in ("id", "title", "origin", "method", "update_mode")}
