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
  renderNav(); navigate(state.user.role === "wallboard" ? "wallboard" : "departments");
}
function renderNav() {
  const nav = $("#navigation"); clear(nav);
  const views = state.user.role === "wallboard" ? [["wallboard", "Besprechungsraum"]] : [
    ["departments", "Dashboards"], ["map", "Karte"], ["catalog", "Module"]
  ];
  if (state.user.role === "admin") views.push(["wallboard", "Besprechungsraum"], ["builder", "Dashboard erstellen"]);
  if (state.user.role === "admin") views.push(["users", "Benutzerverwaltung"], ["permissions", "Berechtigungen"]);
  views.push(["account", "Mein Konto"]);
  for (const [route, label] of views) {
    const button = node("button", "nav-button", label); button.type = "button";
    button.addEventListener("click", () => navigate(route)); nav.append(button);
  }
}
async function navigate(route, detail = null) {
  state.route = route; message("");
  const active = {module:"catalog",department:"departments",dashboard:"departments",maengel:"departments",category:"departments"}[route] || route;
  document.querySelectorAll(".nav-button").forEach(button => button.classList.toggle("active", button.textContent === ({overview:"Dashboards",departments:"Dashboards",maengel:"Dashboards",map:"Karte",catalog:"Module",builder:"Dashboard erstellen",wallboard:"Besprechungsraum",users:"Benutzerverwaltung",permissions:"Berechtigungen",account:"Mein Konto"}[active])));
  const titles = {overview:"Gesamtübersicht",departments:"Dashboards",department:"Fachansicht",dashboard:"Dashboard",maengel:"Mängelmelder",category:"Meldekategorie",module:"Modul",map:"Karte",catalog:"Module",builder:"Dashboard erstellen",wallboard:"Besprechungsraum",users:"Benutzerverwaltung",permissions:"Berechtigungen",account:"Mein Konto"};
  $("#page-title").textContent = titles[route] || "Dashboard";
  const intros = {
    map: "Standorte",
    departments: "Verfügbare Ansichten",
    users: "Konten verwalten",
    account: "Passwort ändern"
  };
  $("#page-intro").textContent = intros[route] || "";
  const region = $("#content-region"); clear(region);
  try {
    if (["overview", "wallboard"].includes(route)) await renderDashboards(route, region);
    else if (route === "departments") await renderDepartments(region);
    else if (route === "department") await renderDepartment(detail, region);
    else if (route === "dashboard") await renderCustomDashboard(detail, region);
    else if (route === "maengel") await renderMaengel(region);
    else if (route === "category") await renderCategory(detail, region);
    else if (route === "module") await renderModuleDetail(detail, region);
    else if (route === "catalog") await renderCatalog(region);
    else if (route === "builder") await renderBuilder(region);
    else if (route === "map") await renderMap(region);
    else if (route === "users") await renderUsers(region);
    else if (route === "permissions") await renderPermissions(region);
    else if (route === "account") renderAccount(region);
  } catch (error) { message(error.message); }
}
function metricCard(module, visual = "metric", detail = false) {
  const card = node("article", `panel metric kind-${module.value_type}`); card.append(node("h2", "", module.title));
  if (detail) card.append(node("p", "muted", module.description));
  renderModulePayload(module, card);
  if (detail) card.append(node("span", `status ${module.status}`, {current:"Aktuell",stale:"Historisch",error:"Quelle gestört",empty:"Keine Daten"}[module.status] || module.status));
  if (detail) { const meta = node("div", "meta");
    meta.append(node("span", "", `Quelle: ${module.source_id}`));
    meta.append(node("span", "", `Quelldaten: ${date(module.source_at)}`));
    meta.append(node("span", "", `Letzte Synchronisation: ${date(module.synced_at)}`));
    card.append(meta); }
  if (!detail) { const open = node("button", "module-open", "Modul einzeln öffnen →"); open.type = "button";
    open.addEventListener("click", () => navigate("module", module.id)); card.append(open); }
  return card;
}
function metricCluster(modules) {
  const panel = node("section", "panel metric-cluster");
  for (const module of modules) { const item = node("div", "cluster-item");
    item.append(node("span", "cluster-label", module.title));
    const formatted = typeof module.value === "number" ? new Intl.NumberFormat("de-DE", {maximumFractionDigits:1}).format(module.value) : String(module.value ?? "—");
    item.append(node("strong", "cluster-value", formatted));
    const open = node("button", "module-open", "Details →"); open.addEventListener("click", () => navigate("module", module.id));
    item.append(open); panel.append(item); }
  return panel;
}
async function renderDashboards(view, region) {
  const dashboards = (await api("/api/dashboards")).filter(item => item.view === view);
  if (!dashboards.length) { region.append(node("p", "panel", "Keine freigegebene Dashboarddefinition vorhanden.")); return; }
  const toolbar = node("div", "toolbar"); const select = node("select"); select.setAttribute("aria-label", "Dashboard auswählen");
  dashboards.sort((a,b) => Number(b.id === (view === "overview" ? "legacy-overview" : "legacy-wallboard")) - Number(a.id === (view === "overview" ? "legacy-overview" : "legacy-wallboard")));
  for (const dash of dashboards) { const option = node("option", "", dash.title); option.value = dash.id; select.append(option); }
  toolbar.append(select); region.append(toolbar);
  const grid = node("div", "grid"); region.append(grid);
  const controls = node("div", "toolbar section-space"); region.append(controls); let visible = view === "overview" ? 8 : Infinity;
  const visibility = node("div"); region.append(visibility);
  async function load() { const dashboard = await api(`/api/dashboards/${encodeURIComponent(select.value)}`); clear(grid);
    if (!dashboard.items.length) grid.append(node("p", "panel", "Für dieses Konto sind hier keine Werte freigegeben."));
    for (const item of dashboard.items.slice(0,visible)) grid.append(metricCard(item.module, item.visual));
    clear(controls);
    if (view === "overview" && dashboard.items.length > 8) {
      const toggle = node("button", "secondary", visible >= dashboard.items.length ? "Weniger anzeigen" : "Mehr Daten anzeigen");
      toggle.addEventListener("click", () => { visible = visible >= dashboard.items.length ? 8 : dashboard.items.length; load().catch(error => message(error.message)); }); controls.append(toggle);
    }
    clear(visibility); await renderDashboardVisibility(dashboard.id, visibility);
  }
  select.addEventListener("change", () => load().catch(error => message(error.message))); await load();
}
async function renderCatalog(region) {
  const modules = await api("/api/modules");
  const panel = node("section", "panel"); panel.append(node("h2", "", "Module"));
  for (const module of modules) { const row = node("div", "catalog-row"); const info = node("div");
    info.append(node("strong", "", module.title));
    const open = node("button", "module-open", "Öffnen"); open.addEventListener("click", () => navigate("module", module.id));
    row.append(info, open); panel.append(row); }
  region.append(panel);
}
function renderModulePayload(module, card) {
  const value = module.value;
  if (value === null || value === undefined) { card.append(node("p", "empty-state", "Für dieses Modul liegen noch keine Daten vor.")); return; }
  if (["number", "text"].includes(module.value_type)) {
    const formatted = typeof value === "number" ? new Intl.NumberFormat("de-DE", {maximumFractionDigits:1}).format(value) : value;
    const display = node("div", "value");
    display.append(node("strong", "value-number", String(formatted)));
    if (module.unit) display.append(node("span", "value-unit", module.unit));
    card.append(display); return;
  }
  if (module.value_type === "table") { renderTableValue(value, card); return; }
  if (["series", "distribution"].includes(module.value_type)) { renderSeriesValue(value, card); return; }
  if (module.value_type === "schematic") { renderSchematicValue(value, card); return; }
  if (module.value_type === "reports") {
    card.append(node("p", "muted", `${value.count || 0} Meldungen`));
    const listing = node("div", "report-list"); card.append(listing);
    renderReportList(listing).catch(error => message(error.message));
  }
}
function renderTableValue(value, card) {
  if (!value || !Array.isArray(value.columns) || !Array.isArray(value.rows)) return;
  const wrap = node("div", "table-wrap"); const table = node("table");
  const head = node("thead"); const heading = node("tr");
  for (const column of value.columns) heading.append(node("th", "", column));
  head.append(heading); table.append(head);
  const body = node("tbody");
  for (const row of value.rows) { const tr = node("tr"); for (const cell of row) tr.append(node("td", "", String(cell))); body.append(tr); }
  table.append(body); wrap.append(table); card.append(wrap);
  if (value.rows.length > 3) { const search = node("input"); search.type = "search"; search.placeholder = "Tabelle filtern"; search.setAttribute("aria-label", "Tabelle filtern");
    search.addEventListener("input", () => { const query = search.value.toLocaleLowerCase("de");
      body.querySelectorAll("tr").forEach(row => row.hidden = !row.textContent.toLocaleLowerCase("de").includes(query)); });
    card.insertBefore(search, wrap); }
}
function renderSeriesValue(value, card) {
  const rows = Array.isArray(value) ? value : value?.values?.map(([label, amount]) => ({label, value:amount}));
  if (!Array.isArray(rows) || !rows.length) { card.append(node("p", "empty-state", "Keine Werte vorhanden.")); return; }
  const recent = rows.length > 31 ? rows.slice(-30) : rows;
  const maximum = Math.max(1, ...recent.map(item => Number(item.value) || 0));
  const list = node("div", "bar-list");
  for (const item of recent) { const row = node("div", "bar-row"); const label = node("span", "", String(item.label));
    const track = node("span", "bar-track"); const fill = node("span", "bar-fill"); fill.style.width = `${Math.max(0,Number(item.value) || 0)/maximum*100}%`; track.append(fill);
    row.append(label, track, node("strong", "", String(item.value))); list.append(row); }
  if (rows.length > recent.length) card.append(node("p", "muted", `Die letzten ${recent.length} von ${rows.length} Zeitpunkten.`));
  card.append(list);
}
function renderSchematicValue(points, card) {
  if (!Array.isArray(points)) return;
  const frame = node("div", "schematic-frame"); const detail = node("p", "muted", "Punkt auswählen für die Beispieldetails.");
  for (const [x,y,label,description] of points) { const marker = node("button", "map-pin", "●"); marker.type = "button"; marker.title = label;
    marker.style.left = `${x}%`; marker.style.top = `${y}%`; marker.addEventListener("click", () => detail.textContent = `${label} · ${description}`); frame.append(marker); }
  card.append(frame, detail);
}
async function renderModuleDetail(moduleId, region) {
  if (!moduleId) throw new Error("Modul-ID fehlt");
  const module = await api(`/api/modules/${encodeURIComponent(moduleId)}`);
  $("#page-title").textContent = module.title;
  $("#page-intro").textContent = module.description;
  const back = node("button", "secondary", "← Zurück zum Modulkatalog"); back.addEventListener("click", () => navigate("catalog")); region.append(back);
  const card = metricCard(module, "metric", true); card.classList.add("module-detail", "section-space"); region.append(card);
  const facts = node("section", "panel section-space"); facts.append(node("h2", "", "Modulinhalt und Herkunft"));
  for (const [label, value] of [["Technische ID",module.id],["Version",module.version],["Datentyp",module.value_type],
    ["Einheit",module.unit || "keine"],["Verantwortung",module.owner],["Klassifikation",module.classification],
    ["Erlaubte Ansichten",module.allowed_views.join(", ")],["Regel",module.rule],
    ["Quellzeitpunkt",date(module.source_at)],["Letzte Synchronisation",date(module.synced_at)]]) {
    const row = node("div", "fact-row"); row.append(node("strong", "", label), node("span", "", String(value))); facts.append(row);
  }
  region.append(facts);
}
async function renderDepartments(region) {
  const all = await api("/api/dashboards");
  const trafficVisible = all.some(item => item.id === "legacy-dept-verkehrstechnik");
  const departments = all.filter(item =>
    item.id === "legacy-maengel" || item.id === "legacy-overview" || item.id === "legacy-wallboard" ||
    item.id.startsWith("legacy-dept-") || item.id.startsWith("user-") ||
    (item.id.startsWith("legacy-topic-") && !trafficVisible));
  const grid = node("div", "grid");
  for (const department of departments) { const card = node("article", "panel directory-card");
    card.append(node("h2", "", department.title));
    const open = node("button", "module-open", "Öffnen →"); open.addEventListener("click", () => navigate(
      department.id === "legacy-maengel" ? "maengel" : department.id.startsWith("legacy-dept-") || department.id.startsWith("legacy-topic-") ? "department" : "dashboard",
      department.id)); card.append(open); grid.append(card); }
  if (!departments.length) grid.append(node("p", "panel", "Keine Fachbereichsansichten für dieses Konto freigegeben."));
  region.append(grid);
}
async function renderCustomDashboard(dashboardId, region) {
  if (!dashboardId || dashboardId.length > 120) throw new Error("Dashboard nicht gefunden");
  const dashboard = await api(`/api/dashboards/${encodeURIComponent(dashboardId)}`);
  $("#page-title").textContent = dashboard.title;
  const back = node("button", "secondary", "← Dashboards"); back.addEventListener("click", () => navigate("departments")); region.append(back);
  const grid = node("div", "grid section-space");
  for (const item of dashboard.items) grid.append(metricCard(item.module));
  region.append(grid);
  await renderDashboardVisibility(dashboardId, region);
}
async function renderDepartment(dashboardId, region) {
  if (!dashboardId?.startsWith("legacy-dept-") && !dashboardId?.startsWith("legacy-topic-")) throw new Error("Fachansicht nicht gefunden");
  const dashboard = await api(`/api/dashboards/${encodeURIComponent(dashboardId)}`);
  $("#page-title").textContent = dashboard.title;
  const back = node("button", "secondary", "← Dashboards"); back.addEventListener("click", () => navigate("departments")); region.append(back);
  if (dashboardId === "legacy-dept-verkehrstechnik") {
    const topics = (await api("/api/dashboards")).filter(item => item.id.startsWith("legacy-topic-"));
    const links = node("div", "grid section-space");
    for (const topic of topics) { const card = node("article", "panel directory-card"); card.append(node("h2", "", topic.title));
      const open = node("button", "module-open", "Fach-Dashboard öffnen →"); open.addEventListener("click", () => navigate("department", topic.id)); card.append(open); links.append(card); }
    region.append(links);
  }
  const grid = node("div", "grid section-space");
  for (const item of dashboard.items) grid.append(metricCard(item.module));
  region.append(grid);
  await renderDashboardVisibility(dashboardId, region);
}
async function renderMaengel(region) {
  const dashboard = await api("/api/dashboards/legacy-maengel");
  const grid = node("div", "grid section-space");
  if (!dashboard.items.length) grid.append(node("p", "panel", "Keine Mängelmelder-Module für dieses Konto freigegeben."));
  const keyIds = ["legacy.maengel.total","legacy.maengel.resolved","legacy.maengel.active"];
  const keyModules = keyIds.map(id => dashboard.items.find(item => item.module_id === id)?.module).filter(Boolean);
  if (keyModules.length) grid.append(metricCluster(keyModules));
  for (const item of dashboard.items) if (!keyIds.includes(item.module_id)) grid.append(metricCard(item.module));
  region.append(grid);
  const categoryModule = dashboard.items.find(item => item.module_id === "legacy.maengel.category_counts")?.module;
  const reportsModule = dashboard.items.find(item => item.module_id === "legacy.maengel.reports");
  if (categoryModule && reportsModule && Array.isArray(categoryModule.value)) {
    const box = node("section", "panel section-space"); box.append(node("h2", "", "Meldekategorien öffnen"));
    const list = node("div", "category-links");
    for (const category of categoryModule.value) { const button = node("button", "category-link", `${category.label} · ${category.value}`);
      button.addEventListener("click", () => navigate("category", category.label)); list.append(button); }
    box.append(list); region.append(box);
  }
  await renderDashboardVisibility("legacy-maengel", region);
}
async function renderCategory(category, region) {
  if (!category) throw new Error("Kategorie fehlt");
  const summary = await api(`/api/legacy/categories/${encodeURIComponent(category)}/summary`);
  $("#page-title").textContent = summary.category;
  $("#page-intro").textContent = "";
  const back = node("button", "secondary", "← Mängelmelder"); back.addEventListener("click", () => navigate("maengel")); region.append(back);
  const moduleLink = node("button", "module-open", "Kategorie als Modul öffnen →");
  moduleLink.addEventListener("click", () => navigate("module", summary.module_id)); region.append(moduleLink);
  const grid = node("div", "grid section-space");
  for (const [label, value] of [["Meldungen",summary.total],["Gelöst",summary.statuses["Gelöst"] || 0],
    ["In Bearbeitung",summary.statuses["In Bearbeitung"] || 0],["Offen",summary.statuses["Offen"] || 0],
    ["Lösungsquote",`${Math.round((summary.statuses["Gelöst"] || 0)/summary.total*100)} %`]]) {
    const card = node("article", "panel metric"); card.append(node("h2", "", label), node("div", "value", String(value))); grid.append(card); }
  region.append(grid);
  const trend = node("section", "panel section-space"); trend.append(node("h2", "", "Meldungseingang im Zeitverlauf"));
  renderSeriesValue(summary.timeline, trend); region.append(trend);
  const reports = node("section", "panel section-space"); reports.append(node("h2", "", "Meldungen dieser Kategorie"));
  await renderReportList(reports, category); region.append(reports);
}
async function renderReportList(container, fixedCategory = null) {
  const controls = node("div", "report-controls");
  const search = node("input"); search.type = "search"; search.placeholder = "Meldungen oder Orte suchen"; search.setAttribute("aria-label", "Meldungen durchsuchen");
  const status = node("select"); status.setAttribute("aria-label", "Status filtern");
  for (const [value,label] of [["","Alle Status"],["Offen","Offen"],["In Bearbeitung","In Bearbeitung"],["Gelöst","Gelöst"]]) {
    const option = node("option", "", label); option.value = value; status.append(option); }
  const size = node("select"); size.setAttribute("aria-label", "Meldungen pro Seite");
  for (const amount of [10,25,50]) { const option = node("option", "", `${amount} pro Seite`); option.value = String(amount); size.append(option); }
  size.value = "25"; controls.append(search,status,size); container.append(controls);
  const body = node("div", "report-rows"); container.append(body);
  const footer = node("div", "report-footer"); const count = node("span"); const previous = node("button", "secondary", "Zurück");
  const next = node("button", "secondary", "Weiter"); footer.append(count,previous,next); container.append(footer);
  let page = 1; let timer = null;
  async function load() {
    const params = new URLSearchParams({page:String(page),page_size:size.value});
    if (fixedCategory) params.set("category",fixedCategory);
    if (status.value) params.set("status",status.value);
    if (search.value.trim()) params.set("search",search.value.trim());
    const result = await api(`/api/legacy/reports?${params}`); clear(body);
    if (!result.rows.length) body.append(node("p", "empty-state", "Keine passenden Meldungen."));
    for (const report of result.rows) { const row = node("article", "report-row"); const info = node("div");
      info.append(node("strong", "", report.description), node("p", "muted", `${report.id} · ${report.category} · ${report.status} · ${report.reported_on}`));
      info.append(node("p", "muted", report.location || "Ort nicht angegeben")); row.append(info);
      if (report.detail_url) { const link = node("a", "module-open", "Originaleintrag ↗"); link.href = report.detail_url;
        link.target = "_blank"; link.rel = "noopener noreferrer"; row.append(link); }
      body.append(row); }
    const pages = Math.max(1,Math.ceil(result.total/Number(size.value)));
    count.textContent = `${result.total} Meldungen · Seite ${page} von ${pages}`;
    previous.disabled = page <= 1; next.disabled = page >= pages;
  }
  function reset() { page = 1; load().catch(error => message(error.message)); }
  status.addEventListener("change",reset); size.addEventListener("change",reset);
  search.addEventListener("input",() => { clearTimeout(timer); timer = setTimeout(reset,300); });
  previous.addEventListener("click",() => { page -= 1; load().catch(error => message(error.message)); });
  next.addEventListener("click",() => { page += 1; load().catch(error => message(error.message)); });
  await load();
}
async function renderBuilder(region) {
  if (state.user.role !== "admin") throw new Error("Nur Admin-Konten dürfen Dashboards erstellen.");
  const panel = node("section", "panel"); panel.append(node("h2", "", "Neues Dashboard zusammenstellen"));
  const form = node("form", "builder"); const titleLabel = node("label", "", "Titel");
  const title = node("input"); title.type = "text"; title.required = true; title.maxLength = 100; titleLabel.append(title); form.append(titleLabel);
  const viewLabel = node("label", "", "Ansicht"); const select = node("select");
  for (const [value, label] of [["overview","Gesamtübersicht"],["department","Fachansicht"],["wallboard","Besprechungsraum"]]) { const option = node("option", "", label); option.value = value; select.append(option); }
  viewLabel.append(select); form.append(viewLabel);
  const list = node("div", "checkbox-list"); form.append(node("strong", "", "Module"), list);
  async function loadOptions() { const available = await api(`/api/modules?view=${select.value}`); clear(list);
    for (const module of available) { const label = node("label"); const input = node("input"); input.type = "checkbox"; input.value = module.id;
      label.append(input, document.createTextNode(` ${module.title}`)); list.append(label); }
  }
  select.addEventListener("change", () => { loadOptions().catch(error => message(error.message)); updateVisibility(); }); await loadOptions();
  const visibility = node("div", "checkbox-list");
  for (const role of ["staff","viewer","wallboard"]) {
    const option = node("label"); const input = node("input"); input.type = "checkbox"; input.value = role;
    option.append(input, document.createTextNode(` Für ${role} sichtbar`)); visibility.append(option);
  }
  function updateVisibility() { visibility.querySelectorAll("label").forEach(label => {
    const input = label.querySelector("input");
    label.hidden = (input.value === "wallboard") !== (select.value === "wallboard");
    if (label.hidden) input.checked = false;
  }); }
  updateVisibility();
  form.append(node("strong", "", "Sichtbarkeit"), visibility);
  const submit = node("button", "primary", "Dashboard speichern"); submit.type = "submit"; form.append(submit);
  form.addEventListener("submit", async event => { event.preventDefault(); const items = [...list.querySelectorAll("input:checked")].map(input => ({module_id: input.value}));
    if (!items.length) { message("Bitte mindestens ein Modul auswählen."); return; }
    const visible_roles = [...visibility.querySelectorAll("input:checked")].map(input => input.value);
    try { const saved = await api("/api/dashboards", {method:"POST",body:JSON.stringify({title:title.value,view:select.value,items,visible_roles})}); await navigate("dashboard",saved.id); message("Dashboard gespeichert."); }
    catch (error) { message(error.message); }
  }); panel.append(form); region.append(panel);
}
async function renderMap(region) {
  const panel = node("section", "panel"); panel.append(node("h2", "", "Karte"));
  const layerModules = await api("/api/modules?view=map");
  const layers = node("div", "layer-controls"); const enabled = new Set(layerModules.map(module => module.id));
  for (const module of layerModules) { const label = node("label"); const input = node("input"); input.type = "checkbox"; input.checked = true;
    input.addEventListener("change",() => { input.checked ? enabled.add(module.id) : enabled.delete(module.id); draw().catch(error => message(error.message)); });
    label.append(input,document.createTextNode(` ${module.title} (${module.value})`)); layers.append(label); }
  panel.append(layers);
  const tools = node("div", "toolbar"); const bounds = {west:8.40,east:8.46,south:49.45,north:49.50};
  const actions = [["＋",() => zoom(.7)],["－",() => zoom(1.4)],["←",() => pan(-1,0)],["→",() => pan(1,0)],["↑",() => pan(0,1)],["↓",() => pan(0,-1)],
    ["Zurücksetzen",() => { Object.assign(bounds,{west:8.40,east:8.46,south:49.45,north:49.50}); draw().catch(error => message(error.message)); }]];
  for (const [label,action] of actions) { const button = node("button", "secondary", label); button.type = "button"; button.addEventListener("click",action); tools.append(button); }
  panel.append(tools);
  const frame = node("div", "map-frame"); frame.append(node("span", "map-label", "Ludwigshafen · schematische Ansicht"));
  const detail = node("div", "map-detail", "Standort auswählen, um Beispieldetails zu sehen."); panel.append(frame,detail); region.append(panel);
  function zoom(factor) { const cx = (bounds.west+bounds.east)/2, cy=(bounds.south+bounds.north)/2;
    const width=Math.min(.09,Math.max(.006,(bounds.east-bounds.west)*factor)); const height=Math.min(.08,Math.max(.005,(bounds.north-bounds.south)*factor));
    Object.assign(bounds,{west:cx-width/2,east:cx+width/2,south:cy-height/2,north:cy+height/2}); draw().catch(error => message(error.message)); }
  function pan(x,y) { const dx=(bounds.east-bounds.west)*.3*x,dy=(bounds.north-bounds.south)*.3*y;
    bounds.west+=dx; bounds.east+=dx; bounds.south+=dy; bounds.north+=dy; draw().catch(error => message(error.message)); }
  async function draw() { const params=new URLSearchParams(Object.fromEntries(Object.entries(bounds).map(([key,value]) => [key,String(value)])));
    const objects=await api(`/api/map?${params}`); frame.querySelectorAll(".map-pin").forEach(pin => pin.remove());
    for (const object of objects.filter(item => enabled.has(item.module_id))) { const pin=node("button", "map-pin", "●"); pin.type="button";
      pin.title=object.label; pin.setAttribute("aria-label",object.label);
      pin.style.left=`${(object.longitude-bounds.west)/(bounds.east-bounds.west)*100}%`;
      pin.style.top=`${(bounds.north-object.latitude)/(bounds.north-bounds.south)*100}%`;
      pin.addEventListener("click",() => { clear(detail); detail.append(node("strong", "", object.label));
        detail.append(node("p", "", `${object.category} · ${object.status} · ${object.detail}`));
        const open=node("button", "module-open", "Kartenmodul öffnen →"); open.addEventListener("click",() => navigate("module",object.module_id)); detail.append(open); }); frame.append(pin); }
    frame.querySelector(".map-label").textContent=`Ludwigshafen · ${objects.filter(item => enabled.has(item.module_id)).length} Beispielmarker im Ausschnitt`;
  }
  await draw();
}
async function renderDashboardVisibility(dashboardId, region) {
  if (state.user.role !== "admin") return;
  const permissions = await api("/api/admin/permissions");
  const dashboard = permissions.dashboards.find(item => item.id === dashboardId);
  if (!dashboard) return;
  const enabled = new Set(permissions.dashboard_visibility.filter(item => item.dashboard_id === dashboardId).map(item => item.role));
  const panel = node("section", "panel section-space"); panel.append(node("h2", "", "Sichtbarkeit"));
  const options = node("div", "permission-list");
  options.append(node("span", "permission-row", "Admin · immer sichtbar"));
  for (const role of dashboard.view === "wallboard" ? ["wallboard"] : ["staff","viewer"]) {
    const label = node("label", "permission-row"); const input = node("input"); input.type = "checkbox"; input.checked = enabled.has(role);
    input.addEventListener("change", async () => { const selected = input.checked; input.disabled = true;
      try { await api(`/api/admin/dashboards/${encodeURIComponent(dashboardId)}/roles/${role}`, {method:"PUT",body:JSON.stringify({can_view:selected})}); message("Sichtbarkeit gespeichert."); }
      catch (error) { input.checked = !selected; message(error.message); }
      finally { input.disabled = false; } });
    label.append(input, document.createTextNode(` ${role}`)); options.append(label);
  }
  panel.append(options); region.append(panel);
}
async function renderPermissions(region) {
  if (state.user.role !== "admin") throw new Error("Nicht berechtigt");
  const data = await api("/api/admin/permissions");
  const toolbar = node("div", "toolbar"); const role = node("select"); role.setAttribute("aria-label", "Rolle auswählen");
  for (const name of data.roles) { const option = node("option", "", name); option.value = name; role.append(option); }
  toolbar.append(node("strong", "", "Rolle"),role); region.append(toolbar);
  region.append(node("p", "muted", "Admin hat immer vollständigen Zugriff. Sichtbare Dashboards benötigen zusätzlich mindestens ein freigegebenes Modul."));
  const content = node("div"); region.append(content);
  function draw() {
    clear(content);
    const selected = role.value;
    const moduleIds = new Set(data.module_permissions.filter(item => item.role === selected).map(item => item.module_id));
    const dashboardIds = new Set(data.dashboard_visibility.filter(item => item.role === selected).map(item => item.dashboard_id));
    const modulePanel = node("section", "panel section-space"); modulePanel.append(node("h2", "", "Module"));
    const moduleSearch = node("input"); moduleSearch.type = "search"; moduleSearch.placeholder = "Module suchen"; moduleSearch.setAttribute("aria-label", "Module suchen");
    modulePanel.append(moduleSearch);
    const moduleList = node("div", "permission-list");
    for (const module of data.modules) {
      if ((selected === "wallboard") !== module.allowed_views.includes("wallboard")) continue;
      const label = node("label", "permission-row"); const input = node("input"); input.type = "checkbox"; input.checked = moduleIds.has(module.id);
      input.addEventListener("change", async () => { const checked = input.checked; input.disabled = true;
        try { await api(`/api/admin/roles/${selected}/modules/${encodeURIComponent(module.id)}`, {method:"PUT",body:JSON.stringify({can_read:checked})});
          data.module_permissions = data.module_permissions.filter(item => !(item.role === selected && item.module_id === module.id));
          if (checked) data.module_permissions.push({role:selected,module_id:module.id});
          message("Modulrecht gespeichert."); }
        catch (error) { input.checked = !checked; message(error.message); }
        finally { input.disabled = false; } });
      label.append(input, document.createTextNode(` ${module.title}`)); moduleList.append(label);
    }
    moduleSearch.addEventListener("input", () => { const term = moduleSearch.value.toLocaleLowerCase("de");
      moduleList.querySelectorAll("label").forEach(row => row.hidden = !row.textContent.toLocaleLowerCase("de").includes(term)); });
    modulePanel.append(moduleList); content.append(modulePanel);
    const dashboardPanel = node("section", "panel section-space"); dashboardPanel.append(node("h2", "", "Dashboards"));
    const dashboardList = node("div", "permission-list");
    for (const dashboard of data.dashboards) {
      if ((selected === "wallboard") !== (dashboard.view === "wallboard")) continue;
      const label = node("label", "permission-row"); const input = node("input"); input.type = "checkbox"; input.checked = dashboardIds.has(dashboard.id);
      input.addEventListener("change", async () => { const checked = input.checked; input.disabled = true;
        try { await api(`/api/admin/dashboards/${encodeURIComponent(dashboard.id)}/roles/${selected}`, {method:"PUT",body:JSON.stringify({can_view:checked})});
          data.dashboard_visibility = data.dashboard_visibility.filter(item => !(item.role === selected && item.dashboard_id === dashboard.id));
          if (checked) data.dashboard_visibility.push({role:selected,dashboard_id:dashboard.id});
          message("Dashboard-Sichtbarkeit gespeichert."); }
        catch (error) { input.checked = !checked; message(error.message); }
        finally { input.disabled = false; } });
      label.append(input, document.createTextNode(` ${dashboard.title}`)); dashboardList.append(label);
    }
    dashboardPanel.append(dashboardList); content.append(dashboardPanel);
  }
  role.addEventListener("change", draw); draw();
}
async function renderUsers(region) {
  if (state.user.role !== "admin") throw new Error("Nicht berechtigt");
  const panel = node("section", "panel"); panel.append(node("h2", "", "Testkonten in PostgreSQL"));
  const users = await api("/api/admin/users");
  for (const user of users) { const row = node("div", "catalog-row"); const details = node("div", "user-details");
    details.append(node("strong", "", user.id));
    if (user.id !== state.user.id) {
      const role = node("select"); role.setAttribute("aria-label", `Rolle von ${user.id}`);
      for (const name of ["admin","staff","viewer","wallboard"]) { const option = node("option", "", name); option.value = name; role.append(option); }
      role.value = user.role; role.addEventListener("change", async () => { const selected = role.value; role.disabled = true;
        try { await api(`/api/admin/users/${encodeURIComponent(user.id)}/role`, {method:"PATCH",body:JSON.stringify({role:selected})}); await renderUsersInto(region); message("Rolle gespeichert."); }
        catch (error) { role.value = user.role; message(error.message); }
        finally { role.disabled = false; } }); details.append(role);
      const disclosure = node("details"); disclosure.append(node("summary", "", "Passwort neu setzen"));
      const reset = node("form", "reset-form"); const input = labeledInput("Neues Passwort", "password", reset);
      input.required = true; input.minLength = 12; input.autocomplete = "new-password";
      const button = node("button", "primary", "Speichern"); button.type = "submit"; reset.append(button);
      reset.addEventListener("submit", async event => { event.preventDefault(); try {
        await api(`/api/admin/users/${encodeURIComponent(user.id)}/password`, {method:"POST",body:JSON.stringify({new_password:input.value})});
        input.value = ""; disclosure.open = false; message("Passwort in der Datenbank aktualisiert.");
      } catch (error) { message(error.message); } }); disclosure.append(reset); details.append(disclosure);
      const remove = node("button", "secondary", "Nutzer löschen"); remove.type = "button";
      remove.addEventListener("click", async () => { if (!window.confirm(`Konto ${user.id} löschen?`)) return;
        try { await api(`/api/admin/users/${encodeURIComponent(user.id)}`, {method:"DELETE"}); message("Nutzer gelöscht."); await renderUsersInto(region); }
        catch (error) { message(error.message); } }); details.append(remove);
    }
    row.append(details); if (user.id === state.user.id) row.append(node("span", "pill", user.role)); panel.append(row); }
  const form = node("form", "builder section-space"); form.append(node("h2", "", "Konto anlegen"));
  const id = labeledInput("Kennung", "text", form); id.required = true; id.maxLength = 80;
  const roleLabel = node("label", "", "Testrolle"); const role = node("select");
  for (const value of ["viewer", "staff", "wallboard", "admin"]) { const option = node("option", "", value); option.value = value; role.append(option); }
  roleLabel.append(role); form.append(roleLabel);
  const password = labeledInput("Startpasswort (mindestens 12 Zeichen)", "password", form); password.required = true; password.minLength = 12; password.autocomplete = "new-password";
  const submit = node("button", "primary", "Konto speichern"); submit.type = "submit"; form.append(submit);
  form.addEventListener("submit", async event => { event.preventDefault(); try {
    await api("/api/admin/users", {method:"POST",body:JSON.stringify({id:id.value,role:role.value,password:password.value})});
    password.value = ""; message("Konto in der Datenbank angelegt."); await renderUsersInto(region);
  } catch (error) { message(error.message); } });
  panel.append(form); region.append(panel);
}
async function renderUsersInto(region) { clear(region); await renderUsers(region); }
function labeledInput(labelText, type, form) {
  const label = node("label", "", labelText); const input = node("input"); input.type = type; label.append(input); form.append(label); return input;
}
function renderAccount(region) {
  const panel = node("section", "panel"); panel.append(node("h2", "", "Passwort ändern"));
  panel.append(node("p", "muted", "Das neue Passwort wird ausschließlich als Hash in PostgreSQL gespeichert. Danach ist eine erneute Anmeldung nötig."));
  const form = node("form", "builder"); const current = labeledInput("Bisheriges Passwort", "password", form);
  const next = labeledInput("Neues Passwort (mindestens 12 Zeichen)", "password", form);
  current.required = next.required = true; next.minLength = 12; current.autocomplete = "current-password"; next.autocomplete = "new-password";
  const submit = node("button", "primary", "Passwort ändern"); submit.type = "submit"; form.append(submit);
  form.addEventListener("submit", async event => { event.preventDefault(); try {
    await api("/api/me/password", {method:"POST",body:JSON.stringify({current_password:current.value,new_password:next.value})});
    current.value = next.value = ""; state.user = null; $("#workspace").hidden = true; $("#identity").hidden = true; $("#login-view").hidden = false;
    message(""); $("#login-error").textContent = "Passwort geändert. Bitte erneut anmelden.";
  } catch (error) { message(error.message); } });
  panel.append(form); region.append(panel);
}
$("#login-form").addEventListener("submit", async event => { event.preventDefault(); $("#login-error").textContent = "";
  try { state.user = await api("/api/login", {method:"POST",body:JSON.stringify({username:$("#username").value,password:$("#password").value})}); $("#password").value = ""; showWorkspace(); }
  catch { $("#login-error").textContent = "Anmeldung fehlgeschlagen."; }
});
$("#logout").addEventListener("click", async () => { try { await api("/api/logout", {method:"POST"}); } finally { state.user = null; $("#workspace").hidden = true; $("#identity").hidden = true; $("#login-view").hidden = false; document.body.classList.remove("wallboard"); } });
initialize();
