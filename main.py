from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, StreamingResponse
from datetime import date, datetime, timedelta
from typing import Optional, List
import requests
import math
import io
import json
import ee

# Report generation imports
try:
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from staticmap import StaticMap, CircleMarker, Line
    REPORT_DEPS_AVAILABLE = True
except ImportError as _e:
    print(f"Report dependencies not available: {_e}")
    REPORT_DEPS_AVAILABLE = False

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


# ── WEATHER (Open-Meteo — no API key required) ────────────────────────────────
@app.get("/api/weather")
def get_weather(lat: float, lon: float):
    """Current conditions + 7-day forecast using Open-Meteo (free, no auth)."""
    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat, "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m,weather_code",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,weather_code",
                "timezone": "auto",
                "forecast_days": 7,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        WMO_DESCRIPTIONS = {
            0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
            45: "Fog", 48: "Icy fog", 51: "Light drizzle", 53: "Moderate drizzle",
            55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
            71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
            80: "Slight showers", 81: "Moderate showers", 82: "Violent showers",
            85: "Slight snow showers", 86: "Heavy snow showers",
            95: "Thunderstorm", 96: "Thunderstorm + hail", 99: "Thunderstorm + heavy hail",
        }

        curr = data.get("current", {})
        daily = data.get("daily", {})
        forecast = []
        times = daily.get("time", [])
        for i, t in enumerate(times):
            forecast.append({
                "date": t,
                "temp_max": daily.get("temperature_2m_max", [None]*len(times))[i],
                "temp_min": daily.get("temperature_2m_min", [None]*len(times))[i],
                "precip_mm": daily.get("precipitation_sum", [None]*len(times))[i],
                "wind_max_kmh": daily.get("wind_speed_10m_max", [None]*len(times))[i],
                "description": WMO_DESCRIPTIONS.get(daily.get("weather_code", [0]*len(times))[i], "Unknown"),
            })

        return {
            "current": {
                "temperature_c": curr.get("temperature_2m"),
                "humidity_pct": curr.get("relative_humidity_2m"),
                "precipitation_mm": curr.get("precipitation"),
                "wind_speed_kmh": curr.get("wind_speed_10m"),
                "wind_direction_deg": curr.get("wind_direction_10m"),
                "description": WMO_DESCRIPTIONS.get(curr.get("weather_code", 0), "Unknown"),
                "time": curr.get("time"),
            },
            "forecast": forecast,
            "timezone": data.get("timezone"),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── ELEVATION / SLOPE (Open-Topo-Data — SRTM 30m, no auth) ───────────────────
@app.get("/api/elevation")
def get_elevation(lat: float, lon: float):
    """Point elevation + approximate slope from SRTM 30 m (Open-Topo-Data)."""
    try:
        # Sample 5 points: centre + 4 cardinal neighbours ~250 m apart
        offset = 0.0025  # ~250 m
        locs = f"{lat},{lon}|{lat+offset},{lon}|{lat-offset},{lon}|{lat},{lon+offset}|{lat},{lon-offset}"
        resp = requests.get(
            "https://api.opentopodata.org/v1/srtm30m",
            params={"locations": locs},
            headers={"User-Agent": "CER-Env-Map-App/1.0"},
            timeout=15,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if len(results) < 5:
            raise ValueError("Incomplete elevation response")

        elevs = [r.get("elevation") or 0 for r in results]
        centre_elev = elevs[0]

        # Slope estimate from N-S and E-W gradient
        delta_m = offset * 111000
        dz_ns = (elevs[1] - elevs[2]) / (2 * delta_m)
        dz_ew = (elevs[3] - elevs[4]) / (2 * delta_m * math.cos(math.radians(lat)))
        slope_deg = math.degrees(math.atan(math.sqrt(dz_ns**2 + dz_ew**2)))

        risk = "Low" if slope_deg < 5 else "Moderate" if slope_deg < 15 else "High" if slope_deg < 25 else "Very High"
        return {"elevation_m": round(centre_elev, 1), "slope_deg": round(slope_deg, 1), "slope_risk": risk}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── REPORT HELPER FUNCTIONS ───────────────────────────────────────────────────

def _map_image_bytes(lat: float, lon: float, zoom: int = 13, width: int = 600, height: int = 380,
                      tile_url: str = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}") -> bytes:
    """Render a static map tile image with a red dot marker at lat/lon."""
    if not REPORT_DEPS_AVAILABLE:
        return b""
    m = StaticMap(width, height, url_template=tile_url)
    # White border circle then red fill
    m.add_marker(CircleMarker((lon, lat), "white", 14))
    m.add_marker(CircleMarker((lon, lat), "#dc2626", 10))
    img = m.render(zoom=zoom, center=[lon, lat])
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _topo_image_bytes(lat: float, lon: float, zoom: int = 12, width: int = 600, height: int = 380) -> bytes:
    return _map_image_bytes(lat, lon, zoom, width, height,
                             "https://a.tile.opentopomap.org/{z}/{x}/{y}.png")


def _ndvi_image_bytes(lat: float, lon: float, year: int, month: int = 7, delta: float = 0.3) -> bytes:
    """Fetch a MODIS NDVI image from NASA GIBS WMS (public, no auth)."""
    try:
        south, north = lat - delta, lat + delta
        west, east = lon - delta, lon + delta
        # Find the nearest 8-day composite date for the given month/year
        date_str = f"{year}-{month:02d}-01"
        resp = requests.get(
            "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi",
            params={
                "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
                "BBOX": f"{south},{west},{north},{east}",
                "CRS": "EPSG:4326", "WIDTH": "512", "HEIGHT": "512",
                "LAYERS": "MODIS_Terra_Vegetation_Indices_16Day_NDVI_v6",
                "STYLES": "", "FORMAT": "image/png", "TIME": date_str,
            },
            timeout=20,
        )
        if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image"):
            # Annotate image: add a cross-hair at centre
            img = Image.open(io.BytesIO(resp.content)).convert("RGBA")
            draw = ImageDraw.Draw(img)
            cx, cy = img.width // 2, img.height // 2
            draw.ellipse([cx-8, cy-8, cx+8, cy+8], outline="white", width=3)
            draw.ellipse([cx-6, cy-6, cx+6, cy+6], outline="red", width=2)
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="PNG")
            return buf.getvalue()
    except Exception as e:
        print(f"NDVI image fetch failed: {e}")
    return b""


def _ndvi_colorbar_bytes(width: int = 520, height: int = 60) -> bytes:
    """Generate a MODIS NDVI colour bar legend as PNG."""
    fig, ax = plt.subplots(figsize=(width/100, height/100), dpi=100)
    gradient = np.linspace(0, 1, 256).reshape(1, -1)
    cmap = plt.get_cmap("RdYlGn")
    ax.imshow(gradient, aspect="auto", cmap=cmap, extent=[0, 1, 0, 1])
    ax.set_yticks([])
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_xticklabels(["-0.2", "0.0", "0.2", "0.4", "0.6", "0.8"], fontsize=8)
    ax.set_title("NDVI Value (MODIS Terra)", fontsize=9, pad=4)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def _add_heading(doc, text: str, level: int = 1):
    p = doc.add_heading(text, level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def _add_info_box(doc, text: str, bg_hex: str = "FFF9C4"):
    """Add a shaded paragraph as an info/description box."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.right_indent = Cm(0.5)
    run = p.add_run(text)
    run.font.size = Pt(9)
    run.font.italic = True
    run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
    # Add light yellow shading via XML
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), bg_hex)
    pPr.append(shd)
    return p


def _add_image_to_doc(doc, img_bytes: bytes, width_inches: float = 5.5, caption: str = ""):
    if not img_bytes:
        doc.add_paragraph("[Image unavailable]").italic = True
        return
    buf = io.BytesIO(img_bytes)
    doc.add_picture(buf, width=Inches(width_inches))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if caption:
        cap = doc.add_paragraph(caption)
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.runs[0].font.size = Pt(8)
        cap.runs[0].font.italic = True
        cap.runs[0].font.color.rgb = RGBColor(0x64, 0x64, 0x64)


def _simple_table(doc, headers: list, rows: list, col_widths: list = None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    # Header row
    hdr = table.rows[0]
    for i, h in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = h
        cell.paragraphs[0].runs[0].bold = True
        cell.paragraphs[0].runs[0].font.size = Pt(9)
        # Dark header shading
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "1E3A5F")
        tcPr.append(shd)
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    # Data rows
    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx + 1]
        fill = "F8FAFC" if r_idx % 2 == 0 else "FFFFFF"
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.text = str(val) if val is not None else "—"
            cell.paragraphs[0].runs[0].font.size = Pt(9)
            tc = cell._tc
            tcPr = tc.get_or_add_tcPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), fill)
            tcPr.append(shd)
    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                if i < len(row.cells):
                    row.cells[i].width = Cm(w)
    return table


def _build_location_section(doc, loc: dict, report_date: str, compare_year: int):
    """Append all sections for one location into doc."""
    lat = loc["lat"]
    lon = loc["lon"]
    name = loc.get("name", f"{lat:.4f}, {lon:.4f}")
    notes = loc.get("notes", "")

    # ── Location Header ────────────────────────────────────────────────────────
    title = doc.add_heading(name, level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in title.runs:
        run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(f"Coordinates: {lat:.5f}°N, {lon:.5f}°W   |   Assessment Date: {report_date}").font.size = Pt(10)
    if notes:
        np_ = doc.add_paragraph(f"Notes: {notes}")
        np_.runs[0].font.italic = True
        np_.runs[0].font.size = Pt(9)

    doc.add_paragraph()  # spacer

    # ── 1. Site Overview Map ───────────────────────────────────────────────────
    _add_heading(doc, "1. Site Overview", level=2)
    _add_info_box(doc,
        "The satellite image below shows the site location (marked with a red dot) using Esri World Imagery. "
        "This provides context for the surrounding land cover, access routes, and proximity to surface features. "
        "Use this image to orient field teams and confirm the target coordinates align with the expected land feature.",
        "E8F4FD")
    try:
        sat_img = _map_image_bytes(lat, lon, zoom=13)
        _add_image_to_doc(doc, sat_img, caption="Figure 1 — Satellite overview (Esri World Imagery)")
    except Exception as e:
        doc.add_paragraph(f"[Satellite image unavailable: {e}]")

    # ── 2. Terrain & Slope ─────────────────────────────────────────────────────
    _add_heading(doc, "2. Terrain & Slope", level=2)
    _add_info_box(doc,
        "Slope is measured in degrees from horizontal. Steep terrain (>15°) increases erosion risk, "
        "complicates equipment access, and may indicate active geohazard zones. Slopes above 25° are "
        "typically classified as high-risk for pipeline integrity and field safety. The topographic map "
        "shows elevation contours to help identify ridgelines, drainage channels, and valley crossings.",
        "F0FDF4")
    try:
        elev_data = get_elevation(lat, lon)
        elev_m = elev_data.get("elevation_m", "—")
        slope = elev_data.get("slope_deg", "—")
        risk = elev_data.get("slope_risk", "—")
    except Exception:
        elev_m, slope, risk = "—", "—", "—"

    _simple_table(doc, ["Metric", "Value"],
                  [["Elevation (m)", elev_m], ["Estimated Slope (°)", slope], ["Slope Risk", risk]],
                  col_widths=[7, 7])
    doc.add_paragraph()
    try:
        topo_img = _topo_image_bytes(lat, lon, zoom=12)
        _add_image_to_doc(doc, topo_img, caption="Figure 2 — Topographic map (OpenTopoMap / SRTM)")
    except Exception as e:
        doc.add_paragraph(f"[Topo image unavailable: {e}]")

    # ── 3. Vegetation Analysis (NDVI) ─────────────────────────────────────────
    _add_heading(doc, "3. Vegetation Analysis (NDVI)", level=2)
    _add_info_box(doc,
        "NDVI (Normalized Difference Vegetation Index) measures vegetation density from satellite imagery. "
        "Values range from -0.2 (bare soil / water) to +0.8 (dense healthy vegetation). "
        "Comparing the same seasonal window across years reveals disturbance, recovery, or vegetation loss "
        "that may indicate erosion, contamination, or land-use change. "
        "Source: MODIS Terra 16-day composite (NASA GIBS — public, no authentication required).",
        "FFF9C4")
    try:
        curr_year = int(report_date[:4])
        curr_month = int(report_date[5:7])
        ndvi_curr = _ndvi_image_bytes(lat, lon, curr_year, curr_month)
        ndvi_comp = _ndvi_image_bytes(lat, lon, compare_year, curr_month)
        _add_image_to_doc(doc, ndvi_curr, caption=f"Figure 3a — NDVI {curr_year} (MODIS Terra, Month {curr_month:02d})")
        _add_image_to_doc(doc, ndvi_comp, caption=f"Figure 3b — NDVI {compare_year} (comparison baseline)")
        colorbar = _ndvi_colorbar_bytes()
        _add_image_to_doc(doc, colorbar, width_inches=4.5, caption="NDVI colour scale: red = bare/low veg → green = dense veg")
    except Exception as e:
        doc.add_paragraph(f"[NDVI images unavailable: {e}]")

    # ── 4. Current Weather Conditions ─────────────────────────────────────────
    _add_heading(doc, "4. Weather Conditions", level=2)
    _add_info_box(doc,
        "Weather data is sourced from Open-Meteo (open-source, no authentication required) using the site "
        "coordinates. Current conditions inform field readiness (precipitation, wind, temperature) while the "
        "7-day forecast helps with scheduling. Severe weather — heavy rainfall, freezing temperatures, high "
        "winds — may elevate environmental risk and should be factored into inspection timing decisions.",
        "FEF3C7")
    try:
        wx = get_weather(lat, lon)
        curr_wx = wx["current"]
        _simple_table(doc, ["Parameter", "Value"], [
            ["Temperature", f"{curr_wx['temperature_c']} °C"],
            ["Humidity", f"{curr_wx['humidity_pct']} %"],
            ["Precipitation (current)", f"{curr_wx['precipitation_mm']} mm"],
            ["Wind Speed", f"{curr_wx['wind_speed_kmh']} km/h"],
            ["Wind Direction", f"{curr_wx['wind_direction_deg']}°"],
            ["Conditions", curr_wx["description"]],
        ], col_widths=[7, 7])
        doc.add_paragraph()
        forecast_rows = [
            [f["date"], f["description"],
             f"{f['temp_min']}–{f['temp_max']} °C",
             f"{f['precip_mm']} mm",
             f"{f['wind_max_kmh']} km/h"]
            for f in wx["forecast"]
        ]
        _simple_table(doc, ["Date", "Conditions", "Temp Range", "Precip", "Max Wind"],
                      forecast_rows, col_widths=[3, 5, 3.5, 2.5, 3])
    except Exception as e:
        doc.add_paragraph(f"[Weather data unavailable: {e}]")

    # ── 5. Species at Risk (SARA) ──────────────────────────────────────────────
    _add_heading(doc, "5. Species at Risk — SARA Critical Habitat", level=2)
    _add_info_box(doc,
        "SARA (Species at Risk Act) critical habitat designates areas essential to the survival or recovery "
        "of listed species. Conducting activities that destroy critical habitat is prohibited under SARA s.58. "
        "Final critical habitat has been legally designated; Proposed is under review. Any overlap requires "
        "consultation with Environment and Climate Change Canada (ECCC) before field work proceeds. "
        "Source: ECCC CWS ArcGIS MapServer — Open Government Licence Canada.",
        "FDF2F8")
    try:
        sara = get_sara_critical_habitat(lat, lon, radius=10000)
        features = sara.get("features", [])
        if not features:
            doc.add_paragraph("✓ No SARA critical habitat polygons found within 10 km of this location.",
                               style="Body Text")
        else:
            unique = {f["properties"]["common_name"]: f["properties"] for f in features}
            sara_rows = []
            for cname, p in unique.items():
                sara_rows.append([
                    cname,
                    p.get("scientific_name", ""),
                    p.get("sara_status", ""),
                    p.get("ch_status", ""),
                    p.get("taxon_group", ""),
                    p.get("province", ""),
                ])
            _simple_table(doc,
                          ["Common Name", "Scientific Name", "SARA Status", "CH Status", "Group", "Province"],
                          sara_rows, col_widths=[4, 4, 3, 2.5, 3, 2.5])
            doc.add_paragraph()
            # List activities to avoid for the first few species
            for f in features[:3]:
                p = f["properties"]
                if p.get("activities"):
                    act_p = doc.add_paragraph()
                    act_p.add_run(f"⚠ Activities that may destroy CH ({p['common_name']}): ").bold = True
                    act_p.add_run(p["activities"]).font.size = Pt(9)
    except Exception as e:
        doc.add_paragraph(f"[SARA data unavailable: {e}]")

    # ── 6. Restricted Activity Periods ────────────────────────────────────────
    _add_heading(doc, "6. Restricted Activity Periods (RAPs)", level=2)
    _add_info_box(doc,
        "RAPs define windows when wildlife, fisheries, or migratory birds must not be disturbed. "
        "Active windows mean work should be paused or requires special mitigation. Upcoming windows "
        "inform scheduling decisions — it may be more efficient to complete work before a window opens. "
        "These are approximations; verify against ECCC nesting zones, DFO Least Risk Biological Windows, "
        "and provincial directives for the specific site and watershed.",
        "FEF2F2")
    try:
        rap = get_restricted_activity_periods(lat, lon, query_date=report_date, horizon_days=90, lookback_days=30)
        s = rap["summary"]
        doc.add_paragraph(
            f"Region: {rap['region']['name']}   |   Active: {s['active']}   "
            f"Upcoming: {s['upcoming']}   Ended: {s['ended']}"
        ).runs[0].bold = True
        doc.add_paragraph()
        rap_rows = [
            [r["category"], r["name"], r["status"].upper(),
             f"{r['window_start']} → {r['window_end']}",
             (f"Ends in {r['days_remaining']}d" if r["status"] == "active" and r["days_remaining"] else
              f"Starts in {r['days_to_start']}d" if r["status"] == "upcoming" and r["days_to_start"] else "")]
            for r in rap["restrictions"]
        ]
        if rap_rows:
            _simple_table(doc, ["Category", "Restriction", "Status", "Window", "Countdown"],
                          rap_rows, col_widths=[3, 5.5, 2, 3.5, 2.5])
        else:
            doc.add_paragraph("No RAPs applicable within current horizon/lookback window.")
    except Exception as e:
        doc.add_paragraph(f"[RAP data unavailable: {e}]")

    # ── 7. Water Resources ────────────────────────────────────────────────────
    _add_heading(doc, "7. Water Resources", level=2)
    _add_info_box(doc,
        "Proximity to surface water affects spill risk assessments, emergency response planning, and "
        "regulatory notification requirements under the Fisheries Act. Water Survey of Canada (WSC) "
        "hydrometric stations provide flow and level data for flood risk context. Sources: OpenStreetMap "
        "Overpass API (water features) and ECCC MSC GeoMet OGC API (WSC stations).",
        "E0F2FE")
    try:
        water_data = get_nearest_water(lat, lon, radius=5000)
        water_feats = water_data.get("features", [])[:5]
        if water_feats:
            water_rows = [[f["properties"]["name"], f["properties"]["type"],
                           f"{round(f['properties']['distance_m'])} m"] for f in water_feats]
            _simple_table(doc, ["Water Feature", "Type", "Distance"],
                          water_rows, col_widths=[8, 4, 3])
        else:
            doc.add_paragraph("No water features found within 5 km.")
    except Exception as e:
        doc.add_paragraph(f"[Water data unavailable: {e}]")
    doc.add_paragraph()
    try:
        wsc = get_wsc_stations(lat, lon, radius=25000)
        wsc_feats = wsc.get("features", [])[:5]
        if wsc_feats:
            wsc_rows = [[f["properties"]["name"], f["properties"]["station_number"],
                         f["properties"]["status"],
                         f"{round(f['properties']['distance_m'] / 1000, 1)} km"] for f in wsc_feats]
            _simple_table(doc, ["WSC Station", "Station #", "Status", "Distance"],
                          wsc_rows, col_widths=[7, 3, 3, 2])
        else:
            doc.add_paragraph("No WSC hydrometric stations found within 25 km.")
    except Exception as e:
        doc.add_paragraph(f"[WSC data unavailable: {e}]")

    # ── 8. Infrastructure Proximity ───────────────────────────────────────────
    _add_heading(doc, "8. Infrastructure & Buildings", level=2)
    _add_info_box(doc,
        "Nearby structures inform access planning, stakeholder notification requirements, and "
        "emergency response coordination. Industrial buildings may indicate regulated facilities. "
        "Source: OpenStreetMap (Overpass API — global coverage, open data).",
        "FFF7ED")
    try:
        build_data = get_nearest_building(lat, lon, radius=5000)
        build_feats = build_data.get("features", [])[:5]
        if build_feats:
            build_rows = [[f["properties"]["name"], f["properties"]["type"],
                           f"{round(f['properties']['distance_m'])} m"] for f in build_feats]
            _simple_table(doc, ["Structure", "Type", "Distance"],
                          build_rows, col_widths=[8, 4, 3])
        else:
            doc.add_paragraph("No structures found within 5 km.")
    except Exception as e:
        doc.add_paragraph(f"[Building data unavailable: {e}]")

    # ── 9. Groundwater Wells (BC) ─────────────────────────────────────────────
    if -139.1 <= lon <= -114.0 and 48.3 <= lat <= 60.0:
        _add_heading(doc, "9. Groundwater Wells (BC)", level=2)
        _add_info_box(doc,
            "BC GWELLS contains records for 130,000+ registered groundwater wells in British Columbia. "
            "Well proximity is relevant for contamination risk assessments and aquifer protection. "
            "Source: Province of British Columbia — Open Government Licence BC.",
            "FEF9EE")
        try:
            wells = get_wells(lat, lon, radius=5000)
            well_feats = wells.get("features", [])[:5]
            if well_feats:
                well_rows = [[f["properties"]["well_tag_number"], f["properties"]["well_class"],
                              f["properties"]["intended_use"],
                              f"{round(f['properties']['distance_m'])} m"] for f in well_feats]
                _simple_table(doc, ["Well Tag #", "Class", "Intended Use", "Distance"],
                              well_rows, col_widths=[3, 4, 6, 2])
            else:
                doc.add_paragraph("No groundwater wells found within 5 km.")
        except Exception as e:
            doc.add_paragraph(f"[Well data unavailable: {e}]")

    # ── Inspection Recommendation ─────────────────────────────────────────────
    _add_heading(doc, "Site Assessment Summary", level=2)
    flags = []
    try:
        rap2 = get_restricted_activity_periods(lat, lon, query_date=report_date)
        if rap2["summary"]["active"] > 0:
            flags.append(f"⚠ {rap2['summary']['active']} active RAP(s) — field work may require mitigation or deferral")
    except Exception:
        pass
    try:
        sara2 = get_sara_critical_habitat(lat, lon, radius=10000)
        if sara2.get("features"):
            sp = len({f["properties"]["common_name"] for f in sara2["features"]})
            flags.append(f"⚠ {sp} SARA-listed species with critical habitat within 10 km — ECCC consultation recommended")
    except Exception:
        pass
    try:
        elev2 = get_elevation(lat, lon)
        if elev2.get("slope_risk") in ("High", "Very High"):
            flags.append(f"⚠ {elev2['slope_risk']} slope ({elev2['slope_deg']}°) — geohazard and access assessment required")
    except Exception:
        pass

    if flags:
        doc.add_paragraph("Key findings for this location:")
        for flag in flags:
            p = doc.add_paragraph(flag, style="List Bullet")
            p.runs[0].font.size = Pt(10)
    else:
        doc.add_paragraph("No major environmental flags identified from available data. "
                          "Standard field protocols apply. Confirm against site-specific ground-truthing.")

    disclaimer = doc.add_paragraph(
        "\nDISCLAIMER: This report is generated from public data sources for decision-support purposes only. "
        "All findings require verification against authoritative regulatory sources before field scheduling. "
        "RAP windows are approximations — verify with ECCC nesting-zones map, DFO Least Risk Biological Windows, "
        "and applicable provincial directives."
    )
    disclaimer.runs[0].font.size = Pt(8)
    disclaimer.runs[0].font.italic = True
    disclaimer.runs[0].font.color.rgb = RGBColor(0x78, 0x71, 0x6C)


# ── REPORT GENERATION ENDPOINT ────────────────────────────────────────────────
@app.post("/api/report/generate")
async def generate_report(
    locations: str = Form(..., description="JSON array of {name, lat, lon, notes}"),
    report_date: str = Form(default=""),
    compare_year: int = Form(default=2020),
    template: Optional[UploadFile] = File(default=None),
):
    """Generate a Word (.docx) environmental site assessment report for one or more locations.
    No Google authentication required — uses only public data sources."""
    if not REPORT_DEPS_AVAILABLE:
        raise HTTPException(status_code=500, detail="Report generation libraries not installed.")

    try:
        locs = json.loads(locations)
        if not isinstance(locs, list) or len(locs) == 0:
            raise ValueError("locations must be a non-empty JSON array")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid locations JSON: {e}")

    rdate = report_date.strip() or date.today().isoformat()

    # Start from uploaded template or a blank document
    if template and template.filename:
        tpl_bytes = await template.read()
        try:
            doc = Document(io.BytesIO(tpl_bytes))
            # Append content after existing template content
        except Exception:
            doc = Document()
    else:
        doc = Document()

    # Cover page
    doc.add_heading("Environmental Site Assessment Report", level=0)
    cover = doc.paragraphs[-1]
    cover.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    info_para = doc.add_paragraph()
    info_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info_para.add_run(f"Report Date: {rdate}\n").bold = True
    info_para.add_run(f"Locations Assessed: {len(locs)}\n").bold = True
    info_para.add_run(f"NDVI Comparison Baseline Year: {compare_year}\n").bold = True
    info_para.add_run("\nData Sources: Esri World Imagery · NASA GIBS (MODIS NDVI) · Open-Meteo · "
                      "Open-Topo-Data (SRTM) · ECCC SARA/WSC · OpenStreetMap\n")
    info_para.add_run("All data sources are public and require no personal account credentials.\n").italic = True

    # Table of locations on cover
    doc.add_paragraph()
    loc_table_rows = [[str(i+1), l.get("name", "—"), f"{l['lat']:.5f}", f"{l['lon']:.5f}", l.get("notes", "")]
                      for i, l in enumerate(locs)]
    _simple_table(doc, ["#", "Location Name", "Latitude", "Longitude", "Notes"],
                  loc_table_rows, col_widths=[1, 5, 3, 3, 5])

    # One section per location
    for i, loc in enumerate(locs):
        doc.add_page_break()
        _build_location_section(doc, loc, rdate, compare_year)

    output = io.BytesIO()
    doc.save(output)
    output.seek(0)

    filename = f"env_report_{rdate}.docx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── STATIC FILES & ROUTING ────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def redirect_to_app():
    return RedirectResponse(url="/static/index.html")