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
    permission_join = "" if user["role"] == "admin" else "JOIN role_module_permissions p ON p.module_id=m.id AND p.role=%s AND p.can_read"
    parameters = (user["scope"],) if user["role"] == "admin" else (user["role"], user["scope"])
    rows = connection.execute(
        f"""SELECT m.id,m.title,m.description,m.unit,m.value_type,m.owner,m.source_id,m.classification,
                  m.allowed_views,m.version,v.value,v.source_at,v.synced_at,
                  CASE WHEN v.status='current' AND v.source_at < now() - interval '1 day' THEN 'stale' ELSE v.status END AS status,v.rule
           FROM modules m {permission_join}
           JOIN module_values v ON v.module_id=m.id WHERE m.scope=%s ORDER BY m.id""",
        parameters,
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
    if user["role"] not in {"wallboard", "admin"} and view == "wallboard":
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
    return row["scope"] == user["scope"] and (
        user["role"] == "admin" or ((row["view"] == "wallboard") == (user["role"] == "wallboard"))
    )


def dashboard_permission(connection, dashboard_id: str, user: dict) -> bool:
    if user["role"] == "admin":
        return True
    return bool(connection.execute(
        "SELECT 1 FROM dashboard_visibility WHERE dashboard_id=%s AND role=%s AND can_view",
        (dashboard_id, user["role"]),
    ).fetchone())


@app.get("/api/dashboards")
def dashboards(user: User):
    with db() as connection:
        rows = connection.execute(
            "SELECT id,title,view,scope,version,updated_at FROM dashboards WHERE scope=%s ORDER BY id",
            (user["scope"],),
        ).fetchall()
        allowed_modules = {module["id"] for module in module_query(connection, user)}
        visible_ids = (
            {row["id"] for row in rows} if user["role"] == "admin" else
            {entry["dashboard_id"] for entry in connection.execute(
                "SELECT dashboard_id FROM dashboard_visibility WHERE role=%s AND can_view", (user["role"],)
            ).fetchall()}
        )
        usable_ids = {entry["dashboard_id"] for entry in connection.execute(
            """SELECT i.dashboard_id,i.module_id FROM dashboard_items i
               JOIN dashboards d ON d.id=i.dashboard_id
               JOIN modules m ON m.id=i.module_id AND d.view=ANY(m.allowed_views)"""
        ).fetchall() if entry["module_id"] in allowed_modules}
    return [{key: row[key] for key in ("id", "title", "view", "version", "updated_at")}
            for row in rows if allowed_dashboard(row, user) and row["id"] in visible_ids and row["id"] in usable_ids]


@app.get("/api/dashboards/{dashboard_id}")
def dashboard(dashboard_id: str, user: User):
    with db() as connection:
        row = connection.execute("SELECT * FROM dashboards WHERE id=%s", (dashboard_id,)).fetchone()
        if not row or not allowed_dashboard(row, user) or not dashboard_permission(connection, dashboard_id, user):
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
    view: Literal["overview", "department", "wallboard"]
    items: list[DashboardItem] = Field(min_length=1, max_length=24)
    visible_roles: list[Literal["staff", "viewer", "wallboard"]] = Field(default_factory=list)


@app.post("/api/dashboards", status_code=201)
def create_dashboard(data: DashboardInput, request: Request, user: User):
    require_csrf(request, user)
    if user["role"] != "admin":
        raise HTTPException(403, "Nicht erlaubt")
    ids = [item.module_id for item in data.items]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Module dürfen nicht doppelt vorkommen")
    if len(set(data.visible_roles)) != len(data.visible_roles):
        raise HTTPException(422, "Rolle doppelt angegeben")
    if any((role == "wallboard") != (data.view == "wallboard") for role in data.visible_roles):
        raise HTTPException(422, "Rolle für diese Ansicht nicht geeignet")
    with db() as connection:
        allowed = {row["id"] for row in module_query(connection, user, data.view)}
        if not set(ids) <= allowed:
            raise HTTPException(403, "Modul nicht freigegeben")
        dashboard_id = f"user-{secrets.token_hex(8)}"
        connection.execute("INSERT INTO dashboards(id,title,view,owner_id,scope) VALUES (%s,%s,%s,%s,%s)", (dashboard_id, data.title, data.view, user["id"], user["scope"]))
        for position, item in enumerate(data.items):
            connection.execute("INSERT INTO dashboard_items(dashboard_id,module_id,position,visual) VALUES (%s,%s,%s,%s)", (dashboard_id, item.module_id, position, item.visual))
        for role in data.visible_roles:
            connection.execute("INSERT INTO dashboard_visibility(dashboard_id,role,can_view) VALUES (%s,%s,true)", (dashboard_id, role))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.create',%s)", (user["id"], dashboard_id))
    return {"id": dashboard_id}


@app.get("/api/map")
def map_objects(user: User, west: float, south: float, east: float, north: float):
    if user["role"] == "wallboard":
        raise HTTPException(403, "Karte nicht freigegeben")
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90 and east-west <= 2 and north-south <= 2):
        raise HTTPException(422, "Ungültiger Kartenausschnitt")
    with db() as connection:
        permission_join = "" if user["role"] == "admin" else "JOIN role_module_permissions p ON p.module_id=m.id AND p.role=%s AND p.can_read"
        parameters = (user["scope"], west, east, south, north) if user["role"] == "admin" else (user["role"], user["scope"], west, east, south, north)
        return connection.execute(
            f"""SELECT o.id,o.label,o.longitude,o.latitude,o.detail,o.synthetic,o.category,o.status,o.source_id,o.source_at,o.module_id FROM map_objects o
               JOIN modules m ON m.id=o.module_id {permission_join}
               WHERE m.scope=%s AND 'map'=ANY(m.allowed_views)
               AND o.longitude BETWEEN %s AND %s AND o.latitude BETWEEN %s AND %s
               ORDER BY o.id LIMIT 200""",
            parameters,
        ).fetchall()


