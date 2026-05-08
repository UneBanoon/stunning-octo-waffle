# CER POC Environmental Map

A browser-based environmental decision-support tool for field and planning teams working on Canadian Energy Regulator (CER) regulated projects. The tool overlays satellite imagery, environmental risk layers, species-at-risk critical habitat, wildlife timing restrictions, and proximity data on an interactive map — all from a single-page interface backed by a lightweight Python API.

---

## Features

### 🗺️ Base Map
Three switchable base layers (top-left control):
- **Satellite (Esri)** — high-resolution aerial imagery (default)
- **Terrain / Topo** — OpenTopoMap hillshade and contours
- **Street Map** — OpenStreetMap

### 📐 Measurement Tools
Draw and measure directly on the map using the Leaflet Draw toolbar:
- **Polyline** — measure distance along a route or corridor
- **Polygon** — delineate a work area and measure its footprint

Drawn shapes persist until the global **Clear All Layers** button is used.

### 🛰️ Sentinel-2 Satellite Imagery
Pulls a cloud-filtered, median-composited true-colour image from Google Earth Engine (Copernicus Sentinel-2 SR Harmonized collection).
- Select any year from 2017 to present
- Adjust the maximum cloud cover threshold (5–60%)
- Uses a seasonal window (May–Sep for past years; Jan–present for the current year) to reduce seasonal bias

### 🌍 Environmental Layers
Single-layer selector covering four analysis types:

| Layer | What it shows | Source |
|---|---|---|
| **Surface Water (NDWI)** | Detected open water using the Normalized Difference Water Index | Sentinel-2 via GEE |
| **Snow & Ice (NDSI)** | Persistent snow and ice cover | Sentinel-2 via GEE |
| **Steep Terrain / Slope Risk** | Terrain slope from 5° (yellow) to 45°+ (red) | USGS SRTM 30 m DEM via GEE |
| **SARA Critical Habitat (ECCC)** | Schedule 1 terrestrial critical habitat polygons (Final and Proposed) | ECCC Canadian Wildlife Service ArcGIS MapServer |

#### SARA Critical Habitat Popup
Clicking a CH polygon shows:
- Species common and scientific name
- Badges: CH status (Final / Proposed), SARA listing (Endangered / Threatened / Special Concern), taxon group
- Population designation, province/territory, ECCC region, polygon area (ha), and date CH was posted
- **Activities that may destroy CH** — most critical for field scheduling
- Biophysical attributes (collapsible)
- Direct link to the recovery document on the SAR Public Registry
- Full raw-field inspector (collapsible) showing every attribute the service returns

> **Note:** SARA CH data covers terrestrial Schedule 1 species led by ECCC and Parks Canada Agency only. Aquatic species managed by Fisheries and Oceans Canada (DFO) are not included. Not all area within a polygon is necessarily critical habitat — consult the recovery document for biophysical attributes.

### 🌿 NDVI Change Tracker
Compares vegetation density between two years using the Normalized Difference Vegetation Index (Sentinel-2 B8/B4).

Two independently toggleable layers:
- **Low Vegetation (Barren)** — areas with NDVI < 0.2, coloured from dark red (bare) to amber (sparse)
- **Year-over-Year Change** — difference between the current and baseline year; blue = vegetation loss, green = gain

### 🚧 Restricted Activity Periods (RAP)
Looks up wildlife, fisheries, and migratory-bird timing windows that apply to the site on a given date.

**Inputs:**
- Query date (defaults to today)
- Upcoming horizon (days to look forward)
- Lookback window (days of recently ended windows to show)

**Restriction categories covered:**

| Category | Examples |
|---|---|
| Migratory Birds (MBCA/MBR 2022) | General nesting periods by ECCC zone (Pacific Coast, Southern Interior, Boreal, Northern Canada) |
| Raptors | Generic nesting envelope Feb–Aug, all species |
| Fish / In-Stream Work | Spring-spawner window (Apr–Jun); fall-spawner window (Sep–Nov) |
| Species at Risk | Woodland Caribou calving (May–Jun) |
| Ungulates | Ungulate Winter Range sensitive period (Dec–Apr) |
| Amphibians | Breeding / migration period (Apr–Jun) |

Each result shows status (🔴 Active / 🟡 Upcoming / 🟢 Ended), the date window, days remaining or until start, regulatory authority, notes, and a link to the authoritative reference.

