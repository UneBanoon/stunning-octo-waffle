# FieldScreen: Environmental Screening Map

> **Live site:** https://unebanoon.github.io/stunning-octo-waffle/ · [Help](https://unebanoon.github.io/stunning-octo-waffle/help.html)
>
> Version 1.3.1 adds the Canada.ca-style design, place/address and legal land description search, UTM and DMS, Use my location, shareable links, source-health flags, layer data dates, a government-data nearest-water search, the one-page screening report and CSV export, ATRIS Indigenous lands, Saskatchewan and Manitoba layers, the updated Overpass server list and the renamed BC water rights layer. Earlier sections below describe the original features.

_Formerly "CER POC Environmental Map"._

A browser-based environmental decision-support tool for field and planning teams. The tool overlays pipeline infrastructure, species-at-risk critical habitat, provincial wildlife and water layers for BC and Alberta, wildlife timing restrictions, recent satellite imagery, and proximity data on an interactive map.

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

### 🗂 Map Layers (BC / Alberta / Federal overlays)
A grouped checklist of 79 toggleable overlays. Each layer name ends with a **source** link to the publisher's page for its data (`BC_RECORDS`, `SOURCE_PAGES` or `infoUrl` in `index.html`). Each layer is tagged **BC**, **AB** or **CA** (national) for coverage. Active layers get a legend entry (top-right), one opacity slider controls them all, and a hint appears when a layer needs a closer zoom.

**Click the map** to list the features from every active layer at that point (bottom-left panel) — species, permit holder, licence number, protected-area name, and so on.

| Group | Layers |
|---|---|
| 🛢 Pipelines & Energy | CER-regulated pipeline systems, CER pipeline incidents, AER-regulated pipelines (AB), BCER pipeline segments (permitted and applications), BCER rights-of-way, BCER facilities |
| 🦌 Wildlife & Habitat | DFO aquatic critical habitat and species-at-risk distribution; BC Ungulate Winter Range, Wildlife Habitat Areas, boreal caribou habitat, caribou herds, CDC occurrences, OGMAs, federal critical habitat posted in BC; Alberta caribou ranges, grizzly zones, goat/sheep areas, Key Wildlife & Biodiversity Zones, sensitive birds, amphibians/reptiles, plant ranges |
| 💧 Water & Wetlands | BC Freshwater Atlas streams and wetlands, water rights licences (points of diversion), aquifers, community and fisheries-sensitive watersheds; Alberta hydrography, merged wetland inventory, HUC watersheds, aquatic critical habitat, trout and grayling zones |
| 🏞 Land, Access & Hazards | Protected areas (CPCAD, BC Parks, Alberta Parks), First Nations reserves, treaty lands and Métis settlements, BC invasive plant sites, Agricultural Land Reserve, remediation sites, Alberta Environmentally Significant Areas, current wildfires (BC and national CWFIS) |

> Pipeline layers replace the earlier GDM Pipelines WMS, whose map tiles are not publicly accessible. The CER layer shows major systems as generalized routes; the AER layer is a 2022 snapshot. None of these are for locating pipe in the field.

To add a layer, append one entry to `OVERLAY_GROUPS` in `index.html` — the checklist, legend and identify pick it up automatically.

### 📄 Screening Report
- One click searches every map layer for the site's province (BC, AB, SK or MB) plus all national layers within 1 km, grading each by its closest feature (at the site / 100 m / 500 m / 1 km), and runs SARA critical habitat, restricted activity periods, nearest water and nearest building; no need to turn anything on first
- Distances are measured in the browser from features fetched by a bounding-box query (ArcGIS `query`, DataBC WFS); a layer that cannot be searched by area falls back to an identify at the site
- Province is decided by longitude for straight borders (both provinces checked within ~1.5 km) and by the Alberta Township System south of 53.85°N, where the BC–AB border follows the continental divide
- Each layer is retried once and flagged "Source unavailable" if it still fails
- Two satellite images of the site (Esri World Imagery): a 1 km overview and a ~300 m close-up, with the site marked, 100 m / 500 m / 1 km rings, a scale bar and north arrow. Drawn as SVG from map tiles, so they scale to the page and print to PDF
- Results grouped by theme with a count of layers that have features; print/PDF or CSV export