def require_module(connection, user: dict, module_id: str) -> None:
    if user["role"] == "admin":
        allowed = connection.execute("SELECT 1 FROM modules WHERE id=%s AND scope=%s", (module_id, user["scope"])).fetchone()
    else:
        allowed = connection.execute(
            """SELECT 1 FROM role_module_permissions p JOIN modules m ON m.id=p.module_id
               WHERE p.role=%s AND p.module_id=%s AND p.can_read AND m.scope=%s""",
            (user["role"], module_id, user["scope"]),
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


class NewUser(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9._-]{2,79}$")
    role: Literal["admin", "staff", "viewer", "wallboard"]
    password: str = Field(min_length=12, max_length=200)

class UserRoleInput(BaseModel):
    role: Literal["admin", "staff", "viewer", "wallboard"]


class ModulePermissionInput(BaseModel):
    can_read: bool


class DashboardVisibilityInput(BaseModel):
    can_view: bool


ManagedRole = Literal["staff", "viewer", "wallboard"]


def require_admin(user: dict) -> None:
    if user["role"] != "admin":
        raise HTTPException(403, "Nur Admin-Konten dürfen Berechtigungen verwalten")


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=12, max_length=200)


@app.get("/api/admin/users")
def list_users(user: User):
    require_admin(user)
    with db() as connection:
        return connection.execute(
            "SELECT id,role,scope,can_manage,active FROM users WHERE scope=%s AND active ORDER BY id",
            (user["scope"],),
        ).fetchall()


@app.post("/api/admin/users", status_code=201)
def create_user(data: NewUser, request: Request, user: User):
    require_csrf(request, user)
    require_admin(user)
    with db() as connection:
        if connection.execute("SELECT 1 FROM users WHERE id=%s", (data.id,)).fetchone():
            raise HTTPException(409, "Kennung bereits vergeben")
        connection.execute(
            "INSERT INTO users(id,password_hash,role,scope,can_manage) VALUES (%s,%s,%s,%s,%s)",
            (data.id, password_hash(data.password), data.role, user["scope"], data.role == "admin"),
        )
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.create',%s)", (user["id"], data.id))
    return {"id": data.id}


