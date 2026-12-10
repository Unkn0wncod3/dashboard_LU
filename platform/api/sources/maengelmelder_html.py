"""Parse bounded Mängelmelder list responses without storing HTML or image URLs.

Adapted from the earlier parser in this repository's Git history.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

DETAIL_HOST = "ludwigshafen.maengelmelder.de"
MAX_HTML_BYTES = 5 * 1024 * 1024
MESSAGE_ID_PATTERN = re.compile(r"^message(?P<id>\d+)$")
TITLE_ID_PATTERN = re.compile(r"\s*\(Nr\.\s*(?P<id>\d+)\)\s*$")
PAGE_NUMBER_PATTERN = re.compile(r"(\d+)$")

@dataclass
class HtmlNode:
    """Kleiner, toleranter DOM-Knoten fuer die benoetigte Offline-Analyse."""

    tag: str
    attrs: dict[str, str]
    children: list["HtmlNode"] = field(default_factory=list)
    text_parts: list[str] = field(default_factory=list)

    @property
    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def text(self) -> str:
        parts = list(self.text_parts)
        for child in self.children:
            parts.append(child.text())
        return " ".join(" ".join(parts).split())

    def descendants(self) -> Iterable["HtmlNode"]:
        for child in self.children:
            yield child
            yield from child.descendants()


class HtmlTreeParser(HTMLParser):
    """Baut ohne Skriptausfuehrung einen fuer die Extraktion ausreichenden Baum."""

    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode("document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = HtmlNode(tag.lower(), {name.lower(): value or "" for name, value in attrs})
        self.stack[-1].children.append(node)
        if tag.lower() not in self.VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if self.stack[-1].tag == tag.lower():
            self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.stack[-1].text_parts.append(data)


def _first_descendant(node: HtmlNode, *, tag: str | None = None, class_name: str | None = None) -> HtmlNode | None:
    for candidate in node.descendants():
        if tag is not None and candidate.tag != tag:
            continue
        if class_name is not None and class_name not in candidate.classes:
            continue
        return candidate
    return None


def _detail_value(tile: HtmlNode, label: str) -> str | None:
    expected = label.casefold().rstrip(":")
    for node in tile.descendants():
        if "wdw-details" not in node.classes:
            continue
        prefix = _first_descendant(node, tag="strong") or _first_descendant(node, tag="b")
        if prefix is None or prefix.text().casefold().rstrip(":") != expected:
            continue
        # In diesen Spans steht der Feldwert als direkter Text neben dem
        # strong/b-Kindelement. So bleibt die Extraktion unabhaengig davon,
        # wie ein vereinfachter DOM-Baum Kind- und Elterntext zusammenfuegt.
        value = " ".join(" ".join(node.text_parts).split()).lstrip(" :")
        return value or None
    return None


def _safe_detail_url(tile: HtmlNode) -> str | None:
    for node in tile.descendants():
        if node.tag != "a":
            continue
        href = node.attrs.get("href", "")
        parsed = urlparse(href)
        if parsed.scheme == "https" and parsed.hostname == DETAIL_HOST and re.fullmatch(r"/bms/\d+", parsed.path):
            return href
    return None


def _parse_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%d.%m.%Y").date().isoformat()
    except ValueError:
        return None


def _page_number(path: Path) -> int | None:
    match = PAGE_NUMBER_PATTERN.search(path.stem)
    return int(match.group(1)) if match else None


def _analysiere_html_inhalt(html: str, *, dateiname: str, seite: int | None) -> dict[str, Any]:
    """Analysiert HTML aus Datei oder HTTP-Antwort ohne Zwischendatei."""

    if len(html.encode("utf-8")) > MAX_HTML_BYTES:
        raise ValueError(f"HTML-Inhalt ist groesser als {MAX_HTML_BYTES} Bytes: {dateiname}")
    parser = HtmlTreeParser()
    parser.feed(html)
    parser.close()

    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    tiles = [node for node in parser.root.descendants() if "message-short-tile" in node.classes]
    for position, tile in enumerate(tiles, start=1):
        id_match = MESSAGE_ID_PATTERN.fullmatch(tile.attrs.get("id", ""))
        message_id = id_match.group("id") if id_match else None

        heading = _first_descendant(tile, class_name="media-heading")
        raw_title = heading.text() if heading else ""
        title_id_match = TITLE_ID_PATTERN.search(raw_title)
        title_id = title_id_match.group("id") if title_id_match else None
        title = TITLE_ID_PATTERN.sub("", raw_title).strip() or None

        location_node = _first_descendant(tile, class_name="message-detail-position")
        location_label = location_node.attrs.get("aria-label", "") if location_node else ""
        location = location_label.removeprefix("Ort ").strip() or None

        reported_raw = _detail_value(tile, "Gemeldet am")
        reported_at = _parse_date(reported_raw)
        category = _detail_value(tile, "Kategorie")
        status = _detail_value(tile, "Status")
        detail_url = _safe_detail_url(tile)
        has_image = any(node.tag == "img" for node in tile.descendants())

        record_errors: list[str] = []
        if not message_id:
            record_errors.append("Meldungs-ID fehlt oder ist ungueltig")
        if title_id and message_id and title_id != message_id:
            record_errors.append("Meldungs-ID im Titel weicht von der Kachel-ID ab")
        if not title:
            record_errors.append("Beschreibung fehlt")
        if not location:
            record_errors.append("Ort fehlt")
        if reported_raw and not reported_at:
            record_errors.append("Meldedatum hat ein unerwartetes Format")
        elif not reported_raw:
            record_errors.append("Meldedatum fehlt")
        if not category:
            record_errors.append("Kategorie fehlt")
        if not status:
            record_errors.append("Status fehlt")
        if not detail_url:
            record_errors.append("Sicherer Detail-Link fehlt")

        record = {
            "id": message_id,
            "beschreibung": title,
            "beschreibung_gekuerzt": bool(title and "..." in title),
            "ort": location,
            "gemeldet_am": reported_at,
            "kategorie": category,
            "status": status,
            "detail_url": detail_url,
            "hat_bild": has_image,
            "quelle": {"datei": dateiname, "seite": seite, "position": position},
        }
        records.append(record)
        if record_errors:
            errors.append({"id": message_id, "position": position, "fehler": record_errors})

    total_node = next((node for node in parser.root.descendants() if node.attrs.get("id") == "wdw-pager-total-entries"), None)
    reported_total_raw = total_node.attrs.get("data-entries-count") if total_node else None
    reported_total = int(reported_total_raw) if reported_total_raw and reported_total_raw.isdigit() else None

    return {
        "datei": dateiname,
        "seite": seite,
        "anzahl_maengel": len(records),
        "gemeldete_gesamtzahl": reported_total,
        "maengel": records,
        "fehler": errors,
    }


