/*
 * Maps for markets in Dhaka Division.
 *
 * With GOOGLE_MAPS_API_KEY set: Google Maps JavaScript API, markers for every
 * market, view restricted to the Dhaka Division bounds, click-to-pick location
 * in the admin market form.
 * Without a key: Google's key-free embedded map (one location at a time).
 *
 * Markup: <div class="map-box" data-lmpr-map data-points="<json_script id>"
 *               data-zoom="12" [data-pick="1" data-lat-input="id" data-lng-input="id"]></div>
 */
(function () {
  const body = document.body;
  const KEY = body.dataset.gmapsKey || "";
  const BOUNDS = JSON.parse(body.dataset.dhakaBounds || '{"south":22.85,"west":89.25,"north":24.85,"east":91.25}');
  const CENTER = JSON.parse(body.dataset.dhakaCenter || '{"lat":23.8103,"lng":90.4125}');
  const maps = {};

  function readPoints(el) {
    const id = el.dataset.points;
    const node = id && document.getElementById(id);
    if (!node) return [];
    try { return JSON.parse(node.textContent) || []; } catch (e) { return []; }
  }

  function embedUrl(lat, lng, zoom) {
    return "https://maps.google.com/maps?q=" + lat + "," + lng + "&z=" + (zoom || 15) + "&output=embed";
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function renderFallback(el) {
    const pts = readPoints(el);
    const first = pts[0] || { lat: CENTER.lat, lng: CENTER.lng };
    const zoom = pts.length === 1 ? 15 : (parseInt(el.dataset.zoom, 10) || 11);
    const iframe = document.createElement("iframe");
    iframe.title = el.getAttribute("aria-label") || "Map";
    iframe.loading = "lazy";
    iframe.referrerPolicy = "no-referrer-when-downgrade";
    iframe.src = embedUrl(first.lat, first.lng, zoom);
    el.innerHTML = "";
    el.appendChild(iframe);
    maps[el.id] = { type: "embed", iframe: iframe };
  }

  function renderGoogle(el) {
    const g = window.google.maps;
    const pts = readPoints(el);
    const restriction = { latLngBounds: BOUNDS, strictBounds: false };
    const map = new g.Map(el, {
      center: pts.length === 1 ? { lat: pts[0].lat, lng: pts[0].lng } : CENTER,
      zoom: pts.length === 1 ? 15 : (parseInt(el.dataset.zoom, 10) || 11),
      minZoom: 8,
      restriction: restriction,
      mapTypeControl: false,
      streetViewControl: false,
      fullscreenControl: true,
      clickableIcons: false,
    });
    const info = new g.InfoWindow();
    const markers = {};
    const fit = new g.LatLngBounds();
    pts.forEach((p) => {
      const m = new g.Marker({ position: { lat: p.lat, lng: p.lng }, map: map, title: p.name });
      markers[p.id] = m;
      fit.extend(m.getPosition());
      m.addListener("click", () => {
        let html = "<strong>" + escapeHtml(p.name) + "</strong>";
        if (p.area) html += "<br><span>" + escapeHtml(p.area) + "</span>";
        if (p.price) html += "<br><span>" + escapeHtml(p.price) + "</span>";
        if (p.url) html += '<br><a href="' + p.url + '">Open market</a>';
        info.setContent(html);
        info.open({ anchor: m, map: map });
      });
    });
    if (pts.length > 1) map.fitBounds(fit, 48);

    // Admin: click on the map to set the market location.
    if (el.dataset.pick) {
      const latIn = document.getElementById(el.dataset.latInput);
      const lngIn = document.getElementById(el.dataset.lngInput);
      let pin = pts[0] ? markers[pts[0].id] : null;
      map.addListener("click", (e) => {
        const lat = e.latLng.lat(), lng = e.latLng.lng();
        if (lat < BOUNDS.south || lat > BOUNDS.north || lng < BOUNDS.west || lng > BOUNDS.east) {
          window.alert("Pick a place inside Dhaka Division.");
          return;
        }
        if (!pin) pin = new g.Marker({ map: map });
        pin.setPosition(e.latLng);
        if (latIn) latIn.value = lat.toFixed(6);
        if (lngIn) lngIn.value = lng.toFixed(6);
      });
    }
    maps[el.id] = { type: "google", map: map, markers: markers, info: info, points: pts };
  }

  function renderAll() {
    document.querySelectorAll("[data-lmpr-map]").forEach((el) => {
      try {
        if (KEY && window.google && window.google.maps) renderGoogle(el);
        else renderFallback(el);
      } catch (err) {
        renderFallback(el);
      }
    });
  }

  // "Show on map" buttons: data-map-focus="<map element id>" data-lat data-lng data-id
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-map-focus]");
    if (!btn) return;
    const entry = maps[btn.dataset.mapFocus];
    if (!entry) return;
    const lat = parseFloat(btn.dataset.lat), lng = parseFloat(btn.dataset.lng);
    if (entry.type === "embed") {
      entry.iframe.src = embedUrl(lat, lng, 16);
    } else {
      entry.map.panTo({ lat: lat, lng: lng });
      entry.map.setZoom(16);
      const m = entry.markers[btn.dataset.id];
      if (m) window.google.maps.event.trigger(m, "click");
    }
    document.getElementById(btn.dataset.mapFocus).scrollIntoView({ behavior: "smooth", block: "center" });
  });

  window.initLmprMaps = renderAll;

  document.addEventListener("DOMContentLoaded", () => {
    if (!document.querySelector("[data-lmpr-map]")) return;
    if (KEY) {
      const s = document.createElement("script");
      s.src = "https://maps.googleapis.com/maps/api/js?key=" + encodeURIComponent(KEY) +
        "&callback=initLmprMaps&loading=async&region=BD&language=en";
      s.async = true;
      s.onerror = renderAll; // network or key problem: fall back to the embedded map
      window.gm_authFailure = function () {
        document.querySelectorAll("[data-lmpr-map]").forEach(renderFallback);
      };
      document.head.appendChild(s);
    } else {
      renderAll();
    }
  });
})();