### 📂 Add Your Own Map File
- Show a shapefile (`.zip`, or `.shp` + `.dbf` + `.prj` picked together), `.kml` or `.kmz` on the map, up to 50 MB per file
- Shapefiles are reprojected from their `.prj`; KML colours are kept; click a feature for its attributes
- Read entirely in the browser (nothing is uploaded to a server) and not saved in shared links or the report
- **Public-site warning:** users must confirm the file is Unclassified with no Protected or sensitive information before choosing a file
- Readers (shpjs, @tmcw/togeojson, JSZip) are vendored in `vendor/` and load only when a file is added

### 🛰 Recent Satellite Imagery
Dated imagery from NASA GIBS — free, no account or key:
- **Sentinel-2** and **Landsat 8/9** true colour (HLS, 30 m)
- **Vegetation disturbance alerts** (OPERA DIST-ALERT, 30 m) — recent clearing, fire, blowdown
- **Surface water extent** (OPERA DSWx, 30 m)
- **NDVI** 8-day vegetation index (MODIS, 250 m)
- **Daily true colour** (VIIRS, 250 m) — smoke, snow, flooding

Pick a product and date, and step day by day with ◀ ▶. The 30 m products are published about 8–10 days after acquisition and are blank where the satellite did not pass or cloud was masked.

Sentinel Hub (10 m, NDVI/EVI) is still available in a collapsed section for anyone with their own instance ID.

### 🌳 SARA Critical Habitat
A layer under **Species at risk and critical habitat**. It queries the ECCC national critical habitat dataset (land species and birds) directly from the browser for polygons within 10 km of the site, and re-runs when the site moves. Final and proposed CH are styled differently. All matching polygons are loaded (paged, up to 1,000 per status); if a search exceeds that, the legend says how many are missing.

The popup shows: species common and scientific name, CH status badge, SARA listing, taxon group, population, site name, province, lead agency, polygon area, the recovery document and its status, a SARA Public Registry search link, and a collapsible raw-fields inspector.

> For DFO-led aquatic species, turn on **DFO aquatic critical habitat** under Map Layers.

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
Queries OpenStreetMap (Overpass API, with two fallback mirrors) for the nearest rivers, streams, ditches, drains, canals, lakes, reservoirs, wetlands, and springs within 1, 5, or 10 km. Up to 15 features sorted by distance, with a dashed line and a marker placed at the **nearest point** of the closest feature.

Distance is measured to the closest point on each feature's geometry — not its centroid — so a creek or ditch that runs close to the site is reported at its true distance. (Earlier centroid-based measurement could over-report the distance to long linear watercourses, e.g. reporting ~551 m when the watercourse actually passed within ~135 m.)

### 🏡 Buildings within 1 km
A map layer under **Land use, heritage and site conditions**. Turn it on to draw every building, shelter and structure mapped in OpenStreetMap within 1 km of the site, with a dashed line to the nearest one. The legend gives the count within 100 m, 500 m and 1 km. It re-runs when you move the site, and the screening report runs it automatically.

