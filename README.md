# CER POC Environmental Map

A browser-based environmental decision-support tool for field and planning teams. The tool overlays pipeline infrastructure, species-at-risk critical habitat, wildlife timing restrictions, water and well infrastructure, and proximity data on an interactive map.

**This is a fully static single-page web app** — no backend, no build step, no API keys. It can be deployed to GitHub Pages, Netlify, S3, or any static host.

---

## Features

### 🗺️ Base Maps
Four switchable base layers (top-left layer control):
- **Satellite (Esri)** — high-resolution aerial imagery (default)
- **Sentinel-2 Cloudless (EOX)** — global cloud-free Sentinel-2 mosaic, free and public, no auth
- **Terrain / Topo** — OpenTopoMap hillshade and contours (a legend explaining the terrain symbology appears top-right when this layer is active)
- **Street Map** — OpenStreetMap

### 📐 Measurement Tools
Draw and measure with the Leaflet Draw toolbar. Each finished shape keeps a permanent on-map label so distances can be verified at a glance:
- **Polyline** — total length along a route or corridor (m / km)
- **Polygon** — geodesic area plus perimeter of a delineated work area

Labels update automatically when a shape is edited, supporting independent verification of company-reported distances.

### 🛢 GDM Pipelines WMS
Discovers and loads layers from `services.gdmpipelines.com/wms` at runtime. Click **Load Available Layers** to fetch the service's GetCapabilities document, then pick a layer from the dropdown and add it to the map.

### 🌳 SARA Critical Habitat
Queries the ECCC Canadian Wildlife Service ArcGIS REST service directly from the browser for Schedule 1 terrestrial critical habitat polygons within a configurable radius (5 / 10 / 25 / 50 km). Final and proposed CH are styled differently.

The popup shows: species common and scientific name, CH status badge, SARA listing, taxon group, population designation, province, ECCC region, polygon area, posted date, **activities that may destroy CH**, biophysical attributes, a link to the recovery document, and a collapsible raw-fields inspector.

> Coverage: ECCC- and Parks Canada-led terrestrial Schedule 1 species only. DFO-led aquatic species are not included.

### 🚧 Restricted Activity Periods (RAP)
Looks up the wildlife, fisheries, and migratory-bird timing windows that apply to the site on a given date. All logic and reference data is bundled into the page — no API call.

Categories covered:
- Migratory Birds (MBCA/MBR 2022) — general nesting periods by ECCC zone
- Raptors — generic nesting envelope Feb–Aug
- Fish / In-Stream Work — spring- and fall-spawner windows
- Species at Risk — Woodland Caribou calving
- Ungulates — Winter Range sensitive period
- Amphibians — breeding / migration period

Status icons: 🔴 Active · 🟡 Upcoming · 🟢 Ended. Each entry links to its authoritative reference (ECCC, DFO, provincial directives).

> RAP windows are approximations for decision-support only. Always verify against the current authoritative source for the specific site and watershed.

### 💧 Water Proximity
Queries OpenStreetMap (Overpass API) for the nearest rivers, streams, ditches, drains, canals, lakes, reservoirs, wetlands, and springs within 1, 5, or 10 km. Up to 15 features sorted by distance, with a dashed line and a marker placed at the **nearest point** of the closest feature.

Distance is measured to the closest point on each feature's geometry — not its centroid — so a creek or ditch that runs close to the site is reported at its true distance. (Earlier centroid-based measurement could over-report the distance to long linear watercourses, e.g. reporting ~551 m when the watercourse actually passed within ~135 m.)

### 🏡 Building Proximity
Queries OpenStreetMap for the nearest structures (buildings, houses, industrial, shelters) within 1, 5, or 10 km.

### 📡 Water Intake Stations (Water Survey of Canada)
Queries the ECCC MSC GeoMet OGC API for WSC hydrometric monitoring stations within 10 / 25 / 50 km. Popup shows station number, province, status, drainage area, real-time availability, and a link to the live ECCC Water Office data page.

### 🔩 Groundwater Wells (BC GWELLS)
Queries the BC GWELLS REST API for well records within 2 / 5 / 10 km. Popup shows well class, intended use, depth, diameter, yield, licence status, and a link to the full GWELLS record.

