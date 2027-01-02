# Vendored libraries

Loaded by index.html only when someone adds their own file (Add your own map file). Copied unchanged from npm.

| File | Package | Licence |
|---|---|---|
| shp-6.2.0.min.js | shpjs 6.2.0 (shapefile reader, reprojects using the .prj) | MIT — LICENSE-shpjs.md |
| togeojson-7.1.4.umd.js | @tmcw/togeojson 7.1.4 (KML to GeoJSON) | BSD-2-Clause — LICENSE-togeojson.txt |
| jszip-3.10.1.min.js | jszip 3.10.1 (opens KMZ archives) | MIT or GPLv3 — LICENSE-jszip.md |
| fzstd-0.1.1.umd.js | fzstd 0.1.1 (Zstandard decompression, for Land change; loaded when that tool is used) | MIT — LICENSE-fzstd.txt |

## Data

| File | Source | Licence |
|---|---|---|
| canada-extent.js | Canada outline from Natural Earth 1:10m admin-0 countries, buffered 12 nmi (22.2 km) seaward, minus US/Greenland/St Pierre land, enclosed waters filled, simplified about 100 m. Loaded at start-up to grey out the map outside Canada. | Public domain |

## Images

| File | Source | Licence |
|---|---|---|
| google-maps-logo.svg | Google Maps attribution assets (logo with dark outline), unchanged. Shown on the map while a Google base map is on, as the [Map Tiles API policies](https://developers.google.com/maps/documentation/tile/policies) require. | Google trademark, used under those policies |