@app.post("/api/admin/users/{user_id}/password")
def reset_user_password(user_id: str, data: PasswordReset, request: Request, user: User):
    require_csrf(request, user)
    require_admin(user)
    with db() as connection:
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
    require_admin(user)
    if user_id == user["id"]:
        raise HTTPException(403, "Eigene Admin-Rolle kann hier nicht geändert werden")
    with db() as connection:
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
    require_admin(user)
    if user_id == user["id"]:
        raise HTTPException(403, "Eigenes Konto kann nicht gelöscht werden")
    with db() as connection:
        target = connection.execute("SELECT id FROM users WHERE id=%s AND scope=%s AND active", (user_id, user["scope"])).fetchone()
        if not target:
            raise HTTPException(404, "Konto nicht gefunden")
        connection.execute("UPDATE dashboards SET owner_id=%s WHERE owner_id=%s", (user["id"], user_id))
        connection.execute("DELETE FROM sessions WHERE user_id=%s", (user_id,))
        connection.execute("DELETE FROM grants WHERE user_id=%s", (user_id,))
        connection.execute("DELETE FROM users WHERE id=%s", (user_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'user.delete',%s)", (user["id"], user_id))
    return {"status": "ok"}


@app.get("/api/admin/permissions")
def list_permissions(user: User):
    require_admin(user)
    with db() as connection:
        modules = connection.execute(
            "SELECT id,title,allowed_views FROM modules WHERE scope=%s ORDER BY title,id", (user["scope"],)
        ).fetchall()
        dashboards = connection.execute(
            "SELECT id,title,view FROM dashboards WHERE scope=%s ORDER BY title,id", (user["scope"],)
        ).fetchall()
        module_permissions = connection.execute(
            """SELECT p.role,p.module_id FROM role_module_permissions p
               JOIN modules m ON m.id=p.module_id WHERE p.can_read AND m.scope=%s""",
            (user["scope"],),
        ).fetchall()
        visibility = connection.execute(
            """SELECT v.dashboard_id,v.role FROM dashboard_visibility v
               JOIN dashboards d ON d.id=v.dashboard_id WHERE v.can_view AND d.scope=%s""",
            (user["scope"],),
        ).fetchall()
    return {"roles": ["staff","viewer","wallboard"], "modules": modules, "dashboards": dashboards,
            "module_permissions": module_permissions, "dashboard_visibility": visibility}


@app.put("/api/admin/roles/{role}/modules/{module_id}")
def set_role_module(role: ManagedRole, module_id: str, data: ModulePermissionInput, request: Request, user: User):
    require_csrf(request, user)
    require_admin(user)
    with db() as connection:
        module = connection.execute("SELECT allowed_views FROM modules WHERE id=%s AND scope=%s", (module_id, user["scope"])).fetchone()
        if not module:
            raise HTTPException(404, "Modul nicht gefunden")
        if data.can_read and ((role == "wallboard") != ("wallboard" in module["allowed_views"])):
            raise HTTPException(422, "Modul für diese Rolle nicht geeignet")
        connection.execute(
            """INSERT INTO role_module_permissions(role,module_id,can_read) VALUES (%s,%s,%s)
               ON CONFLICT(role,module_id) DO UPDATE SET can_read=EXCLUDED.can_read""",
            (role, module_id, data.can_read),
        )
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'role.module_set',%s)", (user["id"], f"{role}:{module_id}"))
    return {"status": "ok"}


@app.put("/api/admin/dashboards/{dashboard_id}/roles/{role}")
def set_dashboard_visibility(dashboard_id: str, role: ManagedRole, data: DashboardVisibilityInput, request: Request, user: User):
    require_csrf(request, user)
    require_admin(user)
    with db() as connection:
        dashboard = connection.execute("SELECT view FROM dashboards WHERE id=%s AND scope=%s", (dashboard_id, user["scope"])).fetchone()
        if not dashboard:
            raise HTTPException(404, "Dashboard nicht gefunden")
        if data.can_view and ((role == "wallboard") != (dashboard["view"] == "wallboard")):
            raise HTTPException(422, "Dashboard für diese Rolle nicht geeignet")
        connection.execute(
            """INSERT INTO dashboard_visibility(dashboard_id,role,can_view) VALUES (%s,%s,%s)
               ON CONFLICT(dashboard_id,role) DO UPDATE SET can_view=EXCLUDED.can_view""",
            (dashboard_id, role, data.can_view),
        )
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES (%s,'dashboard.visibility_set',%s)", (user["id"], f"{dashboard_id}:{role}"))
    return {"status": "ok"}
