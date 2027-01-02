# FieldScreen

> **Live site:** https://unebanoon.github.io/stunning-octo-waffle/ · [Help](https://unebanoon.github.io/stunning-octo-waffle/help.html)

A browser-based map for early environmental screening of pipeline and energy sites in British Columbia, Alberta, Saskatchewan and Manitoba. It puts public federal and provincial data on one interactive map: pipelines and wells, species at risk, wildlife and fish habitat, water, protected areas, Indigenous lands, land use and wildfire. It also provides wildlife timing windows, dated satellite imagery and a printable screening report.

FieldScreen is an independent proof of concept, not an official Government of Canada website. It is for screening only and does not replace field surveys, regulatory review or consultation.

**This is a fully static web app** — no backend, no build step, and no API keys except an optional one for the [Google base maps](#google-base-maps). It can be deployed to GitHub Pages, Netlify, S3, or any static host.

---

## Features

### 👋 Welcome Screen
Opens when you visit the map, with the main steps, where the data comes from and the limits of the tool. It shows once per browser session until **Don't show this again on this browser** is ticked. **About** in the header opens it again, and **Help** opens `help.html`.

### 🔎 Find a Location
One search box accepts:
- **Places and addresses**, such as `Hinton AB` — Natural Resources Canada's geolocation service, with OpenStreetMap Nominatim as a labelled backup
- **Decimal degrees**, **degrees-minutes-seconds** and **UTM** (NAD83)
- **Legal land descriptions** in Alberta, Saskatchewan and Manitoba, such as `6-14-52-25-W5` — exact from the Alberta Township System and Manitoba's quarter-section grid (an LSD in Manitoba is placed within its quarter); calculated and marked approximate in Saskatchewan
- **BC NTS grid descriptions**, such as `d-096-H/094-A-16` (see below)

You can also click the map or press **Use my location**. The panel under the search box shows the site in decimal degrees, DMS, UTM and, where available, its legal land description.

### 🗺️ Base Maps
Switchable base layers (top-left layer control):
- **Satellite (Esri)** — high-resolution aerial imagery (default)
- **Satellite with names (Esri)** — the same imagery with place, road, lake and creek names from Natural Resources Canada's Canada Base Map (Canada only)
- **Satellite (Google)** and **Satellite with names (Google)** — Google satellite imagery, without or with roads and place names. Shown only when a Google key is set (see [Google base maps](#google-base-maps))
- **Sentinel-2 Cloudless (EOX)** — global cloud-free Sentinel-2 mosaic, free and public, no auth
- **Terrain / Topo** — OpenTopoMap hillshade and contours (a legend explaining the terrain symbology appears top-right when this layer is active)
- **Street Map** — OpenStreetMap

The same control has **Grey out outside Canada**, on by default, which shades everything beyond the land border and the 12-nautical-mile territorial sea.

### 📐 Measurement Tools
Draw and measure with the Leaflet Draw toolbar. Each finished shape keeps a permanent on-map label so distances can be verified at a glance:
- **Polyline** — total length along a route or corridor (m / km)
- **Polygon** and **Rectangle** — geodesic area plus perimeter of a delineated work area

The same toolbar edits and deletes shapes. Labels update automatically when a shape is edited, supporting independent verification of company-reported distances.

### 🗂 Map Layers
A grouped checklist of 158 layers. Each is tagged **BC**, **AB**, **SK**, **MB** or **CA** (national) for coverage, and its name ends with a **source** link to the publisher's page for its data (`BC_RECORDS`, `SOURCE_PAGES` or `infoUrl` in `index.html`). **Filter layers** narrows the list by name, theme, province or data provider.

Active layers get a legend entry (top-right) with the source and its data date. One opacity slider controls the image-based layers, and a hint appears when a layer needs a closer zoom. If a data service does not answer, the layer is flagged **Source unavailable** with a **Retry** button, so a blank map is not mistaken for nothing being there.

**Click the map** to move the site there and list the features from the active image-based layers at that point (bottom-left panel) — species, permit holder, licence number, protected-area name, and so on. Layers drawn as individual features, such as wells, stations and some pipelines, open their own popup when clicked.

| Group | Layers |
|---|---|
| Emergency services (1) | Nearest police, fire, ambulance and hospital to the site |
| Pipelines, facilities and incidents (23) | Federally regulated pipeline systems, pipeline incidents and contaminated sites; BCER pipeline segments (permitted and applications), rights-of-way and facilities; Alberta (AER) pipelines, pipeline installations, facilities, release and complaint incidents; Saskatchewan pipelines and flowlines; CER project assessments and projects referred to the Major Projects Office (national); gas plants, gas storage, refineries, power plants and pipeline and power line border crossings, 2016 to 2017 (national) |
| Wells, oil and gas fields and mining (12) | Alberta (AER) wells, abandoned wells, oil and gas fields, strike areas, pools, scheme approvals, oil sands areas and surface mineable area, subsurface orders and control wells, coal mines and permits; Saskatchewan oil and gas wells; producing mines and oil and gas fields, orphaned and abandoned mines (national) |
| Species at risk and critical habitat (12) | SARA critical habitat within 10 km of the site; federal critical habitat posted in BC, BC CDC occurrences; Alberta sensitive birds, amphibians and reptiles, kangaroo rat and swift fox, plant ranges; Saskatchewan rare and endangered species; priority species ranges and Priority Places (national); iNaturalist sightings of species at risk and eBird sightings of birds on the global Red List |
| Fish and aquatic habitat (22) | DFO aquatic critical habitat and species-at-risk distribution; BC fisheries sensitive watersheds; Alberta aquatic critical habitat, trout and grayling zones; Alberta (FWMIS) fish species by waterbody, fish and habitat surveys, stocking, aquatic invasive species, and population ratings for eight fish species; shellfish harvest area classification (national) |
| Wildlife ranges and habitat (15) | BC Ungulate Winter Range, Wildlife Habitat Areas (approved and proposed), boreal caribou habitat, caribou herds; Alberta caribou ranges, grizzly zones, goat and sheep areas, Key Wildlife & Biodiversity Zones; Saskatchewan woodland caribou range; human disturbance in boreal caribou ranges and migratory bird survey locations (national); BC seabird colonies; iNaturalist sightings of plants and animals and eBird bird sightings (national) |
| Water, wetlands and groundwater (23) | Nearest water to the site, hydrometric stations; BC Freshwater Atlas streams and wetlands, community watersheds, water rights licences (points of diversion), aquifers, GWELLS wells; Alberta hydrography, wetland inventory, HUC watersheds; Saskatchewan hydrography, wetlands, groundwater sensitivity; Manitoba provincial waterways; national wetland inventory, areas with flood maps, river water quality ratings, wastewater discharge points and disposal at sea sites; BC shoreline types for spill response; wetlands from satellite imagery and peatlands (national) |
| Parks, protected and conservation lands (12) | CPCAD (national); BC parks and Old Growth Management Areas; Alberta parks and Environmentally Significant Areas; Saskatchewan parks, conservation lands and Wildlife Habitat Protection Act lands; Manitoba parks, Wildlife Management Areas, refuges and special conservation areas |
| Indigenous lands and treaties (11) | ATRIS reserve lands, historic treaties, modern treaties, claims and assertions, communities; BC reserves and treaty lands; Alberta reserves and Métis settlements; Indigenous place names and mining agreements (national) |
| Land use, heritage and site conditions (14) | Buildings within 1 km of the site; BC Agricultural Land Reserve, invasive plant sites, remediation sites; Alberta temporary field authorizations (Public Lands Act) and AER operational areas; Saskatchewan heritage sensitive lands; facilities and releases in the National Pollutant Release Inventory, greenhouse gas emissions, environmental and social sensitivity index (national); land cover and forest harvest, and iNaturalist sightings of introduced species (national) |
| Terrain, natural hazards and weather (7) | Surficial geology, permafrost and ground ice, permafrost boreholes, earthquakes 1980 to 2019, weather alerts in effect now (national); flood susceptibility and slow ground movement (national) |
| Wildfire (6) | Active wildland fires (national); BC current fire locations and perimeters; burned areas 1985 to 2022 and 2023, wildfire fuel types (national) |

> The federal pipeline layer shows major systems as generalized routes, and the AER layers are copies as old as their data date. None of these are for locating pipe in the field.

To add a layer, append one entry to `OVERLAY_GROUPS` in `index.html` — the checklist, legend, identify and report pick it up automatically. Give it a source page too: a `BC_RECORDS` entry for a BC layer, otherwise `SOURCE_PAGES` or `infoUrl`.

Federal layers listed on [Open Canada](https://search.open.canada.ca/opendata/) use the `fed` helper: give it the map service, the sub-layer ids, the Open Canada record id and the fields to show. They are read live and nothing is copied. Each is checked with a real data query, so a service that is up but has lost its data shows as **Source unavailable** instead of a blank map. `nacei` does the same for the North American energy sites, drawn as points.

Alberta's Fish and Wildlife Management Information System (FWMIS) layers use the `fwmis` and `fsi` helpers. They are read live from the province's public map service, and nothing is copied, because its terms do not allow redistribution. Clicks and the report use ArcGIS `query`, not `identify`, because this server's identify answers are not always valid JSON. A lake's rating is one point in the lake, so the report finds the lakes within 1 km first and then their ratings. Wildlife sightings are not in the public service.

Public sightings use the `inat` and `ebird` helpers, and nothing is copied. The map shows each service's own tiles, and clicks and the report ask for the species in an area. The report gives a distance band (100 m, 500 m or 1 km), not a distance, because busy places have too many sightings to measure one by one.

- **iNaturalist** is read live without a key. Only confirmed ("research grade") sightings are used, without those whose place is hidden or known to be off by more than 1 km (`INAT_BASE`). iNaturalist asks for about one request a second, so keep the searches few.
- **eBird** is read from the yearly release that the Cornell Lab publishes on [GBIF](https://www.gbif.org/dataset/4fa7b334-ce0d-4e88-aaae-2e0c138d049e) under CC BY 4.0. eBird's own API (recent sightings, hotspots) needs a private key that its terms do not allow sharing, and a public page would expose it. GBIF knows the global IUCN Red List category but not the Species at Risk Act status.

GBIF answers with species numbers, so `data/ebird-species.json` holds the bird names. Run `python3 scripts/update_ebird_species.py` after each yearly release (about October). GBIF refuses bursts of requests with HTTP 429, so `gbifFetch` waits and asks again.

National raster maps use the `raster` helper (WMS 1.3.0). They have no features to search, so a click and the report read the map at one point: the colour drawn there, matched to `classes`, or the raw value through `fromValue`. Update `classes` if the publisher changes its colours; an unknown colour is reported as a failed check, not as nothing found.

### 📄 Screening Report
- One click searches every map layer for the site's province (BC, AB, SK or MB) plus all national layers within 1 km, grading each by its closest feature (at the site / 100 m / 500 m / 1 km), and runs SARA critical habitat, restricted activity periods, nearest water and nearest building; no need to turn anything on first
- Starts with the nearest emergency services, right after **What the report covers** (see [below](#-nearest-emergency-services))
- Hydrometric stations are searched within 25 km and SARA critical habitat within 10 km
- Distances are measured in the browser from features fetched by a bounding-box query (ArcGIS `query`, DataBC WFS); a layer that cannot be searched by area falls back to an identify at the site (Alberta base hydrography, forest harvest and burned areas are display-only and are listed as not checked)
- Province is decided by longitude for straight borders (both provinces checked within ~1.5 km) and by the Alberta Township System south of 53.85°N, where the BC–AB border follows the continental divide
- Each layer is retried once and flagged "Source unavailable" if it still fails
- `maps-cartes.services.geo.ca` (NRCan) refuses some connections with HTTP 403 and accepts others. `fetchRetry` tries the browser's separate connections in turn; if all are refused, the report waits about a minute for them to close and tries again, up to twice
- The whole report is ready within 3 minutes (`REPORT_LIMIT`). Searches stop 10 seconds earlier, results already in are kept, and anything still unanswered is marked "No answer within 3 minutes — not checked", with a count at the top of the report. The Natural Resources Canada retries run only if they fit in the time left
- Two satellite images of the site (Esri World Imagery): a 1 km overview and a ~300 m close-up, with the site marked, 100 m / 500 m / 1 km rings, a scale bar and north arrow. Drawn as SVG from map tiles, so they scale to the page and print to PDF
- Shows its progress step by step while it builds, and lists the data date for every layer and check
- On phones, each table row becomes a stacked entry instead of a squeezed column layout, and the screen is kept on while the report builds (Screen Wake Lock, where the browser supports it), because a locked phone cuts off the searches
- If a server cuts off a long list of features, the search is repeated so the closest feature is not missed: DataBC with a higher limit, ArcGIS with smaller boxes around the site
- Results grouped by theme with a count of layers that have features; print/PDF or CSV export

### 🔗 Copy Link
Copies a web address that opens the same site, map view, base map, layers and opacity. Your own map files, drawn shapes and satellite imagery are not included.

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

> For DFO-led aquatic species, turn on **DFO aquatic critical habitat** under **Fish and aquatic habitat**.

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

Choose the query date and how many days ahead and back to include. The screening report runs this check for the site automatically.

### 💧 Nearest Water to the Site
A map layer under **Water, wetlands and groundwater**. It searches outward from the site, up to 10 km, for the closest stream, river, lake, wetland or reservoir, draws a dashed line to it and re-runs when the site moves.

It uses official hydrography: the BC Freshwater Atlas, Alberta base hydrography, Saskatchewan hydrography and Natural Resources Canada's Canadian Hydrospatial Network. OpenStreetMap is used only when no provincial source covers the site or none of them answers, and the result says so.

Distance is measured to the closest point on each feature's geometry, not its centroid, so a creek that runs close to the site is reported at its true distance.

### 🏡 Buildings within 1 km
A map layer under **Land use, heritage and site conditions**. Turn it on to draw every building, shelter and structure mapped in OpenStreetMap within 1 km of the site, with a dashed line to the nearest one. The legend gives the count within 100 m, 500 m and 1 km. It re-runs when you move the site, and the screening report runs it automatically.

### 🚑 Nearest Emergency Services
A section at the top of the screening report, and a map layer under **Emergency services**. It finds the closest police, fire, ambulance and hospital locations within 250 km of the site, in a straight line, and lists the next two of each. It is for planning, not for use in an emergency.

| Source | Used for | Age |
|---|---|---|
| Province of BC (First Responders, Hospitals) | Everything in BC | Date on each record |
| Alberta RCMP | RCMP detachments in Alberta | Live |
| Alberta Health Services | Hospitals, EMS stations | 2022, August 2023 |
| Government of Manitoba | Rural hospitals with emergency department status, EMS stations outside Winnipeg | About 2017 |
| OpenStreetMap | Fire outside BC, city police, all of Saskatchewan, Winnipeg, and gaps in the lists above | Date of the copy |

The government lists are read live (`EM_SOURCES` in `index.html`). Where two sources hold the same place, the government record is kept. Manitoba hospitals listed without an emergency department are named but not offered as the closest. If a source does not answer, the report says a closer place may be missing, and it shows nothing rather than a place more than 75 km away.

`data/emergency-osm.json` is a copy of OpenStreetMap's places, because its free search servers are often too busy to answer. It does not update itself: refresh it a few times a year with `python3 scripts/update_emergency_osm.py` and commit the changed file (© OpenStreetMap contributors, ODbL 1.0).

Google Places is not used: [its terms](https://cloud.google.com/maps-platform/terms/maps-service-terms) do not allow its results with a non-Google map. The **Driving directions** links only open Google Maps.

### 📐 BC NTS grid (legal land descriptions in BC)
Search a BC National Topographic System grid description, such as `d-096-H/094-A-16`, `96-H/94-A-16`, `H/94-A-16`, `094-A-16` or `094A16H096d`. Units and blocks are outlined from the provincial grid on DataBC (`WHSE_MINERAL_TENURE.MTA_COAL_GRID_UNIT_SP` / `_BLOCK_SP`, which share the petroleum and natural gas grid's corners); quarter units are split from their unit. The site panel and report show the BC description (down to the quarter unit) for any site in BC. If DataBC doesn't answer, the position is calculated from the grid definition with a fitted NAD27→NAD83 shift (within about 20 m).

### ⚠️ CER Pipeline Incidents
A national map layer under **Pipelines, facilities and incidents** showing every incident in the CER's [comprehensive incident file](https://www.cer-rec.gc.ca/open/incident/pipeline-incidents-comprehensive-data.csv). Incidents published at exactly the same coordinates share one larger dot, whose popup lists each of them. **All CER fields** in the popup shows every column that is filled in for that incident. The screening report lists the incidents within 1 km.

The CER server does not allow other websites to read the CSV, so `data/cer-incidents.json` holds a full copy (every row and column). It does not update itself: to refresh it, run `python3 scripts/update_cer_data.py incidents --check` and commit the changed file. The layer's data date is the date of the CER file it was copied from.

### 🧪 CER Contaminated Sites
A national map layer under **Pipelines, facilities and incidents** showing every [notice of contamination](https://open.canada.ca/data/en/dataset/715015f0-0cf7-4dca-92d3-9b808e6efba6) that companies have submitted to the CER since 2018, with the latest annual update where there is one. Dots are coloured by site status: third-party, closed, or anything else. Popups work the same way as for incidents.

The CER publishes most of these locations to two decimal places or fewer, so a dot can be more than 500 m from the real site. For that reason the screening report lists sites within 2 km rather than 1 km. A few locations have one decimal place or none and can be several kilometres off or more.

`data/cer-contamination.json` is a full copy for the same reason as the incident file. To refresh it, run `python3 scripts/update_cer_data.py contamination --check` and commit the changed file.

### 🛢 AER spatial data
Sixteen Alberta layers hold the datasets on the AER's [spatial data page](https://www.aer.ca/data-and-performance-reports/activity-and-data/spatial-data). The AER offers them only as ZIP files and does not allow other websites to read them, so `data/aer/` holds a converted copy, cut into 0.5° × 0.25° cells so the map loads only the area in view. Every record with a location is kept, with the columns that matter on a map. Not included: the AER's helper files for field, pool and strike area changes and overlaps, licensee mailing addresses, and the bottom-hole, production-string and well-path parts of ST37.

The copy does not update itself. To refresh it, run the script below and commit the changed files. It needs about 2 minutes and downloads about 640 MB.

```bash
pip install geopandas pyogrio shapely
python3 scripts/update_aer_data.py                        # everything
python3 scripts/update_aer_data.py --only pipelines,wells  # some layers
```

Each layer's data date is the date of the AER file it was copied from. The AER allows non-commercial reproduction if it is named as the source and the copy is not presented as an official version; commercial redistribution needs its written permission ([terms](https://www.aer.ca/copyright-and-disclaimer)).

### 📡 Hydrometric Stations (Water Survey of Canada)
A national map layer under **Water, wetlands and groundwater**, loaded for the current map view from regional zoom (level 7). Active stations are teal and discontinued ones grey. The popup shows station number, province, status, drainage area, real-time availability, and a link to the ECCC Water Office page. The screening report lists the 10 nearest stations within 25 km.

> These are monitoring gauges, not water intakes. For licensed intakes in BC, use **Water rights licences (points of diversion)**.

### 🔩 Groundwater Wells (BC GWELLS)
A BC map layer under **Water, wetlands and groundwater**, loaded for the current map view when zoomed in (level 13), up to 1,000 wells at a time. The popup shows well class, intended use, depth, diameter, yield, licence status, and a link to the full GWELLS record. The screening report lists the 10 nearest wells within 1 km.

### 📊 Analytics and Privacy
The map and help pages use Google Analytics, which sets cookies, to count visits. Site coordinates and the map files you add are not sent to it. If you host your own copy, replace or remove the measurement ID (`G-FRNXSDH6KP`) in `index.html` and `help.html`, or your visits will be counted in this site's Analytics.

---

## Architecture

```
stunning-octo-waffle/
├── index.html       # The map: HTML, CSS and vanilla JS in one file
├── help.html        # Help page
├── data/            # Copies of the CER incident and contamination files and AER datasets, and eBird species names, refreshed by hand
├── scripts/         # Scripts that refresh data/ (not needed on the server)
├── vendor/          # Map-file readers and the Canada outline (see vendor/README.md)
└── README.md
```

Deploy these files together anywhere that serves static files.

**External services called directly from the browser:**
| Service | What it provides | CORS required |
|---|---|---|
| `server.arcgisonline.com` | Esri World Imagery base tiles | No (image tiles) |
| `tile.googleapis.com` | Google satellite and hybrid base tiles, when chosen | Yes (session and image credits) |
| `tiles.maps.eox.at` | EOX Sentinel-2 Cloudless tiles | No (image tiles) |
| `gibs.earthdata.nasa.gov` | NASA GIBS dated satellite imagery | No (image tiles) |
| `services5.arcgis.com` | Federally regulated pipeline systems | Yes |
| `openmaps.gov.bc.ca` | BC DataBC WMS overlays; WFS for the report, nearest water and the NTS grid | No (tiles; data queries use JSONP) |
| `catalogue.data.gov.bc.ca` | BC Data Catalogue — data dates | Yes |
| `apps.nrs.gov.bc.ca/gwells` | BC GWELLS groundwater wells | Yes |
| `geospatial.alberta.ca` | Alberta overlays, hydrography and Alberta Township System | Yes (data queries, legend) |
| `gis.saskatchewan.ca` | Saskatchewan overlays and hydrography | Yes (data queries, legend) |
| `services.arcgis.com` | Manitoba overlays | Yes |
| `maps.ducks.ca` | Manitoba quarter-section grid | Yes |
| `geo.sac-isc.gc.ca` | ATRIS Indigenous lands and treaties | Yes (data queries, legend) |
| `egisp.dfo-mpo.gc.ca` | DFO aquatic critical habitat and distribution | Yes (data queries, legend) |
| `maps-cartes.ec.gc.ca` | ECCC SARA critical habitat, CPCAD, wildlife, water, NPRI and emissions layers | Yes (data queries, legend) |
| `maps-cartes.services.geo.ca` | NRCan Canadian Hydrospatial Network; mining, flood map, geology and other federal layers; names on the satellite base map | Yes |
| `geoserver.cwfif.nrcan.gc.ca` | NRCan active wildland fires | Yes (data queries) |
| `geoappext.nrcan.gc.ca` | North American energy sites (gas plants, refineries, power plants, border crossings) | Yes |
| `datacube.services.geo.ca` | NRCan land cover, satellite wetlands, flood susceptibility, ground movement | Yes (point readings) |
| `ca.nfis.org` | NRCan peatlands and wildfire fuel types | Yes (point readings) |
| `opendata.nfis.org` | NRCan forest harvest and burned areas | No (map images only) |
| `api.inaturalist.org` | iNaturalist sightings (map tiles and species in an area) | Yes |
| `api.gbif.org` | eBird sightings, through GBIF (map tiles and species in an area) | Yes |
| `api.weather.gc.ca` | ECCC MSC GeoMet — WSC stations and weather alerts | Yes |
| `www.geolocator.api.geo.ca` | NRCan place and address search | Yes |
| `nominatim.openstreetmap.org` | Backup place and address search | Yes |
| `ovp.dresel.systems`, `maps.vk.com`, `overpass.private.coffee`, `overpass-api.de` | OpenStreetMap buildings, and water where needed (Overpass servers, tried in that order) | Yes |
| `tile.opentopomap.org`, `tile.openstreetmap.org` | Base map tiles | No |
| `services.sentinel-hub.com` | Optional Sentinel Hub imagery, with the user's own instance ID | No (image tiles) |
| `www.googletagmanager.com` | Google Analytics | No |

If any of these services stop sending the right CORS headers, that particular feature will fail; the map flags the layer or check, and the browser console has the details. Image-tile services (base maps, WMS overlays, satellite imagery) do not require CORS.

Libraries are loaded from CDNs: Leaflet, Leaflet.draw, Esri Leaflet (for ArcGIS layers) and Font Awesome, plus the Lato and Noto Sans fonts from Google Fonts. The map-file readers are served from `vendor/`.

---

## Running Locally

Serve the folder over HTTP. If you open `index.html` straight from disk, most of the map works, but **browsers block `fetch()` against `file://` URLs**, so the CER incident, CER contaminated site and AER layers, which load from `data/`, do not. Two quick options:

**Python:**
```bash
python3 -m http.server 8000
```
Then open <http://localhost:8000>.

**Node:**
```bash
npx serve .
```

---

## Deploying to GitHub Pages

The live site is published from this repository's `main` branch, so a change goes live a minute or two after it is merged.

To set up your own copy:

1. Push the repository to GitHub.
2. Go to **Settings → Pages**.
3. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
4. Pick your branch (typically `main`) and the `/ (root)` folder.
5. Save. Within a minute the site will be live at `https://<username>.github.io/<repo-name>/`.

That's it. There is no build step, no Node, no Python.

---

## Google Base Maps

The Google options use Google's [Map Tiles API](https://developers.google.com/maps/documentation/tile/overview) and need an API key, set in `GOOGLE_MAPS_KEY` in `index.html`. Without a key they are not listed. The key in this repository works only on the live site, so replace it or empty it in your own copy. Google charges per tile above a monthly free allowance ([prices](https://developers.google.com/maps/billing-and-pricing/pricing)).

The key can be read by anyone who opens the page, so protect it in Google Cloud:
1. Website restriction: `https://unebanoon.github.io/*`. Browsers send only the site's origin to Google, so a longer path does not match.
2. API restriction: Map Tiles API only.
3. Quotas: lower the Map Tiles API's daily limit for 2D tiles from 100,000 to 3,000. A month then stays under the 100,000 free tiles, which are shared by every project on the same billing account. A quota stops requests; a budget alert only sends an email.

Google imagery loads only when someone picks it. If Google refuses (for example, the daily limit is reached), the map goes back to Esri and says so. The screening report always uses Esri imagery.

---

## Data Sources & Licences

| Data | Provider | Licence |
|---|---|---|
| Esri World Imagery (base maps and report images) | Esri | [Esri Master License Agreement](https://goto.arcgis.com/termsofuse/viewtermsofuse). Esri staff [say](https://community.esri.com/t5/arcgis-location-platform-developers-ques/inquiry-about-world-imagery/td-p/1569266) it needs an ArcGIS licence and is not for commercial use, so check with Esri before using it that way |
| Names on the satellite base map (Canada Base Map – Transportation) | Natural Resources Canada | Open Government Licence — Canada |
| Google satellite and hybrid (base maps) | Google and its imagery suppliers | [Google Maps Platform terms](https://cloud.google.com/maps-platform/terms): no caching, and no tracing or digitizing from the imagery |
| Sentinel-2 Cloudless | EOX IT Services / Copernicus | Modified Copernicus Sentinel data, free |
| OpenTopoMap | OpenTopoMap contributors | CC-BY-SA |
| OpenStreetMap | OpenStreetMap contributors | ODbL |
| AER layers | Alberta Energy Regulator | [AER terms](https://www.aer.ca/copyright-and-disclaimer): non-commercial reproduction with attribution |
| BC overlays (BCER, wildlife, water, land) | Province of British Columbia — DataBC | Open Government Licence — BC (BCER layers: BCER Open Data Licence) |
| Alberta overlays | Government of Alberta | Open Government Licence — Alberta |
| DFO aquatic critical habitat, distribution | Fisheries and Oceans Canada | Open Government Licence — Canada |
| Protected areas (CPCAD) | Environment and Climate Change Canada | Open Government Licence — Canada |
| Active wildland fires | Natural Resources Canada (CWFIF) | Open Government Licence — Canada |
| Dated satellite imagery | NASA EOSDIS GIBS | Free and open |
| SARA Critical Habitat | Environment and Climate Change Canada | Open Government Licence — Canada |
| WSC hydrometric stations, weather alerts | ECCC MSC GeoMet | Open Government Licence — Canada |
| Plant and animal sightings | iNaturalist contributors | Chosen by each observer; the map shows species names and counts and links to the sightings, not photos |
| Bird sightings | eBird, Cornell Lab of Ornithology, through GBIF ([doi.org/10.15468/aomfnb](https://doi.org/10.15468/aomfnb)) | CC BY 4.0 |
| Federal layers from Open Canada | Environment and Climate Change Canada; Natural Resources Canada; Canada Energy Regulator | Open Government Licence — Canada |
| BC Groundwater Wells | Province of British Columbia — GWELLS | Open Government Licence — BC |
| Buildings, backup water and place search | OpenStreetMap contributors | ODbL |
| Place and address search | Natural Resources Canada geolocation service | See provider's terms |
| Survey grids | Alberta Township System (Government of Alberta); Manitoba Land Initiative quarter sections, hosted by Ducks Unlimited Canada; BC NTS grid (DataBC) | See each provider's terms |
| Federally regulated pipelines, Saskatchewan, Manitoba, ATRIS, Canadian Hydrospatial Network | See each layer's **source** link | See each provider's terms |

---

## Limitations

- **Overlays are for screening, not legal boundaries.** Most layers are read live from the publishing agency; the AER, CER incident and CER contaminated site layers are copies refreshed by hand, and eBird is a yearly release. Any of them can lag the authoritative record. Confirm critical habitat against the recovery strategy and timing or setback conditions against the project's approvals.
- **Pipeline layers are indicative.** Federally regulated systems are generalized, the AER layers are copies as old as their data date, and none of them replace a locate.
- **Dated satellite imagery is 30 m at best** from the no-account source, with an 8–10 day delay. Use Sentinel Hub (own account) for 10 m. The satellite base maps are sharper, but they are mosaics from different dates and may not show current conditions. In remote areas Esri has no imagery at the closest zoom.
- **BC data queries** use JSONP because DataBC sends no CORS headers; if DataBC disables JSONP, BC layers will still draw, but clicking the map, the report and the BC part of nearest water will not return their features.
- **SARA CH coverage:** The radius search uses the ECCC national dataset. DFO aquatic critical habitat is a separate layer under Fish and aquatic habitat.
- **RAP windows:** Broad approximations of ECCC, DFO, and provincial guidance. Region boundaries are coarse. Verify against the authoritative source for the specific site.
- **BC GWELLS coverage:** British Columbia only.
- **OSM data quality:** Building results, and water results where OSM is the fallback, depend on OSM completeness, which varies in rural and remote areas.
- **CORS dependency:** All third-party API calls run in the browser. If a service revokes CORS access, that feature fails (the base maps and any WMS tile layers will still work since image tags don't require CORS).

---

## Usage Tips

- **Set your site** by clicking on the map or by typing a place, address, coordinates or legal land description in **Find a location** and pressing **Search** or Enter. Clicks made while drawing a measurement do not move the site.
- **On a phone or tablet**, the tools panel is hidden; open it with the round layers button at the bottom-right.
- **Recenter** the map using the crosshairs button beside **Use my location**.
- Use **Clear all layers** to remove map layers, imagery, your own files, timing-window results and drawn shapes without moving the site.
- The tool sections fold open and closed, and your browser remembers which ones you left open. A badge on each heading shows what is on. **Turn off all map layers** clears only the map layers; satellite imagery, timing windows and each file you add have their own **×** button.
- If SARA species appear as "Unknown species", ECCC has changed its field names again — the collapsible **raw fields inspector** in each popup shows what the service now returns.
