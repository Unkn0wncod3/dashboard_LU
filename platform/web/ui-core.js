const $ = (selector) => document.querySelector(selector);
const state = { user: null, route: "overview", dashboards: [], modules: [] };

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  if (state.user && options.method && options.method !== "GET") headers["X-CSRF-Token"] = state.user.csrf;
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 422 && Array.isArray(result.detail)) {
      const fieldNames = { email: "E-Mail", display_name: "Name", role: "Rolle", password: "Startpasswort", new_password: "Neues Passwort" };
      const reasons = {
        missing: "fehlt",
        string_pattern_mismatch: "hat ein ungültiges Format",
        string_too_short: "ist zu kurz",
        string_too_long: "ist zu lang",
        literal_error: "enthält einen unbekannten Wert",
      };
      const errors = result.detail.map(item => {
        const field = fieldNames[item.loc?.at(-1)] || "Eingabe";
        return `${field} ${reasons[item.type] || "ist ungültig"}`;
      });
      throw new Error(errors.join("; ") || "Eingabe ungültig");
    }
    throw new Error(typeof result.detail === "string" ? result.detail : `HTTP ${response.status}`);
  }
  return result;
}
function node(tag, className = "", text = "") {
  const element = document.createElement(tag); element.className = className; element.textContent = text; return element;
}
function clear(element) { MapViews.disposeWithin(element); element.replaceChildren(); }
function message(text) { const box = $("#message"); box.textContent = text; box.hidden = !text; }
function date(value) { return value ? new Date(value).toLocaleString("de-DE") : "nicht vorhanden"; }

