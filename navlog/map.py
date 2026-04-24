from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import folium
from branca.element import Element

from .fixes import CsvFixesProvider
from .heading_pipeline import HeadingComputationInput, input_backed_heading_pipeline
from .models import LegCalculation, Waypoint
from .navaids import load_us_navaids


# VFRMap serves FAA sectional raster tiles. Template uses TMS Y indexing.
_SECTIONAL_TILES = "https://vfrmap.com/20260319/tiles/sectc/{z}/{y}/{x}.jpg"
_SECTIONAL_ATTR = "FAA sectional via VFRMap"


def _build_navpoints(airports: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    navpoints: list[dict[str, Any]] = []
    fixes_provider = CsvFixesProvider()

    # Keep the payload bounded: include US airports (ICAO idents) as searchable points.
    for ident, airport in airports.items():
        country = str(airport.get("country", "")).upper()
        if country != "US":
            continue

        try:
            lat = float(airport["lat"])
            lon = float(airport["lon"])
        except (KeyError, TypeError, ValueError):
            continue

        navpoints.append(
            {
                "ident": ident.upper(),
                "name": str(airport.get("name") or ident.upper()),
                "lat": lat,
                "lon": lon,
                "kind": "airport",
            }
        )

    navpoints.extend(load_us_navaids())
    navpoints.extend(fixes_provider.load_us_fixes())

    return navpoints


def generate_map_html(
  route: list[Waypoint],
  legs: list[LegCalculation],
  airports: Mapping[str, Mapping[str, Any]],
  output_path: str | Path = "navlog_map.html",
) -> Path:
    heading_pipeline = input_backed_heading_pipeline()
    coords = [(wp.lat_deg, wp.lon_deg) for wp in route]

    center_lat = sum(c[0] for c in coords) / len(coords)
    center_lon = sum(c[1] for c in coords) / len(coords)

    navpoints = _build_navpoints(airports)
    navpoints_json = json.dumps(navpoints, separators=(",", ":"))
    legs_json = json.dumps(
      [
        {
          "from_ident": leg.from_wp.ident,
          "to_ident": leg.to_wp.ident,
          "true_course_deg": leg.true_course_deg,
          "magnetic_course_deg": leg.magnetic_course_deg,
          "true_heading_deg": leg.true_heading_deg,
          "magnetic_heading_deg": leg.magnetic_heading_deg,
          "corrected_heading_deg": heading_pipeline.compute(
              HeadingComputationInput(
                  true_course_deg=leg.true_course_deg,
                  wind_correction_angle_deg=leg.wind_correction_angle_deg,
                  variation_deg=leg.variation_deg,
                  deviation_deg=0.0,
              )
          ).corrected_heading_deg,
          "distance_nm": leg.distance_nm,
          "groundspeed_kt": leg.groundspeed_kt,
          "ete_min": leg.ete_min,
        }
        for leg in legs
      ],
      separators=(",", ":"),
    )

    m = folium.Map(location=[center_lat, center_lon], zoom_start=9, max_zoom=15, tiles=None)
    map_name = m.get_name()

    # Sectional chart base layer. `max_native_zoom` keeps chart detail honest,
    # while `max_zoom` allows deliberate pixel-stretching for closer inspection.
    folium.TileLayer(
        tiles=_SECTIONAL_TILES,
        attr=_SECTIONAL_ATTR,
        name="FAA Sectional",
        max_native_zoom=11,
        max_zoom=15,
        tms=True,
    ).add_to(m)

    # Optional fallback layer.
    folium.TileLayer(
        tiles="OpenStreetMap",
        name="OpenStreetMap",
        show=False,
    ).add_to(m)

    # Route/leg details are computed server-side, but interactive planning starts
    # with a clean map and no pre-seeded plan overlay.

    ui_js = """
    <style>
      #flight-plan-panel {
        position: fixed;
        top: 10px;
        left: 10px;
        z-index: 10000;
        width: min(680px, calc(100vw - 90px));
        background: rgba(24, 31, 44, 0.9);
        color: #fff;
        border: 1px solid rgba(255, 255, 255, 0.2);
        border-radius: 8px;
        padding: 10px;
        font: 13px/1.3 "Segoe UI", Tahoma, sans-serif;
      }
      #fp-input {
        width: 100%;
        border: 1px solid rgba(255,255,255,0.25);
        border-radius: 6px;
        background: rgba(255,255,255,0.08);
        color: #fff;
        padding: 8px;
        box-sizing: border-box;
      }
      #fp-help {
        margin-top: 6px;
        opacity: 0.8;
      }
      #fp-status {
        margin-top: 6px;
        color: #ffd27f;
        min-height: 1em;
      }
      #fp-chips {
        margin: 8px 0 0 0;
        padding: 0;
        list-style: none;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .fp-chip {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(26, 115, 232, 0.22);
        border: 1px solid rgba(115, 180, 255, 0.45);
        border-radius: 16px;
        padding: 4px 10px;
        cursor: grab;
      }
      .fp-chip button {
        border: none;
        border-radius: 50%;
        width: 18px;
        height: 18px;
        background: rgba(255,255,255,0.2);
        color: #fff;
        cursor: pointer;
      }
      #zoom-debug {
        position: fixed;
        top: 10px;
        right: 10px;
        z-index: 9999;
        background: rgba(0, 0, 0, 0.75);
        color: #fff;
        padding: 6px 10px;
        border-radius: 6px;
        font: 12px/1.2 monospace;
      }
      .np-icon {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font: 11px/1 sans-serif;
        border: 1px solid rgba(255, 255, 255, 0.7);
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
      }
      .np-airport { background: #e11d48; color: #fff; }
      .np-vor { background: #16a34a; color: #fff; }
      .np-ndb { background: #7c3aed; color: #fff; }
      .np-fix { background: #0284c7; color: #fff; }
      .fp-add-btn {
        margin-top: 6px;
        border: 1px solid #8bb9ff;
        background: #1d4ed8;
        color: #fff;
        border-radius: 4px;
        padding: 3px 8px;
        cursor: pointer;
        font-size: 12px;
      }
    </style>

    <div id="flight-plan-panel">
      <div><b>Flight Plan</b></div>
      <input id="fp-input" type="text" placeholder="Type identifiers (e.g. KJYO RAMAY KLUA). Press Space or Enter." />
      <div id="fp-help">Drag chips to reorder. Click × to delete. Click visible map icons to append to plan.</div>
      <div id="fp-status"></div>
      <ul id="fp-chips"></ul>
    </div>

    <div id="zoom-debug">Zoom: --</div>

    <script>
      (function() {
        var mapName = '__MAP_NAME__';
        var map = null;

        function initWhenMapReady() {
          map = window[mapName];
          if (!map) {
            window.setTimeout(initWhenMapReady, 80);
            return;
          }
          start();
        }

        function start() {

        var navpoints = __NAVPOINTS_JSON__;
        var backendLegs = __LEGS_JSON__;
        var backendLegByKey = {};
        var pointByIdent = {};
        navpoints.forEach(function(p) {
          pointByIdent[p.ident] = p;
        });
        backendLegs.forEach(function(leg) {
          backendLegByKey[(leg.from_ident || '') + '->' + (leg.to_ident || '')] = leg;
        });

        var statusEl = document.getElementById('fp-status');
        var inputEl = document.getElementById('fp-input');
        var chipsEl = document.getElementById('fp-chips');
        var zoomEl = document.getElementById('zoom-debug');

        var flightPlan = [];
        var poiLayer = L.layerGroup().addTo(map);
        var planLegLayer = L.layerGroup().addTo(map);
        var planMarkerLayer = L.layerGroup().addTo(map);

        function setStatus(msg) {
          statusEl.textContent = msg || '';
        }

        function updateZoomDebug() {
          zoomEl.textContent = 'Zoom: ' + map.getZoom();
        }

        function addIdent(ident) {
          var key = (ident || '').trim().toUpperCase();
          if (!key) {
            return;
          }
          var point = pointByIdent[key];
          if (!point) {
            setStatus('Unknown identifier: ' + key);
            return;
          }
          flightPlan.push(key);
          setStatus('Added: ' + key);
          renderPlan();
        }

        function markerClassForKind(kind) {
          if (kind === 'airport') {
            return 'np-airport';
          }
          if (kind === 'vor') {
            return 'np-vor';
          }
          if (kind === 'ndb') {
            return 'np-ndb';
          }
          return 'np-fix';
        }

        function markerGlyphForKind(kind) {
          if (kind === 'airport') {
            return 'A';
          }
          if (kind === 'vor') {
            return 'V';
          }
          if (kind === 'ndb') {
            return 'N';
          }
          return 'G';
        }

        function kindLabel(kind) {
          if (kind === 'airport') {
            return 'Airport';
          }
          if (kind === 'vor') {
            return 'VOR';
          }
          if (kind === 'ndb') {
            return 'NDB';
          }
          return 'GPS Waypoint';
        }

        function markerSizeForZoom(zoom) {
          if (zoom >= 12) {
            return 28;
          }
          if (zoom === 11) {
            return 24;
          }
          if (zoom === 10) {
            return 22;
          }
          return 18;
        }

        function markerCapForZoom(zoom) {
          if (zoom <= 7) {
            return 0;
          }
          if (zoom === 8) {
            return 150;
          }
          if (zoom === 9) {
            return 300;
          }
          if (zoom === 10) {
            return 600;
          }
          if (zoom === 11) {
            return 1000;
          }
          return 1600;
        }

        window.__navlogAddIdent = addIdent;

        function parseInputTokens(text) {
          text
            .split(/[\\s,]+/)
            .map(function(t) { return t.trim(); })
            .filter(Boolean)
            .forEach(addIdent);
        }

        function toRadians(deg) {
          return deg * Math.PI / 180.0;
        }

        function toDegrees(rad) {
          return rad * 180.0 / Math.PI;
        }

        function normalize360(deg) {
          var n = deg % 360;
          if (n < 0) {
            n += 360;
          }
          return n;
        }

        function trueCourseDeg(fromPt, toPt) {
          var lat1 = toRadians(fromPt.lat);
          var lon1 = toRadians(fromPt.lon);
          var lat2 = toRadians(toPt.lat);
          var lon2 = toRadians(toPt.lon);
          var y = Math.sin(lon2 - lon1) * Math.cos(lat2);
          var x = Math.cos(lat1) * Math.sin(lat2) -
            Math.sin(lat1) * Math.cos(lat2) * Math.cos(lon2 - lon1);
          return normalize360(toDegrees(Math.atan2(y, x)));
        }

        function distanceNm(fromPt, toPt) {
          var R_nm = 3440.065;
          var lat1 = toRadians(fromPt.lat);
          var lon1 = toRadians(fromPt.lon);
          var lat2 = toRadians(toPt.lat);
          var lon2 = toRadians(toPt.lon);
          var dLat = lat2 - lat1;
          var dLon = lon2 - lon1;
          var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
            Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
          var c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
          return R_nm * c;
        }

        function buildLegPopupHtml(fromIdent, toIdent, fromPt, toPt, legNo) {
          var key = fromIdent + '->' + toIdent;
          var calc = backendLegByKey[key];
          if (calc) {
            return '<b>Leg ' + legNo + ': ' + fromIdent + ' -> ' + toIdent + '</b><br>' +
              'TC ' + calc.true_course_deg.toFixed(0) + '&deg; | CH ' + calc.corrected_heading_deg.toFixed(0) + '&deg;<br>' +
              'MC ' + calc.magnetic_course_deg.toFixed(0) + '&deg; | MH ' + calc.magnetic_heading_deg.toFixed(0) + '&deg;<br>' +
              'Dist ' + calc.distance_nm.toFixed(1) + ' NM | GS ' + calc.groundspeed_kt.toFixed(0) + ' kt | ETE ' + calc.ete_min.toFixed(1) + ' min';
          }

          var tc = trueCourseDeg(fromPt, toPt);
          var dist = distanceNm(fromPt, toPt);
          return '<b>Leg ' + legNo + ': ' + fromIdent + ' -> ' + toIdent + '</b><br>' +
            'TC ' + tc.toFixed(0) + '&deg; | CH ' + tc.toFixed(0) + '&deg;<br>' +
            'Dist ' + dist.toFixed(1) + ' NM';
        }

        function renderPlan() {
          chipsEl.innerHTML = '';

          flightPlan.forEach(function(ident, idx) {
            var chip = document.createElement('li');
            chip.className = 'fp-chip';
            chip.draggable = true;
            chip.dataset.index = String(idx);

            var label = document.createElement('span');
            label.textContent = (idx + 1) + '. ' + ident;
            chip.appendChild(label);

            var remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = '×';
            remove.title = 'Remove';
            remove.addEventListener('click', function() {
              flightPlan.splice(idx, 1);
              renderPlan();
            });
            chip.appendChild(remove);

            chip.addEventListener('dragstart', function(ev) {
              ev.dataTransfer.setData('text/plain', chip.dataset.index);
            });

            chip.addEventListener('dragover', function(ev) {
              ev.preventDefault();
            });

            chip.addEventListener('drop', function(ev) {
              ev.preventDefault();
              var fromIdx = Number(ev.dataTransfer.getData('text/plain'));
              var toIdx = Number(chip.dataset.index);
              if (Number.isNaN(fromIdx) || Number.isNaN(toIdx) || fromIdx === toIdx) {
                return;
              }
              var moved = flightPlan.splice(fromIdx, 1)[0];
              flightPlan.splice(toIdx, 0, moved);
              renderPlan();
            });

            chipsEl.appendChild(chip);
          });

          planLegLayer.clearLayers();
          planMarkerLayer.clearLayers();

          for (var legIdx = 0; legIdx < flightPlan.length - 1; legIdx += 1) {
            var fromIdent = flightPlan[legIdx];
            var toIdent = flightPlan[legIdx + 1];
            var fromPt = pointByIdent[fromIdent];
            var toPt = pointByIdent[toIdent];
            if (!fromPt || !toPt) {
              continue;
            }

            var legLine = L.polyline([[fromPt.lat, fromPt.lon], [toPt.lat, toPt.lon]], {
              color: '#ff00ff',
              weight: 6,
              opacity: 0.92,
            });
            legLine.bindPopup(buildLegPopupHtml(fromIdent, toIdent, fromPt, toPt, legIdx + 1));
            planLegLayer.addLayer(legLine);
          }

          flightPlan.forEach(function(ident, idx) {
            var p = pointByIdent[ident];
            if (!p) {
              return;
            }
            var marker = L.circleMarker([p.lat, p.lon], {
              radius: markerSizeForZoom(map.getZoom()) / 3.5 | 0,  // scales with navpoint icons
              color: '#f59e0b',
              weight: 2,
              fillColor: '#f59e0b',
              fillOpacity: 0.4,
            });
            marker.bindTooltip((idx + 1) + '. ' + ident, { direction: 'top' });
            planMarkerLayer.addLayer(marker);
          });
        }

        function renderVisibleNavpoints() {
          poiLayer.clearLayers();
          var zoom = map.getZoom();
          var maxShown = markerCapForZoom(zoom);
          if (maxShown <= 0) {
            return;
          }

          function priorityForKind(kind) {
            if (kind === 'airport') {
              return 0;
            }
            if (kind === 'vor' || kind === 'ndb') {
              return 1;
            }
            return 2;
          }

          var bounds = map.getBounds();
          var shown = 0;
          var inBounds = navpoints.filter(function(p) {
            if (!bounds.contains([p.lat, p.lon])) {
              return false;
            }
            // Keep GPS fixes out until the user is zoomed in enough.
            if (zoom <= 10 && p.kind === 'fix') {
              return false;
            }
            return true;
          });

          // Render order: airports first, then radio navaids, then GPS fixes.
          inBounds.sort(function(a, b) {
            var pa = priorityForKind(a.kind);
            var pb = priorityForKind(b.kind);
            if (pa !== pb) {
              return pa - pb;
            }
            return a.ident.localeCompare(b.ident);
          });

          var sz = markerSizeForZoom(zoom);
          var half = Math.round(sz / 2);
          for (var i = 0; i < inBounds.length; i += 1) {
            if (shown >= maxShown) {
              break;
            }
            var p = inBounds[i];

            var marker = L.marker([p.lat, p.lon], {
              icon: L.divIcon({
                className: 'np-icon ' + markerClassForKind(p.kind),
                html: markerGlyphForKind(p.kind),
                iconSize: [sz, sz],
                iconAnchor: [half, half],
              }),
            });
            marker.bindPopup(
              '<b>' + p.ident + '</b> (' + kindLabel(p.kind) + ')<br>' +
              p.name + '<br>' +
              p.lat.toFixed(6) + ', ' + p.lon.toFixed(6) + '<br>' +
              '<button class="fp-add-btn js-add-ident" type="button" data-ident="' + p.ident + '">Add to Flight Plan</button>'
            );
            marker.bindTooltip(p.ident, { direction: 'top' });
            poiLayer.addLayer(marker);
            shown += 1;
          }
        }

        map.on('popupopen', function(ev) {
          var container = ev.popup && ev.popup.getElement ? ev.popup.getElement() : null;
          if (!container) {
            return;
          }
          var btns = container.querySelectorAll('.js-add-ident');
          btns.forEach(function(btn) {
            btn.addEventListener('click', function() {
              var ident = btn.getAttribute('data-ident') || '';
              addIdent(ident);
            });
          });
        });

        inputEl.addEventListener('keydown', function(ev) {
          if (ev.key === 'Enter' || ev.key === ' ' || ev.key === 'Tab') {
            ev.preventDefault();
            parseInputTokens(inputEl.value);
            inputEl.value = '';
          }
          if (ev.key === 'Backspace' && !inputEl.value && flightPlan.length > 0) {
            flightPlan.pop();
            renderPlan();
          }
        });

        map.on('moveend zoomend', renderVisibleNavpoints);
        map.on('zoomend', function() { updateZoomDebug(); renderPlan(); });

        updateZoomDebug();
        renderVisibleNavpoints();

        renderPlan();
        }

        initWhenMapReady();
      })();
    </script>
    """

    ui_js = ui_js.replace("__MAP_NAME__", map_name)
    ui_js = ui_js.replace("__NAVPOINTS_JSON__", navpoints_json)
    ui_js = ui_js.replace("__LEGS_JSON__", legs_json)
    m.get_root().html.add_child(Element(ui_js))

    folium.LayerControl().add_to(m)

    output_path = Path(output_path)
    m.save(str(output_path))
    return output_path
