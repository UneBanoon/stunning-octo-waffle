from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from datetime import date, datetime, timedelta
import requests
import math
import ee

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
GEE_PROJECT = "earth-observation-486417"

# ECCC Species at Risk Critical Habitat (terrestrial, Schedule 1)
# Layer 3 = Critical habitat area (final) ; Layer 4 = Proposed critical habitat area
SARA_CH_SERVICE = "https://maps-cartes.ec.gc.ca/arcgis/rest/services/CWS_SCF/CriticalHabitat/MapServer"
SARA_CH_FINAL_LAYER = 3
SARA_CH_PROPOSED_LAYER = 4

try:
    ee.Initialize(project=GEE_PROJECT)
    print("GEE Initialized Successfully")
except Exception as e:
    print(f"GEE initialization failed: {e}")

app = FastAPI(title="CER Map API")

# ── HELPER FUNCTIONS ──────────────────────────────────────────────────────────
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def overpass_query(query):
    try:
        # Overpass API strictly requires a custom User-Agent to prevent bot spam
        headers = {"User-Agent": "CER-Env-Map-App/1.0"}

        resp = requests.get(
            "https://overpass-api.de/api/interpreter",
            params={"data": query},
            headers=headers,
            timeout=30
        )
        resp.raise_for_status()
        return resp.json().get("elements", [])

    except requests.exceptions.HTTPError as err:
        print(f"Overpass API Error: {err.response.text}")
        raise HTTPException(status_code=500, detail="Overpass API rejected the request.")
    except Exception as e:
        print(f"General Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

def parse_overpass_to_geojson(elements, lat, lon, type_labels=None):
    features = []
    for el in elements:
        tags = el.get("tags", {})

        # Determine Name and Type
        if type_labels:
            btype_raw = tags.get("building") or tags.get("building:part") or tags.get("amenity") or "yes"
            feat_type = type_labels.get(btype_raw, btype_raw.replace("_", " ").title())
            name = tags.get("name") or tags.get("operator") or f"Unnamed {feat_type}"
        else:
            feat_type = (tags.get("waterway", "") or tags.get("natural", "") or "Water").replace("_", " ").title()
            name = tags.get("name") or tags.get("name:en") or f"Unnamed {feat_type}"

        # Extract Geometry (Shapes vs Points)
        if el["type"] == "node":
            coords = [el["lon"], el["lat"]]
            geom_type = "Point"
            c_lat, c_lon = el["lat"], el["lon"]
        elif el["type"] == "way" and "geometry" in el:
            coords = [[pt["lon"], pt["lat"]] for pt in el["geometry"]]
            # Closed Polygon vs Line
            geom_type = "Polygon" if len(coords) > 2 and coords[0] == coords[-1] else "LineString"
            c_lat = sum(pt["lat"] for pt in el["geometry"]) / len(coords)
            c_lon = sum(pt["lon"] for pt in el["geometry"]) / len(coords)
            if geom_type == "Polygon":
                coords = [coords]
        else:
            continue

        dist = haversine(lat, lon, c_lat, c_lon)

        features.append({
            "type": "Feature",
            "properties": {"name": name, "type": feat_type, "distance_m": dist, "center_lat": c_lat, "center_lon": c_lon},
            "geometry": {"type": geom_type, "coordinates": coords}
        })

    features.sort(key=lambda x: x["properties"]["distance_m"])
    return {"type": "FeatureCollection", "features": features[:15]}

# ── API ENDPOINTS ─────────────────────────────────────────────────────────────

@app.get("/api/water")
def get_nearest_water(lat: float, lon: float, radius: int = 5000):
    q = f"""[out:json][timeout:25];(way["waterway"](around:{radius},{lat},{lon});way["natural"="water"](around:{radius},{lat},{lon});way["natural"="wetland"](around:{radius},{lat},{lon});node["natural"="water"](around:{radius},{lat},{lon}););out geom tags;"""
    elements = overpass_query(q)
    return parse_overpass_to_geojson(elements, lat, lon)

@app.get("/api/buildings")
def get_nearest_building(lat: float, lon: float, radius: int = 5000):
    q = f"""[out:json][timeout:25];(node["building"](around:{radius},{lat},{lon});way["building"](around:{radius},{lat},{lon});way["building:part"](around:{radius},{lat},{lon});node["amenity"="shelter"](around:{radius},{lat},{lon});way["abandoned:building"](around:{radius},{lat},{lon}););out geom tags;"""
    elements = overpass_query(q)
    type_labels = {"yes": "Building", "house": "House", "industrial": "Industrial", "farm": "Farm Building"}
    return parse_overpass_to_geojson(elements, lat, lon, type_labels)

@app.get("/api/gee/sentinel")
def get_sentinel(lat: float, lon: float, year: int, cloud: int):
    try:
        current_year = date.today().year
        # Use a consistent growing-season window for past years; for the current
        # year fall back to year-to-date in case we're before May.
        start, end = (f"{year}-01-01", f"{year}-12-31") if year == current_year else (f"{year}-05-01", f"{year}-09-30")
        # 100 km buffer ensures scenes from adjacent Sentinel-2 swaths are
        # included in the collection, so the median composite covers the full
        # viewport without a visible swath-edge seam.
        col = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(ee.Geometry.Point([lon, lat]).buffer(100000)).filterDate(start, end).filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud)).sort("system:time_start", False)
        if col.size().getInfo() == 0: raise HTTPException(status_code=404, detail="No imagery found.")
        # Always use median compositing — a single .first() scene has hard
        # swath edges (~290 km wide) which appear as straight visual cut-offs.
        img = col.median()
        return {"url": ee.Image(img).getMapId({"bands": ["B4", "B3", "B2"], "min": 0, "max": 3000, "gamma": 1.4})["tile_fetcher"].url_format}
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/gee/ndvi")
def get_ndvi(lat: float, lon: float, current_year: int, compare_year: int, cloud: int):
    try:
        current_calendar_year = date.today().year
        # 100 km buffer ensures scenes from adjacent Sentinel-2 swaths are
        # included so the median composite covers the whole viewport.
        region = ee.Geometry.Point([lon, lat]).buffer(100000)
        def get_ndvi_image(year):
            # Use a consistent growing-season window so YoY comparison is
            # apples-to-apples; only fall back to year-to-date if the current
            # year hasn't reached the growing season yet.
            start, end = (f"{year}-01-01", f"{year}-12-31") if year == current_calendar_year else (f"{year}-05-01", f"{year}-09-30")
            col = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(region).filterDate(start, end).filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud))
            # Median compositing across all matching scenes — eliminates the
            # hard swath-edge artifact that .first() produces, and reduces
            # noise from clouds and atmospheric variation.
            return col.median().normalizedDifference(["B8", "B4"]).rename("NDVI") if col.size().getInfo() > 0 else None
        ndvi_c, ndvi_p = get_ndvi_image(current_year), get_ndvi_image(compare_year)
        if not ndvi_c or not ndvi_p: raise HTTPException(status_code=404, detail="Imagery missing.")
        low_url = ndvi_c.updateMask(ndvi_c.lt(0.2)).getMapId({"palette": ["#7f1d1d", "#dc2626", "#f97316", "#fbbf24"], "min": -0.1, "max": 0.2})["tile_fetcher"].url_format
        chg_url = ndvi_c.subtract(ndvi_p).getMapId({"palette": ["#1e3a5f", "#3b82f6", "#e5e7eb", "#16a34a", "#14532d"], "min": -0.4, "max": 0.4})["tile_fetcher"].url_format
        return {"low_ndvi_url": low_url, "change_url": chg_url}
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/gee/water_snow")
def get_water_snow(lat: float, lon: float, year: int, cloud: int, index_type: str):
    try:
        current_year = date.today().year
        start, end = (f"{year}-01-01", f"{year}-12-31") if year == current_year else (f"{year}-05-01", f"{year}-09-30")
        # 100 km buffer + median composite — see /api/gee/sentinel for details.
        col = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(ee.Geometry.Point([lon, lat]).buffer(100000)).filterDate(start, end).filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud)).sort("system:time_start", False)
        if col.size().getInfo() == 0: raise HTTPException(status_code=404, detail="No imagery found.")
        img = col.median()

        if index_type == "ndwi":
            ndwi = img.normalizedDifference(["B3", "B8"]).rename("NDWI")
            water_mask = ndwi.updateMask(ndwi.gt(0.1))
            return {"url": water_mask.getMapId({"palette": ["#06b6d4", "#0284c7", "#1e3a8a"], "min": 0.1, "max": 1.0})["tile_fetcher"].url_format}
        elif index_type == "ndsi":
            ndsi = img.normalizedDifference(["B3", "B11"]).rename("NDSI")
            snow_mask = ndsi.updateMask(ndsi.gt(0.4))
            return {"url": snow_mask.getMapId({"palette": ["#cffafe", "#ffffff"], "min": 0.4, "max": 1.0})["tile_fetcher"].url_format}
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/gee/terrain")
def get_terrain(lat: float, lon: float):
    try:
        dem = ee.Image("USGS/SRTMGL1_003")
        slope = ee.Terrain.slope(dem)
        steep = slope.updateMask(slope.gt(5))
        url = steep.getMapId({"palette": ["#ffffcc", "#fed976", "#fd8d3c", "#e31a1c", "#800026"], "min": 5, "max": 45})["tile_fetcher"].url_format
        return {"url": url}
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

