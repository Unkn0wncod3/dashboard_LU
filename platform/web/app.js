const $ = (selector) => document.querySelector(selector);
const state = { user: null, route: "overview", dashboards: [], modules: [] };

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  if (state.user && options.method && options.method !== "GET") headers["X-CSRF-Token"] = state.user.csrf;
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail || `HTTP ${response.status}`);
  return result;
}
function node(tag, className = "", text = "") {
  const element = document.createElement(tag); element.className = className; element.textContent = text; return element;
}
function clear(element) { element.replaceChildren(); }
function message(text) { const box = $("#message"); box.textContent = text; box.hidden = !text; }
function date(value) { return value ? new Date(value).toLocaleString("de-DE") : "nicht vorhanden"; }

async function initialize() {
  try { state.user = await api("/api/me"); showWorkspace(); }
  catch { $("#login-view").hidden = false; }
}
function showWorkspace() {
  $("#login-view").hidden = true; $("#workspace").hidden = false; $("#identity").hidden = false;
  $("#user-name").textContent = state.user.id;
  document.body.classList.toggle("wallboard", state.user.role === "wallboard");
  renderNav(); navigate(state.user.role === "wallboard" ? "wallboard" : "overview");
}
function renderNav() {
  const nav = $("#navigation"); clear(nav);
  const views = state.user.role === "wallboard" ? [["wallboard", "Besprechungsraum"]] : [
    ["overview", "Gesamtübersicht"], ["department", "Fachansicht"], ["map", "Stadtkarte"], ["catalog", "Modulkatalog"], ["builder", "Dashboard erstellen"]
  ];
  for (const [route, label] of views) {
    const button = node("button", "nav-button", label); button.type = "button";
    button.addEventListener("click", () => navigate(route)); nav.append(button);
  }
}
async function navigate(route) {
  state.route = route; message("");
  document.querySelectorAll(".nav-button").forEach(button => button.classList.toggle("active", button.textContent === ({overview:"Gesamtübersicht",department:"Fachansicht",map:"Stadtkarte",catalog:"Modulkatalog",builder:"Dashboard erstellen",wallboard:"Besprechungsraum"}[route])));
  const titles = {overview:"Gesamtübersicht",department:"Fachansicht",map:"Stadtkarte",catalog:"Modulkatalog",builder:"Dashboard erstellen",wallboard:"Besprechungsraum"};
  $("#page-title").textContent = titles[route];
  $("#page-intro").textContent = route === "map" ? "Kartenskizze mit synthetischen Standorten. Keine externe Kartenbasis." : "Freigegebene Testmodule mit sichtbarem Datenstand.";
  const region = $("#content-region"); clear(region);
  try {
    if (["overview", "department", "wallboard"].includes(route)) await renderDashboards(route, region);
    else if (route === "catalog") await renderCatalog(region);
    else if (route === "builder") await renderBuilder(region);
    else if (route === "map") await renderMap(region);
  } catch (error) { message(error.message); }
}
function metricCard(module, visual = "metric") {
  const card = node("article", "panel metric"); card.append(node("h2", "", module.title));
  card.append(node("p", "muted", module.description));
  card.append(node("div", "value", `${module.value ?? "—"}${module.unit ? ` ${module.unit}` : ""}`));
  card.append(node("span", `status ${module.status}`, {current:"Beispieldaten",stale:"Veraltet",error:"Quelle gestört",empty:"Keine Daten"}[module.status] || module.status));
  const meta = node("div", "meta");
  meta.append(node("span", "", `Quelle: ${module.source_id}`));
  meta.append(node("span", "", `Quelldaten: ${date(module.source_at)}`));
  meta.append(node("span", "", `Letzte Synchronisation: ${date(module.synced_at)}`));
  card.append(meta); return card;
}
async function renderDashboards(view, region) {
  const dashboards = (await api("/api/dashboards")).filter(item => item.view === view);
  if (!dashboards.length) { region.append(node("p", "panel", "Keine freigegebene Dashboarddefinition vorhanden.")); return; }
  const toolbar = node("div", "toolbar"); const select = node("select"); select.setAttribute("aria-label", "Dashboard auswählen");
  for (const dash of dashboards) { const option = node("option", "", dash.title); option.value = dash.id; select.append(option); }
  toolbar.append(select); region.append(toolbar);
  const grid = node("div", "grid"); region.append(grid);
  async function load() { const dashboard = await api(`/api/dashboards/${encodeURIComponent(select.value)}`); clear(grid);
    if (!dashboard.items.length) grid.append(node("p", "panel", "Für dieses Konto sind hier keine Werte freigegeben."));
    for (const item of dashboard.items) grid.append(metricCard(item.module, item.visual));
  }
  select.addEventListener("change", () => load().catch(error => message(error.message))); await load();
}
async function renderCatalog(region) {
  const modules = await api("/api/modules");
  const panel = node("section", "panel"); panel.append(node("h2", "", "Verfügbare atomare Module"));
  panel.append(node("p", "muted", "Jeder Wert ist einzeln berechtigt und besitzt eine stabile technische ID."));
  for (const module of modules) { const row = node("div", "catalog-row"); const info = node("div");
    info.append(node("strong", "", module.title), node("p", "", module.description), node("p", "", `ID: ${module.id} · Version ${module.version} · Quelle: ${module.source_id}`));
    row.append(info, node("span", "pill", module.classification)); panel.append(row); }
  region.append(panel);
}
async function renderBuilder(region) {
  const modules = await api("/api/modules?view=overview");
  const panel = node("section", "panel"); panel.append(node("h2", "", "Neues Dashboard zusammenstellen"));
  panel.append(node("p", "muted", "Nur bereits freigegebene Module können verwendet werden."));
  const form = node("form", "builder"); const titleLabel = node("label", "", "Titel");
  const title = node("input"); title.type = "text"; title.required = true; title.maxLength = 100; titleLabel.append(title); form.append(titleLabel);
  const viewLabel = node("label", "", "Ansicht"); const select = node("select");
  for (const [value, label] of [["overview","Gesamtübersicht"],["department","Fachansicht"]]) { const option = node("option", "", label); option.value = value; select.append(option); }
  viewLabel.append(select); form.append(viewLabel);
  const list = node("div", "checkbox-list"); form.append(node("strong", "", "Module"), list);
  async function loadOptions() { const available = await api(`/api/modules?view=${select.value}`); clear(list);
    for (const module of available) { const label = node("label"); const input = node("input"); input.type = "checkbox"; input.value = module.id;
      label.append(input, document.createTextNode(` ${module.title}`)); list.append(label); }
  }
  select.addEventListener("change", () => loadOptions().catch(error => message(error.message))); await loadOptions();
  const submit = node("button", "primary", "Dashboard speichern"); submit.type = "submit"; form.append(submit);
  form.addEventListener("submit", async event => { event.preventDefault(); const items = [...list.querySelectorAll("input:checked")].map(input => ({module_id: input.value}));
    if (!items.length) { message("Bitte mindestens ein Modul auswählen."); return; }
    try { await api("/api/dashboards", {method:"POST",body:JSON.stringify({title:title.value,view:select.value,items})}); message("Dashboard gespeichert."); navigate(select.value); }
    catch (error) { message(error.message); }
  }); panel.append(form); region.append(panel);
}
async function renderMap(region) {
  const panel = node("section", "panel"); panel.append(node("h2", "", "Synthetische Stadtkarte"));
  panel.append(node("p", "muted", "Schematische Fläche ohne externe Kartenkacheln. Objekte werden serverseitig nach Ausschnitt und Berechtigung gefiltert."));
  const frame = node("div", "map-frame"); frame.append(node("span", "map-label", "Ludwigshafen · schematische Ansicht"));
  const detail = node("div", "map-detail", "Standort auswählen, um Beispieldetails zu sehen.");
  const west = 8.42, east = 8.46, south = 49.46, north = 49.50;
  const objects = await api(`/api/map?west=${west}&east=${east}&south=${south}&north=${north}`);
  for (const object of objects) { const pin = node("button", "map-pin", "●"); pin.type = "button"; pin.title = object.label;
    pin.style.left = `${(object.longitude-west)/(east-west)*100}%`; pin.style.top = `${(north-object.latitude)/(north-south)*100}%`;
    pin.addEventListener("click", () => { detail.textContent = `${object.label}: ${object.detail} · Synthetisch`; }); frame.append(pin); }
  panel.append(frame, detail); region.append(panel);
}
$("#login-form").addEventListener("submit", async event => { event.preventDefault(); $("#login-error").textContent = "";
  try { state.user = await api("/api/login", {method:"POST",body:JSON.stringify({username:$("#username").value,password:$("#password").value})}); $("#password").value = ""; showWorkspace(); }
  catch { $("#login-error").textContent = "Anmeldung fehlgeschlagen."; }
});
$("#logout").addEventListener("click", async () => { try { await api("/api/logout", {method:"POST"}); } finally { state.user = null; $("#workspace").hidden = true; $("#identity").hidden = true; $("#login-view").hidden = false; document.body.classList.remove("wallboard"); } });
initialize();
