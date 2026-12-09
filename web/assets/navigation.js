(() => {
  "use strict";

  const layout = document.querySelector("#appLayout");
  const toggle = document.querySelector("#sideToggle");
  const nav = document.querySelector("#dashboardNav");
  if (!layout || !toggle || !nav) return;

  const storageKey = "dashboard-navigation-collapsed";
  const mobile = window.matchMedia("(max-width: 720px)");
  const onService = ["/", "/index.html", "/category.html"].includes(location.pathname);
  const iconPaths = {
    overview: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    departments: "M3 21h18M5 21V8l7-4 7 4v13M9 12h2m2 0h2m-6 4h2m2 0h2",
    map: "m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6ZM9 3v15M15 6v15",
    service: "M4 5h16v12H9l-5 4V5ZM8 9h8m-8 4h5",
  };

  function group(label, entries) {
    const heading = document.createElement("div");
    heading.className = "navlabel";
    heading.textContent = label;
    nav.append(heading);
    for (const [label, href, icon, current] of entries) {
      const link = document.createElement("a");
      link.className = current ? "navitem selected" : "navitem";
      link.href = href;
      link.title = label;
      if (current) link.setAttribute("aria-current", "page");
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS(svg.namespaceURI, "path");
      path.setAttribute("d", iconPaths[icon]);
      svg.append(path);
      const text = document.createElement("span");
      text.textContent = label;
      link.append(svg, text);
      nav.append(link);
    }
  }

  nav.replaceChildren();
  group("Arbeitsbereich", [
    ["Gesamtübersicht", "/overview.html", "overview", location.pathname === "/overview.html"],
    ["Fachbereiche", "/departments.html", "departments", location.pathname === "/departments.html"],
    ["Stadtkarte", "/map.html", "map", location.pathname === "/map.html"],
  ]);
  group("Eigenständiger Dienst", [["Mängelmelder", "/", "service", onService]]);
  if (onService) {
    const sections = document.createElement("div");
    sections.className = "navSections";
    for (const [hash, label] of [["abteilungen", "Kategorien"], ["meldungen", "Alle Meldungen"]]) {
      const link = document.createElement("a");
      link.href = "/#" + hash;
      link.textContent = label;
      sections.append(link);
    }
    nav.append(sections);
  }

  let collapsed = false;
  let mobileOpen = false;
  try {
    collapsed = window.localStorage.getItem(storageKey) === "1";
  } catch (_) {
    // Die Navigation bleibt auch ohne lokalen Speicher vollständig nutzbar.
  }
  function update() {
    layout.classList.toggle("sidebarCollapsed", !mobile.matches && collapsed);
    toggle.setAttribute("aria-expanded", String(mobile.matches ? mobileOpen : !collapsed));
    toggle.setAttribute("aria-label", mobile.matches
      ? "Navigationsmenü"
      : collapsed ? "Navigation ausklappen" : "Navigation einklappen");
    nav.hidden = mobile.matches && !mobileOpen;
  }
  update();
  mobile.addEventListener("change", update);

  toggle.addEventListener("click", () => {
    if (mobile.matches) {
      mobileOpen = !mobileOpen;
      update();
      return;
    }
    collapsed = !collapsed;
    update();
    try {
      window.localStorage.setItem(storageKey, collapsed ? "1" : "0");
    } catch (_) {
      // Der Zustand gilt dann nur für die aktuelle Seite.
    }
  });
  nav.addEventListener("click", (event) => {
    if (mobile.matches && event.target.closest("a")) {
      mobileOpen = false;
      toggle.focus();
      update();
    }
  });
})();