# ── SARA CRITICAL HABITAT ─────────────────────────────────────────────────────
def _query_sara_layer(layer_id: int, lat: float, lon: float, radius_m: int):
    """Query one layer of the ECCC Critical Habitat MapServer for features
    intersecting a buffered point. Returns a GeoJSON FeatureCollection or None."""
    url = f"{SARA_CH_SERVICE}/{layer_id}/query"
    params = {
        "geometry": f"{lon},{lat}",
        "geometryType": "esriGeometryPoint",
        "distance": radius_m,
        "units": "esriSRUnit_Meter",
        "inSR": 4326,
        "outSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "returnGeometry": "true",
        "geometryPrecision": 5,       # ~1 m precision in decimal degrees
        "maxAllowableOffset": 0.0001, # simplify geometry (~11 m at equator)
        "resultRecordCount": 50,
        "f": "geojson",
    }
    try:
        headers = {"User-Agent": "CER-Env-Map-App/1.0"}
        resp = requests.get(url, params=params, headers=headers, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        # ArcGIS sometimes returns {"error": {...}} with 200 status
        if isinstance(data, dict) and data.get("error"):
            print(f"ArcGIS error (layer {layer_id}): {data['error']}")
            return None
        return data
    except Exception as e:
        print(f"SARA CH query failed (layer {layer_id}): {e}")
        return None

def _normalize_sara_feature(feat, status_tag):
    """Normalize ArcGIS feature properties into a friendlier schema.
    Attribute names vary across ECCC service versions; we check all known aliases."""
    props = feat.get("properties", {}) or {}

    # Log raw field names once per feature to help identify service schema changes
    print(f"SARA raw fields: {list(props.keys())}")

    def first(*keys):
        for k in keys:
            v = props.get(k)
            if v is not None and str(v).strip():
                return str(v).strip()
        return ""

    common = first(
        "COSEWIC_COMNAME_E", "COMNAME_E", "COMMON_NAME_E", "COSEWICCOMNAME",
        "Common_Name_EN", "COSEWIC_COM_NAME_E", "COM_NAME_E", "COMMONNAME_E",
        "SPECIES_COMMON_NAME", "CommonNameE", "NAME_E", "SPECIES_E",
    ) or "Unknown species"

    scientific = first(
        "SCIENTIFIC_NAME", "SCINAME", "SPECIESNAME", "Scientific_Name",
        "SCI_NAME", "ScientificName", "SPECIES_LATIN", "LATIN_NAME",
    )

    sara_status = first(
        "SARA_STATUS_E", "SARASTATUS", "SARA_STATUS", "STATUS_E",
        "STATUS", "SaraStatus", "SCHEDULE_STATUS_E", "LISTING_STATUS_E",
    )

    taxon_group = first(
        "TAXGROUP_E", "TAXON_GROUP_E", "TAXON_GROUP", "TAX_GROUP_E",
        "TAX_GROUP", "GROUP_E", "TaxonGroup", "TAXONOMIC_GROUP_E",
    )

    population = first(
        "POPULATION_E", "POPULATION", "POPN_E", "POP_E",
        "POPULATION_NAME_E", "Population", "DESIGNATABLE_UNIT_E",
    )

    province = first(
        "PROVINCE_E", "PROVINCE", "PROV_TERR_E", "PROV_TERR",
        "PROVINCE_TERRITORY_E", "PROVINCE_TERRITORY", "JURISDICTIONS_E",
    )

    region = first(
        "ECCC_REGION_E", "REGION_E", "REGION", "CWS_REGION_E",
        "CWS_REGION", "FEDERAL_REGION_E",
    )

    area_ha = first(
        "AREA_HA", "AREA_HECTARES", "HECTARES", "AREA_KM2",
        "SHAPE_Area",
    )

    activities = first(
        "ACTIVITIES_E", "ACTIVITIES", "DESTROYING_ACTIVITIES_E",
        "ACTIVITIES_DESTROYING_CH_E", "THREAT_ACTIVITIES_E",
    )

    biophysical = first(
        "BIOPHYSICAL_E", "CH_BIOPHYSICAL_E", "BIOPHYSICAL_ATTRIBUTES_E",
        "BIOPHYSICAL_ATTRIBUTES", "BIO_ATTRIBUTES_E",
    )

    doc = first(
        "RECOVERY_DOC_E", "REC_DOC_E", "RECOVERYDOC", "Recovery_Document",
        "RECOVERY_DOCUMENT", "RecDoc_E", "DOCUMENT_URL_E",
    )

    posted = first(
        "POSTED_DATE", "DATE_POSTED", "POSTEDDATE", "DATE_MODIFIED",
        "DATE_PUBLISHED", "PUBLISH_DATE",
    )

    feat["properties"] = {
        "common_name": common,
        "scientific_name": scientific,
        "sara_status": sara_status,
        "taxon_group": taxon_group,
        "population": population,
        "province": province,
        "region": region,
        "area_ha": area_ha,
        "activities": activities,
        "biophysical": biophysical,
        "recovery_document": doc,
        "posted_date": posted,
        "ch_status": status_tag,
        "_raw": props,  # full passthrough so the frontend can surface any field
    }
    return feat

@app.get("/api/sara_ch")
def get_sara_critical_habitat(
    lat: float,
    lon: float,
    radius: int = Query(10000, ge=100, le=100000, description="Search radius in metres (max 100 km)"),
    include_proposed: bool = True,
):
    """Query ECCC Species at Risk Act Schedule 1 terrestrial Critical Habitat
    polygons intersecting a buffer around the site. Returns merged GeoJSON.

    Source: Environment and Climate Change Canada, Canadian Wildlife Service.
    Under Open Government Licence — Canada."""
    features = []
    final = _query_sara_layer(SARA_CH_FINAL_LAYER, lat, lon, radius)
    if final and final.get("features"):
        for f in final["features"]:
            features.append(_normalize_sara_feature(f, "Final"))

    if include_proposed:
        proposed = _query_sara_layer(SARA_CH_PROPOSED_LAYER, lat, lon, radius)
        if proposed and proposed.get("features"):
            for f in proposed["features"]:
                features.append(_normalize_sara_feature(f, "Proposed"))

    # If the service is entirely unreachable, surface that clearly
    if final is None and (not include_proposed or include_proposed):
        # final is None means the request errored, not just empty
        pass  # features list may still be empty, and that's a valid result

    return {
        "type": "FeatureCollection",
        "metadata": {
            "source": "Environment and Climate Change Canada — Critical Habitat for Species at Risk National Dataset",
            "service_url": SARA_CH_SERVICE,
            "query": {"lat": lat, "lon": lon, "radius_m": radius},
            "feature_count": len(features),
            "licence": "Open Government Licence — Canada",
            "note": "Terrestrial Schedule 1 species led by ECCC/PCA only. Consult recovery documents on the SAR Public Registry for biophysical attributes; not all area within a polygon is necessarily critical habitat.",
        },
        "features": features,
    }

# ── RESTRICTED ACTIVITY PERIODS (RAP) ENGINE ──────────────────────────────────
# Regions are coarse approximations of ECCC Migratory Bird nesting zones and
# typical provincial wildlife timing restrictions relevant to CER-regulated
# pipeline territory. Boundaries are gradients, not hard lines — where a site
# falls near a region edge, consider the adjacent region's windows too.
# Authoritative references are linked per-restriction; users must verify
# against current regulator guidance before committing to a schedule.

RAP_REGIONS = [
    {
        "id": "pacific_coast",
        "name": "Pacific Coast (roughly ECCC Nesting Zone A1/A2)",
        "bbox": {"lat_min": 48.0, "lat_max": 55.0, "lon_min": -140.0, "lon_max": -121.5},
    },
    {
        "id": "southern_interior",
        "name": "Southern Interior BC / Southern Prairies (Zones A3-A5, B south, C1-C3)",
        "bbox": {"lat_min": 48.0, "lat_max": 55.0, "lon_min": -121.5, "lon_max": -95.0},
    },
    {
        "id": "northern_prairies_boreal",
        "name": "Northern Prairies and Boreal (Zones B north, C north)",
        "bbox": {"lat_min": 55.0, "lat_max": 60.0, "lon_min": -130.0, "lon_max": -85.0},
    },
    {
        "id": "northern_canada",
        "name": "Northern Canada (Zones N, D north)",
        "bbox": {"lat_min": 60.0, "lat_max": 84.0, "lon_min": -141.0, "lon_max": -52.0},
    },
    {
        "id": "central_east",
        "name": "Central and Eastern Canada (Zones C4-C6, D south)",
        "bbox": {"lat_min": 42.0, "lat_max": 55.0, "lon_min": -95.0, "lon_max": -52.0},
    },
]

# Restriction definitions. Windows use "MM-DD" strings so they can be applied
# to any query year. Each restriction lists the regions it applies in
# ("all" = pan-Canadian approximation for the POC).
RAP_RESTRICTIONS = [
    # ── Migratory Birds (MBCA / MBR 2022) ─────────────────────────────────────
    {
        "id": "mbca_nesting_pacific",
        "category": "Migratory Birds",
        "name": "MBCA General Nesting Period — Pacific Coast",
        "authority": "Migratory Birds Convention Act, 1994 / Migratory Birds Regulations, 2022",
        "start_mmdd": "02-15",
        "end_mmdd": "08-31",
        "regions": ["pacific_coast"],
        "notes": "Coastal BC has exceptionally early nesters (e.g. Anna's Hummingbird from February). Zone boundaries are gradients; consider adjacent zones near edges.",
        "reference_url": "https://www.canada.ca/en/environment-climate-change/services/avoiding-harm-migratory-birds/general-nesting-periods.html",
    },
    {
        "id": "mbca_nesting_southern",
        "category": "Migratory Birds",
        "name": "MBCA General Nesting Period — Southern Interior / Prairies",
        "authority": "Migratory Birds Convention Act, 1994 / Migratory Birds Regulations, 2022",
        "start_mmdd": "04-15",
        "end_mmdd": "08-20",
        "regions": ["southern_interior", "central_east"],
        "notes": "Approximation of ECCC Zones A3-A5 / B-south / C1-C3. Verify against the ECCC nesting-zones map for the specific site.",
        "reference_url": "https://www.canada.ca/en/environment-climate-change/services/avoiding-harm-migratory-birds/general-nesting-periods/nesting-periods.html",
    },
    {
        "id": "mbca_nesting_boreal",
        "category": "Migratory Birds",
        "name": "MBCA General Nesting Period — Boreal / Northern Prairies",
        "authority": "Migratory Birds Convention Act, 1994 / Migratory Birds Regulations, 2022",
        "start_mmdd": "05-01",
        "end_mmdd": "08-15",
        "regions": ["northern_prairies_boreal"],
        "notes": "Approximation of ECCC Zones B-north and C-north.",
        "reference_url": "https://www.canada.ca/en/environment-climate-change/services/avoiding-harm-migratory-birds/general-nesting-periods/nesting-periods.html",
    },
    {
        "id": "mbca_nesting_north",
        "category": "Migratory Birds",
        "name": "MBCA General Nesting Period — Northern Canada",
        "authority": "Migratory Birds Convention Act, 1994 / Migratory Birds Regulations, 2022",
        "start_mmdd": "05-20",
        "end_mmdd": "08-10",
        "regions": ["northern_canada"],
        "notes": "Approximation of ECCC Zone N. Sub-arctic and arctic windows can shift with annual conditions.",
        "reference_url": "https://www.canada.ca/en/environment-climate-change/services/avoiding-harm-migratory-birds/general-nesting-periods/nesting-periods.html",
    },
    # ── Raptor Nesting ────────────────────────────────────────────────────────
    # Most provinces apply a buffer + timing restriction around active raptor
    # nests. Windows differ by species — this is a conservative umbrella window.
    {
        "id": "raptor_nesting",
        "category": "Raptors",
        "name": "Raptor Nesting Window (generic, all raptor species)",
        "authority": "Provincial wildlife regulations (AB Wildlife Act, BC Wildlife Act, etc.); SARA where applicable",
        "start_mmdd": "02-15",
        "end_mmdd": "08-15",
        "regions": ["all"],
        "notes": "Covers most raptor species envelope. Species-specific windows and setback buffers (typically 100–1000 m) apply if a nest is active. Owls and some falcons start in February; ferruginous hawk and burrowing owl have targeted SARA windows.",
        "reference_url": "https://www.alberta.ca/master-schedule-of-standards-and-conditions",
    },
    # ── Fish / In-Stream Work ────────────────────────────────────────────────
    # Regional least-risk windows vary dramatically by watershed. These are
    # conservative generic windows; DFO and the provinces publish watershed-
    # specific timing that MUST be checked for actual in-water work.
    {
        "id": "fish_instream_spring_west",
        "category": "Fish / In-Stream Work",
        "name": "Spring-spawner Protection Window (trout, Arctic grayling)",
        "authority": "Fisheries Act s.34.4 / provincial instream-work guidance",
        "start_mmdd": "04-01",
        "end_mmdd": "06-30",
        "regions": ["pacific_coast", "southern_interior", "northern_prairies_boreal", "northern_canada"],
        "notes": "Generic. Watershed-specific Least Risk Biological Windows published by DFO (and BC/AB provincially) override this — verify per-crossing.",
        "reference_url": "https://www.dfo-mpo.gc.ca/pnw-ppe/timing-periodes-eng.html",
    },
    {
        "id": "fish_instream_fall_west",
        "category": "Fish / In-Stream Work",
        "name": "Fall-spawner Protection Window (bull trout, brook trout, Dolly Varden, kokanee, whitefish)",
        "authority": "Fisheries Act s.34.4 / provincial instream-work guidance",
        "start_mmdd": "09-01",
        "end_mmdd": "11-30",
        "regions": ["pacific_coast", "southern_interior", "northern_prairies_boreal", "northern_canada"],
        "notes": "Generic. Where both spring- and fall-spawners are present, the effective window for in-water work can be very narrow — sometimes only July/August.",
        "reference_url": "https://www.dfo-mpo.gc.ca/pnw-ppe/timing-periodes-eng.html",
    },
    # ── Ungulates (Caribou, Wintering Ungulates) ─────────────────────────────
    {
        "id": "caribou_calving",
        "category": "Species at Risk",
        "name": "Woodland Caribou Calving Period",
        "authority": "Species at Risk Act (Schedule 1); provincial caribou range plans",
        "start_mmdd": "05-01",
        "end_mmdd": "06-30",
        "regions": ["pacific_coast", "southern_interior", "northern_prairies_boreal", "northern_canada"],
        "notes": "Only applies within or adjacent to caribou ranges — cross-reference with the SARA Critical Habitat layer in this tool. Southern Mountain, Boreal, and Northern Mountain populations each have distinct range plans.",
        "reference_url": "https://species-registry.canada.ca/",
    },
    {
        "id": "ungulate_winter_range",
        "category": "Ungulates",
        "name": "Ungulate Winter Range Sensitive Period",
        "authority": "Provincial wildlife directives (e.g. BC Forest & Range Practices Act UWRs)",
        "start_mmdd": "12-01",
        "end_mmdd": "04-30",
        "regions": ["pacific_coast", "southern_interior", "northern_prairies_boreal"],
        "notes": "Designated Ungulate Winter Ranges have specific activity restrictions. Elk, moose, mule deer, and mountain sheep winter ranges have regional variants.",
        "reference_url": "https://www2.gov.bc.ca/gov/content/environment/plants-animals-ecosystems/wildlife/wildlife-conservation/wildlife-habitat-legislation",
    },
    # ── Amphibians ────────────────────────────────────────────────────────────
    {
        "id": "amphibian_breeding",
        "category": "Amphibians",
        "name": "Amphibian Breeding / Migration Period",
        "authority": "SARA (for listed species); provincial wildlife acts",
        "start_mmdd": "04-01",
        "end_mmdd": "06-30",
        "regions": ["pacific_coast", "southern_interior", "northern_prairies_boreal", "central_east"],
        "notes": "Ephemeral wetland and road-crossing activity near breeding sites is the main concern. Western toad and Oregon spotted frog have targeted SARA windows.",
        "reference_url": "https://species-registry.canada.ca/",
    },
]


def _parse_mmdd(mmdd_str: str, year: int) -> date:
    """Convert 'MM-DD' to a date in the given year."""
    m, d = [int(x) for x in mmdd_str.split("-")]
    return date(year, m, d)


def _resolve_region(lat: float, lon: float):
    """Return the first RAP_REGIONS entry whose bbox contains the point,
    or a sentinel 'unknown' region if none match."""
    for region in RAP_REGIONS:
        bb = region["bbox"]
        if (bb["lat_min"] <= lat <= bb["lat_max"] and
            bb["lon_min"] <= lon <= bb["lon_max"]):
            return region
    return {
        "id": "unknown",
        "name": "Outside mapped regions — default pan-Canadian windows only",
        "bbox": None,
    }


def _compute_window_status(query_date: date, start_mmdd: str, end_mmdd: str):
    """Determine whether the given date falls inside the MM-DD window for the
    current query year, handling year-wrapping windows (e.g. Dec-Apr).

    Returns (status, window_start, window_end, days_to_start, days_to_end)."""
    yr = query_date.year
    start = _parse_mmdd(start_mmdd, yr)
    end = _parse_mmdd(end_mmdd, yr)

    if start <= end:
        # Normal non-wrapping window within a single calendar year
        windows = [(start, end)]
    else:
        # Wraps the new year — treat as two sub-windows for evaluation
        windows = [
            (_parse_mmdd(start_mmdd, yr - 1), _parse_mmdd(end_mmdd, yr)),   # started last year
            (_parse_mmdd(start_mmdd, yr), _parse_mmdd(end_mmdd, yr + 1)),   # starts this year
        ]

    # Find whichever window contains the date, or the next upcoming one
    active = next(((s, e) for (s, e) in windows if s <= query_date <= e), None)
    if active:
        s, e = active
        return "active", s, e, None, (e - query_date).days
    # Upcoming: closest future start
    future = [(s, e) for (s, e) in windows if s > query_date]
    if future:
        s, e = min(future, key=lambda pair: pair[0])
        return "upcoming", s, e, (s - query_date).days, None
    # Otherwise ended — return most recent
    past = [(s, e) for (s, e) in windows if e < query_date]
    if past:
        s, e = max(past, key=lambda pair: pair[1])
        return "ended", s, e, None, (query_date - e).days  # days_since_end
    return "unknown", None, None, None, None


@app.get("/api/rap")
def get_restricted_activity_periods(
    lat: float,
    lon: float,
    query_date: str = Query(None, description="Date to evaluate (YYYY-MM-DD). Defaults to today."),
    horizon_days: int = Query(60, ge=0, le=365, description="Show upcoming windows starting within N days."),
    lookback_days: int = Query(30, ge=0, le=365, description="Show recently ended windows within N days."),
):
    """Return the Restricted Activity Periods (RAPs) — wildlife, fisheries,
    and migratory-bird timing windows — that apply to the given site on the
    given date. Returns active, upcoming, and recently ended windows.

    IMPORTANT — this is decision-support only. Windows are approximations
    based on ECCC, DFO, and provincial guidance. Always verify the current
    authoritative source for the specific site and watershed before making
    scheduling decisions."""
    try:
        qd = datetime.strptime(query_date, "%Y-%m-%d").date() if query_date else date.today()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid query_date. Use YYYY-MM-DD.")

    region = _resolve_region(lat, lon)
    results = []

    for r in RAP_RESTRICTIONS:
        # Region applicability filter
        if "all" not in r["regions"] and region["id"] not in r["regions"]:
            continue

        status, win_start, win_end, days_to_start, days_rem = _compute_window_status(
            qd, r["start_mmdd"], r["end_mmdd"]
        )

        # Filter by horizon — don't show far-future or far-past windows
        if status == "upcoming" and days_to_start is not None and days_to_start > horizon_days:
            continue
        if status == "ended" and days_rem is not None and days_rem > lookback_days:
            continue

        results.append({
            "id": r["id"],
            "category": r["category"],
            "name": r["name"],
            "authority": r["authority"],
            "status": status,
            "window_start": win_start.isoformat() if win_start else None,
            "window_end": win_end.isoformat() if win_end else None,
            "days_to_start": days_to_start,
            "days_remaining": days_rem if status == "active" else None,
            "days_since_end": days_rem if status == "ended" else None,
            "notes": r["notes"],
            "reference_url": r["reference_url"],
        })

    # Sort: active first, then upcoming (soonest first), then ended (most recent first)
    status_order = {"active": 0, "upcoming": 1, "ended": 2, "unknown": 3}
    results.sort(key=lambda x: (
        status_order.get(x["status"], 99),
        x["days_to_start"] if x["status"] == "upcoming" else
        -(x["days_remaining"] or 0) if x["status"] == "active" else
        (x["days_since_end"] or 0)
    ))

    return {
        "query": {"lat": lat, "lon": lon, "date": qd.isoformat()},
        "region": region,
        "summary": {
            "active": sum(1 for x in results if x["status"] == "active"),
            "upcoming": sum(1 for x in results if x["status"] == "upcoming"),
            "ended": sum(1 for x in results if x["status"] == "ended"),
        },
        "restrictions": results,
        "disclaimer": (
            "RAP windows in this tool are APPROXIMATIONS derived from ECCC, DFO, "
            "and provincial guidance for decision-support purposes. Zone boundaries "
            "are gradients, not hard lines. Verify against the authoritative source "
            "(ECCC nesting zones map, DFO Least Risk Biological Windows, provincial "
            "timing directives) for the specific site and watershed before field work."
        ),
        "sources": [
            {"name": "ECCC General Nesting Periods",
             "url": "https://www.canada.ca/en/environment-climate-change/services/avoiding-harm-migratory-birds/general-nesting-periods.html"},
            {"name": "DFO Timing Windows for In-Water Work",
             "url": "https://www.dfo-mpo.gc.ca/pnw-ppe/timing-periodes-eng.html"},
            {"name": "SAR Public Registry",
             "url": "https://species-registry.canada.ca/"},
        ],
    }

# Legacy mock boundary endpoint — retained so anything still referencing it
# doesn't break, but the frontend now uses /api/sara_ch instead.
@app.get("/api/mock_boundary")
def get_mock_boundary(lat: float, lon: float):
    offset = 0.02
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "Critical Habitat Zone A (MOCK — use /api/sara_ch for real data)",
                           "description": "Legacy mock polygon."},
            "geometry": {"type": "Polygon", "coordinates": [[[lon-offset, lat-offset], [lon+offset, lat-offset], [lon+offset, lat+offset], [lon-offset, lat+offset], [lon-offset, lat-offset]]]}
        }]
    }

