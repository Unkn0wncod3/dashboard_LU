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
        title="Mängelmelder: historischer lokaler Bestand",
        origin="Lokal freigegebene JSON-Kopie des früheren Mängelmelder-Bestands Ludwigshafen; Vollständigkeit ungeprüft.",
        method="Validierter JSON-Import mit Aggregation der Meldungen und Kategorien.",
        update_mode="Manuell; kein automatischer Abruf und keine Live-Daten.",
        adapter="platform/api/import_maengelmelder.py",
        reference="Früherer Git-Stand e683184:maengelmelder_daten/maengel.json (nicht im aktuellen Quellbaum).",
    ),
    "legacy-synthetic-reference": SourceDefinition(
        id="legacy-synthetic-reference",
        title="Synthetische Fach- und Kartenbeispiele",
        origin="Im Projekt hinterlegte Beispieldaten; kein bestätigter städtischer Datenbestand.",
        method="Lokale Referenzdateien für Verkehrstechnik und Stadtkarte.",
        update_mode="Keine automatische Aktualisierung.",
        adapter="platform/api/modules/topic_reference.py; platform/api/modules/stadtkarte.py",
        reference="platform/api/reference_data/synthetic_departments_and_topics.json; synthetic_map_markers.json",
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