> **Disclaimer:** RAP windows are approximations for decision-support only. Zone boundaries are gradients, not hard lines. Always verify against the current authoritative source (ECCC nesting zones map, DFO Least Risk Biological Windows, provincial timing directives) for the specific site and watershed before scheduling field work.

### 💧 Water Proximity
Queries OpenStreetMap (Overpass API) for the nearest rivers, lakes, wetlands, and other water bodies within 1, 5, or 10 km. Returns up to 15 features sorted by distance, drawn on the map with a dashed line to the nearest feature and a result card.

### 🏡 Building Proximity
Queries OpenStreetMap for the nearest structures (buildings, houses, industrial buildings, shelters) within 1, 5, or 10 km. Same display format as Water Proximity.

### 📡 Water Intake Stations (Water Survey of Canada)
Queries the ECCC MSC GeoMet OGC API for Water Survey of Canada (WSC) hydrometric monitoring stations within a configurable radius (10 / 25 / 50 km). These stations monitor flow and water levels on rivers and lakes and are closely correlated with active surface water intake locations — national coverage across ~7,700 active and historical stations.

Each station marker (teal gauge icon) popup shows:
- Station name and number
- Province / territory
- Active or discontinued status
- Gross drainage area (km²)
- Whether real-time data is available
- Direct link to the ECCC Water Office real-time data page for that station

> **Coverage:** National.

### 🔩 Groundwater Wells (BC GWELLS)
Queries the BC Groundwater Wells and Aquifers (GWELLS) REST API for well records within a configurable radius (2 / 5 / 10 km). BC GWELLS is the most complete publicly queryable well database in Canada, covering over 130,000 registered wells.

Each well marker (brown circle icon) popup shows:
- Well tag number
- Well class and subclass (e.g. Water Supply — Domestic)
- Intended water use
- Well and licence status
- Finished depth (m) and diameter (cm)
- Well yield and unit
- Artesian flow (if applicable)
- Civic address
- Direct link to the full GWELLS well record

> **Coverage:** British Columbia only. For other provinces, well data is available as bulk downloads from provincial regulators but there is no equivalent national live query API.

---

## Architecture

```
stunning-octo-waffle/
├── main.py          # FastAPI backend — all API endpoints
├── static/
│   └── index.html   # Single-page frontend (Leaflet.js, no build step)
├── .gitignore
└── README.md
```

**Backend:** Python / FastAPI  
**Frontend:** Plain HTML + CSS + JavaScript (Leaflet.js, Leaflet Draw, Font Awesome)  
**External services:**
- Google Earth Engine — satellite imagery and computed raster layers
- ECCC CWS ArcGIS MapServer — SARA Critical Habitat polygons
- ECCC MSC GeoMet OGC API — Water Survey of Canada hydrometric stations
- BC GWELLS REST API — groundwater wells and aquifers
- OpenStreetMap Overpass API — water and building proximity queries

---

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.9+ | Tested on 3.11 |
| Google account | Required to authenticate with Google Earth Engine |
| GEE-enabled GCP project | A Google Cloud project with the Earth Engine API enabled |
| Internet access | Required for all external data sources |

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/UneBanoon/stunning-octo-waffle.git
cd stunning-octo-waffle
```

### 2. Install Python dependencies

```bash
pip install fastapi uvicorn earthengine-api requests
```

> If you see an error about `_cffi_backend` or `cryptography` on startup, install the pip version over the system package:
> ```bash
> pip install cryptography --ignore-installed
> ```

### 3. Configure the GEE project

Open `main.py` and set the `GEE_PROJECT` constant at the top of the file to your Google Cloud project ID:

```python
GEE_PROJECT = "your-gcp-project-id"
```

The project must have the **Earth Engine API** enabled in the Google Cloud Console. See [earthengine.google.com](https://earthengine.google.com) to register and provision a project.

### 4. Authenticate with Google Earth Engine

Run this once in your terminal — it opens a browser window to complete OAuth and saves credentials locally:

```bash
earthengine authenticate
```

Credentials are reused on subsequent server starts; you do not need to re-authenticate unless they expire.

### 5. Start the server

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

> **Windows note:** Running `uvicorn` directly may fail with "not recognized as a cmdlet" in PowerShell. Using `python -m uvicorn` (above) bypasses PATH issues and works on all platforms.

Then open your browser at:

```
http://localhost:8000
```

The map loads automatically. A GEE authentication failure on startup (printed to the console) means only the GEE-backed layers will be unavailable — the RAP checker, SARA CH, water, building, WSC station, and well queries will continue to work.

---

## API Reference

The FastAPI backend exposes the following REST endpoints. Interactive documentation (Swagger UI) is available at `http://localhost:8000/docs` when the server is running.

