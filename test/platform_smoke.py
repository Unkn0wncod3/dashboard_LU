"""Local Docker integration checks; creates disposable records before the database reset."""
import getpass
import http.cookiejar
import json
import os
import secrets
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"


def client():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def call(opener, path, data=None, csrf=None, method=None):
    headers = {}
    if data is not None:
        headers = {"Content-Type": "application/json", "Origin": BASE}
        data = json.dumps(data).encode()
    if csrf:
        headers["X-CSRF-Token"] = csrf
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with opener.open(request, timeout=20) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def sign_in(name, password):
    opener = client()
    status, result = call(opener, "/api/login", {"username": name, "password": password})
    assert status == 200, (name, status, result)
    return opener, result


assert call(client(), "/api/modules")[0] == 401
password = os.environ.get("DASHBOARD_TEST_ADMIN_PASSWORD") or getpass.getpass("Lokales Startpasswort: ")
admin, me = sign_in("admin@localhost.invalid", password)
roles = ("oberbuergermeister", "bereichsleitung", "abteilungsleitung", "mitarbeiter")
accounts = {role: sign_in(f"{role}@localhost.invalid", password) for role in roles}
assert all(data["role"] == role for role, (_, data) in accounts.items())
assert call(client(), "/api/login", {"username": "wallboard", "password": password})[0] == 401
assert call(admin, "/api/me")[1]["capabilities"] == ["dashboard_layout", "dashboard_edit", "dashboard_rename"]
assert call(accounts["mitarbeiter"][0], "/api/admin/users")[0] == 403
refresh_path = "/api/admin/sources/maengelmelder/refresh"
assert call(accounts["mitarbeiter"][0], refresh_path)[0] == 403
assert call(accounts["mitarbeiter"][0], refresh_path, csrf=accounts["mitarbeiter"][1]["csrf"], method="POST")[0] == 403
refresh_status = call(admin, refresh_path)[1]
assert isinstance(refresh_status["available"], bool)
assert isinstance(refresh_status["schedule"]["enabled"], bool)
assert 15 <= refresh_status["schedule"]["interval_minutes"] <= 1440
schedule_path = refresh_path + "/schedule"
assert call(accounts["mitarbeiter"][0], schedule_path, {"enabled": True}, accounts["mitarbeiter"][1]["csrf"], "PUT")[0] == 404
assert call(admin, schedule_path, {"enabled": True}, me["csrf"], "PUT")[0] == 404
if not refresh_status["available"]:
    assert call(admin, refresh_path, csrf=me["csrf"], method="POST")[0] == 409
groups = call(admin, "/api/module-groups")[1]
assert len(groups) >= 7 and all(group["submodules"] for group in groups)
assert all(item["source"]["title"] and item["source"]["origin"]
           for group in groups for item in group["submodules"])
assert all(group["id"] != "wallboard" for group in groups)
assert call(admin, "/api/module-groups?search=Lichtsignalanlagen")[1][0]["id"] == "lichtsignalanlagen"
assert not any(item["id"].startswith("legacy.department.") for group in groups for item in group["submodules"])
source_count = call(admin, "/api/legacy/source")[1]["row_count"]
assert source_count >= 10592
assert call(accounts["mitarbeiter"][0], "/api/legacy/reports")[1]["total"] == source_count
assert call(admin, "/api/modules/legacy.wallboard.notice")[0] == 404
assert any(department["id"] == "verkehrstechnik" for department in call(admin, "/api/departments")[1])
dashboards = call(admin, "/api/dashboards")[1]
assert {"legacy-overview", "legacy-maengel", "legacy-topic-lsa"} <= {item["id"] for item in dashboards}
assert not any(item["id"].startswith("legacy-dept-") for item in dashboards)
overview = call(admin, "/api/dashboards/legacy-overview")[1]
assert overview["blocks"] and len(overview["items"]) == len(overview["blocks"])
assert call(admin, "/api/dashboards/legacy-wallboard")[0] == 404
assert call(admin, "/api/modules?view=wallboard")[0] == 422
assert call(accounts["mitarbeiter"][0], "/api/map?west=8.40&east=8.46&south=49.45&north=49.50")[0] == 200
assert call(admin, "/api/admin/users/admin", csrf=me["csrf"], method="DELETE")[0] == 403
assert call(accounts["mitarbeiter"][0], "/api/admin/permissions")[0] == 403
assert call(admin, "/api/admin/permissions")[1]["roles"] == list(roles)
assert call(admin, "/api/dashboards", {"title": "Ohne CSRF", "view": "department", "department_id": "allgemein", "items": [{"module_id": "legacy.maengel.total"}]})[0] == 403
capability_path = "/api/admin/roles/mitarbeiter/capabilities/dashboard_rename"
try:
    assert call(admin, capability_path, {"enabled": True}, me["csrf"], "PUT")[0] == 200
    assert "dashboard_rename" in call(accounts["mitarbeiter"][0], "/api/me")[1]["capabilities"]
finally:
    assert call(admin, capability_path, {"enabled": False}, me["csrf"], "PUT")[0] == 200

