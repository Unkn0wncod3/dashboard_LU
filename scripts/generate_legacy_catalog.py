"""Generate the versioned SQL catalog from the repository's synthetic references."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "platform" / "seed"
TARGET = ROOT / "platform" / "api" / "migrations" / "003_legacy_catalog.sql"
departments_data = json.loads((SEED / "departments.json").read_text(encoding="utf-8"))
map_data = json.loads((SEED / "map-markers.json").read_text(encoding="utf-8-sig"))
assert map_data["synthetic"] is True


def q(value: object) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def j(value: object) -> str:
    return q(json.dumps(value, ensure_ascii=False, separators=(",", ":"))) + "::jsonb"


lines = ["-- Aus den bisherigen synthetischen Fach- und Kartenreferenzen erzeugt.",
         "-- Mängelmelder-Werte werden durch den freigegebenen lokalen Import befüllt."]
dashboard_items: dict[str, list[str]] = {}
module_ids: list[str] = []


def add_module(module_id: str, title: str, description: str, value: object,
               kind: str = "text", *, unit: str = "", source: str = "legacy-synthetic-reference",
               views: tuple[str, ...] = ("department",), classification: str = "synthetic",
               status: str = "stale", rule: str = "Übernahme aus der früheren synthetischen Fachreferenz") -> None:
    module_ids.append(module_id)
    views_sql = "ARRAY[" + ",".join(q(view) for view in views) + "]::text[]"
    lines.append(
        "INSERT INTO modules(id,title,description,unit,value_type,scope,classification,owner,source_id,allowed_views) "
        f"VALUES ({q(module_id)},{q(title)},{q(description)},{q(unit)},{q(kind)},'demo',{q(classification)},'Projektprototyp',{q(source)},{views_sql});"
    )
    source_time = "NULL" if value is None else "'2026-11-23 08:00:00+01'::timestamptz"
    sync_time = "NULL" if value is None else "now()"
    lines.append(
        "INSERT INTO module_values(module_id,value,source_at,synced_at,status,rule) "
        f"VALUES ({q(module_id)},{j(value)},{source_time},{sync_time},{q('empty' if value is None else status)},{q(rule)});"
    )


def add_dashboard(dashboard_id: str, title: str, items: list[str], view: str = "department", owner: str = "portal.admin") -> None:
    dashboard_items[dashboard_id] = items
    lines.append(
        "INSERT INTO dashboards(id,title,view,owner_id,scope) "
        f"VALUES ({q(dashboard_id)},{q(title)},{q(view)},{q(owner)},'demo');"
    )
    for position, module_id in enumerate(items):
        lines.append(
            "INSERT INTO dashboard_items(dashboard_id,module_id,position,visual) "
            f"VALUES ({q(dashboard_id)},{q(module_id)},{position},'metric');"
        )


maengel_metrics = [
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
]
maengel_ids = []
for key, title, description, unit in maengel_metrics:
    module_id = f"legacy.maengel.{key}"
    maengel_ids.append(module_id)
    add_module(module_id, title, description, None, "number" if key not in {"top_category","data_as_of","first_date","summary_consistency"} else "text",
               unit=unit, source="legacy-local-import", views=("overview","department"),
               classification="pending-review", rule="Deterministische Aggregation des lokal übernommenen Altbestands")
for key, title, kind in [
    ("timeline", "Meldungseingang im Zeitverlauf", "series"),
    ("status_distribution", "Bearbeitungsstand", "distribution"),
    ("category_counts", "Größte Kategorien", "distribution"),
    ("weekday_counts", "Meldungen nach Wochentag", "distribution"),
    ("reports", "Alle Meldungen", "reports"),
]:
    module_id = f"legacy.maengel.{key}"
    maengel_ids.append(module_id)
    add_module(module_id, title, "Auswertung des lokal übernommenen Mängelmelder-Bestands", None, kind,
               source="legacy-local-import", views=("overview","department"), classification="pending-review",
               rule="Auswertung ohne neue Netzabfrage; Quelldaten können unvollständig sein")
add_dashboard("legacy-overview", "Gesamtübersicht", maengel_ids[:12], "overview")
add_dashboard("legacy-maengel", "Mängelmelder", maengel_ids[:4] + maengel_ids[12:])

for department in departments_data["departments"]:
    department_id = department["id"]
    module_id = f"legacy.department.{department_id}.state"
    description = "Fünf Fach-Dashboards mit synthetischen Beispielen" if department_id == "verkehrstechnik" else "Dashboard in Planung"
    add_module(module_id, "Stand der Fachansicht", department["code"] + " · " + department["name"], description)
    add_dashboard(f"legacy-dept-{department_id}", department["name"], [module_id])

for topic in departments_data["topics"]:
    topic_ids = []
    prefix = f"legacy.topic.{topic['id']}"
    for index, (label, value) in enumerate(topic["metrics"], 1):
        module_id = f"{prefix}.metric.{index}"
        add_module(module_id, label, topic["description"], value)
        topic_ids.append(module_id)
    if topic.get("locations"):
        module_id = f"{prefix}.locations"
        add_module(module_id, "Schematische Karte", topic["description"], topic["locations"], "schematic")
        topic_ids.append(module_id)
    if topic.get("series"):
        module_id = f"{prefix}.series"
        add_module(module_id, topic["series"]["title"], topic["description"], topic["series"], "series")
        topic_ids.append(module_id)
    for index, table in enumerate(topic["tables"], 1):
        module_id = f"{prefix}.table.{index}"
        add_module(module_id, table["title"], topic["description"], table, "table")
        topic_ids.append(module_id)
    add_dashboard(f"legacy-topic-{topic['id']}", topic["name"], topic_ids)

map_category_ids = []
for category in map_data["categories"]:
    module_id = f"legacy.map.{category['id']}"
    map_category_ids.append(module_id)
    count = sum(marker["category"] == category["id"] for marker in map_data["markers"])
    add_module(module_id, category["label"], "Synthetische Kartenebene aus der früheren Beispielkarte", count,
               "number", unit="Standorte", views=("map","department"))
for marker in map_data["markers"]:
    lines.append(
        "INSERT INTO map_objects(id,label,longitude,latitude,module_id,detail,synthetic,category,status,source_id,source_at) "
        f"VALUES ({q(marker['id'])},{q(marker['title'])},{marker['longitude']},{marker['latitude']},"
        f"{q('legacy.map.' + marker['category'])},{q(marker['description'])},true,{q(marker['category'])},"
        f"{q(marker['status'])},{q(marker['source'])},{q(marker['data_timestamp'])}::timestamptz);"
    )
add_module("legacy.wallboard.notice", "Besprechungsraum", "Nur explizit freigegebene synthetische Inhalte", "Keine freigegebenen Echtdaten", views=("wallboard",))
add_dashboard("legacy-wallboard", "Besprechungsraum", ["legacy.wallboard.notice"], "wallboard", "besprechungsraum")

lines.append("INSERT INTO grants(user_id,module_id,can_read,can_delegate) SELECT 'portal.admin',id,true,true FROM modules WHERE id LIKE 'legacy.%' AND NOT ('wallboard'=ANY(allowed_views));")
lines.append("INSERT INTO grants(user_id,module_id,can_read) SELECT 'bereich.verkehrstechnik',id,true FROM modules WHERE id LIKE 'legacy.%' AND (id LIKE 'legacy.topic.%' OR id LIKE 'legacy.department.%' OR id LIKE 'legacy.map.%' OR id LIKE 'legacy.maengel.%');")
lines.append("INSERT INTO grants(user_id,module_id,can_read) SELECT 'portal.lesend',id,true FROM modules WHERE id IN ('legacy.maengel.total','legacy.maengel.resolved');")
lines.append("INSERT INTO grants(user_id,module_id,can_read) VALUES ('besprechungsraum','legacy.wallboard.notice',true);")

TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"Generated {TARGET.name}: {len(module_ids)} modules, {len(dashboard_items)} dashboards, {len(map_data['markers'])} map objects")