### 📐 BC NTS grid (legal land descriptions in BC)
Search a BC National Topographic System grid description, such as `d-096-H/094-A-16`, `96-H/94-A-16`, `H/94-A-16`, `094-A-16` or `094A16H096d`. Units and blocks are outlined from the provincial grid on DataBC (`WHSE_MINERAL_TENURE.MTA_COAL_GRID_UNIT_SP` / `_BLOCK_SP`, which share the petroleum and natural gas grid's corners); quarter units are split from their unit. The site panel and report show the BC description (down to the quarter unit) for any site in BC. If DataBC doesn't answer, the position is calculated from the grid definition with a fitted NAD27→NAD83 shift (within about 20 m).

### 📡 Hydrometric Stations (Water Survey of Canada)
Queries the ECCC MSC GeoMet OGC API for WSC stream-flow and water-level gauges within 10 / 25 / 50 km. Shows active stations by default; untick **Active stations only** to include discontinued ones (grey). Popup shows station number, province, status, drainage area, real-time availability, and a link to the ECCC Water Office data page.

> These are monitoring gauges, not water intakes. For licensed intakes in BC, use **Water rights licences (points of diversion)** under Map Layers.

### 🔩 Groundwater Wells (BC GWELLS)
Queries the BC GWELLS REST API for well records within 2 / 5 / 10 km. Every page of results is loaded before the nearest well is worked out; the map shows the 150 nearest. Popup shows well class, intended use, depth, diameter, yield, licence status, and a link to the full GWELLS record.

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
| `tiles.maps.eox.at` | EOX Sentinel-2 Cloudless tiles | No (image tiles) |
| `gibs.earthdata.nasa.gov` | NASA GIBS dated satellite imagery | No (image tiles) |
| `services5.arcgis.com` (CER) | CER pipeline systems, incidents; AER pipelines | Yes |
| `openmaps.gov.bc.ca` | BC DataBC WMS overlays | No (tiles; identify uses JSONP) |
| `geospatial.alberta.ca` | Alberta overlays (ArcGIS MapServer) | Yes (identify, legend) |
| `egisp.dfo-mpo.gc.ca` | DFO aquatic critical habitat and distribution | Yes (identify, legend) |
| `cwfis.cfs.nrcan.gc.ca` | National wildfire hotspots and perimeters | Yes (identify) |
| `tile.opentopomap.org`, `tile.openstreetmap.org` | Base map tiles | No |
| `maps-cartes.ec.gc.ca/arcgis/.../CriticalHabitat` | ECCC SARA Critical Habitat REST | Yes |
| `overpass-api.de` (+ `overpass.private.coffee`, `overpass.kumi.systems`) | OpenStreetMap proximity queries | Yes |
| `api.weather.gc.ca` | ECCC MSC GeoMet — WSC stations | Yes |
| `apps.nrs.gov.bc.ca/gwells` | BC GWELLS groundwater wells | Yes |

If any of these services stop sending the right CORS headers, that particular feature will fail with a clear error in the browser console. Image-tile services (base maps, WMS overlays, satellite imagery) do not require CORS.

Libraries are loaded from CDNs: Leaflet, Leaflet.draw, Esri Leaflet (for ArcGIS layers) and Font Awesome.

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
| CER pipeline systems, incidents | Canada Energy Regulator | Open Government Licence — Canada |
| AER-regulated pipelines | Alberta Energy Regulator (hosted by CER) | AER terms of use |
| BC overlays (BCER, wildlife, water, land) | Province of British Columbia — DataBC | Open Government Licence — BC (BCER layers: BCER Open Data Licence) |
| Alberta overlays | Government of Alberta | Open Government Licence — Alberta |
| DFO aquatic critical habitat, distribution | Fisheries and Oceans Canada | Open Government Licence — Canada |
| Protected areas (CPCAD) | Environment and Climate Change Canada | Open Government Licence — Canada |
| Wildfire hotspots, perimeters | Natural Resources Canada (CWFIS) | Open Government Licence — Canada |
| Dated satellite imagery | NASA EOSDIS GIBS | Free and open |
| SARA Critical Habitat | Environment and Climate Change Canada | Open Government Licence — Canada |
| WSC Hydrometric Stations | ECCC MSC GeoMet | Open Government Licence — Canada |
| BC Groundwater Wells | Province of British Columbia — GWELLS | Open Government Licence — BC |

---

## Limitations

- **Overlays are for screening, not legal boundaries.** Layers come straight from the publishing agency and can lag the authoritative record. Confirm critical habitat against the recovery strategy and timing or setback conditions against the project's approvals.
- **Pipeline layers are indicative.** CER systems are generalized, the AER layer is a 2022 snapshot, and none of them replace a locate.
- **Satellite imagery is 30 m at best** from the no-account source, with an 8–10 day delay. Use Sentinel Hub (own account) for 10 m.
- **Identify on BC layers** uses JSONP because DataBC sends no CORS headers; if DataBC disables JSONP those layers will still draw but not list attributes.
- **SARA CH coverage:** The radius search uses the ECCC national dataset. DFO aquatic critical habitat is a separate overlay under Map Layers.
- **RAP windows:** Broad approximations of ECCC, DFO, and provincial guidance. Region boundaries are coarse. Verify against the authoritative source for the specific site.
- **BC GWELLS coverage:** British Columbia only.
- **OSM data quality:** Water and building results depend on OSM completeness, which varies in rural and remote areas.
- **CORS dependency:** All third-party API calls run in the browser. If a service revokes CORS access, that feature fails (the base maps and any WMS tile layers will still work since image tags don't require CORS).

---

## Usage Tips

- **Set your site** by clicking on the map or by entering decimal-degree coordinates (`lat, lon`) in the Lat/Lon field and pressing **Set Target** or Enter. Clicks made while drawing a measurement do not move the target.
- **On a phone or tablet**, the tools panel is hidden; open it with the round layers button at the bottom-right.
- **Recenter** the map using the crosshairs button.
- Use **Clear All Layers** to reset overlays and drawn shapes without moving the target marker.
- Each section has its own **×** clear button so layers can be removed individually.
- If SARA species appear as "Unknown species", ECCC has changed its field names again — the collapsible **raw fields inspector** in each popup shows what the service now returns.