> Coverage: British Columbia only.

---

## Architecture

```
stunning-octo-waffle/
├── index.html       # Single-page static site (Leaflet, vanilla JS)
└── README.md
```

That's it. Open `index.html` in a browser, or deploy it anywhere that serves static files.

**External services called directly from the browser:**
| Service | What it provides | CORS required |
|---|---|---|
| `server.arcgisonline.com` | Esri World Imagery base tiles | No (image tiles) |
| `s2maps-tiles.eu` | EOX Sentinel-2 Cloudless tiles | No (image tiles) |
| `tile.opentopomap.org`, `tile.openstreetmap.org` | Base map tiles | No |
| `services.gdmpipelines.com/wms` | Pipeline WMS layers | Yes (for GetCapabilities) |
| `maps-cartes.ec.gc.ca/arcgis/.../CriticalHabitat` | ECCC SARA Critical Habitat REST | Yes |
| `overpass-api.de` | OpenStreetMap proximity queries | Yes |
| `api.weather.gc.ca` | ECCC MSC GeoMet — WSC stations | Yes |
| `apps.nrs.gov.bc.ca/gwells` | BC GWELLS groundwater wells | Yes |

If any of these services stop sending the right CORS headers, that particular feature will fail with a clear error in the browser console. Image-tile services (base maps, GDM WMS tiles themselves) do not require CORS.

---

## Running Locally

You can simply open `index.html` in your browser — no server needed for most features. However, **some browsers block `fetch()` against `file://` URLs**, so for full functionality serve the file over HTTP. Two quick options:

**Python:**
```bash
python -m http.server 8000
```
Then open <http://localhost:8000>.

**Node:**
```bash
npx serve .
```

---

## Deploying to GitHub Pages

1. Push the repository to GitHub.
2. Go to **Settings → Pages**.
3. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
4. Pick your branch (typically `main`) and the `/ (root)` folder.
5. Save. Within a minute the site will be live at `https://<username>.github.io/<repo-name>/`.

That's it. There is no build step, no Node, no Python.

---

## Data Sources & Licences

| Data | Provider | Licence |
|---|---|---|
| Esri World Imagery (base map) | Esri | Esri base map terms of use |
| Sentinel-2 Cloudless | EOX IT Services / Copernicus | Modified Copernicus Sentinel data, free |
| OpenTopoMap | OpenTopoMap contributors | CC-BY-SA |
| OpenStreetMap | OpenStreetMap contributors | ODbL |
| GDM Pipelines WMS | gdmpipelines.com | Per service terms |
| SARA Critical Habitat | Environment and Climate Change Canada | Open Government Licence — Canada |
| WSC Hydrometric Stations | ECCC MSC GeoMet | Open Government Licence — Canada |
| BC Groundwater Wells | Province of British Columbia — GWELLS | Open Government Licence — BC |

---

## Limitations

- **No GEE-derived layers.** Sentinel-2 NDVI, NDWI, NDSI, and slope-from-DEM analyses were removed when the backend was retired — they require server-side raster compute that isn't possible in a static site.
- **SARA CH coverage:** Terrestrial Schedule 1 species led by ECCC or Parks Canada Agency only. Aquatic species (DFO-led) are not included.
- **RAP windows:** Broad approximations of ECCC, DFO, and provincial guidance. Region boundaries are coarse. Verify against the authoritative source for the specific site.
- **BC GWELLS coverage:** British Columbia only.
- **OSM data quality:** Water and building results depend on OSM completeness, which varies in rural and remote areas.
- **CORS dependency:** All third-party API calls run in the browser. If a service revokes CORS access, that feature fails (the base maps and any WMS tile layers will still work since image tags don't require CORS).

---

## Usage Tips

- **Set your site** by clicking on the map or by entering decimal-degree coordinates in the Lat/Lon field and pressing **Set Target**.
- **Recenter** the map using the crosshairs button.
- Use **Clear All Layers** to reset overlays and drawn shapes without moving the target marker.
- Each section has its own **×** clear button so layers can be removed individually.
- If SARA species appear as "Unknown species", open the browser console — every feature logs its raw field names so service schema changes can be diagnosed quickly. The collapsible **raw fields inspector** in each popup also shows all available attributes.
