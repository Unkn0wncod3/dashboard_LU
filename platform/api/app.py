"""Local platform prototype with synthetic reference modules and approved historical data."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from data_mode import DATA_MODE, visible_classification
from modules.catalog import synchronize_catalog
from modules.map_points import synchronize_map_points
from sources.registry import public_source


app = FastAPI(title="Dashboard Ludwigshafen – lokaler Prototyp", docs_url=None, redoc_url=None)
DATABASE_URL = os.environ.get("DATABASE_URL", "")
MIGRATIONS = Path(__file__).parent / "migrations"
MANAGED_ROLES = ("oberbuergermeister", "bereichsleitung", "abteilungsleitung", "mitarbeiter")
ALL_ROLES = ("admin",) + MANAGED_ROLES
CAPABILITIES = ("dashboard_layout", "dashboard_create", "dashboard_edit", "dashboard_rename", "dashboard_assign", "dashboard_delete",
                "department_create", "department_rename", "department_delete", "user_create", "user_department_assign",
                "user_module_assign", "user_profile_edit", "user_password_reset", "user_role_assign", "user_rights_assign", "user_delete")
PERSONAL_CAPABILITIES = {"dashboard_create", "dashboard_edit", "dashboard_rename", "dashboard_assign", "dashboard_delete"}
REFRESH_SOURCE = "legacy-local-import"


@contextmanager
def db():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        yield connection


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"{salt.hex()}:{digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt_hex, _ = stored.split(":", 1)
    return hmac.compare_digest(password_hash(password, bytes.fromhex(salt_hex)), stored)


@app.on_event("startup")
def initialize() -> None:
    with db() as connection:
        with connection.transaction():
            connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            for path in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql")):
                version = int(path.name.split("_", 1)[0])
                if connection.execute("SELECT 1 FROM schema_migrations WHERE version=%s", (version,)).fetchone():
                    continue
                connection.execute(path.read_text(encoding="utf-8"))
                connection.execute("INSERT INTO schema_migrations(version) VALUES (%s)", (version,))
            synchronize_catalog(connection)
            synchronize_map_points(connection)


@app.get("/health")
def health():
    with db() as connection:
        connection.execute("SELECT 1")
    return {"status": "ok"}


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


def same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Anfrageherkunft nicht erlaubt")


@app.post("/api/login")
def login(data: Login, request: Request, response: Response):
    same_origin(request)
    with db() as connection:
        user = connection.execute("SELECT * FROM users WHERE lower(email)=lower(%s) AND active", (data.email,)).fetchone()
        stored_hash = user["password_hash"] if user else "00000000000000000000000000000000:4f0e78d62da82a2779ab8bdcd9c8a9e85c17c1694f12ac68d8aa4ae23ac11d0e"
        if not password_matches(data.password, stored_hash) or not user:
            raise HTTPException(401, "Anmeldung fehlgeschlagen")
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(24)
        connection.execute(
            "INSERT INTO sessions(token_hash,user_id,csrf_token,expires_at) VALUES (%s,%s,%s,%s)",
            (hashlib.sha256(token.encode()).hexdigest(), user["id"], csrf, datetime.now(timezone.utc) + timedelta(hours=8)),
        )
    response.set_cookie("dashboard_session", token, httponly=True, samesite="strict", secure=False, max_age=28800, path="/")
    return {"id": user["id"], "role": user["role"], "can_manage": user["can_manage"], "csrf": csrf}


def current_user(request: Request) -> dict:
    token = request.cookies.get("dashboard_session", "")
    if not token:
        raise HTTPException(401, "Anmeldung erforderlich")
    with db() as connection:
        user = connection.execute(
            """SELECT u.id,u.role,u.scope,u.can_manage,u.display_name,u.email,s.csrf_token FROM sessions s JOIN users u ON u.id=s.user_id
               WHERE s.token_hash=%s AND s.expires_at>now() AND u.active""",
            (hashlib.sha256(token.encode()).hexdigest(),),
        ).fetchone()
    if not user:
        raise HTTPException(401, "Sitzung abgelaufen")
    return user


User = Annotated[dict, Depends(current_user)]


def require_csrf(request: Request, user: dict) -> None:
    same_origin(request)
    if not hmac.compare_digest(request.headers.get("x-csrf-token", ""), user["csrf_token"]):
        raise HTTPException(403, "Ungültiger Sitzungsschutz")


@app.get("/api/me")
def me(user: User):
    with db() as connection:
        capabilities = [name for name in CAPABILITIES if has_capability(connection, user, name)]
    return {"id": user["id"], "display_name": user["display_name"], "email": user["email"], "role": user["role"], "scope": user["scope"], "can_manage": user["can_manage"],
            "capabilities": capabilities, "csrf": user["csrf_token"], "data_mode": DATA_MODE}


@app.post("/api/logout")
def logout(request: Request, response: Response, user: User):
    require_csrf(request, user)
    token = request.cookies.get("dashboard_session", "")
    with db() as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash=%s", (hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie("dashboard_session", path="/")
    return {"status": "ok"}


def module_query(connection, user: dict, view: str | None = None):
    permission_filter = "" if user["role"] == "admin" else f"AND ({module_access_sql()})"
    parameters = (user["scope"],) if user["role"] == "admin" else (user["scope"], user["id"], user["id"])
    rows = connection.execute(
        f"""SELECT m.id,m.group_id,m.title,m.description,m.unit,m.value_type,m.owner,m.source_id,m.classification,
                  m.allowed_views,m.version,v.value,v.source_at,v.synced_at,
                  CASE WHEN v.status='current' AND v.source_at < now() - interval '1 day' THEN 'stale' ELSE v.status END AS status,v.rule
           FROM modules m JOIN module_values v ON v.module_id=m.id
           WHERE m.scope=%s AND m.catalog_visible {permission_filter} ORDER BY m.id""",
        parameters,
    ).fetchall()
    for row in rows:
        row["source"] = public_source(row["source_id"])
    rows = [row for row in rows if visible_classification(row["classification"])]
    if view:
        return [row for row in rows if view in row["allowed_views"]]
    return rows


def module_access_sql() -> str:
    """Personal grants survive department changes; dashboard grants are derived live."""
    return """EXISTS (SELECT 1 FROM user_module_permissions up
                     WHERE up.module_id=m.id AND up.user_id=%s)
              OR EXISTS (SELECT 1 FROM dashboard_blocks b
                JOIN dashboards d ON d.id=b.dashboard_id AND d.scope=m.scope
                JOIN dashboard_departments dd ON dd.dashboard_id=d.id
                LEFT JOIN user_departments ud ON ud.department_id=dd.department_id AND ud.user_id=%s
                WHERE (b.module_id=m.id OR b.group_id=m.group_id)
                  AND (dd.department_id='allgemein' OR ud.user_id IS NOT NULL))"""


def can_read_module(connection, user: dict, module_id: str) -> bool:
    if user["role"] == "admin":
        return True
    return bool(connection.execute(
        f"SELECT 1 FROM modules m WHERE m.id=%s AND m.scope=%s AND ({module_access_sql()})",
        (module_id, user["scope"], user["id"], user["id"]),
    ).fetchone())


def has_capability(connection, user: dict, capability: str) -> bool:
    if user["role"] == "admin":
        return True
    if capability in PERSONAL_CAPABILITIES and connection.execute(
        "SELECT 1 FROM user_capabilities WHERE user_id=%s AND capability=%s", (user["id"], capability)
    ).fetchone():
        return True
    return bool(connection.execute(
        "SELECT 1 FROM role_capabilities WHERE role=%s AND capability=%s AND enabled",
        (user["role"], capability),
    ).fetchone())


def require_capability(connection, user: dict, capability: str) -> None:
    if not has_capability(connection, user, capability):
        raise HTTPException(403, "Berechtigung fehlt")


@app.get("/api/module-groups")
def module_groups(user: User, view: str | None = None, search: str | None = Query(None, max_length=80)):
    if view and view not in {"overview", "department", "map"}:
        raise HTTPException(422, "Unbekannte Ansicht")
    with db() as connection:
        available = module_query(connection, user, view)
        groups = connection.execute(
            "SELECT id,title,description FROM module_groups WHERE scope=%s ORDER BY title",
            (user["scope"],),
        ).fetchall()
    result = []
    needle = (search or "").casefold().strip()
    for group in groups:
        children = [item for item in available if item["group_id"] == group["id"]]
        if not children:
            continue
        if needle and needle not in group["title"].casefold():
            children = [item for item in children if needle in item["title"].casefold()]
            if not children:
                continue
        result.append({**group, "submodules": children})
    return result


@app.get("/api/modules")
def modules(user: User, view: str | None = None):
    if view and view not in {"overview", "department", "map"}:
        raise HTTPException(422, "Unbekannte Ansicht")
    with db() as connection:
        return module_query(connection, user, view)


@app.get("/api/modules/{module_id}")
def module(module_id: str, user: User):
    with db() as connection:
        rows = module_query(connection, user)
    result = next((row for row in rows if row["id"] == module_id), None)
    if not result:
        raise HTTPException(404, "Modul nicht gefunden")
    return result


def allowed_dashboard(row: dict, user: dict) -> bool:
    return row["scope"] == user["scope"]


def dashboard_permission(connection, dashboard_id: str, user: dict) -> bool:
    if user["role"] == "admin":
        return True
    return bool(connection.execute("""SELECT 1 FROM dashboard_departments dd
        WHERE dd.dashboard_id=%s AND (dd.department_id='allgemein' OR EXISTS
        (SELECT 1 FROM user_departments ud WHERE ud.user_id=%s AND ud.department_id=dd.department_id))""",
        (dashboard_id, user["id"])).fetchone())


@app.get("/api/dashboards")
def dashboards(user: User):
    with db() as connection:
        rows = connection.execute(
            "SELECT id,title,view,scope,department_id,version,updated_at FROM dashboards WHERE scope=%s ORDER BY title",
            (user["scope"],),
        ).fetchall()
        available = module_query(connection, user)
        allowed_modules = {module["id"] for module in available}
        allowed_groups = {module["group_id"] for module in available}
        usable_ids = {entry["dashboard_id"] for entry in connection.execute(
            """SELECT b.dashboard_id,b.module_id,b.group_id FROM dashboard_blocks b
               JOIN dashboards d ON d.id=b.dashboard_id"""
        ).fetchall() if entry["module_id"] in allowed_modules or entry["group_id"] in allowed_groups}
        department_links = connection.execute("SELECT dashboard_id,department_id FROM dashboard_departments").fetchall()
        own_departments = {entry["department_id"] for entry in connection.execute("SELECT department_id FROM user_departments WHERE user_id=%s", (user["id"],))}
    return [{**{key: row[key] for key in ("id", "title", "view", "department_id", "version", "updated_at")},
             "department_ids": [link["department_id"] for link in department_links if link["dashboard_id"] == row["id"]]}
            for row in rows if allowed_dashboard(row, user) and row["id"] in usable_ids
            and (user["role"] == "admin" or any(link["dashboard_id"] == row["id"] and link["department_id"] in own_departments | {"allgemein"} for link in department_links))]


def visible_blocks(connection, dashboard_row: dict, user: dict) -> list[dict]:
    available = module_query(connection, user)
    by_id = {item["id"]: item for item in available}
    by_group: dict[str, list[dict]] = {}
    for item in available:
        by_group.setdefault(item["group_id"], []).append(item)
    rows = connection.execute(
        """SELECT id,group_id,module_id,position,width,height FROM dashboard_blocks
           WHERE dashboard_id=%s ORDER BY position,id""",
        (dashboard_row["id"],),
    ).fetchall()
    saved = {(item["block_id"], item["module_id"]): item for item in connection.execute(
        """SELECT l.block_id,l.module_id,l.position,l.width,l.height,l.grid_x,l.grid_y FROM user_dashboard_layout l
           JOIN dashboard_blocks b ON b.id=l.block_id WHERE b.dashboard_id=%s AND l.user_id=%s""",
        (dashboard_row["id"], user["id"]),
    ).fetchall()}
    hidden = {(item["block_id"], item["module_id"]) for item in connection.execute(
        """SELECT h.block_id,h.module_id FROM user_dashboard_hidden h
           JOIN dashboard_blocks b ON b.id=h.block_id
           WHERE b.dashboard_id=%s AND h.user_id=%s""", (dashboard_row["id"], user["id"]),
    ).fetchall()}
    result: list[dict] = []
    for row in rows:
        children = by_group.get(row["group_id"], []) if row["group_id"] else ([by_id[row["module_id"]]] if row["module_id"] in by_id else [])
        for child in children:
            layout = saved.get((row["id"], child["id"]))
            default_width = (2 if child["value_type"] in {"table", "series", "distribution", "schematic", "reports"} else 1) if row["group_id"] else row["width"]
            default_height = (3 if child["value_type"] in {"table", "series", "distribution", "schematic", "reports"} else 2) if row["group_id"] else row["height"]
            result.append({"id": f'{row["id"]}:{child["id"]}', "block_id": row["id"],
                           "group_id": row["group_id"], "module_id": child["id"],
                           "title": child["title"], "submodules": [child],
                           "position": layout["position"] if layout else len(result),
                           "width": layout["width"] if layout else default_width,
                           "height": layout["height"] if layout else default_height,
                           "x": layout["grid_x"] if layout else None,
                           "y": layout["grid_y"] if layout else None,
                           "hidden": (row["id"], child["id"]) in hidden})
    ordered = sorted(result, key=lambda item: (item["position"], item["id"]))
    occupied: set[tuple[int, int]] = set()
    for block in ordered:
        width, height = block["width"], block["height"]
        def fits(x: int, y: int) -> bool:
            return x + width <= 4 and all((column, row) not in occupied
                                          for column in range(x, x + width)
                                          for row in range(y, y + height))
        x, y = block["x"], block["y"]
        if x is None or y is None or not fits(x, y):
            x, y = next((column, row) for row in range(1001) for column in range(4) if fits(column, row))
        block["x"], block["y"] = x, y
        if not block["hidden"]:
            occupied.update((column, row) for column in range(x, x + width) for row in range(y, y + height))
    return ordered


def filtered_maengel_values(connection, from_date: date | None, to_date: date | None) -> dict[str, object]:
    predicates = []
    params: list[date] = []
    if from_date:
        predicates.append("reported_on >= %s")
        params.append(from_date)
    if to_date:
        predicates.append("reported_on <= %s")
        params.append(to_date)
    where = " WHERE " + " AND ".join(predicates) if predicates else ""
    daily = connection.execute(
        "SELECT reported_on AS day,count(*) AS count FROM legacy_reports" + where + " GROUP BY reported_on ORDER BY reported_on", params,
    ).fetchall()
    statuses = {row["status"]: row["count"] for row in connection.execute(
        "SELECT status,count(*) AS count FROM legacy_reports" + where + " GROUP BY status", params,
    ).fetchall()}
    categories = sorted(connection.execute(
        "SELECT category,count(*) AS count FROM legacy_reports" + where + " GROUP BY category", params,
    ).fetchall(), key=lambda row: (-row["count"], row["category"]))
    total = sum(row["count"] for row in daily)
    first, last = (daily[0]["day"], daily[-1]["day"]) if daily else (None, None)
    weekdays = [0] * 7
    for row in daily:
        weekdays[row["day"].weekday()] += row["count"]
    values: dict[str, object] = {
        "total": total, "resolved": statuses.get("Gelöst", 0),
        "active": statuses.get("Offen", 0) + statuses.get("In Bearbeitung", 0),
        "recent": sum(row["count"] for row in daily if last and row["day"] >= last - timedelta(days=6)),
        "top_category": categories[0]["category"] if categories else None,
        "category_count": len(categories),
        "daily_average": round(total / ((last - first).days + 1), 1) if first and last else 0,
        "data_as_of": last.isoformat() if last else None,
        "in_progress": statuses.get("In Bearbeitung", 0), "open": statuses.get("Offen", 0),
        "first_date": first.isoformat() if first else None,
        "summary_consistency": "Zeitraum gefiltert",
        "timeline": [{"label": row["day"].isoformat(), "value": row["count"]} for row in daily],
        "status_distribution": [{"label": key, "value": statuses.get(key, 0)} for key in ("Gelöst", "In Bearbeitung", "Offen")],
        "category_counts": [{"label": row["category"], "value": row["count"]} for row in categories],
        "weekday_counts": [{"label": name, "value": weekdays[index]} for index, name in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"))],
        "reports": {"count": total},
    }
    values.update({"category." + hashlib.sha256(row["category"].encode("utf-8")).hexdigest()[:16]: row["count"]
                   for row in categories})
    return values


@app.get("/api/dashboards/{dashboard_id}")
def dashboard(dashboard_id: str, user: User, from_date: date | None = None, to_date: date | None = None):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "Zeitraum ungültig")
    with db() as connection:
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user) or not dashboard_permission(connection, dashboard_id, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        blocks = visible_blocks(connection, row, user)
        if (from_date or to_date) and any(block["module_id"].startswith("legacy.maengel.") for block in blocks):
            filtered = filtered_maengel_values(connection, from_date, to_date)
            for block in blocks:
                if block["module_id"].startswith("legacy.maengel."):
                    key = block["module_id"].removeprefix("legacy.maengel.")
                    value = filtered[key] if key in filtered else 0 if key.startswith("category.") else block["submodules"][0]["value"]
                    block["submodules"][0] = {**block["submodules"][0], "value": value, "date_filter_applied": key in filtered or key.startswith("category.")}
        selections = connection.execute(
            "SELECT group_id,module_id FROM dashboard_blocks WHERE dashboard_id=%s ORDER BY position,id",
            (dashboard_id,),
        ).fetchall()
        department_ids = [entry["department_id"] for entry in connection.execute("SELECT department_id FROM dashboard_departments WHERE dashboard_id=%s", (dashboard_id,))]
    if not blocks:
        raise HTTPException(404, "Dashboard nicht gefunden")
    return {**{key: row[key] for key in ("id", "title", "view", "department_id", "version", "updated_at")},
            "department_ids": department_ids,
            "blocks": blocks, "selected_items": selections,
            "items": [{"module_id": child["id"], "module": child, "position": block["position"]}
                      for block in blocks for child in block["submodules"]]}


class DashboardItem(BaseModel):
    module_id: str | None = Field(default=None, max_length=120)
    group_id: str | None = Field(default=None, max_length=120)


def validate_blocks(connection, user: dict, items: list[DashboardItem]) -> None:
    allowed = module_query(connection, user)
    modules = {item["id"] for item in allowed}
    groups = {item["group_id"] for item in allowed}
    group_by_module = {item["id"]: item["group_id"] for item in allowed}
    selected = []
    for item in items:
        if bool(item.module_id) == bool(item.group_id):
            raise HTTPException(422, "Genau ein Modul oder Teilmodul auswählen")
        key = ("group", item.group_id) if item.group_id else ("module", item.module_id)
        if key in selected:
            raise HTTPException(422, "Auswahl doppelt")
        selected.append(key)
        if item.module_id and item.module_id not in modules or item.group_id and item.group_id not in groups:
            raise HTTPException(403, "Modul nicht freigegeben")
    selected_groups = {item.group_id for item in items if item.group_id}
    if any(group_by_module.get(item.module_id) in selected_groups for item in items if item.module_id):
        raise HTTPException(422, "Teilmodul bereits durch ganzes Modul ausgewählt")


def block_width(connection, item: DashboardItem) -> int:
    if item.group_id:
        return 2
    row = connection.execute("SELECT value_type FROM modules WHERE id=%s", (item.module_id,)).fetchone()
    return 2 if row and row["value_type"] in {"table", "series", "distribution", "schematic", "reports"} else 1


def block_height(connection, item: DashboardItem) -> int:
    if item.group_id:
        return 2
    row = connection.execute("SELECT value_type FROM modules WHERE id=%s", (item.module_id,)).fetchone()
    return 3 if row and row["value_type"] in {"table", "series", "distribution", "schematic", "reports"} else 2


class DashboardInput(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    view: Literal["overview", "department"]
    items: list[DashboardItem] = Field(min_length=1, max_length=24)
    department_id: str = Field(min_length=1, max_length=80)
    department_ids: list[str] = Field(default_factory=list, max_length=30)


@app.post("/api/dashboards", status_code=201)
def create_dashboard(data: DashboardInput, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_capability(connection, user, "dashboard_create")
    with db() as connection:
        departments = set(data.department_ids or [data.department_id])
        if data.department_id not in departments:
            raise HTTPException(422, "Hauptabteilung muss zugeordnet sein")
        if user["role"] != "admin":
            own = {entry["department_id"] for entry in connection.execute("SELECT department_id FROM user_departments WHERE user_id=%s", (user["id"],))}
            if not departments <= own | {"allgemein"}:
                raise HTTPException(403, "Abteilungsberechtigung fehlt")
        if not departments or len(departments) != len(data.department_ids or [data.department_id]) or any(not connection.execute("SELECT 1 FROM departments WHERE id=%s AND scope=%s", (department_id,user["scope"])).fetchone() for department_id in departments):
            raise HTTPException(404, "Abteilung nicht gefunden")
        validate_blocks(connection, user, data.items)
        dashboard_id = f"user-{secrets.token_hex(8)}"
        connection.execute("INSERT INTO dashboards(id,title,view,owner_id,scope,department_id) VALUES (%s,%s,%s,%s,%s,%s)", (dashboard_id, data.title, data.view, user["id"], user["scope"], data.department_id))
        for department_id in departments:
            connection.execute("INSERT INTO dashboard_departments(dashboard_id,department_id) VALUES (%s,%s)", (dashboard_id, department_id))
        for position, item in enumerate(data.items):
            connection.execute("INSERT INTO dashboard_blocks(dashboard_id,position,group_id,module_id,width,height) VALUES (%s,%s,%s,%s,%s,%s)", (dashboard_id, position, item.group_id, item.module_id, block_width(connection, item), block_height(connection, item)))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.create',%s)", (user["id"], dashboard_id))
    return {"id": dashboard_id}


@app.get("/api/departments")
def departments(user: User):
    visible = {item["id"] for item in dashboards(user)}
    with db() as connection:
        rows = connection.execute("SELECT id,title FROM departments WHERE scope=%s ORDER BY title", (user["scope"],)).fetchall()
        links = connection.execute("SELECT dashboard_id,department_id FROM dashboard_departments").fetchall()
        manage_departments = any(has_capability(connection, user, capability) for capability in ("department_create", "department_rename", "department_delete", "user_department_assign", "dashboard_assign"))
    return [{**row, "dashboard_count": sum(link["department_id"] == row["id"] and (manage_departments or link["dashboard_id"] in visible) for link in links)}
            for row in rows if manage_departments or any(link["department_id"] == row["id"] and link["dashboard_id"] in visible for link in links)]


@app.get("/api/me/departments")
def own_departments(user: User):
    with db() as connection:
        return connection.execute("""SELECT d.id,d.title FROM departments d
            WHERE d.scope=%s AND (%s='admin' OR d.id='allgemein' OR EXISTS
              (SELECT 1 FROM user_departments ud WHERE ud.department_id=d.id AND ud.user_id=%s))
            ORDER BY d.title""", (user["scope"], user["role"], user["id"])).fetchall()


class DepartmentInput(BaseModel):
    title: str = Field(min_length=2, max_length=80)


@app.post("/api/departments", status_code=201)
def create_department(data: DepartmentInput, request: Request, user: User):
    require_csrf(request, user)
    slug = re.sub(r"[^a-z0-9]+", "-", data.title.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("-")
    if not slug:
        raise HTTPException(422, "Name nicht geeignet")
    with db() as connection:
        require_capability(connection, user, "department_create")
        if connection.execute("SELECT 1 FROM departments WHERE id=%s OR title=%s", (slug, data.title)).fetchone():
            raise HTTPException(409, "Abteilung vorhanden")
        connection.execute("INSERT INTO departments(id,title,scope,created_by) VALUES (%s,%s,%s,%s)", (slug, data.title, user["scope"], user["id"]))
        if user["role"] != "admin":
            connection.execute("INSERT INTO user_departments(user_id,department_id) VALUES (%s,%s)", (user["id"], slug))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'department.create',%s)", (user["id"], slug))
    return {"id": slug}


@app.patch("/api/departments/{department_id}")
def rename_department(department_id: str, data: DepartmentInput, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_capability(connection, user, "department_rename")
        if not connection.execute("SELECT 1 FROM departments WHERE id=%s AND scope=%s", (department_id, user["scope"])).fetchone():
            raise HTTPException(404, "Abteilung nicht gefunden")
        if connection.execute("SELECT 1 FROM departments WHERE title=%s AND id<>%s", (data.title, department_id)).fetchone():
            raise HTTPException(409, "Name bereits vergeben")
        connection.execute("UPDATE departments SET title=%s WHERE id=%s", (data.title, department_id))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'department.rename',%s)", (user["id"], department_id))
    return {"status": "ok"}


@app.delete("/api/departments/{department_id}")
def delete_department(department_id: str, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_capability(connection, user, "department_delete")
        if not connection.execute("SELECT 1 FROM departments WHERE id=%s AND scope=%s", (department_id, user["scope"])).fetchone():
            raise HTTPException(404, "Abteilung nicht gefunden")
        if connection.execute("SELECT 1 FROM dashboard_departments WHERE department_id=%s", (department_id,)).fetchone():
            raise HTTPException(409, "Abteilung enthält Dashboards")
        connection.execute("DELETE FROM departments WHERE id=%s", (department_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'department.delete',%s)", (user["id"], department_id))
    return {"status": "ok"}


class DashboardRename(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    department_id: str | None = None
    department_ids: list[str] | None = Field(default=None, max_length=30)


@app.patch("/api/dashboards/{dashboard_id}")
def rename_dashboard(dashboard_id: str, data: DashboardRename, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user) or not dashboard_permission(connection, dashboard_id, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        if data.title != row["title"]:
            require_capability(connection, user, "dashboard_rename")
        if data.department_id is None and data.department_ids is None and data.title == row["title"]:
            return {"status": "ok"}
        if data.department_id is not None or data.department_ids is not None:
            require_capability(connection, user, "dashboard_assign")
        department_id = data.department_id or row["department_id"]
        if not connection.execute("SELECT 1 FROM departments WHERE id=%s AND scope=%s", (department_id, user["scope"])).fetchone():
            raise HTTPException(404, "Abteilung nicht gefunden")
        connection.execute("UPDATE dashboards SET title=%s,department_id=%s,updated_at=now() WHERE id=%s", (data.title, department_id, dashboard_id))
        if data.department_ids is not None:
            if not data.department_ids or len(set(data.department_ids)) != len(data.department_ids):
                raise HTTPException(422, "Abteilungen fehlen oder sind doppelt")
            previous = {entry["department_id"] for entry in connection.execute("SELECT department_id FROM dashboard_departments WHERE dashboard_id=%s", (dashboard_id,))}
            for entry in data.department_ids:
                if not connection.execute("SELECT 1 FROM departments WHERE id=%s AND scope=%s", (entry, user["scope"])).fetchone():
                    raise HTTPException(404, "Abteilung nicht gefunden")
                if entry not in previous:
                    require_own_department(connection, user, entry)
            connection.execute("DELETE FROM dashboard_departments WHERE dashboard_id=%s", (dashboard_id,))
            for entry in data.department_ids:
                connection.execute("INSERT INTO dashboard_departments(dashboard_id,department_id) VALUES (%s,%s)", (dashboard_id, entry))
        elif data.department_id is not None:
            if not connection.execute("SELECT 1 FROM dashboard_departments WHERE dashboard_id=%s AND department_id=%s", (dashboard_id, department_id)).fetchone():
                require_own_department(connection, user, department_id)
            connection.execute("DELETE FROM dashboard_departments WHERE dashboard_id=%s", (dashboard_id,))
            connection.execute("INSERT INTO dashboard_departments(dashboard_id,department_id) VALUES (%s,%s)", (dashboard_id, department_id))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.rename',%s)", (user["id"], dashboard_id))
    return {"status": "ok"}


@app.delete("/api/dashboards/{dashboard_id}")
def delete_dashboard(dashboard_id: str, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_capability(connection, user, "dashboard_delete")
        if not connection.execute("SELECT 1 FROM dashboards WHERE id=%s AND scope=%s", (dashboard_id, user["scope"])).fetchone() or not dashboard_permission(connection, dashboard_id, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        connection.execute("DELETE FROM dashboards WHERE id=%s", (dashboard_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.delete',%s)", (user["id"], dashboard_id))
    return {"status": "ok"}


class LayoutItem(BaseModel):
    block_id: int
    module_id: str = Field(min_length=1, max_length=120)
    position: int = Field(ge=0, le=10_000)
    width: int = Field(ge=1, le=4)
    height: int = Field(ge=1, le=8)
    x: int = Field(ge=0, le=3)
    y: int = Field(ge=0, le=1000)


@app.put("/api/dashboards/{dashboard_id}/layout")
def save_layout(dashboard_id: str, data: list[LayoutItem], request: Request, user: User):
    require_csrf(request, user)
    if len(data) > 500:
        raise HTTPException(422, "Zu viele Teilmodule")
    with db() as connection:
        require_capability(connection, user, "dashboard_layout")
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user) or not dashboard_permission(connection, dashboard_id, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        blocks = visible_blocks(connection, row, user)
        allowed = {(block["block_id"], block["module_id"]) for block in blocks}
        if len(data) != len(allowed) or {(item.block_id, item.module_id) for item in data} != allowed or len({item.position for item in data}) != len(data):
            raise HTTPException(422, "Layout passt nicht zum Dashboard")
        hidden = {(block["block_id"], block["module_id"]) for block in blocks if block["hidden"]}
        occupied: set[tuple[int, int]] = set()
        for item in data:
            if item.x + item.width > 4:
                raise HTTPException(422, "Feld ragt aus dem Raster")
            if (item.block_id, item.module_id) in hidden:
                continue
            cells = {(x, y) for x in range(item.x, item.x + item.width)
                     for y in range(item.y, item.y + item.height)}
            if cells & occupied:
                raise HTTPException(422, "Felder dürfen sich nicht überlappen")
            occupied.update(cells)
        for item in data:
            connection.execute("""INSERT INTO user_dashboard_layout(user_id,block_id,module_id,position,width,height,grid_x,grid_y)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(user_id,block_id,module_id) DO UPDATE SET position=EXCLUDED.position,width=EXCLUDED.width,
                   height=EXCLUDED.height,grid_x=EXCLUDED.grid_x,grid_y=EXCLUDED.grid_y""",
               (user["id"], item.block_id, item.module_id, item.position, item.width, item.height, item.x, item.y))
    return {"status": "ok"}


class PersonalVisibilityInput(BaseModel):
    block_id: int
    module_id: str = Field(min_length=1, max_length=120)
    hidden: bool


@app.put("/api/dashboards/{dashboard_id}/personal-visibility")
def set_personal_visibility(dashboard_id: str, data: PersonalVisibilityInput, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user) or not dashboard_permission(connection, dashboard_id, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        if (data.block_id, data.module_id) not in {
            (block["block_id"], block["module_id"]) for block in visible_blocks(connection, row, user)
        }:
            raise HTTPException(404, "Feld nicht gefunden")
        if data.hidden:
            connection.execute("""INSERT INTO user_dashboard_hidden(user_id,block_id,module_id)
               VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""", (user["id"], data.block_id, data.module_id))
        else:
            connection.execute("""DELETE FROM user_dashboard_hidden WHERE user_id=%s AND block_id=%s AND module_id=%s""",
                               (user["id"], data.block_id, data.module_id))
    return {"status": "ok"}


@app.put("/api/dashboards/{dashboard_id}/blocks")
def replace_blocks(dashboard_id: str, data: list[DashboardItem], request: Request, user: User):
    require_csrf(request, user)
    if not 1 <= len(data) <= 24:
        raise HTTPException(422, "1 bis 24 Elemente erforderlich")
    with db() as connection:
        require_capability(connection, user, "dashboard_edit")
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user) or not dashboard_permission(connection, dashboard_id, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        validate_blocks(connection, user, data)
        connection.execute("DELETE FROM dashboard_blocks WHERE dashboard_id=%s", (dashboard_id,))
        for position, item in enumerate(data):
            connection.execute("INSERT INTO dashboard_blocks(dashboard_id,position,group_id,module_id,width,height) VALUES (%s,%s,%s,%s,%s,%s)", (dashboard_id, position, item.group_id, item.module_id, block_width(connection, item), block_height(connection, item)))
        connection.execute("UPDATE dashboards SET updated_at=now() WHERE id=%s", (dashboard_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.blocks_set',%s)", (user["id"], dashboard_id))
    return {"status": "ok"}


@app.get("/api/map")
def map_objects(user: User, west: float, south: float, east: float, north: float,
                module_ids: list[str] | None = Query(None)):
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90 and east-west <= 2 and north-south <= 2):
        raise HTTPException(422, "Ungültiger Kartenausschnitt")
    if module_ids is not None and (not 1 <= len(module_ids) <= 30 or any(not item or len(item) > 120 for item in module_ids)):
        raise HTTPException(422, "Ungültige Kartenauswahl")
    with db() as connection:
        mode_filter = "AND NOT o.synthetic" if DATA_MODE == "real" else ("AND o.synthetic" if DATA_MODE == "synthetic" else "")
        permission_filter = "" if user["role"] == "admin" else f"AND ({module_access_sql()})"
        module_filter = "AND o.module_id = ANY(%s)" if module_ids is not None else ""
        parameters = [user["scope"]] + ([] if user["role"] == "admin" else [user["id"], user["id"]])
        if module_ids is not None:
            parameters.append(module_ids)
        parameters.extend((west, east, south, north))
        return connection.execute(
            f"""SELECT o.id,o.label,o.longitude,o.latitude,o.detail,o.synthetic,o.category,o.status,
                      o.source_id,o.source_at,o.module_id,o.icon_key,m.title AS module_title,m.group_id FROM map_objects o
               JOIN modules m ON m.id=o.module_id
               WHERE m.scope=%s AND m.catalog_visible AND 'map'=ANY(m.allowed_views) {permission_filter} {module_filter} {mode_filter}
               AND o.longitude BETWEEN %s AND %s AND o.latitude BETWEEN %s AND %s
               ORDER BY o.id LIMIT 200""",
            parameters,
        ).fetchall()


def require_module(connection, user: dict, module_id: str) -> None:
    if user["role"] == "admin":
        allowed = connection.execute("SELECT classification FROM modules WHERE id=%s AND scope=%s", (module_id, user["scope"])).fetchone()
    else:
        allowed = connection.execute(
            f"""SELECT m.classification FROM modules m WHERE m.id=%s AND m.scope=%s AND ({module_access_sql()})""",
            (module_id, user["scope"], user["id"], user["id"]),
        ).fetchone()
    if not allowed or not visible_classification(allowed["classification"]):
        raise HTTPException(403, "Keine Berechtigung für dieses Modul")


@app.get("/api/legacy/source")
def legacy_source(user: User):
    with db() as connection:
        require_module(connection, user, "legacy.maengel.total")
        row = connection.execute(
            """SELECT source_created_at,imported_at,row_count,portal_reported_count,
                      source_claimed_complete,quality_note FROM legacy_import_status WHERE id='maengelmelder'"""
        ).fetchone()
    return row or {"status": "empty"}


@app.get("/api/admin/sources/maengelmelder/refresh")
def maengel_refresh_status(user: User):
    if user["role"] != "admin":
        raise HTTPException(403, "Nur Admin")
    with db() as connection:
        run = connection.execute(
            """SELECT state,requested_at,finished_at,summary,message FROM source_refresh_runs
               WHERE source_id='legacy-local-import'"""
        ).fetchone()
        schedule = connection.execute(
            """SELECT enabled,interval_minutes,next_run_at,updated_at
               FROM source_refresh_schedule WHERE source_id=%s""", (REFRESH_SOURCE,),
        ).fetchone()
    available = os.environ.get("MAENGELMELDER_WEB_CRAWL_ENABLED") == "1"
    return {"available": available,
            "reason": "Mängelmelder-Webcrawler ist deaktiviert" if not available else "",
            "run": run, "schedule": schedule}


@app.post("/api/admin/sources/maengelmelder/refresh", status_code=202)
def start_maengel_refresh(request: Request, user: User):
    require_csrf(request, user)
    if user["role"] != "admin":
        raise HTTPException(403, "Nur Admin")
    if os.environ.get("MAENGELMELDER_WEB_CRAWL_ENABLED") != "1":
        raise HTTPException(409, "Mängelmelder-Webcrawler ist deaktiviert")
    with db() as connection:
        started = connection.execute(
            """INSERT INTO source_refresh_runs(source_id,state,requested_by)
               VALUES ('legacy-local-import','queued',%s)
               ON CONFLICT(source_id) DO UPDATE SET state='queued',requested_by=EXCLUDED.requested_by,
                 requested_at=now(),finished_at=NULL,summary=NULL,message=''
               WHERE source_refresh_runs.state NOT IN ('queued','running')
               RETURNING source_id""",
            (user["id"],),
        ).fetchone()
        if not started:
            raise HTTPException(409, "Abgleich läuft bereits")
        connection.execute(
            "INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'source.refresh_requested','legacy-local-import')",
            (user["id"],),
        )
    return {"status": "queued"}


@app.get("/api/legacy/reports")
def legacy_reports(
    user: User, page: int = Query(1, ge=1, le=10_000), page_size: int = Query(25, ge=1, le=100),
    status: Literal["Gelöst", "In Bearbeitung", "Offen"] | None = None,
    category: str | None = Query(None, max_length=200),
    search: str | None = Query(None, max_length=80),
    from_date: date | None = None, to_date: date | None = None,
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "Zeitraum ungültig")
    predicates = []
    params: list[object] = []
    if status:
        predicates.append("status=%s")
        params.append(status)
    if category:
        predicates.append("category=%s")
        params.append(category)
    if search:
        predicates.append("(description ILIKE %s OR location ILIKE %s)")
        term = "%" + search.replace("%", "\\%").replace("_", "\\_") + "%"
        params.extend((term, term))
    if from_date:
        predicates.append("reported_on >= %s")
        params.append(from_date)
    if to_date:
        predicates.append("reported_on <= %s")
        params.append(to_date)
    where = " WHERE " + " AND ".join(predicates) if predicates else ""
    with db() as connection:
        require_module(connection, user, "legacy.maengel.reports")
        total = connection.execute("SELECT count(*) AS count FROM legacy_reports" + where, params).fetchone()["count"]
        rows = connection.execute(
            """SELECT id,description,location,reported_on,category,status,detail_url,source_at
               FROM legacy_reports""" + where + " ORDER BY reported_on DESC,id DESC LIMIT %s OFFSET %s",
            params + [page_size, (page - 1) * page_size],
        ).fetchall()
    return {"total": total, "page": page, "page_size": page_size, "rows": rows}


@app.get("/api/legacy/categories/{category}/summary")
def legacy_category_summary(category: str, user: User):
    if not category or len(category) > 200:
        raise HTTPException(422, "Ungültige Kategorie")
    with db() as connection:
        require_module(connection, user, "legacy.maengel.reports")
        counts = connection.execute(
            "SELECT status,count(*) AS count FROM legacy_reports WHERE category=%s GROUP BY status",
            (category,),
        ).fetchall()
        timeline = connection.execute(
            """SELECT reported_on AS day,count(*) AS count FROM legacy_reports
               WHERE category=%s GROUP BY reported_on ORDER BY reported_on""",
            (category,),
        ).fetchall()
    if not timeline:
        raise HTTPException(404, "Kategorie nicht gefunden")
    totals = {row["status"]: row["count"] for row in counts}
    module_id = "legacy.maengel.category." + hashlib.sha256(category.encode("utf-8")).hexdigest()[:16]
    return {"category": category, "module_id": module_id, "total": sum(totals.values()), "statuses": totals,
            "timeline": [{"label": row["day"].isoformat(), "value": row["count"]} for row in timeline]}


class NewUser(BaseModel):
    role: Literal["admin", "oberbuergermeister", "bereichsleitung", "abteilungsleitung", "mitarbeiter"]
    password: str = Field(min_length=12, max_length=200)
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    display_name: str = Field(min_length=1, max_length=100)

class UserRoleInput(BaseModel):
    role: Literal["admin", "oberbuergermeister", "bereichsleitung", "abteilungsleitung", "mitarbeiter"]


class ModulePermissionInput(BaseModel):
    can_read: bool


ManagedRole = Literal["oberbuergermeister", "bereichsleitung", "abteilungsleitung", "mitarbeiter"]


def require_admin(user: dict) -> None:
    if user["role"] != "admin":
        raise HTTPException(403, "Nur Admin-Konten dürfen Berechtigungen verwalten")


USER_MANAGEMENT_CAPABILITIES = ("user_create", "user_department_assign", "user_module_assign", "user_profile_edit",
                                "user_password_reset", "user_role_assign", "user_rights_assign", "user_delete")


def role_rank(connection, role: str) -> int:
    if role == "admin":
        return 100
    row = connection.execute("SELECT rank FROM role_hierarchy WHERE role=%s", (role,)).fetchone()
    return row["rank"] if row else 0


def require_lower_role(connection, actor: dict, target_role: str) -> None:
    if role_rank(connection, target_role) >= role_rank(connection, actor["role"]):
        raise HTTPException(403, "Nur niedrigere Rollen dürfen verwaltet werden")


def require_user_action(connection, actor: dict, capability: str, user_id: str) -> dict:
    require_capability(connection, actor, capability)
    target = connection.execute("SELECT id,role,scope FROM users WHERE id=%s AND active", (user_id,)).fetchone()
    if not target or target["scope"] != actor["scope"]:
        raise HTTPException(404, "Konto nicht gefunden")
    if actor["role"] != "admin":
        require_lower_role(connection, actor, target["role"])
    return target


def require_own_department(connection, actor: dict, department_id: str) -> None:
    if actor["role"] != "admin" and department_id != "allgemein" and not connection.execute(
        "SELECT 1 FROM user_departments WHERE user_id=%s AND department_id=%s", (actor["id"], department_id)
    ).fetchone():
        raise HTTPException(403, "Nur eigene Abteilungen dürfen freigegeben werden")


def require_delegable_role(connection, actor: dict, role: str) -> None:
    if actor["role"] == "admin":
        return
    require_lower_role(connection, actor, role)
    granted = connection.execute("SELECT capability FROM role_capabilities WHERE role=%s AND enabled", (role,)).fetchall()
    if any(not has_capability(connection, actor, item["capability"]) for item in granted):
        raise HTTPException(403, "Die Zielrolle enthält Rechte, die Sie selbst nicht besitzen")


@app.get("/api/roles")
def available_roles(user: User):
    with db() as connection:
        own_rank = role_rank(connection, user["role"])
        return {"roles": [row for row in connection.execute("SELECT role,rank FROM role_hierarchy ORDER BY rank DESC") if row["rank"] < own_rank],
                "can_create": has_capability(connection, user, "user_create")}


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=12, max_length=200)


@app.get("/api/admin/users")
def list_users(user: User):
    with db() as connection:
        if not any(has_capability(connection, user, cap) for cap in USER_MANAGEMENT_CAPABILITIES):
            raise HTTPException(403, "Benutzerverwaltung nicht erlaubt")
        rank = role_rank(connection, user["role"])
        return connection.execute(
            """SELECT u.id,u.email,u.display_name,u.role,u.scope,u.can_manage,u.active
               FROM users u LEFT JOIN role_hierarchy h ON h.role=u.role
               WHERE u.scope=%s AND u.active AND (%s='admin' OR h.rank<%s) ORDER BY u.id""",
            (user["scope"], user["role"], rank),
        ).fetchall()


@app.post("/api/admin/users", status_code=201)
def create_user(data: NewUser, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_capability(connection, user, "user_create")
        require_delegable_role(connection, user, data.role)
        if connection.execute("SELECT 1 FROM users WHERE lower(email)=lower(%s)", (data.email,)).fetchone():
            raise HTTPException(409, "E-Mail bereits vergeben")
        user_id = f"user-{secrets.token_hex(12)}"
        connection.execute(
            "INSERT INTO users(id,password_hash,role,scope,can_manage,email,display_name) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (user_id, password_hash(data.password), data.role, user["scope"], data.role == "admin", data.email, data.display_name),
        )
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.create',%s)", (user["id"], user_id))
    return {"id": user_id}


class UserProfileInput(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    display_name: str = Field(min_length=1, max_length=100)


@app.patch("/api/admin/users/{user_id}/profile")
def update_user_profile(user_id: str, data: UserProfileInput, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_user_action(connection, user, "user_profile_edit", user_id)
        if not connection.execute("SELECT 1 FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone():
            raise HTTPException(404, "Konto nicht gefunden")
        if connection.execute("SELECT 1 FROM users WHERE lower(email)=lower(%s) AND id<>%s", (data.email, user_id)).fetchone():
            raise HTTPException(409, "E-Mail bereits vergeben")
        connection.execute("UPDATE users SET email=%s,display_name=%s WHERE id=%s", (data.email, data.display_name, user_id))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.profile_set',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.get("/api/admin/users/{user_id}/departments")
def get_user_departments(user_id: str, user: User):
    with db() as connection:
        require_user_action(connection, user, "user_department_assign", user_id)
        if not connection.execute("SELECT 1 FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone():
            raise HTTPException(404, "Konto nicht gefunden")
        return connection.execute("SELECT department_id FROM user_departments WHERE user_id=%s ORDER BY department_id", (user_id,)).fetchall()


class DepartmentAssignments(BaseModel):
    department_ids: list[str] = Field(max_length=100)


@app.put("/api/admin/users/{user_id}/departments")
def set_user_departments(user_id: str, data: DepartmentAssignments, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_user_action(connection, user, "user_department_assign", user_id)
        if not connection.execute("SELECT 1 FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone():
            raise HTTPException(404, "Konto nicht gefunden")
        if len(set(data.department_ids)) != len(data.department_ids):
            raise HTTPException(422, "Abteilung doppelt")
        previous = {entry["department_id"] for entry in connection.execute("SELECT department_id FROM user_departments WHERE user_id=%s", (user_id,))}
        for department_id in data.department_ids:
            if not connection.execute("SELECT 1 FROM departments WHERE id=%s AND scope=%s", (department_id, user["scope"])).fetchone():
                raise HTTPException(404, "Abteilung nicht gefunden")
            if department_id not in previous:
                require_own_department(connection, user, department_id)
        connection.execute("DELETE FROM user_departments WHERE user_id=%s", (user_id,))
        for department_id in data.department_ids:
            connection.execute("INSERT INTO user_departments(user_id,department_id) VALUES (%s,%s)", (user_id, department_id))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.departments_set',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.get("/api/admin/users/{user_id}/capabilities")
def get_user_capabilities(user_id: str, user: User):
    with db() as connection:
        require_user_action(connection, user, "user_rights_assign", user_id)
        if not connection.execute("SELECT 1 FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone():
            raise HTTPException(404, "Konto nicht gefunden")
        return connection.execute("SELECT capability FROM user_capabilities WHERE user_id=%s ORDER BY capability", (user_id,)).fetchall()


class CapabilityAssignments(BaseModel):
    capabilities: list[str] = Field(max_length=10)


@app.put("/api/admin/users/{user_id}/capabilities")
def set_user_capabilities(user_id: str, data: CapabilityAssignments, request: Request, user: User):
    require_csrf(request, user)
    if len(set(data.capabilities)) != len(data.capabilities) or not set(data.capabilities) <= PERSONAL_CAPABILITIES:
        raise HTTPException(422, "Unbekannte Berechtigung")
    with db() as connection:
        require_user_action(connection, user, "user_rights_assign", user_id)
        if not connection.execute("SELECT 1 FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone():
            raise HTTPException(404, "Konto nicht gefunden")
        previous = {entry["capability"] for entry in connection.execute("SELECT capability FROM user_capabilities WHERE user_id=%s", (user_id,))}
        connection.execute("DELETE FROM user_capabilities WHERE user_id=%s", (user_id,))
        for capability in data.capabilities:
            if capability not in previous and not has_capability(connection, user, capability):
                raise HTTPException(403, "Nur eigene Rechte dürfen weitergegeben werden")
            connection.execute("INSERT INTO user_capabilities(user_id,capability) VALUES (%s,%s)", (user_id, capability))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.capabilities_set',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.post("/api/admin/users/{user_id}/password")
def reset_user_password(user_id: str, data: PasswordReset, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_user_action(connection, user, "user_password_reset", user_id)
        target = connection.execute("SELECT id,scope FROM users WHERE id=%s AND active", (user_id,)).fetchone()
        if not target or target["scope"] != user["scope"]:
            raise HTTPException(404, "Konto nicht gefunden")
        connection.execute("UPDATE users SET password_hash=%s WHERE id=%s", (password_hash(data.new_password), user_id))
        connection.execute("DELETE FROM sessions WHERE user_id=%s", (user_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.password_reset',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.post("/api/me/password")
def change_own_password(data: PasswordChange, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        stored = connection.execute("SELECT password_hash FROM users WHERE id=%s", (user["id"],)).fetchone()
        if not stored or not password_matches(data.current_password, stored["password_hash"]):
            raise HTTPException(403, "Bisheriges Passwort falsch")
        connection.execute("UPDATE users SET password_hash=%s WHERE id=%s", (password_hash(data.new_password), user["id"]))
        connection.execute("DELETE FROM sessions WHERE user_id=%s", (user["id"],))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.password_change',%s)", (user["id"], user["id"]))
    return {"status": "ok"}


@app.patch("/api/admin/users/{user_id}/role")
def change_user_role(user_id: str, data: UserRoleInput, request: Request, user: User):
    require_csrf(request, user)
    if user_id == user["id"]:
        raise HTTPException(403, "Eigene Admin-Rolle kann hier nicht geändert werden")
    with db() as connection:
        require_user_action(connection, user, "user_role_assign", user_id)
        require_delegable_role(connection, user, data.role)
        target = connection.execute("SELECT id FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone()
        if not target:
            raise HTTPException(404, "Konto nicht gefunden")
        connection.execute(
            "UPDATE users SET role=%s,can_manage=%s WHERE id=%s",
            (data.role, data.role == "admin", user_id),
        )
        connection.execute("DELETE FROM sessions WHERE user_id=%s", (user_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.role_change',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.delete("/api/admin/users/{user_id}")
def delete_user(user_id: str, request: Request, user: User):
    require_csrf(request, user)
    if user_id == user["id"]:
        raise HTTPException(403, "Eigenes Konto kann nicht gelöscht werden")
    with db() as connection:
        require_user_action(connection, user, "user_delete", user_id)
        target = connection.execute("SELECT id FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone()
        if not target:
            raise HTTPException(404, "Konto nicht gefunden")
        connection.execute("UPDATE dashboards SET owner_id=%s WHERE owner_id=%s", (user["id"], user_id))
        connection.execute("DELETE FROM sessions WHERE user_id=%s", (user_id,))
        connection.execute("DELETE FROM users WHERE id=%s", (user_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.delete',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.get("/api/user-management/modules")
def manageable_modules(user: User):
    with db() as connection:
        require_capability(connection, user, "user_module_assign")
        return {"groups": connection.execute("SELECT id,title FROM module_groups WHERE scope=%s ORDER BY title", (user["scope"],)).fetchall(),
                "modules": connection.execute("SELECT id,group_id,title FROM modules WHERE scope=%s AND catalog_visible ORDER BY title,id", (user["scope"],)).fetchall()}


@app.get("/api/role-management")
def role_management(user: User):
    require_admin(user)
    with db() as connection:
        return {"roles": connection.execute("SELECT role,rank FROM role_hierarchy ORDER BY rank DESC").fetchall(),
                "capabilities": connection.execute("SELECT role,capability,enabled FROM role_capabilities ORDER BY role,capability").fetchall()}


class RoleRankInput(BaseModel):
    rank: int = Field(ge=1, le=99)


@app.put("/api/role-management/{role}/rank")
def set_role_rank(role: ManagedRole, data: RoleRankInput, request: Request, user: User):
    require_csrf(request, user)
    require_admin(user)
    with db() as connection:
        if connection.execute("SELECT 1 FROM role_hierarchy WHERE rank=%s AND role<>%s", (data.rank, role)).fetchone():
            raise HTTPException(409, "Rang bereits vergeben")
        connection.execute("UPDATE role_hierarchy SET rank=%s WHERE role=%s", (data.rank, role))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'role.rank_set',%s)", (user["id"], role))
    return {"status": "ok"}


class CapabilityInput(BaseModel):
    enabled: bool


@app.put("/api/admin/roles/{role}/capabilities/{capability}")
def set_capability(role: ManagedRole, capability: str, data: CapabilityInput, request: Request, user: User):
    require_csrf(request, user)
    require_admin(user)
    if capability not in CAPABILITIES:
        raise HTTPException(404, "Berechtigung nicht gefunden")
    with db() as connection:
        connection.execute("""INSERT INTO role_capabilities(role,capability,enabled) VALUES (%s,%s,%s)
           ON CONFLICT(role,capability) DO UPDATE SET enabled=EXCLUDED.enabled""", (role, capability, data.enabled))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'role.capability_set',%s)", (user["id"], f"{role}:{capability}"))
    return {"status": "ok"}


@app.get("/api/admin/users/{user_id}/modules")
def user_modules(user_id: str, user: User):
    with db() as connection:
        require_user_action(connection, user, "user_module_assign", user_id)
        if not connection.execute("SELECT 1 FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone():
            raise HTTPException(404, "Konto nicht gefunden")
        return connection.execute("SELECT module_id FROM user_module_permissions WHERE user_id=%s ORDER BY module_id", (user_id,)).fetchall()


@app.get("/api/admin/users/{user_id}/module-access")
def user_module_access(user_id: str, user: User):
    with db() as connection:
        require_user_action(connection, user, "user_module_assign", user_id)
        return connection.execute("""SELECT DISTINCT m.id AS module_id
            FROM modules m JOIN dashboard_blocks b ON b.module_id=m.id OR b.group_id=m.group_id
            JOIN dashboards d ON d.id=b.dashboard_id AND d.scope=m.scope
            JOIN dashboard_departments dd ON dd.dashboard_id=d.id
            LEFT JOIN user_departments ud ON ud.department_id=dd.department_id AND ud.user_id=%s
            WHERE m.scope=%s AND m.catalog_visible AND (dd.department_id='allgemein' OR ud.user_id IS NOT NULL)
            ORDER BY m.id""", (user_id, user["scope"])).fetchall()


@app.put("/api/admin/users/{user_id}/modules/{module_id}")
def set_user_module(user_id: str, module_id: str, data: ModulePermissionInput, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_user_action(connection, user, "user_module_assign", user_id)
        target = connection.execute("SELECT role FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone()
        module = connection.execute("SELECT allowed_views FROM modules WHERE id=%s AND scope=%s AND catalog_visible", (module_id, user["scope"])).fetchone()
        if not target or not module:
            raise HTTPException(404, "Konto oder Modul nicht gefunden")
        if data.can_read:
            if not can_read_module(connection, user, module_id):
                raise HTTPException(403, "Nur selbst lesbare Teilmodule dürfen freigegeben werden")
            connection.execute("INSERT INTO user_module_permissions(user_id,module_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (user_id,module_id))
        else:
            connection.execute("DELETE FROM user_module_permissions WHERE user_id=%s AND module_id=%s", (user_id,module_id))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.module_set',%s)", (user["id"], f"{user_id}:{module_id}"))
    return {"status": "ok"}


@app.put("/api/admin/users/{user_id}/groups/{group_id}")
def set_user_group(user_id: str, group_id: str, data: ModulePermissionInput, request: Request, user: User):
    require_csrf(request, user)
    with db() as connection:
        require_user_action(connection, user, "user_module_assign", user_id)
        target = connection.execute("SELECT role FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone()
        group = connection.execute("SELECT 1 FROM module_groups WHERE id=%s AND scope=%s", (group_id, user["scope"])).fetchone()
        if not target or not group:
            raise HTTPException(404, "Konto oder Modul nicht gefunden")
        children = connection.execute("SELECT id,allowed_views FROM modules WHERE group_id=%s AND scope=%s AND catalog_visible", (group_id,user["scope"])).fetchall()
        if not children:
            raise HTTPException(404, "Modul ohne Teilmodule")
        for item in children:
            if data.can_read:
                if not can_read_module(connection, user, item["id"]):
                    raise HTTPException(403, "Nur selbst lesbare Teilmodule dürfen freigegeben werden")
                connection.execute("INSERT INTO user_module_permissions(user_id,module_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (user_id,item["id"]))
            else:
                connection.execute("DELETE FROM user_module_permissions WHERE user_id=%s AND module_id=%s", (user_id,item["id"]))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.group_set',%s)", (user["id"], f"{user_id}:{group_id}"))
    return {"status": "ok", "count": len(children)}
