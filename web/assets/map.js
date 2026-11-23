(() => {
  "use strict";

  const viewport = document.querySelector("#mapViewport");
  const tilePane = document.querySelector("#mapTilePane");
  const markerPane = document.querySelector("#mapMarkerPane");
  const coordinates = document.querySelector("#mapCoordinates");
  const scaleLabel = document.querySelector("#mapScale");
  const loadStatus = document.querySelector("#mapLoadStatus");
  const markerStatus = document.querySelector("#mapMarkerStatus");
  const layersToggle = document.querySelector("#mapLayersToggle");
  const layersPanel = document.querySelector("#mapLayersPanel");
  const layerOptions = document.querySelector("#mapLayerOptions");
  const detailPanel = document.querySelector("#mapMarkerDetail");
  if (!viewport || !tilePane || !markerPane || !coordinates || !scaleLabel || !loadStatus || !markerStatus || !layersToggle || !layersPanel || !layerOptions || !detailPanel) return;

  const TILE_SIZE = 256;
  const MIN_ZOOM = 10;
  const MAX_ZOOM = 18;
  const initialView = { latitude: 49.4774, longitude: 8.4452, zoom: 13 };
  const state = { ...initialView, dragging: false, pointerId: null, startX: 0, startY: 0, dragX: 0, dragY: 0, generation: 0 };
  let markers = [];
  let categories = new Map();
  let enabledCategories = new Set();
  let selectedMarkerId = null;

  function project(latitude, longitude, zoom) {
    const size = TILE_SIZE * (2 ** zoom);
    const safeLatitude = Math.max(-85.05112878, Math.min(85.05112878, latitude));
    const sin = Math.sin((safeLatitude * Math.PI) / 180);
    return {
      x: ((longitude + 180) / 360) * size,
      y: (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * size,
    };
  }

  function unproject(x, y, zoom) {
    const size = TILE_SIZE * (2 ** zoom);
    const longitude = (x / size) * 360 - 180;
    const latitude = (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / size))) * 180) / Math.PI;
    return { latitude, longitude };
  }

  function setCenterFromPixels(x, y) {
    const next = unproject(x, y, state.zoom);
    state.latitude = next.latitude;
    state.longitude = ((next.longitude + 540) % 360) - 180;
  }

  function formatCoordinates(latitude, longitude) {
    const latitudeSuffix = latitude >= 0 ? "N" : "S";
    const longitudeSuffix = longitude >= 0 ? "E" : "W";
    return `${Math.abs(latitude).toLocaleString("de-DE", { minimumFractionDigits: 3, maximumFractionDigits: 3 })}° ${latitudeSuffix} · ${Math.abs(longitude).toLocaleString("de-DE", { minimumFractionDigits: 3, maximumFractionDigits: 3 })}° ${longitudeSuffix}`;
  }

  function updateCoordinateLabel(clientX, clientY) {
    const rect = viewport.getBoundingClientRect();
    const center = project(state.latitude, state.longitude, state.zoom);
    const point = unproject(
      center.x + clientX - rect.left - rect.width / 2 - state.dragX,
      center.y + clientY - rect.top - rect.height / 2 - state.dragY,
      state.zoom,
    );
    coordinates.textContent = formatCoordinates(point.latitude, point.longitude);
  }

  function renderMarkerDetails(marker) {
    const category = categories.get(marker.category);
    selectedMarkerId = marker.id;
    document.querySelector("#mapDetailType").textContent = category?.label || marker.category;
    document.querySelector("#mapDetailTitle").textContent = marker.title;
    const fields = document.querySelector("#mapDetailFields");
    fields.replaceChildren();
    const rows = [
      ["Beispiel-ID", marker.id],
      ["Status", marker.status],
      ["Beschreibung", marker.description],
      ["Datenstand", new Date(marker.data_timestamp).toLocaleString("de-DE")],
      ["Quelle", marker.source],
    ];
    rows.forEach(([label, value]) => {
      const term = document.createElement("dt");
      const description = document.createElement("dd");
      term.textContent = label;
      description.textContent = value;
      fields.append(term, description);
    });
    document.querySelector("#mapDetailNotice").textContent = "Synthetischer Beispieldatensatz – kein bestätigtes städtisches Objekt.";
    detailPanel.hidden = false;
    renderMarkers();
  }

  function renderMarkers() {
    const rect = viewport.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const center = project(state.latitude, state.longitude, state.zoom);
    const fragment = document.createDocumentFragment();

    markerPane.replaceChildren();
    markerPane.style.transform = "translate(0, 0)";
    markers.forEach((marker) => {
      if (!enabledCategories.has(marker.category)) return;
      const point = project(marker.latitude, marker.longitude, state.zoom);
      const left = point.x - center.x + rect.width / 2;
      const top = point.y - center.y + rect.height / 2;
      if (left < -50 || left > rect.width + 50 || top < -50 || top > rect.height + 60) return;
      const category = categories.get(marker.category);
      const button = document.createElement("button");
      const icon = document.createElement("span");
      button.type = "button";
      button.className = `mapMarker${marker.id === selectedMarkerId ? " isSelected" : ""}`;
      button.style.left = `${Math.round(left)}px`;
      button.style.top = `${Math.round(top)}px`;
      button.style.setProperty("--marker-color", category?.color || "#61a83d");
      button.title = `${category?.label || marker.category}: ${marker.title}`;
      button.setAttribute("aria-label", button.title);
      icon.className = "mapMarkerIcon";
      icon.textContent = category?.icon || "•";
      button.append(icon);
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        renderMarkerDetails(marker);
      });
      fragment.append(button);
    });
    markerPane.append(fragment);
  }

  function renderLayerOptions() {
    const fragment = document.createDocumentFragment();
    layerOptions.replaceChildren();
    categories.forEach((category) => {
      const label = document.createElement("label");
      const checkbox = document.createElement("input");
      const swatch = document.createElement("span");
      const text = document.createElement("span");
      const count = document.createElement("span");
      label.className = "mapLayerOption";
      checkbox.type = "checkbox";
      checkbox.checked = enabledCategories.has(category.id);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) enabledCategories.add(category.id);
        else enabledCategories.delete(category.id);
        renderMarkers();
      });
      swatch.className = "mapLayerSwatch";
      swatch.style.background = category.color;
      swatch.textContent = category.icon;
      text.textContent = category.label;
      count.className = "mapLayerCount";
      count.textContent = String(markers.filter((marker) => marker.category === category.id).length);
      label.append(checkbox, swatch, text, count);
      fragment.append(label);
    });
    layerOptions.append(fragment);
  }

  async function loadMarkers() {
    try {
      const response = await fetch("/assets/beispielmarker.json", { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (data?.synthetic !== true || !Array.isArray(data.categories) || !Array.isArray(data.markers)) throw new Error("Unerwartetes JSON-Schema");
      categories = new Map(data.categories.filter((entry) => entry && typeof entry.id === "string" && typeof entry.label === "string" && typeof entry.color === "string" && typeof entry.icon === "string").map((entry) => [entry.id, entry]));
      markers = data.markers.filter((entry) => entry && typeof entry.id === "string" && typeof entry.title === "string" && categories.has(entry.category) && Number.isFinite(entry.latitude) && Number.isFinite(entry.longitude) && entry.latitude >= -85.0511 && entry.latitude <= 85.0511 && entry.longitude >= -180 && entry.longitude <= 180 && typeof entry.status === "string" && typeof entry.description === "string" && typeof entry.source === "string" && !Number.isNaN(Date.parse(entry.data_timestamp)));
      enabledCategories = new Set(categories.keys());
      markerStatus.textContent = `${markers.length} synthetische Beispielmarker geladen`;
      renderLayerOptions();
      renderMarkers();
    } catch (error) {
      markerStatus.textContent = `Beispielmarker nicht verfügbar: ${error.message}`;
      markerStatus.classList.add("hasError");
    }
  }

  function renderTiles() {
    const rect = viewport.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const generation = ++state.generation;
    const center = project(state.latitude, state.longitude, state.zoom);
    const left = center.x - rect.width / 2;
    const top = center.y - rect.height / 2;
    const firstX = Math.floor(left / TILE_SIZE);
    const lastX = Math.floor((left + rect.width) / TILE_SIZE);
    const firstY = Math.floor(top / TILE_SIZE);
    const lastY = Math.floor((top + rect.height) / TILE_SIZE);
    const tileLimit = 2 ** state.zoom;
    const fragment = document.createDocumentFragment();
    let pending = 0;
    let failed = 0;

    tilePane.replaceChildren();
    tilePane.style.transform = "translate(0, 0)";
    markerPane.style.transform = "translate(0, 0)";
    state.dragX = 0;
    state.dragY = 0;
    loadStatus.textContent = "Kartenkacheln werden geladen …";
    loadStatus.className = "mapLoadStatus";

    function tileSettled(event) {
      if (generation !== state.generation) return;
      pending -= 1;
      if (event.type === "error") {
        failed += 1;
        event.currentTarget.classList.add("mapTileError");
      }
      if (pending === 0) {
        loadStatus.textContent = failed ? `${failed} Kartenkachel${failed === 1 ? "" : "n"} nicht verfügbar` : "Kartenbasis geladen";
        loadStatus.className = failed ? "mapLoadStatus hasError" : "mapLoadStatus isLoaded";
      }
    }

    for (let tileY = firstY; tileY <= lastY; tileY += 1) {
      if (tileY < 0 || tileY >= tileLimit) continue;
      for (let tileX = firstX; tileX <= lastX; tileX += 1) {
        const wrappedX = ((tileX % tileLimit) + tileLimit) % tileLimit;
        const image = document.createElement("img");
        image.className = "mapTile";
        image.alt = "";
        image.decoding = "async";
        image.draggable = false;
        image.referrerPolicy = "origin";
        image.style.left = `${Math.round(tileX * TILE_SIZE - left)}px`;
        image.style.top = `${Math.round(tileY * TILE_SIZE - top)}px`;
        image.addEventListener("load", tileSettled, { once: true });
        image.addEventListener("error", tileSettled, { once: true });
        image.src = `https://tile.openstreetmap.org/${state.zoom}/${wrappedX}/${tileY}.png`;
        fragment.append(image);
        pending += 1;
      }
    }
    tilePane.append(fragment);
    scaleLabel.textContent = `Zoomstufe ${state.zoom}`;
    renderMarkers();
  }

  function setZoom(nextZoom, clientX = null, clientY = null) {
    const zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Math.round(nextZoom)));
    if (zoom === state.zoom) return;
    const rect = viewport.getBoundingClientRect();
    const anchorX = clientX === null ? rect.left + rect.width / 2 : clientX;
    const anchorY = clientY === null ? rect.top + rect.height / 2 : clientY;
    const oldCenter = project(state.latitude, state.longitude, state.zoom);
    const oldAnchor = unproject(oldCenter.x + anchorX - rect.left - rect.width / 2, oldCenter.y + anchorY - rect.top - rect.height / 2, state.zoom);
    state.zoom = zoom;
    const projectedAnchor = project(oldAnchor.latitude, oldAnchor.longitude, state.zoom);
    setCenterFromPixels(projectedAnchor.x - (anchorX - rect.left - rect.width / 2), projectedAnchor.y - (anchorY - rect.top - rect.height / 2));
    renderTiles();
  }

  viewport.addEventListener("wheel", (event) => {
    event.preventDefault();
    setZoom(state.zoom + (event.deltaY < 0 ? 1 : -1), event.clientX, event.clientY);
  }, { passive: false });
  viewport.addEventListener("pointerdown", (event) => {
    if (event.target.closest("button, a, aside")) return;
    state.dragging = true;
    state.pointerId = event.pointerId;
    state.startX = event.clientX;
    state.startY = event.clientY;
    viewport.setPointerCapture(event.pointerId);
    viewport.classList.add("isDragging");
  });
  viewport.addEventListener("pointermove", (event) => {
    updateCoordinateLabel(event.clientX, event.clientY);
    if (!state.dragging || event.pointerId !== state.pointerId) return;
    state.dragX = event.clientX - state.startX;
    state.dragY = event.clientY - state.startY;
    tilePane.style.transform = `translate(${state.dragX}px, ${state.dragY}px)`;
    markerPane.style.transform = `translate(${state.dragX}px, ${state.dragY}px)`;
  });
  function finishDrag(event) {
    if (event.pointerId !== state.pointerId) return;
    state.dragging = false;
    state.pointerId = null;
    viewport.classList.remove("isDragging");
    const center = project(state.latitude, state.longitude, state.zoom);
    setCenterFromPixels(center.x - state.dragX, center.y - state.dragY);
    renderTiles();
  }
  viewport.addEventListener("pointerup", finishDrag);
  viewport.addEventListener("pointercancel", finishDrag);
  viewport.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? 60 : 24;
    const center = project(state.latitude, state.longitude, state.zoom);
    if (event.key === "ArrowLeft") center.x -= step;
    else if (event.key === "ArrowRight") center.x += step;
    else if (event.key === "ArrowUp") center.y -= step;
    else if (event.key === "ArrowDown") center.y += step;
    else if (["+", "="].includes(event.key)) { setZoom(state.zoom + 1); event.preventDefault(); return; }
    else if (event.key === "-") { setZoom(state.zoom - 1); event.preventDefault(); return; }
    else return;
    event.preventDefault();
    setCenterFromPixels(center.x, center.y);
    renderTiles();
  });
  document.querySelector("#mapZoomIn").addEventListener("click", () => setZoom(state.zoom + 1));
  document.querySelector("#mapZoomOut").addEventListener("click", () => setZoom(state.zoom - 1));
  document.querySelector("#mapReset").addEventListener("click", () => {
    Object.assign(state, initialView);
    coordinates.textContent = formatCoordinates(state.latitude, state.longitude);
    renderTiles();
  });
  layersToggle.addEventListener("click", () => {
    layersPanel.hidden = !layersPanel.hidden;
    layersToggle.setAttribute("aria-expanded", String(!layersPanel.hidden));
  });
  document.querySelector("#mapLayersClose").addEventListener("click", () => {
    layersPanel.hidden = true;
    layersToggle.setAttribute("aria-expanded", "false");
    layersToggle.focus();
  });
  document.querySelector("#mapMarkerDetailClose").addEventListener("click", () => {
    detailPanel.hidden = true;
    selectedMarkerId = null;
    renderMarkers();
  });
  new ResizeObserver(renderTiles).observe(viewport);
  renderTiles();
  loadMarkers();
})();
