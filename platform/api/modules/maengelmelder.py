"""Mängelmelder submodules sourced from one validated local import."""
from __future__ import annotations

from .definitions import Module, Submodule


SOURCE_ID = "legacy-local-import"
METRICS = (
    ("total", "Meldungen insgesamt", "Anzahl lokal übernommener Meldungen", "Meldungen"),
    ("resolved", "Gelöst", "Meldungen mit normalisiertem Status Gelöst", "Meldungen"),
    ("active", "Aktiver Bestand", "Offen oder in Bearbeitung", "Meldungen"),
    ("recent", "Letzte 7 Tage", "Eingänge in den letzten sieben Tagen des Quelldatenbestands", "Meldungen"),
    ("top_category", "Größte Kategorie", "Kategorie mit den meisten übernommenen Meldungen", ""),
    ("category_count", "Kategorien", "Anzahl verschiedener Kategorien", "Kategorien"),
    ("daily_average", "Pro Kalendertag", "Meldungen je Tag zwischen erstem und letztem Eingang", "Meldungen/Tag"),
    ("data_as_of", "Datenstand", "Neuestes Meldedatum im übernommenen Bestand", ""),
    ("in_progress", "In Bearbeitung", "Meldungen in Bearbeitung", "Meldungen"),
    ("open", "Offen", "Offene Meldungen", "Meldungen"),
    ("first_date", "Zeitraum seit", "Ältestes Meldedatum im übernommenen Bestand", ""),
    ("summary_consistency", "Bestandsabgleich", "Abgleich mit der im Altbestand gemeldeten Portalzahl", ""),
)


def metric(key: str, title: str, description: str, unit: str) -> Submodule:
    value_type = "text" if key in {"top_category", "data_as_of", "first_date", "summary_consistency"} else "number"
    return Submodule(f"legacy.maengel.{key}", title, description, value_type, SOURCE_ID,
                     unit=unit, classification="pending-review", allowed_views=("overview", "department"),
                     rule="Deterministische Aggregation des lokal übernommenen Altbestands")


CHARTS = (
    ("timeline", "Meldungseingang im Zeitverlauf", "series"),
    ("status_distribution", "Bearbeitungsstand", "distribution"),
    ("category_counts", "Größte Kategorien", "distribution"),
    ("weekday_counts", "Meldungen nach Wochentag", "distribution"),
    ("reports", "Alle Meldungen", "reports"),
)


def chart(key: str, title: str, value_type: str) -> Submodule:
    return Submodule(f"legacy.maengel.{key}", title,
                     "Auswertung des lokal übernommenen Mängelmelder-Bestands", value_type, SOURCE_ID,
                     classification="pending-review", allowed_views=("overview", "department"),
                     rule="Auswertung ohne neue Netzabfrage; Quelldaten können unvollständig sein")


MODULE = Module("maengelmelder", "Mängelmelder",
                tuple(metric(*item) for item in METRICS) + tuple(chart(*item) for item in CHARTS))
