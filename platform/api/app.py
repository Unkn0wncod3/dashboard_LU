"""Local platform prototype with synthetic reference modules and approved historical data."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


app = FastAPI(title="Dashboard Ludwigshafen – lokaler Prototyp", docs_url=None, redoc_url=None)
DATABASE_URL = os.environ.get("DATABASE_URL", "")
MIGRATIONS = Path(__file__).parent / "migrations"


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


@app.get("/health")
def health():
    with db() as connection:
        connection.execute("SELECT 1")
    return {"status": "ok"}


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


def same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Anfrageherkunft nicht erlaubt")


@app.post("/api/login")
def login(data: Login, request: Request, response: Response):
    same_origin(request)
    with db() as connection:
        user = connection.execute("SELECT * FROM users WHERE id=%s AND active", (data.username,)).fetchone()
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
            """SELECT u.id,u.role,u.scope,u.can_manage,s.csrf_token FROM sessions s JOIN users u ON u.id=s.user_id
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
    return {"id": user["id"], "role": user["role"], "scope": user["scope"], "can_manage": user["can_manage"], "csrf": user["csrf_token"]}


@app.post("/api/logout")
def logout(request: Request, response: Response, user: User):
    require_csrf(request, user)
    token = request.cookies.get("dashboard_session", "")
    with db() as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash=%s", (hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie("dashboard_session", path="/")
    return {"status": "ok"}


def module_query(connection, user: dict, view: str | None = None):
    rows = connection.execute(
        """SELECT m.id,m.title,m.description,m.unit,m.value_type,m.owner,m.source_id,m.classification,
                  m.allowed_views,m.version,v.value,v.source_at,v.synced_at,
                  CASE WHEN v.status='current' AND v.source_at < now() - interval '1 day' THEN 'stale' ELSE v.status END AS status,v.rule
           FROM modules m JOIN grants g ON g.module_id=m.id AND g.user_id=%s AND g.can_read
           JOIN module_values v ON v.module_id=m.id WHERE m.scope=%s ORDER BY m.id""",
        (user["id"], user["scope"]),
    ).fetchall()
    if view:
        return [row for row in rows if view in row["allowed_views"]]
    return rows


@app.get("/api/modules")
def modules(user: User, view: str | None = None):
    if view and view not in {"overview", "department", "map", "wallboard"}:
        raise HTTPException(422, "Unbekannte Ansicht")
    if user["role"] == "wallboard" and view != "wallboard":
        raise HTTPException(403, "Ansicht nicht freigegeben")
    if user["role"] != "wallboard" and view == "wallboard":
        raise HTTPException(403, "Ansicht nicht freigegeben")
    with db() as connection:
        return module_query(connection, user, view)


@app.get("/api/modules/{module_id}")
def module(module_id: str, user: User):
    with db() as connection:
        rows = module_query(connection, user, "wallboard" if user["role"] == "wallboard" else None)
    result = next((row for row in rows if row["id"] == module_id), None)
    if not result:
        raise HTTPException(404, "Modul nicht gefunden")
    return result


def allowed_dashboard(row: dict, user: dict) -> bool:
    return row["scope"] == user["scope"] and ((row["view"] == "wallboard") == (user["role"] == "wallboard"))


@app.get("/api/dashboards")
def dashboards(user: User):
    with db() as connection:
        rows = connection.execute(
            """SELECT d.id,d.title,d.view,d.scope,d.version,d.updated_at FROM dashboards d
               WHERE d.scope=%s AND EXISTS (
                 SELECT 1 FROM dashboard_items i JOIN grants g ON g.module_id=i.module_id
                 JOIN modules m ON m.id=i.module_id
                 WHERE i.dashboard_id=d.id AND g.user_id=%s AND g.can_read AND d.view=ANY(m.allowed_views)
               ) ORDER BY d.id""",
            (user["scope"], user["id"]),
        ).fetchall()
    return [{key: row[key] for key in ("id", "title", "view", "version", "updated_at")} for row in rows if allowed_dashboard(row, user)]


@app.get("/api/dashboards/{dashboard_id}")
def dashboard(dashboard_id: str, user: User):
    with db() as connection:
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        allowed = {m["id"]: m for m in module_query(connection, user, row["view"])}
        items = connection.execute("SELECT module_id,position,visual FROM dashboard_items WHERE dashboard_id=%s ORDER BY position", (dashboard_id,)).fetchall()
    if not any(item["module_id"] in allowed for item in items):
        raise HTTPException(404, "Dashboard nicht gefunden")
    return {**{key: row[key] for key in ("id", "title", "view", "version", "updated_at")},
            "items": [{**item, "module": allowed[item["module_id"]]} for item in items if item["module_id"] in allowed]}


class DashboardItem(BaseModel):
    module_id: str = Field(min_length=1, max_length=120)
    visual: Literal["metric", "status"] = "metric"