temp = "test." + secrets.token_hex(4)
temp_email = temp + "@localhost.invalid"
temp_password = secrets.token_urlsafe(18)
status, created_user = call(admin, "/api/admin/users", {"email": temp_email, "display_name": "Testnutzer", "role": "mitarbeiter", "password": temp_password}, me["csrf"])
assert status == 201 and created_user["id"]
temp_id = created_user["id"]
try:
    temporary, _ = sign_in(temp_email, temp_password)
    grant_path = f"/api/admin/users/{temp_id}/modules/legacy.topic.lsa.table.1"
    assert call(admin, grant_path, {"can_read": True}, me["csrf"], "PUT")[0] == 200
    assert call(temporary, "/api/modules/legacy.topic.lsa.table.1")[0] == 200
    assert call(admin, f"/api/admin/users/{temp_id}/modules")[1] == [{"module_id": "legacy.topic.lsa.table.1"}]
    group_path = f"/api/admin/users/{temp_id}/groups/lichtsignalanlagen"
    assert call(admin, group_path, {"can_read": True}, me["csrf"], "PUT")[1]["count"] == 8
    assert len(call(admin, f"/api/admin/users/{temp_id}/modules")[1]) == 8
    assert call(admin, group_path, {"can_read": False}, me["csrf"], "PUT")[0] == 200
    assert call(admin, f"/api/admin/users/{temp_id}/modules")[1] == []
    assert call(admin, f"/api/admin/users/{temp_id}/groups/wallboard", {"can_read": True}, me["csrf"], "PUT")[0] == 404
    assert call(admin, f"/api/admin/users/{temp_id}/role", {"role": "bereichsleitung"}, me["csrf"], "PATCH")[0] == 200
    assert call(temporary, "/api/me")[0] == 401
finally:
    assert call(admin, f"/api/admin/users/{temp_id}", csrf=me["csrf"], method="DELETE")[0] == 200

dashboard = {"title": "Temporäres Testdashboard", "view": "department", "department_id": "verkehrstechnik", "items": [{"group_id": "lichtsignalanlagen"}, {"module_id": "legacy.maengel.total"}], "visible_roles": ["mitarbeiter"]}
status, created = call(admin, "/api/dashboards", dashboard, me["csrf"])
assert status == 201, created
path = f"/api/dashboards/{created['id']}"
detail = call(admin, path)[1]
assert len(detail["selected_items"]) == 2 and len(detail["blocks"]) == 9
assert sum(block["group_id"] == "lichtsignalanlagen" for block in detail["blocks"]) == 8
layout = [{"block_id": block["block_id"], "module_id": block["module_id"], "position": len(detail["blocks"]) - index - 1,
           "width": 2, "height": 4 if index == 0 else 2, "x": (index % 2) * 2, "y": (index // 2) * 4} for index, block in enumerate(detail["blocks"])]
assert call(admin, path + "/layout", layout, me["csrf"], "PUT")[0] == 200
updated = call(admin, path)[1]["blocks"]
assert updated[0]["module_id"] == layout[-1]["module_id"]
assert next(block for block in updated if block["module_id"] == layout[0]["module_id"])["height"] == 4
assert next(block for block in updated if block["module_id"] == layout[1]["module_id"])["height"] == 2
assert call(admin, path + "/layout", [{**layout[0], "module_id": "legacy.wallboard.notice"}, *layout[1:]], me["csrf"], "PUT")[0] == 422
assert call(admin, path, {"title": "Umbenanntes Testdashboard"}, me["csrf"], "PATCH")[0] == 200
assert call(accounts["mitarbeiter"][0], path)[0] == 200
assert call(accounts["mitarbeiter"][0], path + "/blocks", [{"module_id": "legacy.maengel.total"}], accounts["mitarbeiter"][1]["csrf"], "PUT")[0] == 403
assert call(admin, path + "/blocks", [{"module_id": "legacy.maengel.total"}], me["csrf"], "PUT")[0] == 200
assert len(call(admin, path)[1]["blocks"]) == 1
assert call(admin, path, csrf=me["csrf"], method="DELETE")[0] == 200
assert call(admin, path)[0] == 404
department_name = "Testabteilung " + secrets.token_hex(4)
status, department = call(admin, "/api/departments", {"title": department_name}, me["csrf"])
assert status == 201
department_path = f"/api/departments/{department['id']}"
assert call(admin, department_path, {"title": department_name + " neu"}, me["csrf"], "PATCH")[0] == 200
assert call(admin, department_path, csrf=me["csrf"], method="DELETE")[0] == 200
whole = {"title": "Ganzes Modul Test", "view": "overview", "department_id": "allgemein", "items": [{"group_id": "maengelmelder"}], "visible_roles": []}
status, created = call(admin, "/api/dashboards", whole, me["csrf"])
assert status == 201
whole_path = f"/api/dashboards/{created['id']}"
assert len(call(admin, whole_path)[1]["blocks"]) == len(next(group for group in groups if group["id"] == "maengelmelder")["submodules"])
assert call(admin, whole_path, csrf=me["csrf"], method="DELETE")[0] == 200
print("OK: Rollen, Module, Dashboards, Layout, Nutzerrechte, Karte, Altbestand und CSRF")
