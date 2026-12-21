"""Complete paginated web refresh; PostgreSQL is the persistent inventory.

No JSON or HTML is saved locally. Requests are limited to the known host.
The operator may explicitly disable the robots.txt check for this local crawler.
"""
from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from app import db
from import_maengelmelder import import_document, validate_document
from sources.maengelmelder_html import MAX_HTML_BYTES, _analysiere_html_inhalt


HOST = "ludwigshafen.maengelmelder.de"
LIST_URL = f"https://{HOST}/bms/list.ajax"
ROBOTS_URL = f"https://{HOST}/robots.txt"
USER_AGENT = "Stadt-Ludwigshafen-Dashboard/1.0 (begrenzter lokaler Datenabgleich)"
ROWS_PER_PAGE = 100
REQUEST_TIMEOUT = 15
MAX_PAGES = 1000
MAX_REPORTS = 100_000
MAX_RUN_SECONDS = 30 * 60


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise ValueError(f"Unerwartete HTTP-Weiterleitung ({code}); Abruf beendet")


def allowed_by_robots(opener) -> None:
    request = Request(ROBOTS_URL, headers={"User-Agent": USER_AGENT})
    with opener.open(request, timeout=REQUEST_TIMEOUT) as response:
        robots = response.read(100_001)
    if len(robots) > 100_000:
        raise ValueError("robots.txt ist zu groß")
    parser = RobotFileParser()
    parser.parse(robots.decode("utf-8-sig", errors="replace").splitlines())
    if not parser.can_fetch(USER_AGENT, LIST_URL):
        raise PermissionError("robots.txt erlaubt den Mängelmelder-Listenabruf nicht")


def fetch_page(opener, page: int) -> dict:
    if page < 1:
        raise ValueError("Ungültige Seitennummer")
    form = urlencode({"address": "", "pageid": page, "rows": ROWS_PER_PAGE}).encode("ascii")
    request = Request(LIST_URL, data=form, headers={
        "User-Agent": USER_AGENT,
        "Referer": f"https://{HOST}/bms",
        "Content-Type": "application/x-www-form-urlencoded",
    }, method="POST")
    with opener.open(request, timeout=REQUEST_TIMEOUT) as response:
        if urlparse(response.url).hostname != HOST or urlparse(response.url).scheme != "https":
            raise ValueError("Antwort stammt nicht vom freigegebenen HTTPS-Host")
        if response.headers.get_content_type() not in {"text/html", "text/plain"}:
            raise ValueError("Unerwarteter Antworttyp")
        payload = response.read(MAX_HTML_BYTES + 1)
    if len(payload) > MAX_HTML_BYTES:
        raise ValueError("HTML-Antwort ist zu groß")
    html = payload.decode("utf-8-sig")
    result = _analysiere_html_inhalt(html, dateiname=f"Webseite {page}", seite=page)
    if not result["maengel"]:
        raise ValueError("Listenseite enthält keine Meldungen")
    for issue in result["fehler"]:
        critical = set(issue["fehler"]) - {"Ort fehlt", "Sicherer Detail-Link fehlt"}
        if critical:
            raise ValueError(f"Listenseite {page} enthält ungültige Meldungsfelder")
    return result


def refresh(max_pages: int = MAX_PAGES, delay_seconds: float = 2.0,
            progress: Callable[[int, int, int], None] | None = None) -> dict[str, int | str]:
    if os.environ.get("MAENGELMELDER_WEB_CRAWL_ENABLED") != "1":
        raise PermissionError("Mängelmelder-Webcrawler ist deaktiviert")
    if not 1 <= max_pages <= MAX_PAGES or not 1 <= delay_seconds <= 30:
        raise ValueError(f"Abrufgrenzen: 1–{MAX_PAGES} Seiten und 1–30 Sekunden Pause")
    opener = build_opener(NoRedirect())
    if os.environ.get("MAENGELMELDER_IGNORE_ROBOTS_TXT") != "1":
        allowed_by_robots(opener)
    with db() as connection:
        known_ids = {row["id"] for row in connection.execute("SELECT id FROM legacy_reports").fetchall()}

    deadline = time.monotonic() + MAX_RUN_SECONDS
    collected: dict[str, dict] = {}
    portal_total: int | None = None
    fetched_pages = 0
    for page_number in range(1, max_pages + 1):
        if time.monotonic() >= deadline:
            raise TimeoutError("Gesamtabruf nach 30 Minuten abgebrochen; kein Teilbestand importiert")
        page = fetch_page(opener, page_number)
        if time.monotonic() >= deadline:
            raise TimeoutError("Gesamtabruf nach 30 Minuten abgebrochen; kein Teilbestand importiert")
        fetched_pages += 1
        reported_total = page["gemeldete_gesamtzahl"]
        if page_number == 1:
            if not isinstance(reported_total, int) or not 1 <= reported_total <= MAX_REPORTS:
                raise ValueError("Portal-Gesamtzahl fehlt oder liegt außerhalb der Abrufgrenze")
            portal_total = reported_total
        elif reported_total is not None and reported_total != portal_total:
            raise ValueError("Portal-Gesamtzahl hat sich während des Abrufs geändert")
        previous_count = len(collected)
        for record in page["maengel"]:
            message_id = record["id"]
            collected.setdefault(message_id, {key: record[key] for key in (
                "id", "beschreibung", "ort", "gemeldet_am", "kategorie", "status", "detail_url")})
        if len(collected) == previous_count:
            raise ValueError(f"Listenseite {page_number} wiederholt nur bekannte Meldungen")
        if len(collected) > portal_total:
            raise ValueError("Mehr eindeutige Meldungen als vom Portal gemeldet")
        if progress is not None:
            progress(fetched_pages, len(collected), portal_total)
        if len(collected) == portal_total:
            break
        if page_number < max_pages:
            time.sleep(delay_seconds)
    if len(collected) != portal_total:
        raise ValueError(f"Abruf unvollständig: {len(collected)} von {portal_total} Meldungen nach {fetched_pages} Seiten")

    now = datetime.now(timezone.utc).isoformat()
    document = {
        "erstellt_am": now,
        "maengel": list(collected.values()),
        "abdeckung": {
            "vom_portal_gemeldete_gesamtzahl": portal_total,
            "vollstaendig": True,
            "hinweis": f"Alle {portal_total} vom Portal gemeldeten Einträge auf {fetched_pages} Seiten abgerufen. Früher gespeicherte, dort nicht mehr sichtbare Einträge bleiben im Bestand.",
        },
    }
    validated, rows = validate_document(document)
    received, total = import_document(validated, rows)
    return {"abgerufene_seiten": fetched_pages, "gepruefte_meldungen": received,
            "neue_meldungen": sum(module_id not in known_ids for module_id in collected),
            "datenbankbestand": total, "portal_gesamtzahl": portal_total}


def main() -> None:
    parser = argparse.ArgumentParser(description="Alle Mängelmelder-Seiten geprüft in PostgreSQL aktualisieren")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    args = parser.parse_args()
    try:
        result = refresh(args.max_pages, args.delay_seconds)
    except PermissionError as error:
        raise SystemExit(f"Webabgleich nicht ausgeführt: {error}.") from None
    print("Mängelmelder-Abgleich:", result)


if __name__ == "__main__":
    main()
