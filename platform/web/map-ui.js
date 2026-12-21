/* OpenStreetMap basemap shared by the city view and geographic submodules. */
const MapViews = (() => {
  const tileUrl = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  const mounted = new WeakMap();

  function mount(element, options = {}, ready = () => {}) {
    if (!window.L) { element.textContent = "Kartenbibliothek konnte nicht geladen werden."; return; }
    const record = {map:null, observer:null, resize:null};
    mounted.set(element, record);
    record.observer = new IntersectionObserver(entries => {
      if (!entries.some(entry => entry.isIntersecting) || !element.isConnected || record.map) return;
      record.observer.disconnect();
      record.map = L.map(element, {
        center:options.center || [49.477, 8.438], zoom:options.zoom || 13,
        minZoom:11, maxZoom:18, zoomControl:false, scrollWheelZoom:options.scrollWheelZoom !== false,
        attributionControl:true, preferCanvas:true
      });
      L.tileLayer(tileUrl, {
        minZoom:11, maxZoom:18, maxNativeZoom:18, keepBuffer:1,
        updateWhenIdle:true,
        attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'
      }).addTo(record.map);
      L.control.zoom({position:"topright",zoomInTitle:"Vergrößern",zoomOutTitle:"Verkleinern"}).addTo(record.map);
      record.resize = new ResizeObserver(() => record.map?.invalidateSize({pan:false}));
      record.resize.observe(element);
      ready(record.map);
    });
    record.observer.observe(element);
  }

  function disposeWithin(root) {
    const elements = root.matches?.(".osm-map") ? [root] : [...root.querySelectorAll(".osm-map")];
    for (const element of elements) {
      const record = mounted.get(element);
      if (!record) continue;
      record.observer?.disconnect();
      record.resize?.disconnect();
      record.map?.remove();
      mounted.delete(element);
    }
  }

  return {mount,disposeWithin};
})();
