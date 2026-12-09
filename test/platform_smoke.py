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


def request(opener, path, *, data=None, csrf=None, method=None):
    headers = {}
    if data is not None:
        headers.update({"Content-Type": "application/json", "Origin": BASE})
        data = json.dumps(data).encode()
    if csrf:
        headers["X-CSRF-Token"] = csrf
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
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
admin_password = os.environ.get("DASHBOARD_TEST_ADMIN_PASSWORD") or getpass.getpass("Passwort für admin: ")
admin, admin_me = sign_in("admin", admin_password)
assert admin_me["role"] == "admin"

roles = [("staff", "staff"), ("viewer", "viewer"), ("wallboard", "wallboard")]
accounts = {}
for account, role in roles:
    opener, me = sign_in(account, admin_password)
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
assert request(admin, "/api/modules?view=wallboard")[0] == 200
status, permissions = request(admin, "/api/admin/permissions")
assert status == 200 and {item["role"] for item in permissions["dashboard_visibility"]} >= {"staff", "viewer", "wallboard"}
assert request(staff, "/api/admin/permissions")[0] == 403
assert request(admin, "/api/admin/users/admin", method="DELETE", csrf=admin_me["csrf"])[0] == 403

try:
    status, _ = request(admin, "/api/admin/roles/viewer/modules/legacy.maengel.resolved",
                        data={"can_read": False}, csrf=admin_me["csrf"], method="PUT")
    assert status == 200
    assert request(viewer, "/api/modules/legacy.maengel.resolved")[0] == 404
finally:
    assert request(admin, "/api/admin/roles/viewer/modules/legacy.maengel.resolved",
                   data={"can_read": True}, csrf=admin_me["csrf"], method="PUT")[0] == 200

try:
    assert request(admin, "/api/admin/dashboards/legacy-maengel/roles/viewer",
                   data={"can_view": False}, csrf=admin_me["csrf"], method="PUT")[0] == 200
    assert request(viewer, "/api/dashboards/legacy-maengel")[0] == 404
finally:
    assert request(admin, "/api/admin/dashboards/legacy-maengel/roles/viewer",
                   data={"can_view": True}, csrf=admin_me["csrf"], method="PUT")[0] == 200

temp_id = "test." + secrets.token_hex(4)
temp_password = secrets.token_urlsafe(18)
status, _ = request(admin, "/api/admin/users", data={"id":temp_id,"role":"viewer","password":temp_password}, csrf=admin_me["csrf"])
assert status == 201
try:
    temporary, temp_me = sign_in(temp_id, temp_password)
    assert temp_me["role"] == "viewer"
    assert request(admin, f"/api/admin/users/{temp_id}/role", data={"role":"staff"},
                   csrf=admin_me["csrf"], method="PATCH")[0] == 200
    assert request(temporary, "/api/me")[0] == 401
    temporary, temp_me = sign_in(temp_id, temp_password)
    assert temp_me["role"] == "staff"
finally:
    assert request(admin, f"/api/admin/users/{temp_id}", csrf=admin_me["csrf"], method="DELETE")[0] == 200
assert request(temporary, "/api/me")[0] == 401
print("OK: Dashboards, Rollenrechte, Sichtbarkeit, Nutzerverwaltung, Datenzugriff und CSRF")
