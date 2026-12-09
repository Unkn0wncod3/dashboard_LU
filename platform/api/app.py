"""Local synthetic platform prototype. No external data connection is enabled."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


app = FastAPI(title="Dashboard Ludwigshafen – lokaler Prototyp", docs_url=None, redoc_url=None)
DATABASE_URL = os.environ.get("DATABASE_URL", "")
MIGRATION = Path(__file__).parent / "migrations" / "001_initial.sql"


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


def seed(connection: psycopg.Connection) -> None:
    users = [
        ("demo.admin", "admin", True, "DEMO_ADMIN_PASSWORD"),
        ("demo.fach", "staff", False, "DEMO_STAFF_PASSWORD"),
        ("demo.lesen", "viewer", False, "DEMO_VIEWER_PASSWORD"),
        ("demo.wallboard", "wallboard", False, "DEMO_WALLBOARD_PASSWORD"),
    ]
    for user_id, role, can_manage, env in users:
        password = os.environ.get(env)
        if not password or password.startswith("REPLACE_"):
            raise RuntimeError(f"{env} must be set to a local test password")
        connection.execute(
            "INSERT INTO users(id,password_hash,role,scope,can_manage) VALUES (%s,%s,%s,'demo',%s)",
            (user_id, password_hash(password), role, can_manage),
        )
    now = datetime.now(timezone.utc)
    modules = [
        ("demo.assets.total", "Beispielobjekte", "Synthetische Anzahl von Beispielobjekten", "Objekte", "number", ["overview", "department", "wallboard"], 12),
        ("demo.assets.alerts", "Offene Hinweise", "Synthetische Hinweise zu Beispielobjekten", "Hinweise", "number", ["overview", "department"], 3),
        ("demo.assets.availability", "Verfügbarkeit", "Synthetischer Betriebsstatus", "", "text", ["department"], "Testbetrieb"),
        ("demo.assets.map", "Beispielstandorte", "Synthetische Standorte ohne echte Fachdaten", "Standorte", "number", ["map", "department"], 2),
    ]
    for module_id, title, description, unit, value_type, views, value in modules:
        connection.execute(
            """INSERT INTO modules(id,title,description,unit,value_type,scope,classification,owner,source_id,allowed_views)
               VALUES (%s,%s,%s,%s,%s,'demo','synthetic','Projektprototyp','synthetic-seed',%s)""",
            (module_id, title, description, unit, value_type, views),
        )
        connection.execute(
            """INSERT INTO module_values(module_id,value,source_at,synced_at,status,rule)
               VALUES (%s,%s,%s,%s,'current','synthetic fixed example')""",
            (module_id, psycopg.types.json.Jsonb(value), now, now),
        )
    grants = {
        "demo.admin": [(m[0], True) for m in modules],
        "demo.fach": [(modules[0][0], False), (modules[1][0], False), (modules[3][0], False)],
        "demo.lesen": [(modules[0][0], False)],
        "demo.wallboard": [(modules[0][0], False)],
    }
    for user_id, entries in grants.items():
        for module_id, delegate in entries:
            connection.execute(
                "INSERT INTO grants(user_id,module_id,can_delegate) VALUES (%s,%s,%s)",
                (user_id, module_id, delegate),
            )
    dashboards = [
        ("demo-overview", "Gesamtübersicht", "overview", "demo.admin", [modules[0][0], modules[1][0]]),
        ("demo-department", "Fachansicht · Beispiel", "department", "demo.fach", [modules[0][0], modules[1][0], modules[2][0], modules[3][0]]),
        ("demo-wallboard", "Besprechungsraum · Beispiel", "wallboard", "demo.wallboard", [modules[0][0]]),
    ]
    for dash_id, title, view, owner, items in dashboards:
        connection.execute(
            "INSERT INTO dashboards(id,title,view,owner_id,scope) VALUES (%s,%s,%s,%s,'demo')",
            (dash_id, title, view, owner),
        )
        for position, module_id in enumerate(items):
            connection.execute(
                "INSERT INTO dashboard_items(dashboard_id,module_id,position,visual) VALUES (%s,%s,%s,'metric')",
                (dash_id, module_id, position),
            )
    for object_id, label, longitude, latitude, detail in [
        ("demo-a", "Beispielstandort A", 8.438, 49.477, "Rein synthetischer Karteneintrag"),
        ("demo-b", "Beispielstandort B", 8.447, 49.485, "Rein synthetischer Karteneintrag"),
    ]:
        connection.execute(
            "INSERT INTO map_objects(id,label,longitude,latitude,module_id,detail) VALUES (%s,%s,%s,%s,%s,%s)",
            (object_id, label, longitude, latitude, modules[3][0], detail),
        )


@app.on_event("startup")
def initialize() -> None:
    with db() as connection:
        with connection.transaction():
            connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version integer PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            if not connection.execute("SELECT 1 FROM schema_migrations WHERE version=1").fetchone():
                connection.execute(MIGRATION.read_text(encoding="utf-8"))
                seed(connection)
                connection.execute("INSERT INTO schema_migrations(version) VALUES (1)")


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
    return {"id": user["id"], "role": user["role"], "csrf": csrf}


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
    return {"id": user["id"], "role": user["role"], "scope": user["scope"], "csrf": user["csrf_token"]}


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
        rows = connection.execute("SELECT id,title,view,scope,version,updated_at FROM dashboards WHERE scope=%s ORDER BY id", (user["scope"],)).fetchall()
    return [{key: row[key] for key in ("id", "title", "view", "version", "updated_at")} for row in rows if allowed_dashboard(row, user)]


@app.get("/api/dashboards/{dashboard_id}")
def dashboard(dashboard_id: str, user: User):
    with db() as connection:
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user):
            raise HTTPException(404, "Dashboard nicht gefunden")
        allowed = {m["id"]: m for m in module_query(connection, user, row["view"])}
        items = connection.execute("SELECT module_id,position,visual FROM dashboard_items WHERE dashboard_id=%s ORDER BY position", (dashboard_id,)).fetchall()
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
    if user["role"] == "wallboard":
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
            """SELECT o.id,o.label,o.longitude,o.latitude,o.detail,o.synthetic FROM map_objects o
               JOIN modules m ON m.id=o.module_id JOIN grants g ON g.module_id=m.id
               WHERE g.user_id=%s AND g.can_read AND m.scope=%s AND 'map'=ANY(m.allowed_views)
               AND o.longitude BETWEEN %s AND %s AND o.latitude BETWEEN %s AND %s
               ORDER BY o.id LIMIT 200""",
            (user["id"], user["scope"], west, east, south, north),
        ).fetchall()


class GrantInput(BaseModel):
    user_id: str = Field(min_length=1, max_length=80)
    module_id: str = Field(min_length=1, max_length=120)
    can_read: bool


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
