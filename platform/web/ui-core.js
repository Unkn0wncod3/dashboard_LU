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
function metricCard(module, visual = "metric", detail = false) {
  const card = node("article", `panel metric kind-${module.value_type}`); card.append(node("h2", "", module.title));
  if (detail) card.append(node("p", "muted", module.description));
  renderModulePayload(module, card);
  if (detail) card.append(node("span", `status ${module.status}`, {current:"Aktuell",stale:"Historisch",error:"Quelle gestört",empty:"Keine Daten"}[module.status] || module.status));
  if (detail) { const meta = node("div", "meta");
    meta.append(node("span", "", `Quelle: ${module.source?.title || module.source_id}`));
    meta.append(node("span", "", `Quelldaten: ${date(module.source_at)}`));
    meta.append(node("span", "", `Letzte Synchronisation: ${date(module.synced_at)}`));
    card.append(meta); }
  if (!detail) { const open = node("button", "module-open", "Modul einzeln öffnen →"); open.type = "button";
    open.addEventListener("click", () => navigate("module", module.id)); card.append(open); }
  return card;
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
    ["Erlaubte Ansichten",module.allowed_views.join(", ")],
    ["Herkunft",module.source?.origin || "Quellenbeschreibung fehlt"],
    ["Importart",module.source?.method || "unbekannt"],
    ["Aktualisierung",module.source?.update_mode || "unbekannt"],
    ["Quellenkennung",module.source_id],["Regel",module.rule],
    ["Quellzeitpunkt",date(module.source_at)],["Letzte Synchronisation",date(module.synced_at)]]) {
    const row = node("div", "fact-row"); row.append(node("strong", "", label), node("span", "", String(value))); facts.append(row);
  }
  region.append(facts);
}
async function renderCategory(category, region) {
  if (!category) throw new Error("Kategorie fehlt");
  const summary = await api(`/api/legacy/categories/${encodeURIComponent(category)}/summary`);
  $("#page-title").textContent = summary.category;
  $("#page-intro").textContent = "";
  const back = node("button", "secondary", "← Mängelmelder"); back.addEventListener("click", () => navigate("group", "maengelmelder")); region.append(back);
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
  try { await api("/api/login", {method:"POST",body:JSON.stringify({username:$("#username").value,password:$("#password").value})}); state.user = await api("/api/me"); $("#password").value = ""; showWorkspace(); }
  catch { $("#login-error").textContent = "Anmeldung fehlgeschlagen."; }
});
$("#logout").addEventListener("click", async () => { try { await api("/api/logout", {method:"POST"}); } finally { state.user = null; $("#workspace").hidden = true; $("#identity").hidden = true; $("#login-view").hidden = false; } });