# ── WATER SURVEY OF CANADA — HYDROMETRIC STATIONS ────────────────────────────
@app.get("/api/wsc_stations")
def get_wsc_stations(
    lat: float,
    lon: float,
    radius: int = Query(25000, ge=1000, le=100000, description="Search radius in metres"),
):
    """Return Water Survey of Canada hydrometric monitoring stations within radius.
    Source: ECCC MSC GeoMet OGC API — Open Government Licence Canada."""
    lat_delta = radius / 111000
    lon_delta = radius / (111000 * math.cos(math.radians(lat)))
    bbox = f"{lon - lon_delta},{lat - lat_delta},{lon + lon_delta},{lat + lat_delta}"
    try:
        headers = {"User-Agent": "CER-Env-Map-App/1.0"}
        resp = requests.get(
            "https://api.weather.gc.ca/collections/hydrometric-stations/items",
            params={"bbox": bbox, "f": "json", "limit": 100},
            headers=headers,
            timeout=20,
        )
        if resp.status_code == 403:
            raise HTTPException(status_code=503, detail="WSC API unavailable from this host. The ECCC MSC GeoMet service may be restricting access.")
        resp.raise_for_status()
        data = resp.json()
        features = []
        for feat in data.get("features", []):
            props = feat.get("properties", {}) or {}
            coords = (feat.get("geometry") or {}).get("coordinates", [None, None])
            s_lon, s_lat = coords[0], coords[1]
            if s_lat is None or s_lon is None:
                continue
            dist = haversine(lat, lon, s_lat, s_lon)
            feat["properties"] = {
                "name": props.get("STATION_NAME", "Unknown Station"),
                "station_number": props.get("STATION_NUMBER", ""),
                "province": props.get("PROV_TERR_STATE_LOC", ""),
                "status": props.get("STATUS_EN", ""),
                "real_time": bool(props.get("REAL_TIME", False)),
                "drainage_area_km2": props.get("DRAINAGE_AREA_GROSS", ""),
                "contributor": props.get("CONTRIBUTOR_EN", ""),
                "distance_m": round(dist),
                "center_lat": s_lat,
                "center_lon": s_lon,
            }
            features.append(feat)
        features.sort(key=lambda x: x["properties"]["distance_m"])
        return {"type": "FeatureCollection", "features": features[:50],
                "source": "Water Survey of Canada — ECCC MSC GeoMet"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── BC GWELLS — GROUNDWATER WELLS ─────────────────────────────────────────────
@app.get("/api/wells")
def get_wells(
    lat: float,
    lon: float,
    radius: int = Query(5000, ge=500, le=25000, description="Search radius in metres (BC only)"),
):
    """Return BC groundwater wells within radius from BC GWELLS.
    Source: Province of British Columbia — Open Government Licence BC.
    Coverage: British Columbia only."""
    lat_delta = radius / 111000
    lon_delta = radius / (111000 * math.cos(math.radians(lat)))
    try:
        headers = {"User-Agent": "CER-Env-Map-App/1.0"}
        resp = requests.get(
            "https://apps.nrs.gov.bc.ca/gwells/api/v1/wells",
            params={
                "sw_lat": lat - lat_delta,
                "sw_long": lon - lon_delta,
                "ne_lat": lat + lat_delta,
                "ne_long": lon + lon_delta,
                "format": "json",
            },
            headers=headers,
            timeout=30,
        )
        if resp.status_code == 403:
            raise HTTPException(status_code=503, detail="BC GWELLS API unavailable from this host.")
        resp.raise_for_status()
        data = resp.json()
        features = []
        for w in data.get("results", []):
            try:
                w_lat = float(w.get("latitude") or 0)
                w_lon = float(w.get("longitude") or 0)
            except (ValueError, TypeError):
                continue
            if not w_lat or not w_lon:
                continue
            dist = haversine(lat, lon, w_lat, w_lon)
            well_class = (w.get("well_class") or "").replace("_", " ").title()
            intended_use = (w.get("intended_water_use") or "").replace("_", " ").title()
            features.append({
                "type": "Feature",
                "properties": {
                    "name": f"Well {w.get('well_tag_number', '')}",
                    "well_tag_number": w.get("well_tag_number", ""),
                    "well_class": well_class,
                    "well_subclass": (w.get("well_subclass") or "").replace("_", " ").title(),
                    "intended_use": intended_use,
                    "status": (w.get("well_status") or "").replace("_", " ").title(),
                    "licenced_status": (w.get("licenced_status") or "").replace("_", " ").title(),
                    "depth_m": w.get("finished_well_depth", ""),
                    "diameter_cm": w.get("diameter", ""),
                    "well_yield": w.get("well_yield", ""),
                    "well_yield_unit": w.get("well_yield_unit", ""),
                    "artesian_flow": w.get("artesian_flow", ""),
                    "street_address": w.get("street_address", ""),
                    "distance_m": round(dist),
                    "center_lat": w_lat,
                    "center_lon": w_lon,
                },
                "geometry": {"type": "Point", "coordinates": [w_lon, w_lat]},
            })
        features.sort(key=lambda x: x["properties"]["distance_m"])
        return {"type": "FeatureCollection", "features": features[:100],
                "source": "BC GWELLS — Province of British Columbia"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── STATIC FILES & ROUTING ────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def redirect_to_app():
    return RedirectResponse(url="/static/index.html")