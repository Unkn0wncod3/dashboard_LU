"""Read-only and reversible API checks against the local synthetic stack."""
import http.cookiejar
import json
import urllib.error
import urllib.request
from pathlib import Path


BASE = "http://127.0.0.1:8080"
env = dict(line.split("=", 1) for line in (Path(__file__).parents[1] / ".env").read_text().splitlines() if "=" in line)


def client():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def request(opener, path, *, data=None, csrf=None):
    headers = {}
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    if csrf:
        headers["X-CSRF-Token"] = csrf
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    try:
        with opener.open(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def sign_in(account, password_key):
    opener = client()
    status, me = request(opener, "/api/login", data={"username": account, "password": env[password_key]})
    assert status == 200, (account, status, me)
    return opener, me


status, _ = request(client(), "/api/modules")
assert status == 401
admin, admin_me = sign_in("demo.admin", "DEMO_ADMIN_PASSWORD")
staff, staff_me = sign_in("demo.fach", "DEMO_STAFF_PASSWORD")
viewer, viewer_me = sign_in("demo.lesen", "DEMO_VIEWER_PASSWORD")
wallboard, wallboard_me = sign_in("demo.wallboard", "DEMO_WALLBOARD_PASSWORD")

status, modules = request(viewer, "/api/modules?view=overview")
assert status == 200 and [module["id"] for module in modules] == ["demo.assets.total"]
status, _ = request(viewer, "/api/modules/demo.assets.alerts")
assert status == 404
status, dashboard = request(viewer, "/api/dashboards/demo-overview")
assert status == 200 and [item["module_id"] for item in dashboard["items"]] == ["demo.assets.total"]
status, _ = request(viewer, "/api/dashboards/demo-wallboard")
assert status == 404
status, _ = request(wallboard, "/api/dashboards/demo-overview")
assert status == 404
status, dashboard = request(wallboard, "/api/dashboards/demo-wallboard")
assert status == 200 and len(dashboard["items"]) == 1
status, _ = request(wallboard, "/api/map?west=8.42&east=8.46&south=49.46&north=49.50")
assert status == 403
status, objects = request(staff, "/api/map?west=8.42&east=8.46&south=49.46&north=49.50")
assert status == 200 and len(objects) == 2 and all(obj["synthetic"] for obj in objects)
status, objects = request(viewer, "/api/map?west=8.42&east=8.46&south=49.46&north=49.50")
assert status == 200 and objects == []
status, _ = request(staff, "/api/admin/grants", data={"user_id":"demo.lesen","module_id":"demo.assets.alerts","can_read":True}, csrf=staff_me["csrf"])
assert status == 403
status, _ = request(viewer, "/api/dashboards", data={"title":"Unzulässig","view":"overview","items":[{"module_id":"demo.assets.alerts"}]}, csrf=viewer_me["csrf"])
assert status == 403
status, _ = request(admin, "/api/dashboards", data={"title":"CSRF Test","view":"overview","items":[{"module_id":"demo.assets.total"}]})
assert status == 403
grant = {"user_id":"demo.lesen","module_id":"demo.assets.alerts","can_read":True}
status, _ = request(admin, "/api/admin/grants", data=grant, csrf=admin_me["csrf"])
assert status == 200
try:
    status, _ = request(viewer, "/api/modules/demo.assets.alerts")
    assert status == 200
finally:
    grant["can_read"] = False
    status, _ = request(admin, "/api/admin/grants", data=grant, csrf=admin_me["csrf"])
    assert status == 200
status, _ = request(viewer, "/api/modules/demo.assets.alerts")
assert status == 404
status, _ = request(admin, "/api/admin/grants", data={"user_id":"demo.wallboard","module_id":"demo.assets.map","can_read":True}, csrf=admin_me["csrf"])
assert status == 403

persistence_file = Path(__file__).parents[1] / ".local" / "persistence-id"
if persistence_file.exists():
    dashboard_id = persistence_file.read_text().strip()
else:
    status, created = request(admin, "/api/dashboards", data={"title":"Persistenztest · synthetisch","view":"overview","items":[{"module_id":"demo.assets.total"}]}, csrf=admin_me["csrf"])
    assert status == 201
    dashboard_id = created["id"]
    persistence_file.write_text(dashboard_id)
status, dashboard = request(admin, f"/api/dashboards/{dashboard_id}")
assert status == 200 and dashboard["items"][0]["module_id"] == "demo.assets.total"
print("OK: Anmeldung, Einzelrechte, Dashboards, Karte, Wallboard, Delegation, CSRF und Persistenz")
