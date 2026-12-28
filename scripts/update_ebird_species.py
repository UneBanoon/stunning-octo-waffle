#!/usr/bin/env python3
"""List the bird species in eBird's Canadian records on GBIF, in data/ebird-species.json.

GBIF's area searches answer with species numbers, not names. Looking each one up from the page would run into
GBIF's request limit, so the names are kept here: {number: [English name, scientific name, IUCN category]}.
Run it again after eBird's yearly release on GBIF (about October). It takes about 8 minutes. A species that is not
in the file still works: the page looks up its name.

Usage: python3 scripts/update_ebird_species.py
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

API = 'https://api.gbif.org/v1/occurrence/search?country=CA&datasetKey=4fa7b334-ce0d-4e88-aaae-2e0c138d049e'
OUT = Path(__file__).resolve().parent.parent / 'data' / 'ebird-species.json'


def get(query):
    for attempt in range(6):
        try:
            with urllib.request.urlopen(f'{API}&{query}', timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f'GBIF did not answer: {query}')


keys = [c['name'] for c in get('limit=0&facet=speciesKey&facetLimit=5000')['facets'][0]['counts']]
if len(keys) < 500:
    raise SystemExit(f'Only {len(keys)} species came back, so the file was left as it is.')
species = {}
for key in sorted(keys, key=int):
    rec = get(f'limit=1&speciesKey={key}')['results'][0]
    species[key] = [rec.get('vernacularName') or rec['species'], rec['species'], rec.get('iucnRedListCategory', '')]
    time.sleep(0.05)
OUT.write_text('{\n' + ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, ensure_ascii=False)}' for k, v in species.items()) + '\n}\n', encoding='utf-8')
print(f'{len(species)} species written to {OUT}')
