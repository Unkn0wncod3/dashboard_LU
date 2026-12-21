"""Register and synchronize code-defined modules without overwriting values."""
from __future__ import annotations

from psycopg.types.json import Jsonb
from sources.registry import SOURCES

from .definitions import Module, Submodule, validate_catalog
from .map_points import load_points
from . import (lichtsignalanlagen, maengelmelder, markierung, parkscheinautomaten,
               stadtkarte, strassenbeleuchtung, verkehrsmanagement)


SYNTHETIC_SOURCE_AT = "2026-11-23 08:00:00+01"
MODULES = (
    maengelmelder.MODULE,
    markierung.MODULE,
    verkehrsmanagement.MODULE,
    strassenbeleuchtung.MODULE,
    parkscheinautomaten.MODULE,
    lichtsignalanlagen.MODULE,
    stadtkarte.MODULE,
)
validate_catalog(MODULES)
for group in MODULES:
    for submodule in group.submodules:
        if submodule.source_id not in SOURCES:
            raise ValueError(f"Quelle für Teilmodul {submodule.id} nicht dokumentiert: {submodule.source_id}")


def catalog() -> tuple[Module, ...]:
    return MODULES


def synchronize_catalog(connection) -> None:
    """Upsert definitions without changing imported values or configured rights."""
    existing_sources = {row["id"]: row["source_id"] for row in connection.execute(
        "SELECT id,source_id FROM modules"
    ).fetchall()}
    point_source_at, _ = load_points()
    for group in MODULES:
        connection.execute(
            """INSERT INTO module_groups(id,title,description,scope) VALUES (%s,%s,%s,'demo')
               ON CONFLICT(id) DO UPDATE SET title=EXCLUDED.title,description=EXCLUDED.description""",
            (group.id, group.title, group.description),
        )
        for child in group.submodules:
            connection.execute(
                """INSERT INTO modules(id,title,description,unit,value_type,scope,classification,owner,
                                       source_id,allowed_views,group_id)
                   VALUES (%s,%s,%s,%s,%s,'demo',%s,'Projektprototyp',%s,%s,%s)
                   ON CONFLICT(id) DO UPDATE SET title=EXCLUDED.title,description=EXCLUDED.description,
                   unit=EXCLUDED.unit,value_type=EXCLUDED.value_type,classification=EXCLUDED.classification,
                   source_id=EXCLUDED.source_id,allowed_views=EXCLUDED.allowed_views,group_id=EXCLUDED.group_id""",
                (child.id, child.title, child.description, child.unit, child.value_type,
                 child.classification, child.source_id, list(child.allowed_views), group.id),
            )
            connection.execute(
                """INSERT INTO module_values(module_id,value,source_at,synced_at,status,rule)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(module_id) DO NOTHING""",
                (child.id, Jsonb(child.value),
                 point_source_at if child.id.endswith(".map_standorte") else SYNTHETIC_SOURCE_AT if child.value is not None else None,
                 point_source_at if child.id.endswith(".map_standorte") else SYNTHETIC_SOURCE_AT if child.value is not None else None,
                 "stale" if child.value is not None else "empty", child.rule),
            )
            if child.id in existing_sources and existing_sources[child.id] != child.source_id:
                connection.execute(
                    """UPDATE module_values SET value='null'::jsonb,source_at=NULL,synced_at=NULL,
                       status='empty',rule='Quellenzuordnung geändert; neuer Import erforderlich'
                       WHERE module_id=%s""",
                    (child.id,),
                )
