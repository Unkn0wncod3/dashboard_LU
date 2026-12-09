import { departments, topics } from "./department-examples.js";

const main = document.querySelector("#departmentsMain");
const route = "/departments.html";
const trafficRoute = route + "?abteilung=verkehrstechnik";
const params = new URLSearchParams(location.search);
const department = departments.find(({ id }) => id === params.get("abteilung"));
const traffic = department?.id === "verkehrstechnik";
const topic = traffic ? topics.find(({ id }) => id === params.get("thema")) : undefined;
const number = new Intl.NumberFormat("de-DE");

function element(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function link(text, href, className = "") {
  const node = element("a", text, className);
  node.href = href;
  return node;
}

function header(title, description, example = false) {
  document.title = title + " · Dashboard Platform";
  const crumbs = element("nav", "", "fachCrumbs");
  crumbs.setAttribute("aria-label", "Brotkrumen");
  crumbs.append(link("Gesamtübersicht", "/overview.html"));
  if (department || params.size) crumbs.append(link("Bereichsleitung", route));
  if (topic) crumbs.append(link(department.name, trafficRoute));
  const current = element("span", title);
  current.setAttribute("aria-current", "page");
  crumbs.append(current);
  const intro = element("header", "", "fachIntro");
  intro.append(element("h1", title), element("p", description));
  if (example) intro.append(element("span", "Synthetische Beispieldaten", "fachBadge"));
  main.replaceChildren(crumbs, intro);
}

function cards(items) {
  const grid = element("div", "", "fachCards");
  for (const { href, title, caption, status } of items) {
    const card = link("", href, "fachCard");
    card.append(element("span", caption, "fachCaption"), element("strong", title), element("span", status, "fachCardStatus"));
    const arrow = element("span", "↗", "fachArrow");
    arrow.setAttribute("aria-hidden", "true");
    card.append(arrow);
    grid.append(card);
  }
  main.append(grid);
}

function section(title) {
  const panel = element("section", "", "panel fachPanel");
  panel.append(element("h2", title));
  main.append(panel);
  return panel;
}

function table({ title, columns, rows }, searchable = false) {
  const panel = section(title);
  const viewport = element("div", "", "fachTableWrap");
  const table = element("table");
  table.setAttribute("aria-label", title);
  const head = table.createTHead().insertRow();
  for (const column of columns) {
    const cell = element("th", column);
    cell.scope = "col";
    head.append(cell);
  }
  const body = table.createTBody();
  const entries = rows.map((row) => {
    const entry = body.insertRow();
    row.forEach((value) => entry.insertCell().textContent = value);
    return entry;
  });
  if (searchable) {
    const label = element("label", "Tabelle filtern", "fachFilter");
    const input = element("input");
    input.type = "search";
    const empty = element("p", "Keine passenden Einträge.");
    empty.hidden = true;
    input.addEventListener("input", () => {
      const query = input.value.trim().toLocaleLowerCase("de");
      for (const entry of entries) entry.hidden = !entry.textContent.toLocaleLowerCase("de").includes(query);
      empty.hidden = entries.some((entry) => !entry.hidden);
    });
    label.append(input);
    panel.append(label, empty);
  }
  viewport.append(table);
  panel.append(viewport);
}

function chart({ title, unit, values }) {
  const panel = section(title);
  const bars = element("ul", "", "fachBars");
  const maximum = unit === "%" ? 100 : Math.max(...values.map(([, value]) => value));
  for (const [label, value] of values) {
    const row = element("li");
    const track = element("span", "", "fachBar");
    const fill = element("span");
    fill.style.width = (value / maximum * 100) + "%";
    track.setAttribute("aria-hidden", "true");
    track.append(fill);
    row.append(element("span", label), track, element("strong", number.format(value) + " " + unit));
    bars.append(row);
  }
  panel.append(bars);
}

function schematic(locations) {
  const panel = section("Schematische Karte");
  const map = element("div", "", "fachSchematic");
  const detail = element("p", "Wähle einen Punkt für die Beispieldetails.", "fachMapDetails");
  detail.setAttribute("role", "status");
  const markers = locations.map(([x, y, label, detailText], index) => {
    const marker = element("button", String(index + 1), "fachMarker");
    marker.type = "button";
    marker.style.left = x + "%";
    marker.style.top = y + "%";
    marker.setAttribute("aria-label", label);
    marker.setAttribute("aria-pressed", "false");
    marker.addEventListener("click", () => {
      markers.forEach((item) => item.setAttribute("aria-pressed", String(item === marker)));
      detail.textContent = label + " · " + detailText;
    });
    return marker;
  });
  map.append(...markers);
  panel.append(map, detail);
}

if ((params.has("abteilung") && !department) || (params.has("thema") && !topic)) {
  header("Fachansicht nicht gefunden", "Wähle eine Abteilung in der Bereichsleitung.");
  main.append(link("Zur Bereichsleitung", route, "backLink"));
} else if (topic) {
  header(topic.name, topic.description, true);
  const metrics = element("dl", "", "fachMetrics");
  for (const [label, value] of topic.metrics) {
    const metric = element("div", "", "panel");
    metric.append(element("dt", label), element("dd", value));
    metrics.append(metric);
  }
  main.append(metrics);
  if (topic.locations) schematic(topic.locations);
  if (topic.series) chart(topic.series);
  topic.tables.forEach((data, index) => table(data, index === 0 && data.rows.length > 2));
} else if (traffic) {
  header("Verkehrstechnik", "4-145 · Abteilungsleitung", true);
  cards(topics.map(({ id, name, description }) => ({
    href: trafficRoute + "&thema=" + id, title: name, caption: "Fachdashboard", status: description,
  })));
} else if (department) {
  header(department.name, department.code + " · In Planung");
  section("Dashboard in Planung").append(element("p", "Die Fachreferenz führt diese Abteilung als geplante Ansicht."));
} else {
  header("Bereichsleitung", "Abteilungen und ihre Fach-Dashboards");
  cards(departments.map(({ id, code, name }) => ({
    href: route + "?abteilung=" + id, title: name, caption: code,
    status: id === "verkehrstechnik" ? topics.length + " Fach-Dashboards mit Beispieldaten" : "In Planung",
  })));
}