async function initialize() {
  try { state.user = await api("/api/me"); showWorkspace(); }
  catch { $("#login-view").hidden = false; }
}
function metricCard(module, visual = "metric", detail = false, range = null) {
  const card = node("article", `panel metric kind-${module.value_type}`); card.append(node("h2", "", module.title));
  if (detail) card.append(node("p", "muted", module.description));
  renderModulePayload(module, card, range);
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
function renderModulePayload(module, card, range = null) {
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
  if (module.value_type === "series") { renderTrendValue(value, card); return; }
  if (module.value_type === "distribution") { renderSeriesValue(value, card); return; }
  if (module.value_type === "schematic") { renderSchematicValue(value, card); return; }
  if (module.value_type === "reports") {
    const summary=node("p", "muted", `${value.count || 0} Meldungen`);card.append(summary);
    const listing = node("div", "report-list"); card.append(listing);
    renderReportList(listing,null,range,total=>{summary.textContent=`${total} Meldungen`;}).catch(error => message(error.message));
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
  const shown = rows.length > 30 ? rows.slice(0,30) : rows;
  const maximum = Math.max(1, ...shown.map(item => Number(item.value) || 0));
  const list = node("div", "bar-list");
  for (const item of shown) { const row = node("div", "bar-row"); const label = node("span", "", String(item.label));
    const track = node("span", "bar-track"); const fill = node("span", "bar-fill"); fill.style.width = `${Math.max(0,Number(item.value) || 0)/maximum*100}%`; track.append(fill);
    row.append(label, track, node("strong", "", String(item.value))); list.append(row); }
  if (rows.length > shown.length) card.append(node("p", "muted", `Die ersten ${shown.length} von ${rows.length} Werten.`));
  card.append(list);
}
function renderTrendValue(value, card) {
  const rows = Array.isArray(value) ? value : value?.values?.map(([label, amount]) => ({label, value:amount}));
  if (!Array.isArray(rows) || !rows.length) { card.append(node("p", "empty-state", "Keine Werte im gewählten Zeitraum.")); return; }
  const values = rows.map(item => Math.max(0, Number(item.value) || 0));
  const dates = rows.map(item => /^\d{4}-\d{2}-\d{2}$/.test(String(item.label)) ? Date.parse(`${item.label}T00:00:00Z`) : NaN);
  const dated = dates.every(Number.isFinite), first = dates[0], last = dates.at(-1), max = Math.max(1, ...values);
  const points = rows.map((item,index) => ({
    x: dated && last > first ? 24 + (dates[index]-first)/(last-first)*592 : 24 + index/Math.max(1,rows.length-1)*592,
    y: 170 - values[index]/max*142,
  }));
  const chart=node("div","trend-chart"),svg=document.createElementNS("http://www.w3.org/2000/svg","svg"),tooltip=node("div","trend-tooltip");
  svg.setAttribute("viewBox","0 0 640 190");svg.setAttribute("preserveAspectRatio","none");svg.setAttribute("aria-hidden","true");
  const shape=(tag,attributes)=>{const item=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [key,val] of Object.entries(attributes))item.setAttribute(key,String(val));svg.append(item);return item;};
  for(const y of [28,99,170])shape("line",{x1:24,y1:y,x2:616,y2:y,class:"trend-gridline"});
  const path=points.map((point,index)=>`${index?"L":"M"}${point.x.toFixed(1)} ${point.y.toFixed(1)}`).join(" ");
  shape("path",{d:`${path} L${points.at(-1).x.toFixed(1)} 170 L${points[0].x.toFixed(1)} 170 Z`,class:"trend-area"});
  shape("path",{d:path,class:"trend-line"});
  if(points.length===1)shape("circle",{cx:points[0].x,cy:points[0].y,r:5,class:"trend-marker"});
  const marker=shape("circle",{cx:points[0].x,cy:points[0].y,r:5,class:"trend-marker"});marker.style.display="none";
  function show(index){const point=points[index],item=rows[index],dateValue=dates[index];
    const label=dated?new Intl.DateTimeFormat("de-DE",{weekday:"short",day:"2-digit",month:"2-digit",year:"numeric",timeZone:"UTC"}).format(new Date(dateValue)):String(item.label);
    tooltip.textContent=`${label} · Anzahl: ${new Intl.NumberFormat("de-DE").format(values[index])}`;
    tooltip.style.left="50%";tooltip.hidden=false;
    marker.setAttribute("cx",point.x);marker.setAttribute("cy",point.y);marker.style.display="";
  }
  chart.addEventListener("pointermove",event=>{const box=chart.getBoundingClientRect(),x=(event.clientX-box.left)/box.width*640;let closest=0;for(let i=1;i<points.length;i++)if(Math.abs(points[i].x-x)<Math.abs(points[closest].x-x))closest=i;show(closest);});
  chart.addEventListener("pointerleave",()=>{tooltip.hidden=true;marker.style.display="none";});
  chart.tabIndex=0;chart.setAttribute("aria-label",`Zeitverlauf mit ${rows.length} Werten. Mit Pfeiltasten Werte prüfen.`);
  let selected=0;chart.addEventListener("keydown",event=>{if(!["ArrowLeft","ArrowRight"].includes(event.key))return;event.preventDefault();selected=Math.max(0,Math.min(rows.length-1,selected+(event.key==="ArrowRight"?1:-1)));show(selected);});
  tooltip.hidden=true;chart.append(svg,tooltip);card.append(chart);
  card.append(node("div","trend-axis",`${rows[0].label} – ${rows.at(-1).label}`));
}
function renderSchematicValue(points, card) {
  if (!Array.isArray(points)) return;
  const frame = node("div", "schematic-frame osm-map");
  frame.setAttribute("aria-label", "OpenStreetMap-Karte von Ludwigshafen");
  const note = node("p", "map-note", "Beispielpunkte ohne Geokoordinaten – keine Verortung auf der Karte.");
  const list = node("div", "schematic-list");
  const detail = node("p", "muted", "Beispielpunkt auswählen, um Details zu sehen.");
  for (const point of points) {
    const label = String(point[2] || "Beispielpunkt"), description = String(point[3] || "");
    const item = node("button", "schematic-item", label); item.type = "button";
    item.addEventListener("click", () => { detail.textContent = `${label} · ${description}`; });
    list.append(item);
  }
  card.append(frame,note,list,detail);
  MapViews.mount(frame,{zoom:13});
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
async function renderReportList(container, fixedCategory = null, range = null, onTotal = null) {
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
  let page = 1; let timer = null; let requestId = 0;
  async function load() {
    const currentRequest = ++requestId;
    const wasConnected = container.isConnected;
    const params = new URLSearchParams({page:String(page),page_size:size.value});
    if (fixedCategory) params.set("category",fixedCategory);
    if (range?.from_date) params.set("from_date",range.from_date);
    if (range?.to_date) params.set("to_date",range.to_date);
    if (status.value) params.set("status",status.value);
    if (search.value.trim()) params.set("search",search.value.trim());
    const result = await api(`/api/legacy/reports?${params}`);
    if (currentRequest !== requestId || (wasConnected && !container.isConnected)) return;
    clear(body);
    if (!result.rows.length) body.append(node("p", "empty-state", "Keine passenden Meldungen."));
    for (const report of result.rows) { const row = node("article", "report-row"); const info = node("div");
      info.append(node("strong", "", report.description), node("p", "muted", `${report.id} · ${report.category} · ${report.status} · ${report.reported_on}`));
      info.append(node("p", "muted", report.location || "Ort nicht angegeben")); row.append(info);
      if (report.detail_url) { const link = node("a", "module-open", "Originaleintrag ↗"); link.href = report.detail_url;
        link.target = "_blank"; link.rel = "noopener noreferrer"; row.append(link); }
      body.append(row); }
    const pages = Math.max(1,Math.ceil(result.total/Number(size.value)));
    if(onTotal)onTotal(result.total);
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
  const [layerModules,groups]=await Promise.all([api("/api/modules?view=map"),api("/api/module-groups")]);
  const groupNames=new Map(groups.map(group=>[group.id,group.title]));
  const enabled=new Set(layerModules.map(module=>module.id));
  const panel=node("section","panel city-map-panel");panel.append(node("h2","","Stadtkarte"),node("p","muted","Standort-Teilmodule einzeln ein- und ausblenden. Alle Beispielpunkte sind synthetisch."));
  const controls=node("div","map-layer-toolbar");controls.append(action("Alle anzeigen",()=>{for(const module of layerModules)enabled.add(module.id);drawControls();loadVisible();}),action("Alle ausblenden",()=>{enabled.clear();drawControls();loadVisible();}));panel.append(controls);
  const layers=node("div","map-layers");panel.append(layers);
  const frame=node("div","map-frame osm-map");frame.setAttribute("aria-label","Interaktive Stadtkarte von Ludwigshafen; mit Mausrad oder Knöpfen zoomen");
  const count=node("p","map-note","Karte wird geladen …");const detail=node("section","map-detail");detail.setAttribute("aria-live","polite");detail.append(node("p","muted","Punkt auf der Karte auswählen, um Details zu sehen."));
  panel.append(frame,count,detail);region.append(panel);
  let map,markerLayer,objects=[],requestId=0,selectedModuleId=null;
  function drawControls(){
    clear(layers);const byGroup=new Map();for(const module of layerModules){const items=byGroup.get(module.group_id)||[];items.push(module);byGroup.set(module.group_id,items);}
    for(const [groupId,items] of byGroup){const group=node("section","map-layer-group");group.append(node("h3","",groupNames.get(groupId)||"Weitere Standorte"));
      for(const module of items){const active=enabled.has(module.id),button=action(`${module.title} · ${module.value?.rows?.length??0}`,()=>{active?enabled.delete(module.id):enabled.add(module.id);drawControls();loadVisible();},"map-layer-toggle");button.setAttribute("aria-pressed",String(active));button.classList.toggle("active",active);group.append(button);}layers.append(group);}
    if(!layerModules.length)layers.append(node("p","muted","Für dieses Konto sind keine Karten-Teilmodule freigegeben."));
  }
  drawControls();
  const symbols={traffic_signal:"🚦",road_marking:"▰",abfall:"♻",beleuchtung:"✦",verkehr:"↔",gruen:"◆",haltestelle:"H"};
  function markerIcon(object){const key=Object.hasOwn(symbols,object.icon_key)?object.icon_key:Object.hasOwn(symbols,object.category)?object.category:"standard";
    const symbol=symbols[key]||"⌖";return L.divIcon({className:"osm-marker",html:`<span class="marker-pin marker-${key}" aria-hidden="true"><span class="marker-symbol">${symbol}</span></span>`,iconSize:[38,42],iconAnchor:[19,39]});}
  function drawMarkers(){
    if(!markerLayer)return;markerLayer.clearLayers();const visible=objects.filter(object=>enabled.has(object.module_id));
    if(selectedModuleId&&!enabled.has(selectedModuleId)){selectedModuleId=null;clear(detail);detail.append(node("p","muted","Punkt auf der Karte auswählen, um Details zu sehen."));}
    for(const object of visible){const marker=L.marker([object.latitude,object.longitude],{icon:markerIcon(object),keyboard:true,title:object.label,alt:object.label});marker.on("click",()=>{selectedModuleId=object.module_id;
      clear(detail);detail.append(node("h3","",object.label),node("p","muted",object.module_title||object.category));
      for(const [label,value] of [["Status",object.status],["Beschreibung",object.detail],["Koordinaten",`${Number(object.latitude).toFixed(5)}, ${Number(object.longitude).toFixed(5)}`],["Quelldaten",date(object.source_at)]]){const row=node("div","map-detail-row");row.append(node("strong","",label),node("span","",value||"Keine Angabe"));detail.append(row);}
      if(object.synthetic)detail.append(node("p","map-synthetic","Synthetischer Beispielstandort – keine bestätigte Anlage"));
      detail.append(action("Teilmodul öffnen →",()=>navigate("module",object.module_id),"module-open"));
    });marker.addTo(markerLayer);}
    count.textContent=`${visible.length} Punkte aus ${enabled.size} aktiven Teilmodulen im sichtbaren Ausschnitt${objects.length>=200?" · maximal 200 Punkte pro Ausschnitt":""}`;
  }
  async function loadVisible(){
    const current=++requestId;if(!map||!frame.isConnected)return;if(!enabled.size){objects=[];drawMarkers();return;}
    const bounds=map.getBounds(),params=new URLSearchParams({west:String(bounds.getWest()),east:String(bounds.getEast()),south:String(bounds.getSouth()),north:String(bounds.getNorth())});
    for(const id of enabled)params.append("module_ids",id);
    try{const result=await api(`/api/map?${params}`);if(current!==requestId||!frame.isConnected)return;objects=result;drawMarkers();}
    catch(error){if(current===requestId)count.textContent=`Kartenobjekte konnten nicht geladen werden: ${error.message}`;}
  }
  MapViews.mount(frame,{center:[49.477,8.438],zoom:13,scrollWheelZoom:true},instance=>{map=instance;markerLayer=L.layerGroup().addTo(map);map.on("moveend",loadVisible);loadVisible();});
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
  try { await api("/api/login", {method:"POST",body:JSON.stringify({email:$("#username").value,password:$("#password").value})}); state.user = await api("/api/me"); $("#password").value = ""; showWorkspace(); }
  catch { $("#login-error").textContent = "Anmeldung fehlgeschlagen."; }
});
$("#logout").addEventListener("click", async () => { try { await api("/api/logout", {method:"POST"}); } finally { state.user = null; $("#workspace").hidden = true; $("#identity").hidden = true; $("#login-view").hidden = false; } });
