"""Integration checks against the running, local Docker stack (synthetic users)."""
from __future__ import annotations

import getpass
import http.cookiejar
import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request


BASE = "http://127.0.0.1:8080"


def client():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def request(opener, path, *, data=None, csrf=None):
    headers = {}
    if data is not None:
        headers.update({"Content-Type": "application/json", "Origin": BASE})
        data = json.dumps(data).encode()
    if csrf:
        headers["X-CSRF-Token"] = csrf
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    try:
        with opener.open(req, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def sign_in(account, password):
    opener = client()
    status, me = request(opener, "/api/login", data={"username": account, "password": password})
    assert status == 200, (account, status, me)
    return opener, me


assert request(client(), "/api/modules")[0] == 401
admin_password = os.environ.get("DASHBOARD_TEST_ADMIN_PASSWORD") or getpass.getpass("Passwort für portal.admin: ")
admin, admin_me = sign_in("portal.admin", admin_password)
assert admin_me["role"] == "admin"

roles = [("bereich.verkehrstechnik", "staff"), ("portal.lesend", "viewer"), ("besprechungsraum", "wallboard")]
accounts = {}
for account, role in roles:
    password = secrets.token_urlsafe(24)
    status, _ = request(admin, f"/api/admin/users/{account}/password", data={"new_password": password}, csrf=admin_me["csrf"])
    assert status == 200
    opener, me = sign_in(account, password)
    assert me["role"] == role
    accounts[role] = (opener, me)
staff, staff_me = accounts["staff"]
viewer, viewer_me = accounts["viewer"]
wallboard, wallboard_me = accounts["wallboard"]

status, modules = request(admin, "/api/modules")
assert status == 200 and len(modules) >= 79
status, module = request(admin, "/api/modules/legacy.topic.lsa.table.1")
assert status == 200 and module["value_type"] == "table" and len(module["value"]["rows"]) == 3
status, viewer_modules = request(viewer, "/api/modules?view=overview")
assert status == 200 and {item["id"] for item in viewer_modules} == {"legacy.maengel.total", "legacy.maengel.resolved"}
assert request(viewer, "/api/modules/legacy.topic.lsa.table.1")[0] == 404

status, source = request(admin, "/api/legacy/source")
assert status == 200 and source["row_count"] == 10592 and source["source_claimed_complete"] is False
status, result = request(staff, "/api/legacy/reports?page=1&page_size=25")
assert status == 200 and result["total"] == 10592 and len(result["rows"]) == 25
assert request(viewer, "/api/legacy/reports")[0] == 403
status, category_module = request(admin, "/api/modules/legacy.maengel.category_counts")
assert status == 200 and len(category_module["value"]) >= 10
category = category_module["value"][0]["label"]
status, category_summary = request(admin, "/api/legacy/categories/" + urllib.parse.quote(category) + "/summary")
assert status == 200 and category_summary["total"] > 0
assert request(admin, "/api/modules/" + category_summary["module_id"])[0] == 200

status, dashboards = request(admin, "/api/dashboards")
ids = {item["id"] for item in dashboards}
assert {"legacy-overview", "legacy-maengel", "legacy-dept-verkehrstechnik", "legacy-topic-lsa"} <= ids
status, overview = request(admin, "/api/dashboards/legacy-overview")
assert status == 200 and len(overview["items"]) == 12
status, fach = request(staff, "/api/dashboards/legacy-topic-lsa")
assert status == 200 and len(fach["items"]) >= 5
assert request(viewer, "/api/dashboards/legacy-topic-lsa")[0] == 404
assert request(wallboard, "/api/dashboards/legacy-overview")[0] == 404
assert request(wallboard, "/api/dashboards/legacy-wallboard")[0] == 200

status, objects = request(staff, "/api/map?west=8.40&east=8.46&south=49.45&north=49.50")
assert status == 200 and len(objects) == 30 and all(item["synthetic"] for item in objects)
assert request(wallboard, "/api/map?west=8.40&east=8.46&south=49.45&north=49.50")[0] == 403
assert request(staff, "/api/dashboards", data={"title":"Unzulässig","view":"department","items":[{"module_id":"legacy.topic.lsa.metric.1"}]}, csrf=staff_me["csrf"])[0] == 403
assert request(admin, "/api/dashboards", data={"title":"CSRF Test","view":"overview","items":[{"module_id":"legacy.maengel.total"}]})[0] == 403
assert request(staff, "/api/admin/users")[0] == 403
print("OK: Altansichten, Einzelmodule, 10.592 Meldungen, Kategorien, Karte, Rechte, Admin-Grenze und CSRF")