| Method | Path | Key Parameters | Description |
|---|---|---|---|
| `GET` | `/api/gee/sentinel` | `lat`, `lon`, `year`, `cloud` | Sentinel-2 true-colour tile URL |
| `GET` | `/api/gee/water_snow` | `lat`, `lon`, `year`, `cloud`, `index_type` | NDWI or NDSI tile URL |
| `GET` | `/api/gee/terrain` | `lat`, `lon` | Slope-risk tile URL (SRTM DEM) |
| `GET` | `/api/gee/ndvi` | `lat`, `lon`, `current_year`, `compare_year`, `cloud` | NDVI low-veg and YoY change tile URLs |
| `GET` | `/api/sara_ch` | `lat`, `lon`, `radius` | SARA critical habitat GeoJSON within radius |
| `GET` | `/api/rap` | `lat`, `lon`, `query_date`, `horizon_days`, `lookback_days` | Restricted Activity Periods for a site and date |
| `GET` | `/api/water` | `lat`, `lon`, `radius` | Nearest water bodies GeoJSON (OSM) |
| `GET` | `/api/buildings` | `lat`, `lon`, `radius` | Nearest buildings GeoJSON (OSM) |
| `GET` | `/api/wsc_stations` | `lat`, `lon`, `radius` | Water Survey of Canada hydrometric stations GeoJSON |
| `GET` | `/api/wells` | `lat`, `lon`, `radius` | BC groundwater wells GeoJSON (BC GWELLS) |

---

## Data Sources & Licences

| Data | Provider | Licence |
|---|---|---|
| Sentinel-2 SR Harmonized imagery | Copernicus / ESA via Google Earth Engine | Copernicus Data Space — free for non-commercial use |
| SRTM 30 m Digital Elevation Model | USGS via Google Earth Engine | Public domain |
| SARA Critical Habitat (terrestrial) | Environment and Climate Change Canada — Canadian Wildlife Service | Open Government Licence — Canada |
| WSC Hydrometric Stations | Environment and Climate Change Canada — MSC GeoMet OGC API | Open Government Licence — Canada |
| BC Groundwater Wells | Province of British Columbia — BC GWELLS | Open Government Licence — BC |
| OpenStreetMap (water, buildings) | OpenStreetMap contributors | ODbL |
| Esri World Imagery (base map) | Esri | Esri base map terms of use |
| OpenTopoMap (base map) | OpenTopoMap contributors | CC-BY-SA |

---

## Limitations

- **SARA CH coverage:** Covers terrestrial Schedule 1 species where ECCC or Parks Canada Agency leads recovery. DFO-led aquatic species are not included.
- **RAP windows:** Broad approximations based on published guidance. Region boundaries are coarse and the tool does not account for site-specific conditions, active nest surveys, or real-time provincial advisories.
- **Sentinel-2 imagery:** Cloud filtering reduces available scenes. In persistently cloudy regions or during years with limited satellite revisit, imagery may not load — increase the cloud threshold slider if needed.
- **OSM data quality:** Water and building results depend on the completeness of OpenStreetMap in the area. Remote and rural areas may have incomplete coverage.
- **GEE quota:** Google Earth Engine enforces per-user compute quotas. High-frequency use may result in temporary throttling.
- **WSC stations:** These are flow and level monitoring stations, not water licence points. They indicate where water is actively measured but do not represent all intake or withdrawal locations.
- **BC GWELLS coverage:** Groundwater well data is British Columbia only. Alberta, Saskatchewan, Ontario, and other provinces publish well data as bulk downloads but do not expose a live queryable REST API.

---

## Usage Tips

- **Set your site** by clicking anywhere on the map, or by entering coordinates (decimal degrees, comma-separated) in the Lat/Lon field and pressing **Set Target**.
- **Recenter** the map on the target at any time using the crosshairs button beside Set Target.
- Use **Clear All Layers** at the bottom of the sidebar to reset all overlays and drawn shapes without moving the target marker.
- Individual layers each have a **×** clear button so you can remove one layer without affecting others.
- The **NDVI checkboxes** let you toggle Low Veg and Change layers on/off after loading without re-fetching data from GEE.
- If SARA species appear as "Unknown species", check the server console for `SARA raw fields: [...]` log lines — these show the actual field names returned by the ECCC service, which may have changed in a schema update. The collapsible **raw fields inspector** in the popup also shows all available attributes directly in the browser.