class DashboardInput(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    view: Literal["overview", "department"]
    items: list[DashboardItem] = Field(min_length=1, max_length=24)


@app.post("/api/dashboards", status_code=201)
def create_dashboard(data: DashboardInput, request: Request, user: User):
    require_csrf(request, user)
    if user["role"] != "admin":
        raise HTTPException(403, "Nicht erlaubt")
    ids = [item.module_id for item in data.items]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Module dürfen nicht doppelt vorkommen")
    with db() as connection:
        allowed = {row["id"] for row in module_query(connection, user, data.view)}
        if not set(ids) <= allowed:
            raise HTTPException(403, "Modul nicht freigegeben")
        dashboard_id = f"user-{secrets.token_hex(8)}"
        connection.execute("INSERT INTO dashboards(id,title,view,owner_id,scope) VALUES (%s,%s,%s,%s,%s)", (dashboard_id, data.title, data.view, user["id"], user["scope"]))
        for position, item in enumerate(data.items):
            connection.execute("INSERT INTO dashboard_items(dashboard_id,module_id,position,visual) VALUES (%s,%s,%s,%s)", (dashboard_id, item.module_id, position, item.visual))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.create',%s)", (user["id"], dashboard_id))
    return {"id": dashboard_id}


@app.get("/api/map")
def map_objects(user: User, west: float, south: float, east: float, north: float):
    if user["role"] == "wallboard":
        raise HTTPException(403, "Karte nicht freigegeben")
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90 and east-west <= 2 and north-south <= 2):
        raise HTTPException(422, "Ungültiger Kartenausschnitt")
    with db() as connection:
        return connection.execute(
            """SELECT o.id,o.label,o.longitude,o.latitude,o.detail,o.synthetic,o.category,o.status,o.source_id,o.source_at,o.module_id FROM map_objects o
               JOIN modules m ON m.id=o.module_id JOIN grants g ON g.module_id=m.id
               WHERE g.user_id=%s AND g.can_read AND m.scope=%s AND 'map'=ANY(m.allowed_views)
               AND o.longitude BETWEEN %s AND %s AND o.latitude BETWEEN %s AND %s
               ORDER BY o.id LIMIT 200""",
            (user["id"], user["scope"], west, east, south, north),
        ).fetchall()


def require_module(connection, user: dict, module_id: str) -> None:
    allowed = connection.execute(
        """SELECT 1 FROM grants g JOIN modules m ON m.id=g.module_id
           WHERE g.user_id=%s AND g.module_id=%s AND g.can_read AND m.scope=%s""",
        (user["id"], module_id, user["scope"]),
    ).fetchone()
    if not allowed:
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


class GrantInput(BaseModel):
    user_id: str = Field(min_length=1, max_length=80)
    module_id: str = Field(min_length=1, max_length=120)
    can_read: bool


class NewUser(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9._-]{2,79}$")
    role: Literal["staff", "viewer", "wallboard"]
    password: str = Field(min_length=12, max_length=200)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=12, max_length=200)


@app.get("/api/admin/users")
def list_users(user: User):
    if not user["can_manage"]:
        raise HTTPException(403, "Keine Verwaltungsberechtigung")
    with db() as connection:
        return connection.execute(
            "SELECT id,role,scope,can_manage,active FROM users WHERE scope=%s ORDER BY id",
            (user["scope"],),
        ).fetchall()


@app.post("/api/admin/users", status_code=201)
def create_user(data: NewUser, request: Request, user: User):
    require_csrf(request, user)
    if not user["can_manage"]:
        raise HTTPException(403, "Keine Verwaltungsberechtigung")
    with db() as connection:
        if connection.execute("SELECT 1 FROM users WHERE id=%s", (data.id,)).fetchone():
            raise HTTPException(409, "Kennung bereits vergeben")
        connection.execute(
            "INSERT INTO users(id,password_hash,role,scope) VALUES (%s,%s,%s,%s)",
            (data.id, password_hash(data.password), data.role, user["scope"]),
        )
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.create',%s)", (user["id"], data.id))
    return {"id": data.id}


@app.post("/api/admin/users/{user_id}/password")
def reset_user_password(user_id: str, data: PasswordReset, request: Request, user: User):
    require_csrf(request, user)
    if not user["can_manage"]:
        raise HTTPException(403, "Keine Verwaltungsberechtigung")
    with db() as connection:
        target = connection.execute("SELECT id,scope,can_manage FROM users WHERE id=%s AND active", (user_id,)).fetchone()
        if not target or target["scope"] != user["scope"] or target["can_manage"]:
            raise HTTPException(403, "Konto nicht verwaltbar")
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


@app.post("/api/admin/grants")
def set_grant(data: GrantInput, request: Request, user: User):
    require_csrf(request, user)
    if not user["can_manage"]:
        raise HTTPException(403, "Keine Verwaltungsberechtigung")
    with db() as connection:
        target = connection.execute("SELECT id,scope,role FROM users WHERE id=%s AND active", (data.user_id,)).fetchone()
        module = connection.execute("SELECT id,scope,allowed_views FROM modules WHERE id=%s", (data.module_id,)).fetchone()
        own = connection.execute("SELECT can_read,can_delegate FROM grants WHERE user_id=%s AND module_id=%s", (user["id"], data.module_id)).fetchone()
        if not target or not module or target["scope"] != user["scope"] or module["scope"] != user["scope"] or not own or not own["can_read"] or not own["can_delegate"]:
            raise HTTPException(403, "Delegation nicht erlaubt")
        if target["role"] == "wallboard" and "wallboard" not in module["allowed_views"]:
            raise HTTPException(403, "Zielansicht nicht freigegeben")
        if target["role"] != "wallboard" and not any(view != "wallboard" for view in module["allowed_views"]):
            raise HTTPException(403, "Zielansicht nicht freigegeben")
        connection.execute(
            """INSERT INTO grants(user_id,module_id,can_read) VALUES (%s,%s,%s)
               ON CONFLICT(user_id,module_id) DO UPDATE SET can_read=EXCLUDED.can_read""",
            (data.user_id, data.module_id, data.can_read),
        )
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'grant.set',%s)", (user["id"], f"{data.user_id}:{data.module_id}"))
    return {"status": "ok"}
