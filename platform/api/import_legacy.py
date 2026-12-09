"""Import the explicitly approved, already available Mängelmelder snapshot from stdin.

No network access or crawling is performed. The entire input is validated before
the transaction changes the local database.
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from app import db


MAX_BYTES = 16_000_000
DETAIL_URL = re.compile(r"https://ludwigshafen\.maengelmelder\.de/bms/\d+")
REPORT_ID = re.compile(r"[A-Za-z0-9_-]{1,80}")


def normalize_status(raw: str) -> str:
    value = raw.casefold()
    if "bearbeit" in value or "progress" in value:
        return "In Bearbeitung"
    if any(fragment in value for fragment in ("gel", "abgeschlossen", "behoben", "erledigt", "resolved", "closed")):
        return "Gelöst"
    return "Offen"


def parse_input() -> tuple[dict, list[tuple]]:
    payload = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Importdatei zu groß")
    data = json.loads(payload)
    if not isinstance(data, dict) or not isinstance(data.get("maengel"), list):
        raise ValueError("Unerwartetes Importformat")
    if len(data["maengel"]) > 100_000:
        raise ValueError("Zu viele Meldungen")
    created = datetime.fromisoformat(data["erstellt_am"])
    if created.tzinfo is None:
        raise ValueError("Quellzeitpunkt ohne Zeitzone")
    rows = []
    seen = set()
    for record in data["maengel"]:
        if not isinstance(record, dict):
            raise ValueError("Ungültiger Meldungseintrag")
        report_id = str(record.get("id", ""))
        description = record.get("beschreibung")
        location = record.get("ort") or ""
        category = record.get("kategorie")
        raw_status = record.get("status")
        detail_url = record.get("detail_url") or None
        if not REPORT_ID.fullmatch(report_id) or report_id in seen:
            raise ValueError("Ungültige oder doppelte Meldungs-ID")
        if not all(isinstance(item, str) for item in (description, location, category, raw_status)):
            raise ValueError("Ungültige Textfelder")
        if len(description) > 2000 or len(location) > 300 or len(category) > 200 or not category:
            raise ValueError("Textfeld außerhalb der Grenzen")
        if detail_url is not None and (not isinstance(detail_url, str) or not DETAIL_URL.fullmatch(detail_url)):
            raise ValueError("Nicht freigegebener Detail-Link")
        reported_on = date.fromisoformat(record["gemeldet_am"])
        seen.add(report_id)
        rows.append((report_id, description, location, reported_on, category, normalize_status(raw_status), detail_url, created))
    if not rows:
        raise ValueError("Keine Meldungen im Import")
    return data, rows


def aggregate(data: dict, rows: list[tuple]) -> dict[str, object]:
    dates = [row[3] for row in rows]
    first, last = min(dates), max(dates)
    statuses = collections.Counter(row[5] for row in rows)
    categories = collections.Counter(row[4] for row in rows)
    by_day = collections.Counter(dates)
    weekdays = collections.Counter(day.weekday() for day in dates)
    day_count = (last - first).days + 1
    portal_count = data.get("abdeckung", {}).get("vom_portal_gemeldete_gesamtzahl")
    top = sorted(categories.items(), key=lambda item: (-item[1], item[0]))[0]
    result: dict[str, object] = {
        "total": len(rows), "resolved": statuses["Gelöst"],
        "active": statuses["Offen"] + statuses["In Bearbeitung"],
        "recent": sum(day >= last - timedelta(days=6) for day in dates),
        "top_category": top[0], "category_count": len(categories),
        "daily_average": round(len(rows) / day_count, 1),
        "data_as_of": last.isoformat(), "in_progress": statuses["In Bearbeitung"],
        "open": statuses["Offen"], "first_date": first.isoformat(),
        "summary_consistency": "Gleichstand" if portal_count == len(rows) else "Abweichender Portalstand",
        "timeline": [{"label": day.isoformat(), "value": count} for day, count in sorted(by_day.items())],
        "status_distribution": [{"label": key, "value": statuses[key]} for key in ("Gelöst", "In Bearbeitung", "Offen")],
        "category_counts": [{"label": key, "value": count} for key, count in sorted(categories.items(), key=lambda item: (-item[1], item[0]))],
        "weekday_counts": [{"label": name, "value": weekdays[index]} for index, name in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"))],
        "reports": {"count": len(rows)},
    }
    return result


def main() -> None:
    data, rows = parse_input()
    source_at = datetime.fromisoformat(data["erstellt_am"]).astimezone(timezone.utc)
    aggregates = aggregate(data, rows)
    coverage = data.get("abdeckung", {})
    missing_locations = sum(not row[2] for row in rows)
    quality_note = (str(coverage.get("hinweis", "Quellstand nicht als vollständig bestätigt"))
                    + f" Fehlender Ort bei {missing_locations} Meldungen.")[:1000]
    with db() as connection:
        with connection.transaction():
            connection.execute("CREATE TEMP TABLE import_stage (LIKE legacy_reports INCLUDING DEFAULTS) ON COMMIT DROP")
            with connection.cursor() as cursor:
                with cursor.copy("COPY import_stage(id,description,location,reported_on,category,status,detail_url,source_at) FROM STDIN") as copy:
                    for row in rows:
                        copy.write_row(row)
            connection.execute(
                """INSERT INTO legacy_reports(id,description,location,reported_on,category,status,detail_url,source_at)
                   SELECT id,description,location,reported_on,category,status,detail_url,source_at FROM import_stage
                   ON CONFLICT(id) DO UPDATE SET description=EXCLUDED.description, location=EXCLUDED.location,
                   reported_on=EXCLUDED.reported_on,category=EXCLUDED.category,status=EXCLUDED.status,
                   detail_url=EXCLUDED.detail_url,source_at=EXCLUDED.source_at,imported_at=now()"""
            )
            connection.execute(
                """INSERT INTO legacy_import_status(id,source_created_at,row_count,portal_reported_count,source_claimed_complete,quality_note)
                   VALUES ('maengelmelder',%s,%s,%s,%s,%s)
                   ON CONFLICT(id) DO UPDATE SET source_created_at=EXCLUDED.source_created_at,imported_at=now(),
                   row_count=EXCLUDED.row_count,portal_reported_count=EXCLUDED.portal_reported_count,
                   source_claimed_complete=EXCLUDED.source_claimed_complete,quality_note=EXCLUDED.quality_note""",
                (source_at, len(rows), coverage.get("vom_portal_gemeldete_gesamtzahl"), bool(coverage.get("vollstaendig")),
                 quality_note),
            )
            for key, value in aggregates.items():
                connection.execute(
                    """UPDATE module_values SET value=%s,source_at=%s,synced_at=now(),status='stale'
                       WHERE module_id=%s""",
                    (Jsonb(value), source_at, f"legacy.maengel.{key}"),
                )
            for category, count in collections.Counter(row[4] for row in rows).items():
                module_id = "legacy.maengel.category." + hashlib.sha256(category.encode("utf-8")).hexdigest()[:16]
                connection.execute(
                    """INSERT INTO modules(id,title,description,unit,value_type,scope,classification,owner,source_id,allowed_views)
                       VALUES (%s,%s,'Anzahl der Meldungen dieser Kategorie im lokalen Altbestand','Meldungen','number',
                               'demo','pending-review','Projektprototyp','legacy-local-import',ARRAY['department'])
                       ON CONFLICT(id) DO NOTHING""",
                    (module_id, category),
                )
                connection.execute(
                    """INSERT INTO module_values(module_id,value,source_at,synced_at,status,rule)
                       VALUES (%s,%s,%s,now(),'stale','Gezählt nach exakter Kategorie im lokalen Altbestand')
                       ON CONFLICT(module_id) DO UPDATE SET value=EXCLUDED.value,source_at=EXCLUDED.source_at,
                       synced_at=EXCLUDED.synced_at,status=EXCLUDED.status""",
                    (module_id, Jsonb(count), source_at),
                )
                connection.execute(
                    """INSERT INTO grants(user_id,module_id,can_read,can_delegate)
                       VALUES ('admin',%s,true,true),('staff',%s,true,false)
                       ON CONFLICT(user_id,module_id) DO NOTHING""",
                    (module_id, module_id),
                )
                connection.execute(
                    """INSERT INTO role_module_permissions(role,module_id,can_read)
                       VALUES ('staff',%s,true)
                       ON CONFLICT(role,module_id) DO NOTHING""",
                    (module_id,),
                )
    print(f"Lokaler Altbestand importiert: {len(rows)} eindeutige Meldungen; Quelle als veraltet/ungeprüft markiert.")


if __name__ == "__main__":
    main()
