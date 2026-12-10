"""Bounded manual or scheduled web refresh; PostgreSQL is the persistent inventory.

No JSON or HTML is saved locally. Requests are limited to the known host.
The operator may explicitly disable the robots.txt check for this local crawler.
"""
from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timezone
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


def refresh(max_pages: int = 3, delay_seconds: float = 2.0) -> dict[str, int | str]:
    if os.environ.get("MAENGELMELDER_WEB_CRAWL_ENABLED") != "1":
        raise PermissionError("Mängelmelder-Webcrawler ist deaktiviert")
    if not 1 <= max_pages <= 20 or not 1 <= delay_seconds <= 30:
        raise ValueError("Abrufgrenzen: 1–20 Seiten und 1–30 Sekunden Pause")
    opener = build_opener(NoRedirect())
    if os.environ.get("MAENGELMELDER_IGNORE_ROBOTS_TXT") != "1":
        allowed_by_robots(opener)
    with db() as connection:
        known_ids = {row["id"] for row in connection.execute("SELECT id FROM legacy_reports").fetchall()}

    collected: dict[str, dict] = {}
    portal_totals: set[int] = set()
    stop_reason = "Seitenlimit erreicht"
    fetched_pages = 0
    for page_number in range(1, max_pages + 1):
        page = fetch_page(opener, page_number)
        fetched_pages += 1
        if page["gemeldete_gesamtzahl"] is not None:
            portal_totals.add(page["gemeldete_gesamtzahl"])
        seen_known = False
        for record in page["maengel"]:
            message_id = record["id"]
            if message_id in known_ids:
                seen_known = True
            collected.setdefault(message_id, {key: record[key] for key in (
                "id", "beschreibung", "ort", "gemeldet_am", "kategorie", "status", "detail_url")})
        if seen_known:
            stop_reason = "Bekannte Meldung erreicht"
            break
        if page_number < max_pages:
            time.sleep(delay_seconds)

    now = datetime.now(timezone.utc).isoformat()
    portal_total = next(iter(portal_totals)) if len(portal_totals) == 1 else None
    document = {
        "erstellt_am": now,
        "maengel": list(collected.values()),
        "abdeckung": {
            "vom_portal_gemeldete_gesamtzahl": portal_total,
            "vollstaendig": False,
            "hinweis": f"Begrenzter Webabgleich ({fetched_pages} Seiten; {stop_reason}). Ältere Statuswerte können veraltet sein.",
        },
    }
    validated, rows = validate_document(document)
    received, total = import_document(validated, rows)
    return {"abgerufene_seiten": fetched_pages, "gepruefte_meldungen": received,
            "neue_meldungen": sum(module_id not in known_ids for module_id in collected),
            "datenbankbestand": total, "abbruchgrund": stop_reason}


def main() -> None:
    parser = argparse.ArgumentParser(description="Mängelmelder begrenzt aus dem Web in PostgreSQL aktualisieren")
    parser.add_argument("--max-pages", type=int, default=3)
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    args = parser.parse_args()
    try:
        result = refresh(args.max_pages, args.delay_seconds)
    except PermissionError as error:
        raise SystemExit(f"Webabgleich nicht ausgeführt: {error}.") from None
    print("Mängelmelder-Abgleich:", result)


if __name__ == "__main__":
    main()
